#include "recorder.h"

#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#include "driver/sdmmc_host.h"
#include "esp_log.h"
#include "esp_random.h"
#include "esp_vfs_fat.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "sdmmc_cmd.h"

// Waveshare V2 11_FactoryProgram uses native one-bit SDMMC on these pins.
enum { SD_CMD = 39, SD_D0 = 40, SD_CLK = 41, QUEUE_SAMPLES = 128 };
#define SD_MOUNT "/sdcard"

static portMUX_TYPE status_lock = portMUX_INITIALIZER_UNLOCKED;
static recorder_status_t status;
static bool live;
static QueueHandle_t queue;
static TaskHandle_t worker;

static sdmmc_card_t *card;
static FILE *log_file;
static TickType_t last_sync;

recorder_status_t recorder_status(void)
{
    portENTER_CRITICAL(&status_lock);
    recorder_status_t copy = status;
    portEXIT_CRITICAL(&status_lock);
    return copy;
}

const char *recorder_sd_name(sd_state_t state)
{
    static const char *const names[] = {"checking", "unavailable", "ready", "error"};
    return names[state];
}

const char *recorder_state_name(record_state_t state)
{
    static const char *const names[] = {"off", "starting", "recording", "stopping", "error"};
    return names[state];
}

bool recorder_request(bool start)
{
    portENTER_CRITICAL(&status_lock);
    bool allowed = start
        ? live && status.sd == SD_READY && (status.state == RECORD_OFF || status.state == RECORD_ERROR)
        : status.state == RECORD_ON || status.state == RECORD_STARTING;
    if (allowed) {
        status.state = start ? RECORD_STARTING : RECORD_STOPPING;
        if (start) {
            status.samples = status.drops = 0;
            status.file_bytes = 0;
            status.error = 0;
            status.file[0] = '\0';
        }
    }
    portEXIT_CRITICAL(&status_lock);
    if (allowed) xTaskNotifyGive(worker);
    return allowed;
}

void recorder_live(bool available)
{
    portENTER_CRITICAL(&status_lock);
    live = available;
    portEXIT_CRITICAL(&status_lock);
    if (!available) recorder_request(false);
}

void recorder_submit(const wing_sample_t *sample)
{
    if (recorder_status().state == RECORD_ON && xQueueSend(queue, sample, 0) != pdTRUE) {
        portENTER_CRITICAL(&status_lock);
        ++status.drops;
        portEXIT_CRITICAL(&status_lock);
    }
}

static void update_card(void)
{
    esp_err_t code;
    if (card) {
        code = sdmmc_get_status(card);
        if (code != ESP_OK) {
            esp_vfs_fat_sdcard_unmount(SD_MOUNT, card);
            card = NULL;
        }
    } else {
        const esp_vfs_fat_sdmmc_mount_config_t config = {
            .format_if_mount_failed = false, .max_files = 2,
        };
        sdmmc_host_t host = SDMMC_HOST_DEFAULT();
        sdmmc_slot_config_t slot = SDMMC_SLOT_CONFIG_DEFAULT();
        slot.width = 1;
        slot.cmd = SD_CMD;
        slot.d0 = SD_D0;
        slot.clk = SD_CLK;
        code = esp_vfs_fat_sdmmc_mount(SD_MOUNT, &host, &slot, &config, &card);
    }
    portENTER_CRITICAL(&status_lock);
    status.sd = code == ESP_OK ? SD_READY : code == ESP_ERR_TIMEOUT || code == ESP_ERR_NOT_FOUND
        ? SD_UNAVAILABLE : SD_ERROR;
    if (status.state == RECORD_OFF) status.error = code;
    portEXIT_CRITICAL(&status_lock);
}

static void finish_record(int error)
{
    uint64_t file_bytes = 0;
    if (log_file) {
        if (fflush(log_file) != 0 && !error) error = errno ? errno : EIO;
        if (fsync(fileno(log_file)) != 0 && !error) error = errno ? errno : EIO;
        if (!error) {
            struct stat info;
            if (fstat(fileno(log_file), &info) != 0) error = errno ? errno : EIO;
            else file_bytes = info.st_size;
        }
        if (fclose(log_file) != 0 && !error) error = errno ? errno : EIO;
        log_file = NULL;
    }
    UBaseType_t abandoned = uxQueueMessagesWaiting(queue);
    xQueueReset(queue);
    portENTER_CRITICAL(&status_lock);
    status.state = error ? RECORD_ERROR : RECORD_OFF;
    status.error = error;
    status.file_bytes = error ? 0 : file_bytes;
    status.drops += abandoned;
    portEXIT_CRITICAL(&status_lock);
}

static void open_record(void)
{
    static const char columns[] =
        "device_id,session,packet_sequence,sample_sequence,sensor_us,receiver_us,validity,type,"
        "pressure_u24,temperature_i24,x_i16,y_i16,z_i16\n";
    char filename[13];
    char path[sizeof(SD_MOUNT) + sizeof(filename) + 1];
    int fd = -1;
    for (unsigned attempt = 0; attempt < 8; ++attempt) {
        snprintf(filename, sizeof(filename), "W%07" PRIu32 ".CSV", esp_random() % UINT32_C(10000000));
        snprintf(path, sizeof(path), "%s/%s", SD_MOUNT, filename);
        fd = open(path, O_WRONLY | O_CREAT | O_EXCL, 0666);
        if (fd >= 0 || errno != EEXIST) break;
    }
    if (fd < 0) {
        finish_record(errno ? errno : EIO);
        return;
    }
    log_file = fdopen(fd, "w");
    if (!log_file) {
        int error = errno;
        close(fd);
        finish_record(error ? error : EIO);
        return;
    }
    if (fputs(columns, log_file) == EOF || fflush(log_file) != 0 || fsync(fd) != 0) {
        finish_record(errno ? errno : EIO);
        return;
    }
    last_sync = xTaskGetTickCount();
    portENTER_CRITICAL(&status_lock);
    memcpy(status.file, filename, sizeof(filename));
    if (status.state == RECORD_STARTING) status.state = RECORD_ON;
    portEXIT_CRITICAL(&status_lock);
}

static bool write_record(const wing_sample_t *sample)
{
    if (fprintf(log_file, "%016" PRIX64 ",%" PRIu32 ",%" PRIu32 ",%" PRIu32 ",%" PRIu64 ",%" PRIu64 ",%" PRIu32 ",",
                sample->hardware_id, sample->session, sample->packet, sample->sequence,
                sample->sensor_us, sample->arrival_us, sample->validity) < 0) return false;
    int result = sample->type == WING_PRESSURE
        ? fprintf(log_file, "pressure,%" PRIu32 ",%" PRId32 ",,,\n", sample->pressure.pressure, sample->pressure.temperature)
        : fprintf(log_file, "acceleration,,,%d,%d,%d\n", sample->accel.x, sample->accel.y, sample->accel.z);
    if (result < 0) return false;
    portENTER_CRITICAL(&status_lock);
    ++status.samples;
    portEXIT_CRITICAL(&status_lock);
    return true;
}

static void record_task(void *arg)
{
    TickType_t next_card_check = xTaskGetTickCount();
    while (true) {
        record_state_t state = recorder_status().state;
        if (state == RECORD_STARTING) {
            open_record();
        } else if (state == RECORD_ON || state == RECORD_STOPPING) {
            wing_sample_t sample;
            TickType_t wait = state == RECORD_ON ? pdMS_TO_TICKS(40) : 0;
            if (log_file && xQueueReceive(queue, &sample, wait) == pdTRUE) {
                if (!write_record(&sample)) {
                    portENTER_CRITICAL(&status_lock);
                    ++status.drops;
                    portEXIT_CRITICAL(&status_lock);
                    finish_record(errno ? errno : EIO);
                }
            } else if (state == RECORD_STOPPING) {
                finish_record(0);
            }
            if (log_file && xTaskGetTickCount() - last_sync >= pdMS_TO_TICKS(1000)) {
                if (fflush(log_file) != 0 || fsync(fileno(log_file)) != 0) finish_record(errno ? errno : EIO);
                last_sync = xTaskGetTickCount();
            }
        } else {
            if ((int32_t)(xTaskGetTickCount() - next_card_check) >= 0) {
                update_card();
                next_card_check = xTaskGetTickCount() + pdMS_TO_TICKS(5000);
            }
            ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(100));
        }
    }
}

void recorder_init(void)
{
    // Card errors are exposed by status, including a normal empty-slot timeout.
    esp_log_level_set("sdmmc_cmd", ESP_LOG_NONE);
    esp_log_level_set("sdmmc_common", ESP_LOG_NONE);
    esp_log_level_set("vfs_fat_sdmmc", ESP_LOG_NONE);
    queue = xQueueCreate(QUEUE_SAMPLES, sizeof(wing_sample_t));
    assert(queue);
    BaseType_t created = xTaskCreate(record_task, "record_sd", 5120, NULL, 2, &worker);
    assert(created == pdPASS);
}
