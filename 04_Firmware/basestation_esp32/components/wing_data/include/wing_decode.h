#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

enum { WING_FRAME_HEADER = 24, WING_FRAME_MAX = 244, WING_DIAGNOSTIC_SIZE = 100 };
enum { WING_INFO = 1, WING_PRESSURE, WING_ACCEL, WING_DIAG, WING_STREAM_START, WING_CONFIG };

typedef struct {
    uint64_t hardware_id, sensor_us, arrival_us;
    uint32_t session, packet, sequence, validity;
    uint8_t type;
    union {
        struct { uint32_t pressure; int32_t temperature; } pressure;
        struct { int16_t x, y, z; } accel;
    };
} wing_sample_t;

typedef struct {
    uint64_t base_us;
    uint32_t packet, session;
    uint16_t count, length;
    uint8_t kind, flags;
    const uint8_t *payload;
} wing_frame_t;

uint32_t wing_le32(const uint8_t *data);
uint64_t wing_le64(const uint8_t *data);
bool wing_decode_frame(const uint8_t *data, size_t size, wing_frame_t *frame);
bool wing_decode_sample(const wing_frame_t *frame, unsigned index, wing_sample_t *sample);
bool wing_decode_fixtures(void);
