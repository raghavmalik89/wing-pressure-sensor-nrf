#pragma once

#include "wing_decode.h"

typedef enum {
    RX_OFF, RX_IDLE, RX_SCANNING, RX_CONNECTING, RX_DISCOVERING,
    RX_READY, RX_STARTING, RX_STREAMING, RX_DRAINING, RX_ERROR
} receiver_state_t;

typedef struct {
    receiver_state_t state;
    uint64_t id;
    uint64_t last_pressure_us, battery_us;
    uint32_t session, pressure_raw, battery_mv, validity;
    uint32_t frames, packet_gaps, samples[2], sample_gaps[2], first_sequence[2];
    uint32_t malformed, queue_drops, duplicates, tx_samples[2];
    uint64_t first_us[2], last_us[2];
    uint16_t mtu;
    int rssi, error;
    bool seen, battery_valid, final;
} receiver_status_t;

typedef struct {
    int min_pa, max_pa;
    bool present, break_before;
} receiver_bucket_t;

enum { RECEIVER_SCAN_LIMIT = 12, RECEIVER_NAME_SIZE = 22 };
typedef struct {
    char name[RECEIVER_NAME_SIZE];
    int8_t rssi;
} receiver_scan_result_t;

void receiver_init(void);
void receiver_poll(void);
bool receiver_scan(bool connect, uint64_t expected_id);
unsigned receiver_scan_results(receiver_scan_result_t *output, unsigned capacity);
bool receiver_connect_result(unsigned result);
bool receiver_disconnect(void);
bool receiver_stream(bool start);
receiver_status_t receiver_status(void);
const char *receiver_state_name(receiver_state_t state);
void receiver_history(unsigned seconds, uint64_t end_us, receiver_bucket_t *output, unsigned columns);
