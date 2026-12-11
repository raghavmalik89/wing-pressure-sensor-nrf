#include "capture.h"

#include <stdio.h>
#include <stdlib.h>

#include "board.h"
#include "driver/usb_serial_jtag.h"
#include "esp_heap_caps.h"
#include "freertos/FreeRTOS.h"
#include "lvgl.h"

enum { ROW_BYTES = BOARD_WIDTH * 2, BLOCK_BYTES = 288 };
static lv_draw_buf_t frame;
static void *memory;

static bool send_line(const char *line, int length)
{
    return usb_serial_jtag_write_bytes(line, length, pdMS_TO_TICKS(500)) == length;
}

static void base64(const uint8_t *data, unsigned size, char *encoded)
{
    static const char alphabet[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    for (unsigned i = 0; i < size; i += 3) {
        uint32_t block = (uint32_t)data[i] << 16;
        if (i + 1 < size) block |= (uint32_t)data[i + 1] << 8;
        if (i + 2 < size) block |= data[i + 2];
        *encoded++ = alphabet[(block >> 18) & 63];
        *encoded++ = alphabet[(block >> 12) & 63];
        *encoded++ = i + 1 < size ? alphabet[(block >> 6) & 63] : '=';
        *encoded++ = i + 2 < size ? alphabet[block & 63] : '=';
    }
    *encoded = '\0';
}

bool capture_take(void)
{
    capture_release();
    unsigned stride = lv_draw_buf_width_to_stride(BOARD_WIDTH, LV_COLOR_FORMAT_RGB565);
    unsigned size = stride * BOARD_HEIGHT + LV_DRAW_BUF_ALIGN;
    memory = heap_caps_malloc(size, MALLOC_CAP_SPIRAM);
    bool ok = memory &&
              lv_draw_buf_init(&frame, BOARD_WIDTH, BOARD_HEIGHT, LV_COLOR_FORMAT_RGB565,
                               stride, memory, size) == LV_RESULT_OK &&
              lv_snapshot_take_to_draw_buf(lv_screen_active(), LV_COLOR_FORMAT_RGB565, &frame) == LV_RESULT_OK;
    if (!ok) capture_release();
    return ok;
}

void capture_send(const char *id)
{
    capture_take();
    capture_send_saved(id);
}

void capture_send_saved(const char *id)
{
    bool ok = memory != NULL;
    char line[480];
    char encoded[BLOCK_BYTES * 4 / 3 + 1];
    if (ok) {
        for (unsigned y = 0; y < BOARD_HEIGHT && ok; ++y) {
            const uint8_t *row = frame.data + y * frame.header.stride;
            for (unsigned x = 0; x < ROW_BYTES && ok; x += BLOCK_BYTES) {
                unsigned chunk = ROW_BYTES - x < BLOCK_BYTES ? ROW_BYTES - x : BLOCK_BYTES;
                base64(row + x, chunk, encoded);
                int length = snprintf(line, sizeof(line), "{\"capture\":%s,\"offset\":%u,\"data\":\"%s\"}\n",
                                      id, y * ROW_BYTES + x, encoded);
                ok = send_line(line, length);
            }
        }
    }
    int length = snprintf(line, sizeof(line),
                          "{\"id\":%s,\"ok\":%s,\"width\":%u,\"height\":%u,\"format\":\"rgb565le\",\"chunk_bytes\":%u}\n",
                          id, ok ? "true" : "false", BOARD_WIDTH, BOARD_HEIGHT, BLOCK_BYTES);
    send_line(line, length);
}

void capture_chunk(const char *id, const char *offset)
{
    char *end;
    unsigned long position = strtoul(offset, &end, 10);
    unsigned x = position % ROW_BYTES;
    char line[480];
    int length;
    if (!memory || end == offset || *end || position >= ROW_BYTES * BOARD_HEIGHT || x % BLOCK_BYTES != 0) {
        length = snprintf(line, sizeof(line), "{\"id\":%s,\"ok\":false,\"error\":\"invalid capture offset\"}\n", id);
    } else {
        char encoded[BLOCK_BYTES * 4 / 3 + 1];
        unsigned chunk = ROW_BYTES - x < BLOCK_BYTES ? ROW_BYTES - x : BLOCK_BYTES;
        base64(frame.data + position / ROW_BYTES * frame.header.stride + x, chunk, encoded);
        length = snprintf(line, sizeof(line), "{\"id\":%s,\"ok\":true,\"offset\":%lu,\"data\":\"%s\"}\n",
                          id, position, encoded);
    }
    send_line(line, length);
}

void capture_release(void)
{
    heap_caps_free(memory);
    memory = NULL;
}
