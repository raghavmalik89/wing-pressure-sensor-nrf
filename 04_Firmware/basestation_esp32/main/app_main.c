#include <inttypes.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "board.h"
#include "capture.h"
#include "display_ui.h"
#include "driver/usb_serial_jtag.h"
#include "esp_app_desc.h"
#include "esp_heap_caps.h"
#include "esp_mac.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lvgl.h"
#include "receiver.h"
#include "recorder.h"
#include "ui_model.h"

static ui_scenario_t current_scenario;

static void console_printf(const char *format, ...) __attribute__((format(printf, 1, 2)));

static void console_printf(const char *format, ...)
{
    char line[640];
    va_list arguments;
    va_start(arguments, format);
    int length = vsnprintf(line, sizeof(line), format, arguments);
    va_end(arguments);
    if (length > 0 && length < sizeof(line)) {
        usb_serial_jtag_write_bytes(line, length, pdMS_TO_TICKS(50));
    }
}

static void reply(const char *id, bool ok, const char *key, const char *value)
{
    console_printf("{\"id\":%s,\"ok\":%s,\"%s\":%s}\n", id, ok ? "true" : "false", key, value);
}

static void storage_reply(const char *id, bool ok)
{
    recorder_status_t state = recorder_status();
    console_printf("{\"id\":%s,\"ok\":%s,\"sd\":\"%s\",\"record\":\"%s\",\"samples\":%" PRIu32
           ",\"drops\":%" PRIu32 ",\"error\":%d,\"file\":\"%s\",\"bytes\":%" PRIu64 "}\n",
           id, ok ? "true" : "false", recorder_sd_name(state.sd), recorder_state_name(state.state),
           state.samples, state.drops, state.error, state.file, state.file_bytes);
}

static double rate(const receiver_status_t *receiver, unsigned index)
{
    uint64_t elapsed = receiver->last_us[index] - receiver->first_us[index];
    return elapsed && receiver->samples[index] > 1
        ? (receiver->samples[index] - 1) * 1000000.0 / elapsed : 0;
}

static void receiver_reply(const char *id, bool ok)
{
    receiver_status_t ble = receiver_status();
    console_printf("{\"id\":%s,\"ok\":%s,\"state\":\"%s\",\"device\":\"%016" PRIX64 "\",\"mtu\":%u,"
           "\"seen\":%s,\"rssi\":%d,\"error\":%d,\"battery_report\":%s,\"battery_valid\":%s,\"battery_mv\":%" PRIu32
           ",\"pressure_raw\":%" PRIu32 ",\"pressure_hz\":%.3f,\"acceleration_hz\":%.3f,\"pressure_samples\":%" PRIu32
           ",\"acceleration_samples\":%" PRIu32 ",\"pressure_gaps\":%" PRIu32 ",\"acceleration_gaps\":%" PRIu32
           ",\"packet_gaps\":%" PRIu32 ",\"malformed\":%" PRIu32 ",\"queue_drops\":%" PRIu32
           ",\"duplicates\":%" PRIu32 ",\"tx_pressure\":%" PRIu32 ",\"tx_acceleration\":%" PRIu32
           ",\"final\":%s}\n",
           id, ok ? "true" : "false", receiver_state_name(ble.state), ble.id, ble.mtu,
           ble.seen ? "true" : "false", ble.rssi, ble.error, ble.battery_us ? "true" : "false",
           ble.battery_valid ? "true" : "false", ble.battery_mv,
           ble.pressure_raw, rate(&ble, 0), rate(&ble, 1), ble.samples[0], ble.samples[1], ble.sample_gaps[0], ble.sample_gaps[1],
           ble.packet_gaps, ble.malformed, ble.queue_drops, ble.duplicates, ble.tx_samples[0],
           ble.tx_samples[1], ble.final ? "true" : "false");
}

static void binding_reply(const char *id, bool ok)
{
    unsigned slot;
    uint64_t draft, saved;
    display_ui_binding_status(&slot, &draft, &saved);
    console_printf("{\"id\":%s,\"ok\":%s,\"screen\":\"%s\",\"slot\":%u,\"draft\":\"%016" PRIX64
                   "\",\"saved\":\"%016" PRIX64 "\",\"count\":%u}\n",
                   id, ok ? "true" : "false", display_ui_page(), slot + 1, draft, saved,
                   receiver_scan_results(NULL, 0));
}

static void run_command(char *line)
{
    char *command = strchr(line, ' ');
    if (!command || command == line) {
        reply("null", false, "error", "\"expected numeric request ID and command\"");
        return;
    }
    *command++ = '\0';
    char *end;
    unsigned long id_value = strtoul(line, &end, 10);
    if (end != command - 1 || line[0] < '0' || line[0] > '9') {
        reply("null", false, "error", "\"invalid request ID\"");
        return;
    }
    char id[16];
    snprintf(id, sizeof(id), "%lu", id_value);

    if (strcmp(command, "sys info") == 0) {
        const esp_app_desc_t *app = esp_app_get_description();
        uint8_t mac[6];
        ESP_ERROR_CHECK(esp_efuse_mac_get_default(mac));
        console_printf("{\"id\":%s,\"ok\":true,\"board\":\"Waveshare ESP32-S3 3.49 V2\","
               "\"firmware\":\"%s\",\"idf\":\"%s\",\"lvgl\":\"%d.%d.%d\","
               "\"mac\":\"%02X:%02X:%02X:%02X:%02X:%02X\",\"simulated\":%s,\"ble\":true}\n",
               id, app->version, app->idf_ver, LVGL_VERSION_MAJOR, LVGL_VERSION_MINOR, LVGL_VERSION_PATCH,
               mac[0], mac[1], mac[2], mac[3], mac[4], mac[5], display_ui_simulated() ? "true" : "false");
    } else if (strcmp(command, "sys health") == 0) {
        board_stats_t stats = board_stats();
        console_printf("{\"id\":%s,\"ok\":true,\"uptime_ms\":%" PRId64 ",\"reset_reason\":%d,"
               "\"internal_free\":%zu,\"internal_min\":%zu,\"internal_largest\":%zu,"
               "\"psram_free\":%zu,\"psram_largest\":%zu,\"ui_stack_min\":%u,"
               "\"frames\":%" PRIu32 ",\"last_flush_us\":%" PRIu32 ","
               "\"touch_polls\":%" PRIu32 ",\"touch_errors\":%" PRIu32 ",\"touch_invalid\":%" PRIu32 ","
               "\"touch_presses\":%" PRIu32 ",\"touch_idle\":%" PRIu32 "}\n",
               id, esp_timer_get_time() / 1000, esp_reset_reason(),
               heap_caps_get_free_size(MALLOC_CAP_INTERNAL), heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL),
               heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL), heap_caps_get_free_size(MALLOC_CAP_SPIRAM),
               heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM), (unsigned)uxTaskGetStackHighWaterMark(NULL),
               stats.frames, stats.last_flush_us, stats.touch_polls, stats.touch_errors, stats.touch_invalid,
               stats.touch_presses, stats.touch_idle);
    } else if (strcmp(command, "sd status") == 0 || strcmp(command, "record status") == 0) {
        storage_reply(id, true);
    } else if (strcmp(command, "record start") == 0 || strcmp(command, "record stop") == 0) {
        bool start = strcmp(command, "record start") == 0;
        storage_reply(id, (!start || !display_ui_simulated()) && recorder_request(start));
    } else if (strcmp(command, "ble status") == 0 || strcmp(command, "stream stats") == 0) {
        receiver_reply(id, true);
    } else if (strcmp(command, "ble scan") == 0) {
        receiver_reply(id, receiver_scan(false, 0));
    } else if (strncmp(command, "ble result ", 11) == 0) {
        receiver_scan_result_t results[RECEIVER_SCAN_LIMIT];
        unsigned count = receiver_scan_results(results, RECEIVER_SCAN_LIMIT);
        const char *argument = command + 11;
        unsigned long index = strtoul(argument, &end, 10);
        if (end == argument || *end || !index || index > count) {
            reply(id, false, "error", "\"unknown scan result\"");
        } else {
            receiver_scan_result_t result = results[index - 1];
            console_printf("{\"id\":%s,\"ok\":true,\"result\":%lu,\"name\":\"%s\",\"rssi\":%d}\n",
                           id, index, result.name, result.rssi);
        }
    } else if (strcmp(command, "ble connect") == 0 || strncmp(command, "ble connect ", 12) == 0) {
        uint64_t target = 0;
        bool valid = true;
        if (command[11] != '\0') {
            const char *value = command + 12;
            target = strtoull(value, &end, 16);
            valid = strlen(value) == 16 && end == value + 16 && target != 0 && value[0] != '-';
        }
        receiver_reply(id, valid && receiver_scan(true, target));
    } else if (strcmp(command, "ble disconnect") == 0) {
        receiver_reply(id, receiver_disconnect());
    } else if (strcmp(command, "stream start") == 0 || strcmp(command, "stream stop") == 0) {
        receiver_reply(id, receiver_stream(strcmp(command, "stream start") == 0));
    } else if (strcmp(command, "ui live") == 0) {
        display_ui_live();
        reply(id, true, "simulated", "false");
    } else if (strcmp(command, "ui bind status") == 0) {
        binding_reply(id, true);
    } else if (strcmp(command, "ui bind discard") == 0) {
        display_ui_bind_discard();
        binding_reply(id, true);
    } else if (strcmp(command, "ui bind save") == 0) {
        binding_reply(id, display_ui_bind_save());
    } else if (strncmp(command, "ui bind scan ", 13) == 0 || strncmp(command, "ui bind select ", 15) == 0) {
        bool scan = command[8] == 's' && command[9] == 'c';
        const char *argument = command + (scan ? 13 : 15);
        unsigned long index = strtoul(argument, &end, 10);
        bool valid = end != argument && !*end && index && index <= (scan ? UI_SLOT_COUNT : RECEIVER_SCAN_LIMIT);
        bool ok = valid && (scan ? display_ui_bind_scan(index - 1) : display_ui_bind_select(index - 1));
        binding_reply(id, ok);
    } else if (strncmp(command, "ui scenario ", 12) == 0) {
        if (!ui_scenario_parse(command + 12, &current_scenario)) {
            reply(id, false, "error", "\"unknown scenario\"");
            return;
        }
        display_ui_scenario(current_scenario);
        ui_model_t model = ui_model_simulate(current_scenario);
        console_printf("{\"id\":%s,\"ok\":true,\"scenario\":\"%s\",\"simulated\":true,"
               "\"connected\":%u,\"expected\":%u}\n", id, ui_scenario_name(current_scenario),
               model.connected, model.expected);
    } else if (strncmp(command, "ui screen ", 10) == 0) {
        bool opened = display_ui_screen(command + 10);
        console_printf("{\"id\":%s,\"ok\":%s,\"screen\":\"%s\"}\n", id, opened ? "true" : "false", display_ui_page());
    } else if (strcmp(command, "ui status") == 0) {
        unsigned position = 0;
        int pa = 0;
        bool valid = display_ui_live_pressure(&position, &pa);
        char value[16] = "null";
        if (valid) snprintf(value, sizeof(value), "%d", pa);
        console_printf("{\"id\":%s,\"ok\":true,\"screen\":\"%s\",\"pressure_mode\":\"%s\","
                       "\"position\":%u,\"pressure_pa\":%s}\n", id, display_ui_page(),
                       display_ui_simulated() ? "simulated" : "absolute", position, value);
    } else if (strcmp(command, "ui capture latch") == 0) {
        bool ready = capture_take();
        reply(id, ready, "latched", ready ? "true" : "false");
    } else if (strcmp(command, "ui capture") == 0 || strcmp(command, "ui capture saved") == 0) {
        receiver_state_t state = receiver_status().state;
        if (state == RX_STARTING || state == RX_STREAMING || state == RX_DRAINING) {
            reply(id, false, "error", "\"capture requires a stopped stream\"");
        } else if (strcmp(command, "ui capture saved") == 0) {
            capture_send_saved(id);
        } else {
            capture_send(id);
        }
    } else if (strncmp(command, "ui capture chunk ", 17) == 0) {
        capture_chunk(id, command + 17);
    } else if (strcmp(command, "ui capture release") == 0) {
        capture_release();
        reply(id, true, "released", "true");
    } else if (strncmp(command, "ui brightness ", 14) == 0) {
        const char *value = command + 14;
        unsigned long brightness = strtoul(value, &end, 10);
        if (end == value || *end || brightness > 100) {
            reply(id, false, "error", "\"brightness must be 0 to 100\"");
            return;
        }
        display_ui_brightness(brightness);
        console_printf("{\"id\":%s,\"ok\":true,\"brightness\":%lu}\n", id, brightness);
    } else if (strcmp(command, "test self") == 0) {
        bool ready = lv_display_get_horizontal_resolution(NULL) == BOARD_WIDTH &&
                     lv_display_get_vertical_resolution(NULL) == BOARD_HEIGHT && board_stats().frames > 0;
        bool decode = wing_decode_fixtures();
        console_printf("{\"id\":%s,\"ok\":%s,\"display_ready\":%s,\"decoder_fixtures\":%s}\n", id,
               ready && decode ? "true" : "false", ready ? "true" : "false", decode ? "true" : "false");
    } else {
        reply(id, false, "error", "\"unknown command\"");
    }
}

static void poll_console(void)
{
    static char line[96];
    static size_t used;
    static bool overflow;
    char input[32];
    int len = usb_serial_jtag_read_bytes(input, sizeof(input), 0);
    for (int i = 0; i < len; ++i) {
        char c = input[i];
        if (c == '\n') {
            line[used] = '\0';
            if (overflow) reply("null", false, "error", "\"line too long or invalid\"");
            else if (used) run_command(line);
            used = 0;
            overflow = false;
        } else if (c != '\r') {
            if (used < sizeof(line) - 1 && c >= ' ' && c <= '~' && !overflow) line[used++] = c;
            else overflow = true;
        }
    }
}

void app_main(void)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    usb_serial_jtag_driver_config_t usb = {.rx_buffer_size = 256, .tx_buffer_size = 1536};
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&usb));
    board_init();
    recorder_init();

    display_ui_init();
    receiver_init();
    console_printf("{\"event\":\"ready\",\"simulated\":false}\n");

    // This task owns all LVGL objects. Polling the USB RX buffer never waits.
    while (true) {
        receiver_poll();
        display_ui_poll();
        uint32_t delay = lv_timer_handler();
        poll_console();
        vTaskDelay(pdMS_TO_TICKS(delay < 10 ? (delay ? delay : 1) : 10));
    }
}
