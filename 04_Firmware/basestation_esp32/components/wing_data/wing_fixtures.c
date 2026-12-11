#include "wing_decode.h"

#include <string.h>

bool wing_decode_fixtures(void)
{
    uint8_t buffer[WING_FRAME_MAX + 1] = {0};
    uint8_t *frame = buffer + 1;  // Deliberately unaligned.
    wing_frame_t parsed;
    wing_sample_t sample = {0};
    frame[0] = 1;
    frame[2] = WING_PRESSURE;
    frame[12] = 100;
    frame[20] = 2;
    frame[22] = 28;
    const uint8_t two_pressure_samples[] = {
        7, 0, 0, 0, 24, 0, 0, 0, 1, 0, 1, 0xff, 0xff, 0xff,
        8, 0, 0, 0, 30, 0, 0, 0, 0xfe, 0xff, 0xff, 64, 0, 0,
    };
    memcpy(frame + WING_FRAME_HEADER, two_pressure_samples, sizeof(two_pressure_samples));
    if (!wing_decode_frame(frame, 52, &parsed) || !wing_decode_sample(&parsed, 0, &sample) ||
        sample.sequence != 7 || sample.sensor_us != 124 || sample.pressure.pressure != 0xffffff ||
        sample.pressure.temperature != 65537) return false;
    if (!wing_decode_sample(&parsed, 1, &sample) || sample.pressure.temperature != -2 ||
        sample.pressure.pressure != 64 || wing_decode_sample(&parsed, 2, &sample)) return false;
    if (wing_decode_frame(frame, 23, &parsed) || wing_decode_frame(frame, 51, &parsed)) return false;
    frame[20] = 1;
    if (wing_decode_frame(frame, 52, &parsed)) return false;
    frame[2] = WING_ACCEL;
    frame[22] = 14;
    uint8_t *payload = frame + WING_FRAME_HEADER;
    payload[8] = 0xff;
    payload[9] = 0xff;
    payload[10] = 1;
    payload[11] = 0;
    payload[12] = 0;
    payload[13] = 0x80;
    if (!wing_decode_frame(frame, 38, &parsed) || !wing_decode_sample(&parsed, 0, &sample) ||
        sample.accel.x != -1 || sample.accel.y != 1 || sample.accel.z != -32768) return false;
    frame[20] = 0;
    frame[2] = WING_DIAG;
    frame[3] = 1;
    frame[22] = WING_DIAGNOSTIC_SIZE;
    memset(payload, 0, WING_DIAGNOSTIC_SIZE);
    if (!wing_decode_frame(frame, 127 - 3, &parsed) || parsed.flags != 1 || wing_le32(payload + 12)) return false;
    frame[2] = WING_STREAM_START;
    frame[22] = 9;
    if (!wing_decode_frame(frame, 33, &parsed)) return false;
    frame[2] = WING_CONFIG;
    frame[22] = 20;
    if (!wing_decode_frame(frame, 44, &parsed)) return false;
    frame[2] = WING_INFO;
    frame[22] = 15;
    if (!wing_decode_frame(frame, 39, &parsed)) return false;
    frame[2] = 250;
    frame[22] = WING_FRAME_MAX - WING_FRAME_HEADER;
    if (!wing_decode_frame(frame, 247 - 3, &parsed) || parsed.kind != 250) return false;
    frame[0] = 2;
    return !wing_decode_frame(frame, 247 - 3, &parsed);
}
