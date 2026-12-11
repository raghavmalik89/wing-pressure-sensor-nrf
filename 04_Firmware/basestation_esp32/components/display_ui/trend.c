#include "trend.h"

#include <limits.h>

#include "esp_heap_caps.h"
#include "ui_layout.h"
#include "ui_style.h"

static lv_draw_buf_t pixels;

lv_obj_t *trend_create(lv_obj_t *parent)
{
    if (!pixels.data) {
        unsigned stride = lv_draw_buf_width_to_stride(PLOT_W, LV_COLOR_FORMAT_RGB565);
        unsigned size = stride * PLOT_H + LV_DRAW_BUF_ALIGN;
        void *buffer = heap_caps_malloc(size, MALLOC_CAP_SPIRAM);
        assert(buffer);
        lv_result_t result = lv_draw_buf_init(&pixels, PLOT_W, PLOT_H, LV_COLOR_FORMAT_RGB565,
                                               stride, buffer, size);
        assert(result == LV_RESULT_OK);
    }
    lv_obj_t *plot = lv_canvas_create(parent);
    lv_obj_remove_style_all(plot);
    lv_canvas_set_draw_buf(plot, &pixels);
    lv_obj_set_pos(plot, PLOT_X, PLOT_Y);
    lv_obj_remove_flag(plot, LV_OBJ_FLAG_CLICKABLE | LV_OBJ_FLAG_SCROLLABLE);
    return plot;
}

static uint16_t *row(int y)
{
    return (uint16_t *)(pixels.data + pixels.header.stride * y);
}

static int ordinate(int value, int low, int high)
{
    if (value > high) value = high;
    if (value < low) value = low;
    return ((high - value) * (PLOT_H - 1) + (high - low) / 2) / (high - low);
}

static void segment(int x, int start, int end, uint16_t color)
{
    if (start > end) {
        int swap = start;
        start = end;
        end = swap;
    }
    for (int y = start; y <= end; ++y) row(y)[x] = color;
}

static int synthetic_pressure(int64_t sample, int baseline)
{
    // Integer waveform. Separately sampled short and long cycles keep the fixture repeatable.
    static const int8_t wave[] = {0, 1, 1, 2, 2, 1, 0, -1, -1, -2, -2, -1, 0, 1, 2, 2};
    uint32_t index = sample;
    return baseline + wave[(index / 8) & 15] + wave[(index / 29) & 15];
}

static void draw_grid(void)
{
    for (int y = 0; y < PLOT_H; ++y) {
        bool horizontal = y == 0 || y == 27 || y == 53 || y == 80;
        for (int x = 0; x < PLOT_W; ++x) {
            row(y)[x] = ui_rgb565(horizontal || x % 88 == 0 ? UI_BORDER : UI_BG);
        }
    }
}

void trend_draw(lv_obj_t *plot, unsigned seconds, int low, int high,
                int base_pa, uint32_t end_sample, bool has_history, bool missing)
{
    draw_grid();
    unsigned samples = has_history ? seconds * 50 : 0;
    int64_t start = (int64_t)end_sample - samples;
    int previous = -1;
    for (int x = 0; x < PLOT_W && samples; ++x) {
        unsigned first = (unsigned)x * samples / PLOT_W;
        unsigned stop = (unsigned)(x + 1) * samples / PLOT_W;
        if (missing && stop > samples * 2 / 3) {
            previous = -1;
            continue;
        }
        int min = INT_MAX;
        int max = INT_MIN;
        for (unsigned i = first; i < stop; ++i) {
            int sample = synthetic_pressure(start + i, base_pa);
            if (sample < min) min = sample;
            if (sample > max) max = sample;
        }
        int newest = ordinate(synthetic_pressure(start + stop - 1, base_pa), low, high);
        uint16_t color = ui_rgb565(UI_CYAN);
        if (previous >= 0) segment(x, previous, newest, color);
        segment(x, ordinate(max, low, high), ordinate(min, low, high), color);
        previous = newest;
    }
    lv_obj_invalidate(plot);
}

void trend_draw_live(lv_obj_t *plot, int low, int high, const receiver_bucket_t *buckets)
{
    draw_grid();
    uint16_t color = ui_rgb565(UI_ABSOLUTE);
    int previous = -1;
    for (int x = 0; x < PLOT_W && buckets; ++x) {
        const receiver_bucket_t *bucket = &buckets[x];
        if (!bucket->present) {
            previous = -1;
            continue;
        }
        int top = ordinate(bucket->max_pa, low, high);
        int bottom = ordinate(bucket->min_pa, low, high);
        int middle = (top + bottom) / 2;
        if (previous >= 0 && !bucket->break_before) segment(x, previous, middle, color);
        segment(x, top, bottom, color);
        previous = middle;
    }
    lv_obj_invalidate(plot);
}
