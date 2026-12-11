#pragma once

#include "wing_decode.h"

typedef enum { SD_CHECKING, SD_UNAVAILABLE, SD_READY, SD_ERROR } sd_state_t;
typedef enum { RECORD_OFF, RECORD_STARTING, RECORD_ON, RECORD_STOPPING, RECORD_ERROR } record_state_t;
typedef struct {
    sd_state_t sd;
    record_state_t state;
    uint32_t samples;
    uint32_t drops;
    uint64_t file_bytes;
    int error;
    char file[13];
} recorder_status_t;

void recorder_init(void);
void recorder_live(bool available);
bool recorder_request(bool start);
void recorder_submit(const wing_sample_t *sample);
recorder_status_t recorder_status(void);
const char *recorder_sd_name(sd_state_t state);
const char *recorder_state_name(record_state_t state);
