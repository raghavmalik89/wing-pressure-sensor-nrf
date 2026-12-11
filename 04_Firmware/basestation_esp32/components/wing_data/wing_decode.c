#include "wing_decode.h"

#include <limits.h>

static uint32_t le24(const uint8_t *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16;
}

uint32_t wing_le32(const uint8_t *p)
{
    return le24(p) | (uint32_t)p[3] << 24;
}

uint64_t wing_le64(const uint8_t *p)
{
    return wing_le32(p) | (uint64_t)wing_le32(p + 4) << 32;
}

static uint16_t le16(const uint8_t *p)
{
    return (uint16_t)p[0] | (uint16_t)p[1] << 8;
}

static int16_t signed16(const uint8_t *p)
{
    uint16_t value = le16(p);
    return value <= INT16_MAX ? value : (int32_t)value - 0x10000;
}

bool wing_decode_frame(const uint8_t *data, size_t size, wing_frame_t *frame)
{
    if (size < WING_FRAME_HEADER || size > WING_FRAME_MAX || data[0] != 1 || data[1] != 0) return false;
    wing_frame_t f = {
        .kind = data[2], .flags = data[3], .packet = wing_le32(data + 4),
        .session = wing_le32(data + 8), .base_us = wing_le64(data + 12),
        .count = le16(data + 20), .length = le16(data + 22), .payload = data + WING_FRAME_HEADER,
    };
    if (f.length != size - WING_FRAME_HEADER) return false;
    if (f.kind == WING_PRESSURE || f.kind == WING_ACCEL) {
        if (!f.count || f.length != f.count * 14) return false;
    } else {
        static const unsigned sizes[] = {0, 15, 0, 0, WING_DIAGNOSTIC_SIZE, 9, 20};
        if (f.count || (f.kind <= WING_CONFIG && f.kind && f.length != sizes[f.kind])) return false;
    }
    *frame = f;
    return true;
}

bool wing_decode_sample(const wing_frame_t *f, unsigned index, wing_sample_t *sample)
{
    if (index >= f->count || (f->kind != WING_PRESSURE && f->kind != WING_ACCEL)) return false;
    const uint8_t *p = f->payload + 14 * index;
    uint32_t elapsed = wing_le32(p + 4);
    if (elapsed > UINT64_MAX - f->base_us) return false;
    sample->type = f->kind;
    sample->sensor_us = f->base_us + elapsed;
    sample->session = f->session;
    sample->packet = f->packet;
    sample->sequence = wing_le32(p);
    if (f->kind == WING_PRESSURE) {
        uint32_t temperature = le24(p + 8);
        sample->pressure.temperature = temperature & 0x800000 ? (int32_t)temperature - 0x1000000 : (int32_t)temperature;
        sample->pressure.pressure = le24(p + 11);
    } else {
        sample->accel.x = signed16(p + 8);
        sample->accel.y = signed16(p + 10);
        sample->accel.z = signed16(p + 12);
    }
    return true;
}
