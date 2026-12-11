#include "receiver.h"

#include <string.h>

#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "host/ble_hs.h"
#include "host/util/util.h"
#include "nimble/nimble_port.h"
#include "nimble/nimble_port_freertos.h"
#include "recorder.h"

#define WING_UUID(n) BLE_UUID128_INIT(0x10,0x72,0xcb,0x5f,0x73,0x09,0xc9,0x8b,0xa1,0x42,0xd7,0x31,n,0x91,0xfd,0x67)
enum { SERVICE, INFO, TELEMETRY, DIAG, CONFIG, CONTROL, CHARACTERISTICS };
static const ble_uuid128_t uuid[] = {
    WING_UUID(0), WING_UUID(1), WING_UUID(2), WING_UUID(3), WING_UUID(4), WING_UUID(5)
};
static const ble_uuid16_t cccd_uuid = BLE_UUID16_INIT(0x2902);
static const uint8_t notify_flag[] = {1, 0};
static const uint64_t default_id = UINT64_C(0x9F8829D773817271);

typedef struct {
    uint64_t arrival_us;
    uint32_t generation;
    uint16_t length;
    uint8_t bytes[WING_FRAME_MAX];
} rx_item_t;

static portMUX_TYPE status_lock = portMUX_INITIALIZER_UNLOCKED;
static receiver_status_t status;
static uint16_t connection = BLE_HS_CONN_HANDLE_NONE;
static uint32_t generation;
static uint8_t own_addr;
static bool connect_after_scan;
static bool radio_ready;
static uint64_t requested_id;
static QueueHandle_t queue;
static struct {
    ble_addr_t address;
    receiver_scan_result_t result;
} discovered[RECEIVER_SCAN_LIMIT];
static unsigned discovered_count;
static unsigned next_candidate;
static bool try_next_candidate;

// Discovery handles belong to the NimBLE host task. The control handle is published at RX_READY.
static uint16_t service_start, service_end, definition[CHARACTERISTICS], value[CHARACTERISTICS];
static uint16_t cccd[CHARACTERISTICS];
static unsigned descriptor_for, subscribe_for;
static uint16_t control_handle;
static uint32_t last_packet, last_sequence[2];
static bool have_packet;
static bool recording_live;
static uint64_t control_deadline_us;
enum { HISTORY_CAPACITY = 30000 };
typedef struct { uint64_t us; uint32_t raw, sequence; } pressure_point_t;
static pressure_point_t *history;
static unsigned history_write, history_count;

static int gap_event(struct ble_gap_event *event, void *arg);

static void connect_next_candidate(void);
receiver_status_t receiver_status(void)
{
    portENTER_CRITICAL(&status_lock);
    receiver_status_t copy = status;
    portEXIT_CRITICAL(&status_lock);
    return copy;
}

const char *receiver_state_name(receiver_state_t state)
{
    static const char *const names[] = {
        "off", "idle", "scanning", "connecting", "discovering", "ready", "starting", "streaming", "draining", "error"
    };
    return names[state];
}

static void change_state(receiver_state_t state, int error)
{
    portENTER_CRITICAL(&status_lock);
    status.state = state;
    status.error = error;
    portEXIT_CRITICAL(&status_lock);
}

static void fail(uint16_t conn, int reason)
{
    change_state(RX_ERROR, reason);
    if (conn != BLE_HS_CONN_HANDLE_NONE) ble_gap_terminate(conn, BLE_ERR_REM_USER_CONN_TERM);
}

static int subscribe_done(uint16_t conn, const struct ble_gatt_error *err,
                          struct ble_gatt_attr *attr, void *arg)
{
    if (err->status) {
        fail(conn, err->status);
        return 0;
    }
    if (subscribe_for == TELEMETRY) {
        subscribe_for = DIAG;
        int rc = ble_gattc_write_flat(conn, cccd[DIAG], notify_flag, sizeof(notify_flag), subscribe_done, NULL);
        if (rc) fail(conn, rc);
    } else {
        portENTER_CRITICAL(&status_lock);
        control_handle = value[CONTROL];
        status.state = RX_READY;
        portEXIT_CRITICAL(&status_lock);
    }
    return 0;
}

static int read_config(uint16_t conn, const struct ble_gatt_error *err,
                       struct ble_gatt_attr *attr, void *arg)
{
    uint8_t data[WING_FRAME_MAX];
    wing_frame_t frame;
    if (err->status || !attr || OS_MBUF_PKTLEN(attr->om) > sizeof(data) ||
        os_mbuf_copydata(attr->om, 0, OS_MBUF_PKTLEN(attr->om), data) ||
        !wing_decode_frame(data, OS_MBUF_PKTLEN(attr->om), &frame) || frame.kind != WING_CONFIG) {
        fail(conn, err->status ? err->status : BLE_HS_EBADDATA);
        return 0;
    }
    subscribe_for = TELEMETRY;
    int rc = ble_gattc_write_flat(conn, cccd[TELEMETRY], notify_flag, sizeof(notify_flag), subscribe_done, NULL);
    if (rc) fail(conn, rc);
    return 0;
}

static int read_identity(uint16_t conn, const struct ble_gatt_error *err,
                         struct ble_gatt_attr *attr, void *arg)
{
    uint8_t data[WING_FRAME_MAX];
    wing_frame_t frame;
    if (err->status || !attr || OS_MBUF_PKTLEN(attr->om) > sizeof(data) ||
        os_mbuf_copydata(attr->om, 0, OS_MBUF_PKTLEN(attr->om), data) ||
        !wing_decode_frame(data, OS_MBUF_PKTLEN(attr->om), &frame) || frame.kind != WING_INFO) {
        fail(conn, err->status ? err->status : BLE_HS_EBADDATA);
        return 0;
    }
    uint64_t id = wing_le64(frame.payload);
    portENTER_CRITICAL(&status_lock);
    status.id = id;
    bool expected = id && (!requested_id || id == requested_id);
    bool retry = !expected && connect_after_scan && next_candidate < discovered_count;
    if (retry) {
        try_next_candidate = true;
        status.state = RX_CONNECTING;
    }
    portEXIT_CRITICAL(&status_lock);
    if (retry) {
        int rc = ble_gap_terminate(conn, BLE_ERR_REM_USER_CONN_TERM);
        if (rc) {
            portENTER_CRITICAL(&status_lock);
            try_next_candidate = false;
            portEXIT_CRITICAL(&status_lock);
            fail(conn, rc);
        }
        return 0;
    }
    if (!expected) {
        fail(conn, BLE_HS_EREJECT);
        return 0;
    }
    int rc = ble_gattc_read(conn, value[CONFIG], read_config, NULL);
    if (rc) fail(conn, rc);
    return 0;
}

static void discover_descriptor(uint16_t conn, unsigned index);

static int descriptor_done(uint16_t conn, const struct ble_gatt_error *err,
                           uint16_t chr_val, const struct ble_gatt_dsc *desc, void *arg)
{
    unsigned index = descriptor_for;
    if (err->status == 0) {
        if (ble_uuid_cmp(&desc->uuid.u, &cccd_uuid.u) == 0) cccd[index] = desc->handle;
    } else if (err->status != BLE_HS_EDONE || !cccd[index]) {
        fail(conn, err->status != BLE_HS_EDONE ? err->status : BLE_HS_ENOENT);
    } else if (index == TELEMETRY) {
        discover_descriptor(conn, DIAG);
    } else {
        int rc = ble_gattc_read(conn, value[INFO], read_identity, NULL);
        if (rc) fail(conn, rc);
    }
    return 0;
}

static void discover_descriptor(uint16_t conn, unsigned index)
{
    descriptor_for = index;
    uint16_t end = service_end;
    for (unsigned i = INFO; i < CHARACTERISTICS; ++i) {
        if (definition[i] > value[index] && definition[i] <= end) end = definition[i] - 1;
    }
    int rc = end > value[index]
        ? ble_gattc_disc_all_dscs(conn, value[index], end, descriptor_done, NULL) : BLE_HS_ENOENT;
    if (rc) fail(conn, rc);
}

static int characteristic_done(uint16_t conn, const struct ble_gatt_error *err,
                               const struct ble_gatt_chr *chr, void *arg)
{
    if (err->status == 0) {
        for (unsigned i = INFO; i < CHARACTERISTICS; ++i) {
            if (ble_uuid_cmp(&chr->uuid.u, &uuid[i].u) == 0) {
                definition[i] = chr->def_handle;
                value[i] = chr->val_handle;
                break;
            }
        }
    } else if (err->status == BLE_HS_EDONE) {
        bool complete = true;
        for (unsigned i = INFO; i < CHARACTERISTICS; ++i) complete &= value[i] != 0;
        if (complete) discover_descriptor(conn, TELEMETRY);
        else fail(conn, BLE_HS_ENOENT);
    } else {
        fail(conn, err->status);
    }
    return 0;
}

static int service_done(uint16_t conn, const struct ble_gatt_error *err,
                        const struct ble_gatt_svc *svc, void *arg)
{
    if (err->status == 0) {
        service_start = svc->start_handle;
        service_end = svc->end_handle;
    } else if (err->status == BLE_HS_EDONE && service_start) {
        int rc = ble_gattc_disc_all_chrs(conn, service_start, service_end, characteristic_done, NULL);
        if (rc) fail(conn, rc);
    } else {
        fail(conn, err->status != BLE_HS_EDONE ? err->status : BLE_HS_ENOENT);
    }
    return 0;
}

static int mtu_done(uint16_t conn, const struct ble_gatt_error *err, uint16_t mtu, void *arg)
{
    if (err->status || mtu < 127) {
        fail(conn, err->status ? err->status : BLE_HS_EMSGSIZE);
        return 0;
    }
    portENTER_CRITICAL(&status_lock);
    status.mtu = mtu;
    portEXIT_CRITICAL(&status_lock);
    int rc = ble_gattc_disc_svc_by_uuid(conn, &uuid[SERVICE].u, service_done, NULL);
    if (rc) fail(conn, rc);
    return 0;
}

static bool has_service(const struct ble_hs_adv_fields *fields)
{
    for (unsigned i = 0; i < fields->num_uuids128; ++i) {
        if (ble_uuid_cmp(&fields->uuids128[i].u, &uuid[SERVICE].u) == 0) return true;
    }
    return false;
}

static void advertised(const struct ble_gap_disc_desc *ad)
{
    struct ble_hs_adv_fields fields;
    if (ble_hs_adv_parse_fields(&fields, ad->data, ad->length_data)) return;
    bool connectable = ad->event_type == BLE_HCI_ADV_RPT_EVTYPE_ADV_IND ||
                       ad->event_type == BLE_HCI_ADV_RPT_EVTYPE_DIR_IND;
    bool service = connectable && has_service(&fields);
    char name[RECEIVER_NAME_SIZE] = {0};
    if (fields.name_len) {
        unsigned length = fields.name_len < sizeof(name) - 1 ? fields.name_len : sizeof(name) - 1;
        for (unsigned i = 0; i < length; ++i) {
            uint8_t ch = fields.name[i];
            name[i] = ch >= ' ' && ch <= '~' && ch != '"' && ch != '\\' ? ch : '?';
        }
    }
    portENTER_CRITICAL(&status_lock);
    if (status.state != RX_SCANNING) {
        portEXIT_CRITICAL(&status_lock);
        return;
    }
    unsigned index = 0;
    for (; index < discovered_count; ++index) {
        if (ble_addr_cmp(&ad->addr, &discovered[index].address) == 0) break;
    }
    if (index == discovered_count && service && index < RECEIVER_SCAN_LIMIT) {
        ++discovered_count;
        discovered[index].address = ad->addr;
        discovered[index].result.name[0] = '\0';
    }
    if (index < discovered_count) {
        if (name[0]) memcpy(discovered[index].result.name, name, sizeof(name));
        discovered[index].result.rssi = ad->rssi;
    }
    if (service) {
        status.seen = true;
        status.rssi = ad->rssi;
    }
    portEXIT_CRITICAL(&status_lock);
}

static void connect_next_candidate(void)
{
    ble_addr_t address;
    portENTER_CRITICAL(&status_lock);
    bool available = next_candidate < discovered_count;
    if (available) {
        unsigned index = next_candidate++;
        address = discovered[index].address;
        status.state = RX_CONNECTING;
        status.id = 0;
        status.mtu = 0;
        status.rssi = discovered[index].result.rssi;
    }
    portEXIT_CRITICAL(&status_lock);
    if (available) {
        int rc = ble_gap_connect(own_addr, &address, 15000, NULL, gap_event, NULL);
        if (rc) fail(BLE_HS_CONN_HANDLE_NONE, rc);
    } else {
        change_state(RX_IDLE, 0);
    }
}

static int gap_event(struct ble_gap_event *event, void *arg)
{
    switch (event->type) {
    case BLE_GAP_EVENT_DISC:
        advertised(&event->disc);
        break;
    case BLE_GAP_EVENT_DISC_COMPLETE: {
        portENTER_CRITICAL(&status_lock);
        bool scanning = status.state == RX_SCANNING;
        bool connect = connect_after_scan;
        portEXIT_CRITICAL(&status_lock);
        if (scanning && connect) connect_next_candidate();
        else if (scanning) change_state(RX_IDLE, 0);
        break;
    }
    case BLE_GAP_EVENT_CONNECT:
        if (event->connect.status) {
            fail(BLE_HS_CONN_HANDLE_NONE, event->connect.status);
            break;
        }
        portENTER_CRITICAL(&status_lock);
        connection = event->connect.conn_handle;
        ++generation;
        status.state = RX_DISCOVERING;
        portEXIT_CRITICAL(&status_lock);
        service_start = service_end = 0;
        memset(definition, 0, sizeof(definition));
        memset(value, 0, sizeof(value));
        memset(cccd, 0, sizeof(cccd));
        int rc = ble_gattc_exchange_mtu(event->connect.conn_handle, mtu_done, NULL);
        if (rc) fail(event->connect.conn_handle, rc);
        break;
    case BLE_GAP_EVENT_DISCONNECT: {
        portENTER_CRITICAL(&status_lock);
        connection = BLE_HS_CONN_HANDLE_NONE;
        control_handle = 0;
        ++generation;
        bool retry = try_next_candidate;
        try_next_candidate = false;
        if (!retry && status.state != RX_ERROR) status.state = RX_IDLE;
        status.battery_valid = false;
        portEXIT_CRITICAL(&status_lock);
        if (retry) connect_next_candidate();
        break;
    }
    case BLE_GAP_EVENT_NOTIFY_RX:
        if (event->notify_rx.attr_handle == value[TELEMETRY] || event->notify_rx.attr_handle == value[DIAG]) {
            rx_item_t item = {.generation = generation, .arrival_us = esp_timer_get_time(),
                              .length = OS_MBUF_PKTLEN(event->notify_rx.om)};
            if (item.length > sizeof(item.bytes) ||
                os_mbuf_copydata(event->notify_rx.om, 0, item.length, item.bytes) != 0 ||
                xQueueSend(queue, &item, 0) != pdTRUE) {
                portENTER_CRITICAL(&status_lock);
                ++status.queue_drops;
                portEXIT_CRITICAL(&status_lock);
            }
        }
        break;
    default:
        break;
    }
    return 0;
}

static void synced(void)
{
    int rc = ble_hs_util_ensure_addr(0);
    if (!rc) rc = ble_hs_id_infer_auto(0, &own_addr);
    portENTER_CRITICAL(&status_lock);
    radio_ready = rc == 0;
    status.state = rc ? RX_ERROR : RX_IDLE;
    status.error = rc;
    portEXIT_CRITICAL(&status_lock);
}

static void host_task(void *arg)
{
    nimble_port_run();
    nimble_port_freertos_deinit();
}

void receiver_init(void)
{
    esp_log_level_set("NimBLE", ESP_LOG_ERROR);
    queue = xQueueCreate(32, sizeof(rx_item_t));
    assert(queue);
    history = heap_caps_malloc(sizeof(*history) * HISTORY_CAPACITY, MALLOC_CAP_SPIRAM);
    assert(history);
    esp_err_t rc = nimble_port_init();
    if (rc != ESP_OK) {
        change_state(RX_ERROR, rc);
        return;
    }
    ble_att_set_preferred_mtu(247);
    ble_hs_cfg.sync_cb = synced;
    nimble_port_freertos_init(host_task);
}

bool receiver_scan(bool connect, uint64_t expected_id)
{
    portENTER_CRITICAL(&status_lock);
    bool idle = radio_ready && connection == BLE_HS_CONN_HANDLE_NONE &&
                (status.state == RX_IDLE || status.state == RX_ERROR);
    if (idle) {
        status = (receiver_status_t){.state = RX_SCANNING};
        connect_after_scan = connect;
        requested_id = expected_id ? expected_id : default_id;
        discovered_count = 0;
        next_candidate = 0;
        try_next_candidate = false;
    }
    portEXIT_CRITICAL(&status_lock);
    if (!idle) return false;
    struct ble_gap_disc_params params = {.passive = connect, .filter_duplicates = 1};
    int rc = ble_gap_disc(own_addr, 6000, &params, gap_event, NULL);
    if (rc) fail(BLE_HS_CONN_HANDLE_NONE, rc);
    return rc == 0;
}

unsigned receiver_scan_results(receiver_scan_result_t *output, unsigned capacity)
{
    portENTER_CRITICAL(&status_lock);
    unsigned total = discovered_count;
    unsigned count = capacity < total ? capacity : total;
    for (unsigned i = 0; i < count; ++i) {
        output[i] = discovered[i].result;
        if (!output[i].name[0]) {
            // The address suffix is only a temporary label for unnamed advertisements.
            static const char hex[] = "0123456789ABCDEF";
            const uint8_t *bytes = discovered[i].address.val;
            memcpy(output[i].name, "WING ", 5);
            output[i].name[5] = hex[bytes[1] >> 4];
            output[i].name[6] = hex[bytes[1] & 15];
            output[i].name[7] = hex[bytes[0] >> 4];
            output[i].name[8] = hex[bytes[0] & 15];
            output[i].name[9] = '\0';
        }
    }
    portEXIT_CRITICAL(&status_lock);
    return total;
}

bool receiver_connect_result(unsigned result)
{
    ble_addr_t address;
    portENTER_CRITICAL(&status_lock);
    bool allowed = radio_ready && connection == BLE_HS_CONN_HANDLE_NONE &&
                   (status.state == RX_IDLE || status.state == RX_ERROR) && result < discovered_count;
    if (allowed) {
        address = discovered[result].address;
        status = (receiver_status_t){.state = RX_CONNECTING, .seen = true, .rssi = discovered[result].result.rssi};
        requested_id = 0;
        connect_after_scan = false;
        try_next_candidate = false;
    }
    portEXIT_CRITICAL(&status_lock);
    if (!allowed) return false;
    int rc = ble_gap_connect(own_addr, &address, 15000, NULL, gap_event, NULL);
    if (rc) fail(BLE_HS_CONN_HANDLE_NONE, rc);
    return rc == 0;
}

bool receiver_disconnect(void)
{
    portENTER_CRITICAL(&status_lock);
    uint16_t handle = connection;
    portEXIT_CRITICAL(&status_lock);
    return handle != BLE_HS_CONN_HANDLE_NONE && ble_gap_terminate(handle, BLE_ERR_REM_USER_CONN_TERM) == 0;
}

static int control_done(uint16_t conn, const struct ble_gatt_error *err,
                        struct ble_gatt_attr *attr, void *arg)
{
    if (err->status) fail(conn, err->status);
    return 0;
}

bool receiver_stream(bool start)
{
    portENTER_CRITICAL(&status_lock);
    bool allowed = start ? status.state == RX_READY : status.state == RX_STREAMING;
    uint16_t handle = connection;
    uint16_t control = control_handle;
    if (allowed) status.state = start ? RX_STARTING : RX_DRAINING;
    portEXIT_CRITICAL(&status_lock);
    if (!allowed) return false;
    control_deadline_us = esp_timer_get_time() + UINT64_C(8000000);
    uint8_t command = start ? 1 : 2;
    int rc = ble_gattc_write_flat(handle, control, &command, sizeof(command), control_done, NULL);
    if (rc) fail(handle, rc);
    return rc == 0;
}

static bool advance(uint32_t current, uint32_t *previous, uint32_t *gaps)
{
    uint32_t step = current - *previous;
    if (step == 0 || step >= UINT32_C(0x80000000)) return false;
    *gaps += step - 1;
    *previous = current;
    return true;
}

static void process_item(const rx_item_t *item)
{
    wing_frame_t frame;
    bool decoded = wing_decode_frame(item->bytes, item->length, &frame);
    portENTER_CRITICAL(&status_lock);
    if (generation != item->generation || connection == BLE_HS_CONN_HANDLE_NONE) {
        portEXIT_CRITICAL(&status_lock);
        return;
    }
    if (!decoded) {
        ++status.malformed;
        portEXIT_CRITICAL(&status_lock);
        return;
    }
    if (frame.kind == WING_STREAM_START && status.state == RX_STARTING && frame.payload[0] == 1) {
        status.session = frame.session;
        status.packet_gaps = status.frames = status.duplicates = 0;
        status.last_pressure_us = 0;
        status.validity = 0;
        status.battery_us = 0;
        status.battery_valid = false;
        status.final = false;
        memset(status.samples, 0, sizeof(status.samples));
        memset(status.sample_gaps, 0, sizeof(status.sample_gaps));
        memset(status.tx_samples, 0, sizeof(status.tx_samples));
        history_count = history_write = 0;
        last_sequence[0] = wing_le32(frame.payload + 1);
        last_sequence[1] = wing_le32(frame.payload + 5);
        have_packet = false;
        status.state = RX_STREAMING;
    }
    if ((status.state != RX_STREAMING && status.state != RX_DRAINING) || status.session != frame.session) {
        portEXIT_CRITICAL(&status_lock);
        return;
    }
    if (have_packet && !advance(frame.packet, &last_packet, &status.packet_gaps)) {
        ++status.duplicates;
        portEXIT_CRITICAL(&status_lock);
        return;
    }
    ++status.frames;
    have_packet = true;
    last_packet = frame.packet;
    if (frame.kind == WING_DIAG) {
        status.validity = wing_le32(frame.payload + 4);
        status.battery_valid = wing_le32(frame.payload + 12) != 0;
        status.battery_mv = status.battery_valid ? wing_le32(frame.payload + 16) : 0;
        status.battery_us = item->arrival_us;
        if (frame.flags & 1) {
            status.tx_samples[0] = wing_le32(frame.payload + 19 * 4);
            status.tx_samples[1] = wing_le32(frame.payload + 20 * 4);
            status.final = true;
            status.state = RX_READY;
        }
    }
    uint64_t id = status.id;
    portEXIT_CRITICAL(&status_lock);

    for (unsigned i = 0; i < frame.count; ++i) {
        wing_sample_t sample = {.hardware_id = id, .arrival_us = item->arrival_us};
        bool accepted = wing_decode_sample(&frame, i, &sample);
        unsigned index = frame.kind == WING_PRESSURE ? 0 : 1;
        portENTER_CRITICAL(&status_lock);
        if (accepted && generation == item->generation &&
            advance(sample.sequence, &last_sequence[index], &status.sample_gaps[index])) {
            sample.validity = status.validity;
            if (++status.samples[index] == 1) {
                status.first_us[index] = sample.sensor_us;
                status.first_sequence[index] = sample.sequence;
            }
            status.last_us[index] = sample.sensor_us;
            if (index == 0) {
                status.pressure_raw = sample.pressure.pressure;
                status.last_pressure_us = item->arrival_us;
                if (status.validity & 1) {
                    history[history_write] = (pressure_point_t){sample.sensor_us, sample.pressure.pressure, sample.sequence};
                    history_write = (history_write + 1) % HISTORY_CAPACITY;
                    if (history_count < HISTORY_CAPACITY) ++history_count;
                }
            }
        } else {
            accepted = false;
        }
        portEXIT_CRITICAL(&status_lock);
        if (accepted) recorder_submit(&sample);
    }
}

void receiver_history(unsigned seconds, uint64_t end_us, receiver_bucket_t *output, unsigned columns)
{
    memset(output, 0, sizeof(*output) * columns);
    if (!seconds || !columns || !end_us) return;
    uint64_t duration = seconds * UINT64_C(1000000);
    bool have_next = false;
    uint32_t next_sequence = 0;
    unsigned next_x = 0;
    for (unsigned i = 0; i < history_count; ++i) {
        const pressure_point_t *point = &history[(history_write + HISTORY_CAPACITY - 1 - i) % HISTORY_CAPACITY];
        if (point->us > end_us) continue;
        uint64_t age = end_us - point->us;
        if (age >= duration) break;
        unsigned x = columns - 1 - age * columns / duration;
        int pa = (point->raw + 32) / 64;
        receiver_bucket_t *bucket = &output[x];
        if (have_next && next_sequence - point->sequence != 1) output[next_x].break_before = true;
        if (!bucket->present) {
            bucket->present = true;
            bucket->min_pa = bucket->max_pa = pa;
        } else {
            if (pa < bucket->min_pa) bucket->min_pa = pa;
            if (pa > bucket->max_pa) bucket->max_pa = pa;
        }
        have_next = true;
        next_sequence = point->sequence;
        next_x = x;
    }
}

void receiver_poll(void)
{
    rx_item_t item;
    for (unsigned i = 0; i < 16 && xQueueReceive(queue, &item, 0) == pdTRUE; ++i) process_item(&item);
    receiver_status_t snapshot = receiver_status();
    uint64_t now = esp_timer_get_time();
    if ((snapshot.state == RX_STARTING || snapshot.state == RX_DRAINING) && now >= control_deadline_us) {
        change_state(RX_ERROR, BLE_HS_ETIMEOUT);
        receiver_disconnect();
    }
    bool available = (snapshot.state == RX_STREAMING || snapshot.state == RX_DRAINING) &&
                     (snapshot.validity & 1) && snapshot.last_pressure_us &&
                     now - snapshot.last_pressure_us < UINT64_C(2000000);
    if (available != recording_live) {
        recording_live = available;
        recorder_live(available);
    }
}
