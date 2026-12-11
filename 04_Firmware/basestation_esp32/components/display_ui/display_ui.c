#include "display_ui.h"

#include <assert.h>
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#include "board.h"
#include "esp_timer.h"
#include "lvgl.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "receiver.h"
#include "recorder.h"
#include "trend.h"
#include "ui_layout.h"
#include "ui_style.h"

typedef enum { OVERVIEW, TREND, BINDING, DISCOVERY, MENU, DIAGNOSTICS, RESEARCH, BRIGHTNESS } page_t;
typedef enum {
    BACK, OPEN_MENU, OPEN_BINDING, SCAN, SAVE, CANCEL, REPLACE, HOLD, SCALE,
    OPEN_DIAGNOSTICS, OPEN_RESEARCH, OPEN_BRIGHTNESS, TOGGLE_RECORD, OPEN_LIVE, END_LIVE,
    SELECT_SLOT = 20, SELECT_TIME = 24, BIND_SLOT = 28, SELECT_DEVICE = 32,
} action_t;

static const char *const page_names[] = {
    "overview", "trend", "binding", "discovery", "menu", "diagnostics", "research", "brightness"
};
static const uint64_t default_bindings[UI_SLOT_COUNT] = {
    UINT64_C(0x9F8829D773817271), UINT64_C(0x9F8829D773817284), UINT64_C(0x9F8829D773817296), 0,
};
static const struct { uint64_t id; const char *name; int rssi; } fixture_devices[] = {
    {UINT64_C(0x9F8829D773817302), "WING-817302", -48},
    {UINT64_C(0x9F8829D773817315), "WING-817315", -62},
    {UINT64_C(0x9F8829D773817329), "WING-817329", -75},
};
static const unsigned times[] = {10, 30, 60, 600};
static const char *const time_names[] = {"10 s", "30 s", "1 min", "10 min"};

typedef struct { uint64_t ids[UI_SLOT_COUNT]; uint32_t version; } binding_config_t;
typedef struct {
    binding_config_t draft;
    uint64_t saved[UI_SLOT_COUNT];
    const char *storage_namespace;
} binding_bank_t;
static binding_bank_t physical_bindings = {.storage_namespace = "wing_bind"};
static binding_bank_t simulated_bindings = {.storage_namespace = "sim_bind"};
static esp_err_t nvs_status;
static const char *binding_message;
static page_t page;
static ui_model_t model;
static unsigned slot = 2;
static unsigned binding_slot = 3;
static uint64_t pending_replacement;
static bool verify_binding, scan_after_disconnect, end_live;
static unsigned time_window;
static unsigned brightness = 100;
static bool wide_scale;
static bool hold;
static uint32_t held_sample;
static ui_slot_t held_slot;
static uint32_t visible_sample;
static ui_slot_t visible_slot;
static lv_obj_t *root;
static lv_obj_t *plot;
static recorder_status_t recording_status;
static receiver_state_t link_state;
static bool auto_start;
static bool boot_live_pending;
static unsigned live_index;
static int trend_anchor_pa = -1;
static bool has_live_bindings;
static uint64_t visible_live_us;
static receiver_bucket_t live_buckets[PLOT_W], held_buckets[PLOT_W];
static lv_obj_t *live_value;

static const lv_font_t *font_small, *font_normal, *font_axis, *font_button, *font_title;
static const lv_font_t *font_tile, *font_pressure, *font_caption, *font_binding;
static const lv_font_t *font_absolute;
extern const uint8_t dejavu_start[] asm("_binary_DejaVuSans_ttf_start");
extern const uint8_t dejavu_end[] asm("_binary_DejaVuSans_ttf_end");
extern const uint8_t dejavu_bold_start[] asm("_binary_DejaVuSans_Bold_ttf_start");
extern const uint8_t dejavu_bold_end[] asm("_binary_DejaVuSans_Bold_ttf_end");

static void render(void);
static void click(lv_event_t *event);
static uint64_t first_live_binding(void);
static void request_live(uint64_t id);

static binding_bank_t *binding_bank(void)
{
    return model.simulated ? &simulated_bindings : &physical_bindings;
}

static void move_to(page_t destination)
{
    if (destination == TREND && page != TREND) {
        hold = false;
        trend_anchor_pa = -1;
    }
    page = destination;
    pending_replacement = 0;
    render();
}

static lv_obj_t *rect(lv_obj_t *parent, ui_rect_t area, uint32_t background, int border)
{
    lv_obj_t *object = lv_obj_create(parent);
    lv_obj_remove_style_all(object);
    lv_obj_remove_flag(object, LV_OBJ_FLAG_SCROLLABLE | LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_pos(object, area.x, area.y);
    lv_obj_set_size(object, area.w, area.h);
    lv_obj_set_style_bg_color(object, ui_color(background), 0);
    lv_obj_set_style_bg_opa(object, LV_OPA_COVER, 0);
    if (border) {
        lv_obj_set_style_border_color(object, ui_color(UI_BORDER), 0);
        lv_obj_set_style_border_width(object, border, 0);
        lv_obj_set_style_border_post(object, true, 0);
    }
    return object;
}

static lv_obj_t *label(lv_obj_t *parent, const char *title, const lv_font_t *font, uint32_t color,
                       int x, int y, int width, lv_text_align_t align)
{
    lv_obj_t *object = lv_label_create(parent);
    lv_obj_remove_style_all(object);
    lv_obj_set_style_text_font(object, font, 0);
    lv_obj_set_style_text_color(object, ui_color(color), 0);
    lv_obj_set_style_text_align(object, align, 0);
    lv_obj_set_pos(object, x, y - font->line_height / 2);
    lv_obj_set_width(object, width);
    lv_label_set_long_mode(object, LV_LABEL_LONG_CLIP);
    lv_label_set_text(object, title);
    return object;
}

static void target(lv_obj_t *object, action_t action)
{
    lv_obj_add_flag(object, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_add_event_cb(object, click, LV_EVENT_CLICKED, (void *)(uintptr_t)action);
}

static void button(lv_obj_t *parent, ui_rect_t area, const char *title, action_t action,
                   bool enabled, bool selected)
{
    lv_obj_t *object = rect(parent, area, selected ? UI_BLUE : UI_PANEL, 1);
    label(object, title, font_button, enabled ? UI_TEXT : UI_SECONDARY,
          0, area.h / 2, area.w, LV_TEXT_ALIGN_CENTER);
    if (enabled) target(object, action);
}

static void dot(lv_obj_t *parent, int x, int y, uint32_t color)
{
    lv_obj_t *object = rect(parent, RECT(x - 4, y - 4, 8, 8), color, 0);
    lv_obj_set_style_radius(object, LV_RADIUS_CIRCLE, 0);
}

static void header(bool back, const char *title)
{
    rect(root, RECT(0, 0, BOARD_WIDTH, HEADER_H), UI_PANEL, 0);
    rect(root, RECT(0, HEADER_H - 1, BOARD_WIDTH, 1), UI_BORDER, 0);
    if (back) {
        lv_obj_t *object = rect(root, RECT(0, 0, 94, HEADER_H - 1), UI_PANEL, 0);
        label(object, "‹  BACK", font_title, UI_TEXT, 12, HEADER_CENTER, 80, LV_TEXT_ALIGN_LEFT);
        target(object, BACK);
    }
    label(root, title, font_title, UI_TEXT, back ? 100 : 12, HEADER_CENTER,
          page == TREND ? 110 : 340, LV_TEXT_ALIGN_LEFT);
}

static unsigned alerts(void)
{
    unsigned count = 0;
    for (unsigned i = 0; i < UI_SLOT_COUNT; ++i) count += model.slots[i].critical;
    return count;
}

static void rim(void)
{
    lv_obj_t *frame = rect(root, RECT(0, 0, BOARD_WIDTH, BOARD_HEIGHT), UI_BG, 3);
    lv_obj_set_style_bg_opa(frame, LV_OPA_TRANSP, 0);
    lv_obj_set_style_border_color(frame, ui_color(UI_RED), 0);
}

static void sim_mark(int x)
{
    label(root, "SIM", font_small, UI_SECONDARY, x, HEADER_CENTER, 30, LV_TEXT_ALIGN_LEFT);
}

static const char *sd_badge(sd_state_t state)
{
    static const char *const names[] = {"SD ...", "NO SD", "SD OK", "SD ERR"};
    return names[state];
}

static void battery_label(lv_obj_t *tile, const ui_slot_t *sample)
{
    if (sample->state == UI_UNUSED) return;
    char value[16] = "BAT —";
    if (sample->battery_valid) {
        snprintf(value, sizeof(value), "%" PRIu32 ".%02" PRIu32 " V",
                 sample->battery_mv / 1000, (sample->battery_mv % 1000) / 10);
    }
    label(tile, value, font_axis, UI_SECONDARY, 96, 161 - OVERVIEW_TILE_Y, 51, LV_TEXT_ALIGN_RIGHT);
}

static void format_absolute(char *value, size_t size, int pa, bool unit)
{
    snprintf(value, size, "%d.%02d%s", pa / 100, pa % 100, unit ? " hPa" : "");
}

static void update_live_value(int pa)
{
    if (!live_value) return;
    char text[24];
    format_absolute(text, sizeof(text), pa, page == TREND);
    lv_label_set_text(live_value, text);
}

static void overview(void)
{
    unsigned count = alerts();
    const char *title = count == 1 ? "CRITICAL  /  R MID LOW" : count > 1 ? "CRITICAL  /  MULTIPLE" :
                        model.simulated ? "WING PRESSURE" : "LIVE SENSOR / ABS";
    header(false, title);
    if (model.simulated) sim_mark(521);
    bool running = recording_status.state == RECORD_ON;
    bool transitioning = recording_status.state == RECORD_STARTING || recording_status.state == RECORD_STOPPING;
    bool ready = !model.simulated && live_index < UI_SLOT_COUNT &&
                 model.slots[live_index].state == UI_STREAMING && recording_status.sd == SD_READY;
    const char *action = running ? "STOP REC" : recording_status.state == RECORD_STARTING ? "STARTING" :
                         recording_status.state == RECORD_STOPPING ? "SAVING" : "START REC";
    button(root, RECT(237, 2, 99, 26), action, TOGGLE_RECORD, !transitioning && (running || ready), running);
    char value[24];
    snprintf(value, sizeof(value), "%u/%u", model.connected, model.expected);
    dot(root, 348, 15, model.connected == model.expected ? UI_GREEN : UI_SECONDARY);
    label(root, value, font_small, UI_TEXT, 358, 15, 44, LV_TEXT_ALIGN_LEFT);
    bool failed = recording_status.state == RECORD_ERROR;
    dot(root, 397, 15, failed || recording_status.sd == SD_ERROR ? UI_RED :
        recording_status.sd == SD_READY ? UI_GREEN : UI_SECONDARY);
    label(root, failed ? "REC ERR" : sd_badge(recording_status.sd), font_small, UI_TEXT,
          407, 15, 55, LV_TEXT_ALIGN_LEFT);
    if (model.simulated) snprintf(value, sizeof(value), "%u%%", model.battery_percent);
    else snprintf(value, sizeof(value), "—");
    label(root, value, font_normal, UI_TEXT, 465, 15, 60, LV_TEXT_ALIGN_CENTER);
    button(root, MENU_RECT, "MENU", OPEN_MENU, true, false);

    for (unsigned i = 0; i < UI_SLOT_COUNT; ++i) {
        ui_slot_t sample = model.slots[i];
        lv_obj_t *tile = rect(root, RECT(i * TILE_W, OVERVIEW_TILE_Y, TILE_W, BOARD_HEIGHT - OVERVIEW_TILE_Y), UI_BG, 0);
        target(tile, SELECT_SLOT + i);
        if (sample.critical) rect(tile, RECT(2, 4, 156, 134), UI_RED_PANEL, 1);
        if (i < UI_SLOT_COUNT - 1) rect(tile, RECT(159, 7, 1, 124), UI_BORDER, 0);
        const char *name = !model.simulated && !has_live_bindings && i == 0 ? "SENSOR" : ui_position[i];
        label(tile, name, font_tile, UI_TEXT, 0, TILE_NAME_Y + 1 - OVERVIEW_TILE_Y,
              TILE_W, LV_TEXT_ALIGN_CENTER);
        bool valid = sample.state == UI_STREAMING;
        bool editable = !model.simulated && i == live_index && valid;
        if (valid) {
            if (model.simulated) snprintf(value, sizeof(value), "%+d", sample.pressure_pa);
            else format_absolute(value, sizeof(value), sample.pressure_pa, false);
            lv_obj_t *number = label(tile, value, model.simulated ? font_pressure : font_absolute,
                                     model.simulated ? UI_TEXT : UI_ABSOLUTE, 0, TILE_PRESSURE_Y + 1 - OVERVIEW_TILE_Y,
                                     TILE_W, LV_TEXT_ALIGN_CENTER);
            if (editable) live_value = number;
        } else {
            rect(tile, RECT(66, TILE_PRESSURE_Y - OVERVIEW_TILE_Y - 2, 28, 3), UI_TEXT, 0);
        }
        const char *state = !model.simulated && i == live_index && link_state == RX_SCANNING ? "SCANNING" :
                            !model.simulated && i == live_index && (link_state == RX_CONNECTING || link_state == RX_DISCOVERING)
                            ? "CONNECTING" : ui_state_title(sample.state);
        label(tile, valid ? (model.simulated ? "Pa" : "ABS hPa") : state, font_normal,
              valid && !model.simulated ? UI_ABSOLUTE : UI_SECONDARY,
              0, TILE_UNIT_Y + 1 - OVERVIEW_TILE_Y, TILE_W, LV_TEXT_ALIGN_CENTER);
        rect(tile, RECT(15, TILE_BAR_Y - OVERVIEW_TILE_Y, TILE_BAR_W, TILE_BAR_H), UI_TRACK, 0);
        if (model.simulated && valid && sample.pressure_pa > 0) {
            int pa = sample.pressure_pa > 70 ? 70 : sample.pressure_pa;
            rect(tile, RECT(15, TILE_BAR_Y - OVERVIEW_TILE_Y, (pa * TILE_BAR_W + 35) / 70, TILE_BAR_H),
                 sample.critical ? UI_RED : UI_GREEN, 0);
        }
        const char *caption = sample.critical ? "LOW" :
                              model.simulated && valid && sample.pressure_pa > 70 ? "MAX" :
                              model.simulated && valid && sample.pressure_pa < 0 ? "NEGATIVE" : NULL;
        if (caption) label(tile, caption, font_caption, UI_TEXT, sample.critical ? 0 : 15,
                           158 - OVERVIEW_TILE_Y, sample.critical ? TILE_W : 78,
                           sample.critical ? LV_TEXT_ALIGN_CENTER : LV_TEXT_ALIGN_LEFT);
        battery_label(tile, &sample);
    }
    if (count) rim();
}

static uint32_t now_sample(void)
{
    return 2000 + lv_tick_get() / 20;
}

static void trend_scale(int *low, int *high)
{
    if (model.simulated) {
        *low = wide_scale ? -80 : -40;
        *high = wide_scale ? 160 : 80;
    } else {
        *low = trend_anchor_pa - (wide_scale ? 400 : 100);
        if (*low < 0) *low = 0;
        *high = *low + (wide_scale ? 900 : 300);
    }
}

static bool recenter_trend(int pa)
{
    int low, high;
    trend_scale(&low, &high);
    return trend_anchor_pa < 0 || pa < low || pa > high;
}

static void graph_refresh(lv_timer_t *timer)
{
    if (page != TREND || !plot || (timer && hold)) return;
    visible_slot = hold ? held_slot : model.slots[slot];
    visible_sample = hold ? held_sample : now_sample();
    int low, high;
    trend_scale(&low, &high);
    if (!model.simulated) {
        if (hold) {
            trend_draw_live(plot, low, high, held_buckets);
        } else if (slot == live_index && visible_slot.state == UI_STREAMING) {
            visible_live_us = receiver_status().last_us[0];
            receiver_history(times[time_window], visible_live_us, live_buckets, PLOT_W);
            trend_draw_live(plot, low, high, live_buckets);
        } else {
            memset(live_buckets, 0, sizeof(live_buckets));
            visible_live_us = 0;
            trend_draw_live(plot, low, high, NULL);
        }
        return;
    }
    bool has_history = visible_slot.state != UI_UNUSED && visible_slot.state != UI_INVALID_REFERENCE;
    trend_draw(plot, times[time_window], low, high, visible_slot.pressure_pa, visible_sample,
               has_history, visible_slot.state != UI_STREAMING);
}

static void trend_page(void)
{
    ui_slot_t sample = model.slots[slot];
    if (!model.simulated && !hold && sample.state == UI_STREAMING && recenter_trend(sample.pressure_pa)) {
        trend_anchor_pa = (sample.pressure_pa + 50) / 100 * 100;
    }
    header(true, !model.simulated && !has_live_bindings && slot == 0 ? "SENSOR" : ui_position[slot]);
    char value[24];
    if (sample.state != UI_STREAMING) snprintf(value, sizeof(value), "—");
    else if (model.simulated) snprintf(value, sizeof(value), "%+d Pa", sample.pressure_pa);
    else format_absolute(value, sizeof(value), sample.pressure_pa, true);
    lv_obj_t *number = label(root, value, font_tile, model.simulated ? UI_CYAN : UI_ABSOLUTE,
                             212, 15, 130, LV_TEXT_ALIGN_LEFT);
    if (!model.simulated && slot == live_index && sample.state == UI_STREAMING) live_value = number;
    if (model.simulated) sim_mark(351);
    else label(root, "ABS", font_small, UI_ABSOLUTE, 351, 15, 35, LV_TEXT_ALIGN_LEFT);
    dot(root, 402, 15, hold || sample.state != UI_STREAMING ? UI_SECONDARY : UI_GREEN);
    const char *state = sample.state == UI_DISCONNECTED ? "NO LINK" :
                        sample.state == UI_INVALID_REFERENCE ? "NO REF" : ui_state_title(sample.state);
    label(root, sample.state == UI_STREAMING ? (hold ? "HOLD" : "LIVE") : state,
          font_small, UI_TEXT, 412, 15, 65, LV_TEXT_ALIGN_LEFT);
    bool active = model.simulated ? model.recording : recording_status.state == RECORD_ON;
    dot(root, 480, 15, active ? UI_RED : UI_SECONDARY);
    label(root, active ? "REC" : "OFF", font_small, UI_TEXT, 490, 15, 55, LV_TEXT_ALIGN_LEFT);
    if (model.simulated) {
        snprintf(value, sizeof(value), "%u%%", model.battery_percent);
    } else if (sample.battery_valid) {
        snprintf(value, sizeof(value), "%" PRIu32 ".%02" PRIu32 " V",
                 sample.battery_mv / 1000, (sample.battery_mv % 1000) / 10);
    } else {
        snprintf(value, sizeof(value), "BAT —");
    }
    label(root, value, font_normal, UI_TEXT, 553, 15, 74, LV_TEXT_ALIGN_RIGHT);
    plot = trend_create(root);
    graph_refresh(NULL);
    int low, high;
    trend_scale(&low, &high);
    static const int y[] = {42, 69, 95, 122};
    for (unsigned i = 0; i < 4; ++i) {
        int tick = high - ((high - low) / 3) * (int)i;
        if (model.simulated) snprintf(value, sizeof(value), tick > 0 ? "+%d" : "%d", tick);
        else if (trend_anchor_pa >= 0) snprintf(value, sizeof(value), "%d", tick / 100);
        else snprintf(value, sizeof(value), "—");
        label(root, value, font_axis, UI_SECONDARY, 0, y[i], 38, LV_TEXT_ALIGN_RIGHT);
    }
    snprintf(value, sizeof(value), "-%s", time_names[time_window]);
    label(root, value, font_axis, UI_SECONDARY, 45, 129, 100, LV_TEXT_ALIGN_LEFT);
    label(root, "0 s", font_axis, UI_SECONDARY, 445, 129, 40, LV_TEXT_ALIGN_RIGHT);
    button(root, TREND_HOLD, "HOLD", HOLD, true, hold);
    button(root, TREND_SCALE, "SCALE", SCALE, true, wide_scale);
    for (unsigned i = 0; i < 4; ++i) {
        button(root, RECT(45 + i * 112, 136, 108, 32), time_names[i], SELECT_TIME + i, true, time_window == i);
    }
}

static void binding(void)
{
    const binding_config_t *bindings = &binding_bank()->draft;
    header(true, "SENSOR BINDING");
    if (model.simulated) sim_mark(495);
    unsigned count = 0;
    char status[32];
    for (unsigned i = 0; i < UI_SLOT_COUNT; ++i) count += bindings->ids[i] != 0;
    snprintf(status, sizeof(status), "%u / %u BOUND", count, UI_SLOT_COUNT);
    label(root, status, font_small, UI_SECONDARY, 525, 15, 102, LV_TEXT_ALIGN_RIGHT);
    if (binding_message) label(root, binding_message, font_small, UI_SECONDARY,
                               300, 15, 160, LV_TEXT_ALIGN_LEFT);
    for (unsigned i = 0; i < UI_SLOT_COUNT; ++i) {
        lv_obj_t *panel = rect(root, RECT(8 + i * BIND_PANEL_STEP, BIND_PANEL_Y, BIND_PANEL_W, BIND_PANEL_H), UI_PANEL, 1);
        target(panel, BIND_SLOT + i);
        label(panel, ui_position[i], font_title, UI_TEXT, 0, BIND_NAME_Y - BIND_PANEL_Y,
              BIND_PANEL_W, LV_TEXT_ALIGN_CENTER);
        uint64_t id = bindings->ids[i];
        if (id) snprintf(status, sizeof(status), "%06" PRIX64, id & UINT64_C(0xffffff));
        else snprintf(status, sizeof(status), "UNASSIGNED");
        label(panel, status, font_small, UI_SECONDARY, 0, BIND_ID_Y - BIND_PANEL_Y - 1,
              BIND_PANEL_W, LV_TEXT_ALIGN_CENTER);
        label(panel, id ? "BOUND" : "+ BIND", font_binding, id ? UI_GREEN : UI_CYAN,
              0, BIND_STATUS_Y - BIND_PANEL_Y, BIND_PANEL_W, LV_TEXT_ALIGN_CENTER);
    }
    button(root, BIND_SCAN, "SCAN", SCAN, true, false);
    button(root, BIND_IDENTIFY, "IDENTIFY", SCAN, false, false);
    button(root, BIND_SAVE, "SAVE", SAVE, true, true);
}

static bool already_assigned(uint64_t id)
{
    const binding_config_t *bindings = &binding_bank()->draft;
    for (unsigned i = 0; i < UI_SLOT_COUNT; ++i) {
        if (bindings->ids[i] == id) return true;
    }
    return false;
}

static void discovery(void)
{
    char title[32];
    snprintf(title, sizeof(title), "BIND SENSOR — %s", ui_position[binding_slot]);
    header(true, title);
    if (model.simulated) {
        sim_mark(512);
        label(root, "SCANNING", font_small, UI_SECONDARY, 542, 15, 85, LV_TEXT_ALIGN_RIGHT);
    }
    if (pending_replacement) {
        label(root, "Replace the existing binding?", font_tile, UI_TEXT, 8, 72, 624, LV_TEXT_ALIGN_CENTER);
        button(root, RECT(95, 107, 209, 42), "CANCEL", CANCEL, true, false);
        button(root, RECT(336, 107, 209, 42), "REPLACE", REPLACE, true, true);
        return;
    }
    receiver_scan_result_t found[RECEIVER_SCAN_LIMIT];
    unsigned count = model.simulated ? sizeof(fixture_devices) / sizeof(fixture_devices[0])
                                     : receiver_scan_results(found, RECEIVER_SCAN_LIMIT);
    if (!model.simulated) {
        bool scanning = link_state == RX_SCANNING || scan_after_disconnect;
        if (scanning || verify_binding || binding_message || count == 0) {
            const char *message = verify_binding ? "Verifying sensor identity" : scanning ? "Searching for Wing Sensors" :
                                  binding_message ? binding_message : "No Wing Sensors found";
            label(root, message, font_tile, UI_TEXT, 16, 75, 608, LV_TEXT_ALIGN_CENTER);
            if (!scanning && !verify_binding) {
                button(root, RECT(220, 109, 200, 40), "SCAN AGAIN", SCAN, true, false);
            }
            return;
        }
        snprintf(title, sizeof(title), "%u FOUND", count);
        label(root, title, font_small, UI_SECONDARY, 484, 15, 143, LV_TEXT_ALIGN_RIGHT);
    }
    lv_obj_t *list = rect(root, RECT(0, 35, 640, 137), UI_BG, 0);
    if (count > 3) {
        lv_obj_add_flag(list, LV_OBJ_FLAG_SCROLLABLE);
        lv_obj_set_scroll_dir(list, LV_DIR_VER);
        lv_obj_set_scrollbar_mode(list, LV_SCROLLBAR_MODE_AUTO);
    }
    for (unsigned i = 0; i < count; ++i) {
        int height = 40;
        lv_obj_t *row = rect(list, RECT(8, 1 + i * 44, 624, height), UI_PANEL, 0);
        bool available = !model.simulated || !already_assigned(fixture_devices[i].id);
        const char *name = model.simulated ? fixture_devices[i].name : found[i].name;
        int rssi = model.simulated ? fixture_devices[i].rssi : found[i].rssi;
        dot(row, 14, height / 2, available ? UI_GREEN : UI_SECONDARY);
        label(row, name, font_title, UI_TEXT, 26, height / 2, 245, LV_TEXT_ALIGN_LEFT);
        if (rssi == 127) snprintf(title, sizeof(title), "—");
        else snprintf(title, sizeof(title), "%d dBm", rssi);
        label(row, title, font_small, UI_SECONDARY, 280, height / 2, 130, LV_TEXT_ALIGN_LEFT);
        button(row, RECT(469, 3, 150, height - 6), available ? "SELECT" : "BOUND",
               SELECT_DEVICE + i, available, false);
    }
}

static void brightness_changed(lv_event_t *event)
{
    display_ui_brightness(lv_slider_get_value(lv_event_get_target_obj(event)));
}

static void supporting(void)
{
    const char *title = page == MENU ? "MENU" : page == BRIGHTNESS ? "BRIGHTNESS" :
                        page == RESEARCH ? "RESEARCH MODE" : "DIAGNOSTICS";
    header(true, title);
    if (model.simulated) sim_mark(595);
    switch (page) {
    case MENU: {
        bool streaming = link_state == RX_STREAMING || link_state == RX_STARTING || link_state == RX_DRAINING;
        bool recording = recording_status.state == RECORD_ON || recording_status.state == RECORD_STARTING ||
                         recording_status.state == RECORD_STOPPING;
        button(root, RECT(435, 2, 142, 26), streaming ? "END LIVE" : "LIVE SENSOR",
               streaming ? END_LIVE : OPEN_LIVE, !streaming || !recording, false);
        button(root, RECT(8, 42, 306, 50), "SENSOR BINDING", OPEN_BINDING, true, false);
        button(root, RECT(326, 42, 306, 50), "DIAGNOSTICS", OPEN_DIAGNOSTICS, true, false);
        button(root, RECT(8, 104, 306, 50), "RESEARCH MODE", OPEN_RESEARCH, true, false);
        button(root, RECT(326, 104, 306, 50), "BRIGHTNESS", OPEN_BRIGHTNESS, true, false);
        break;
    }
    case DIAGNOSTICS: {
        board_stats_t data = board_stats();
        char value[80];
        snprintf(value, sizeof(value), "Touch polls %" PRIu32 "   Errors %" PRIu32, data.touch_polls, data.touch_errors);
        label(root, value, font_title, UI_TEXT, 16, 63, 608, LV_TEXT_ALIGN_LEFT);
        snprintf(value, sizeof(value), "Frames %" PRIu32 "   LCD transfer %" PRIu32 " ms", data.frames, data.last_flush_us / 1000);
        label(root, value, font_title, UI_TEXT, 16, 104, 608, LV_TEXT_ALIGN_LEFT);
        snprintf(value, sizeof(value), "%s   Recorder %s   Dropped %" PRIu32,
                 sd_badge(recording_status.sd), recorder_state_name(recording_status.state), recording_status.drops);
        label(root, value, font_title, UI_TEXT, 16, 144, 608, LV_TEXT_ALIGN_LEFT);
        break;
    }
    case RESEARCH:
        label(root, model.simulated ? "SIMULATED PRESSURE" : "ABSOLUTE SENSOR PRESSURE",
              font_title, model.simulated ? UI_TEXT : UI_ABSOLUTE, 16, 64, 608, LV_TEXT_ALIGN_LEFT);
        label(root, "Ambient reference unavailable", font_title, UI_SECONDARY, 16, 103, 608, LV_TEXT_ALIGN_LEFT);
        break;
    case BRIGHTNESS: {
        lv_obj_t *slider = lv_slider_create(root);
        lv_obj_remove_style_all(slider);
        lv_obj_set_pos(slider, 32, 84);
        lv_obj_set_size(slider, 576, 25);
        lv_obj_set_style_bg_color(slider, ui_color(UI_TRACK), LV_PART_MAIN);
        lv_obj_set_style_bg_opa(slider, LV_OPA_COVER, LV_PART_MAIN);
        lv_obj_set_style_bg_color(slider, ui_color(UI_BLUE), LV_PART_INDICATOR);
        lv_obj_set_style_bg_opa(slider, LV_OPA_COVER, LV_PART_INDICATOR);
        lv_obj_set_style_bg_color(slider, ui_color(UI_TEXT), LV_PART_KNOB);
        lv_obj_set_style_bg_opa(slider, LV_OPA_COVER, LV_PART_KNOB);
        lv_slider_set_range(slider, 5, 100);
        lv_slider_set_value(slider, brightness, LV_ANIM_OFF);
        lv_obj_add_event_cb(slider, brightness_changed, LV_EVENT_VALUE_CHANGED, NULL);
        break;
    }
    default:
        break;
    }
}

static void render(void)
{
    lv_obj_clean(root);
    plot = NULL;
    live_value = NULL;
    switch (page) {
    case OVERVIEW: overview(); break;
    case TREND: trend_page(); break;
    case BINDING: binding(); break;
    case DISCOVERY: discovery(); break;
    default: supporting(); break;
    }
    if (page != OVERVIEW && alerts()) {
        int position = page == TREND ? 290 : page == BINDING ? 425 : page == DISCOVERY ? 442 : 502;
        label(root, "CRITICAL", font_small, UI_RED, position, HEADER_CENTER, 62, LV_TEXT_ALIGN_LEFT);
        rim();
    }
}

bool display_ui_bind_save(void)
{
    if (page != BINDING) return false;
    binding_bank_t *bank = binding_bank();
    nvs_handle_t nvs;
    esp_err_t result = nvs_status;
    if (result == ESP_OK) result = nvs_open(bank->storage_namespace, NVS_READWRITE, &nvs);
    if (result == ESP_OK) {
        result = nvs_set_blob(nvs, "positions", &bank->draft, sizeof(bank->draft));
        if (result == ESP_OK) result = nvs_commit(nvs);
        nvs_close(nvs);
    }
    if (result == ESP_OK) {
        memcpy(bank->saved, bank->draft.ids, sizeof(bank->saved));
        if (!model.simulated) {
            receiver_status_t feed = receiver_status();
            uint64_t id = bank->saved[binding_slot];
            if (feed.state == RX_READY && feed.id && already_assigned(feed.id)) id = feed.id;
            if (id) request_live(id);
        }
    }
    binding_message = result == ESP_OK ? "SAVED" : "SAVE FAILED";
    render();
    return result == ESP_OK;
}

void display_ui_binding_status(unsigned *position, uint64_t *draft, uint64_t *saved)
{
    const binding_bank_t *bank = binding_bank();
    *position = binding_slot;
    *draft = bank->draft.ids[binding_slot];
    *saved = bank->saved[binding_slot];
}

void display_ui_bind_discard(void)
{
    binding_bank_t *bank = binding_bank();
    memcpy(bank->draft.ids, bank->saved, sizeof(bank->saved));
    binding_message = NULL;
    move_to(BINDING);
}

static void stage_binding(uint64_t id)
{
    binding_bank()->draft.ids[binding_slot] = id;
    binding_message = "UNSAVED";
    move_to(BINDING);
}

static bool consider_binding(uint64_t id)
{
    if (!id || already_assigned(id)) {
        binding_message = id ? "SENSOR ALREADY BOUND" : "IDENTITY UNAVAILABLE";
        move_to(BINDING);
        return false;
    }
    if (binding_bank()->draft.ids[binding_slot]) {
        pending_replacement = id;
        render();
    } else {
        stage_binding(id);
    }
    return true;
}

static bool open_discovery(unsigned position)
{
    if (position >= UI_SLOT_COUNT || verify_binding) return false;
    binding_slot = position;
    binding_message = NULL;
    bool requested = true;
    if (!model.simulated) {
        receiver_state_t state = receiver_status().state;
        if (state == RX_READY) {
            scan_after_disconnect = receiver_disconnect();
            requested = scan_after_disconnect;
        } else {
            requested = receiver_scan(false, 0);
        }
        if (!requested) binding_message = "END LIVE BEFORE SCANNING";
        link_state = receiver_status().state;
    }
    move_to(DISCOVERY);
    return requested;
}

bool display_ui_bind_scan(unsigned position)
{
    if (model.simulated) display_ui_live();
    return open_discovery(position);
}

bool display_ui_bind_select(unsigned index)
{
    if (page != DISCOVERY || pending_replacement || verify_binding || scan_after_disconnect) return false;
    if (model.simulated) {
        return index < sizeof(fixture_devices) / sizeof(fixture_devices[0]) &&
               consider_binding(fixture_devices[index].id);
    }
    bool started = receiver_connect_result(index);
    if (started) {
        verify_binding = true;
        binding_message = NULL;
        render();
    }
    return started;
}

static uint64_t first_live_binding(void)
{
    for (unsigned i = 0; i < UI_SLOT_COUNT; ++i) {
        if (physical_bindings.saved[i]) return physical_bindings.saved[i];
    }
    return 0;
}

static void request_live(uint64_t id)
{
    receiver_status_t feed = receiver_status();
    if (feed.state == RX_READY && (!id || feed.id == id)) {
        receiver_stream(true);
    } else if (feed.state == RX_IDLE || feed.state == RX_ERROR) {
        auto_start = receiver_scan(true, id);
    }
}

static void click(lv_event_t *event)
{
    action_t action = (uintptr_t)lv_event_get_user_data(event);
    if (action >= SELECT_DEVICE) {
        display_ui_bind_select(action - SELECT_DEVICE);
    } else if (action >= BIND_SLOT) {
        open_discovery(action - BIND_SLOT);
    } else if (action >= SELECT_TIME) {
        time_window = action - SELECT_TIME;
        if (!model.simulated && hold && slot == live_index) {
            receiver_history(times[time_window], visible_live_us, held_buckets, PLOT_W);
        }
        render();
    } else if (action >= SELECT_SLOT) {
        slot = action - SELECT_SLOT;
        move_to(TREND);
    } else {
        switch (action) {
        case BACK:
            if (page == DISCOVERY) {
                scan_after_disconnect = false;
                binding_message = NULL;
                move_to(BINDING);
            }
            else if (page == TREND || page == MENU) move_to(OVERVIEW);
            else {
                binding_bank_t *bank = binding_bank();
                if (page == BINDING) memcpy(bank->draft.ids, bank->saved, sizeof(bank->saved));
                binding_message = NULL;
                move_to(MENU);
            }
            break;
        case OPEN_MENU: move_to(MENU); break;
        case OPEN_BINDING: binding_message = NULL; move_to(BINDING); break;
        case SCAN: open_discovery(binding_slot); break;
        case SAVE: display_ui_bind_save(); break;
        case CANCEL: pending_replacement = 0; render(); break;
        case REPLACE: if (pending_replacement) stage_binding(pending_replacement); break;
        case HOLD:
            hold = !hold;
            if (hold) {
                held_slot = visible_slot;
                held_sample = visible_sample;
                if (!model.simulated) memcpy(held_buckets, live_buckets, sizeof(held_buckets));
            }
            render();
            break;
        case SCALE: wide_scale = !wide_scale; render(); break;
        case OPEN_DIAGNOSTICS: move_to(DIAGNOSTICS); break;
        case OPEN_RESEARCH: move_to(RESEARCH); break;
        case OPEN_BRIGHTNESS: move_to(BRIGHTNESS); break;
        case TOGGLE_RECORD:
            recorder_request(recording_status.state != RECORD_ON);
            break;
        case OPEN_LIVE:
            display_ui_live();
            request_live(link_state == RX_READY ? 0 : first_live_binding());
            move_to(OVERVIEW);
            break;
        case END_LIVE:
            end_live = link_state == RX_DRAINING || receiver_stream(false);
            break;
        default: break;
        }
    }
}

static void load_binding_bank(binding_bank_t *bank, const uint64_t *defaults)
{
    bank->draft.version = 1;
    if (defaults) memcpy(bank->draft.ids, defaults, sizeof(bank->draft.ids));
    nvs_handle_t nvs;
    if (nvs_status == ESP_OK && nvs_open(bank->storage_namespace, NVS_READONLY, &nvs) == ESP_OK) {
        binding_config_t stored;
        size_t size = sizeof(stored);
        if (nvs_get_blob(nvs, "positions", &stored, &size) == ESP_OK &&
            size == sizeof(stored) && stored.version == 1) {
            bool unique = true;
            for (unsigned i = 0; i < UI_SLOT_COUNT; ++i) {
                for (unsigned j = i + 1; j < UI_SLOT_COUNT; ++j) unique &= !stored.ids[i] || stored.ids[i] != stored.ids[j];
            }
            if (unique) bank->draft = stored;
        }
        nvs_close(nvs);
    }
    memcpy(bank->saved, bank->draft.ids, sizeof(bank->saved));
}

void display_ui_init(void)
{
    const size_t regular_bytes = dejavu_end - dejavu_start;
    const size_t bold_bytes = dejavu_bold_end - dejavu_bold_start;
    font_small = lv_tiny_ttf_create_data_ex(dejavu_start, regular_bytes, 12, LV_FONT_KERNING_NORMAL, 24);
    font_normal = lv_tiny_ttf_create_data_ex(dejavu_start, regular_bytes, 13, LV_FONT_KERNING_NORMAL, 24);
    font_axis = lv_tiny_ttf_create_data_ex(dejavu_start, regular_bytes, 11, LV_FONT_KERNING_NORMAL, 16);
    font_caption = lv_tiny_ttf_create_data_ex(dejavu_bold_start, bold_bytes, 12, LV_FONT_KERNING_NORMAL, 16);
    font_button = lv_tiny_ttf_create_data_ex(dejavu_bold_start, bold_bytes, 13, LV_FONT_KERNING_NORMAL, 24);
    font_title = lv_tiny_ttf_create_data_ex(dejavu_bold_start, bold_bytes, 15, LV_FONT_KERNING_NORMAL, 32);
    font_binding = lv_tiny_ttf_create_data_ex(dejavu_bold_start, bold_bytes, 16, LV_FONT_KERNING_NORMAL, 24);
    font_tile = lv_tiny_ttf_create_data_ex(dejavu_bold_start, bold_bytes, 17, LV_FONT_KERNING_NORMAL, 24);
    font_pressure = lv_tiny_ttf_create_data_ex(dejavu_bold_start, bold_bytes, 36, LV_FONT_KERNING_NORMAL, 16);
    font_absolute = lv_tiny_ttf_create_data_ex(dejavu_bold_start, bold_bytes, 30, LV_FONT_KERNING_NORMAL, 16);
    assert(font_small && font_normal && font_axis && font_caption && font_button && font_title &&
           font_binding && font_tile && font_pressure && font_absolute);

    nvs_status = nvs_flash_init();
    load_binding_bank(&simulated_bindings, default_bindings);
    load_binding_bank(&physical_bindings, NULL);
    boot_live_pending = first_live_binding() != 0;
    root = lv_screen_active();
    lv_obj_remove_style_all(root);
    lv_obj_remove_flag(root, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_style_bg_opa(root, LV_OPA_COVER, 0);
    lv_obj_set_style_bg_color(root, ui_color(UI_BG), 0);
    lv_timer_create(graph_refresh, 100, NULL);
    display_ui_live();
}

void display_ui_scenario(ui_scenario_t scenario)
{
    if (!model.simulated) {
        hold = false;
        trend_anchor_pa = -1;
        binding_message = NULL;
        pending_replacement = 0;
    }
    model = ui_model_simulate(scenario);
    render();
}

bool display_ui_screen(const char *screen)
{
    for (unsigned i = 0; i < sizeof(page_names) / sizeof(page_names[0]); ++i) {
        if (strcmp(page_names[i], screen) == 0) {
            if (i == DISCOVERY && !model.simulated) return open_discovery(binding_slot);
            if (i == TREND && !model.simulated && live_index < UI_SLOT_COUNT) slot = live_index;
            move_to(i);
            return true;
        }
    }
    return false;
}

const char *display_ui_page(void)
{
    return page_names[page];
}

void display_ui_brightness(unsigned value)
{
    brightness = value;
    board_set_brightness(value);
}

static ui_slot_t live_slot(receiver_status_t feed, uint64_t now)
{
    bool streaming = feed.state == RX_STREAMING || feed.state == RX_DRAINING;
    bool fresh = streaming && feed.last_pressure_us && now - feed.last_pressure_us < UINT64_C(2000000);
    bool voltage = feed.battery_valid && feed.battery_us && now - feed.battery_us < UINT64_C(5000000);
    ui_sample_state_t state = UI_DISCONNECTED;
    if (streaming) state = fresh && (feed.validity & 1) ? UI_STREAMING : UI_STALE;
    else if (feed.state == RX_READY || feed.state == RX_STARTING) state = UI_STOPPED;
    return (ui_slot_t){
        .pressure_pa = (feed.pressure_raw + 32) / 64,
        .state = state,
        .battery_valid = voltage, .battery_mv = voltage ? feed.battery_mv : 0,
    };
}

static bool update_live_model(receiver_status_t feed, uint64_t now)
{
    ui_model_t next = {0};
    unsigned index = UI_SLOT_COUNT;
    unsigned first = UI_SLOT_COUNT;
    for (unsigned i = 0; i < UI_SLOT_COUNT; ++i) {
        uint64_t id = physical_bindings.saved[i];
        next.slots[i].state = id ? UI_DISCONNECTED : UI_UNUSED;
        if (id) {
            ++next.expected;
            if (first == UI_SLOT_COUNT) first = i;
            if (id == feed.id) index = i;
        }
    }
    bool bound = next.expected != 0;
    if (!bound) {
        next.expected = 1;
        index = 0;
    } else if (!feed.id && feed.state <= RX_DISCOVERING) {
        index = first;
    }
    if (index < UI_SLOT_COUNT) {
        next.slots[index] = live_slot(feed, now);
        next.connected = feed.id && feed.state >= RX_DISCOVERING && feed.state <= RX_DRAINING;
    }
    bool redraw = has_live_bindings != bound || live_index != index ||
                  model.connected != next.connected || model.expected != next.expected;
    for (unsigned i = 0; i < UI_SLOT_COUNT; ++i) {
        const ui_slot_t *old = &model.slots[i];
        const ui_slot_t *current = &next.slots[i];
        redraw |= current->state != old->state || current->battery_valid != old->battery_valid ||
                  current->battery_mv != old->battery_mv;
    }
    if (!redraw && index < UI_SLOT_COUNT && next.slots[index].state == UI_STREAMING &&
        next.slots[index].pressure_pa != model.slots[index].pressure_pa) {
        int pa = next.slots[index].pressure_pa;
        if (page == TREND && slot == index && !hold && recenter_trend(pa)) redraw = true;
        else update_live_value(pa);
    }
    live_index = index;
    has_live_bindings = bound;
    model = next;
    return redraw;
}

void display_ui_live(void)
{
    if (model.simulated) {
        hold = false;
        trend_anchor_pa = -1;
        binding_message = NULL;
        pending_replacement = 0;
    }
    update_live_model(receiver_status(), esp_timer_get_time());
    if (page == TREND && live_index < UI_SLOT_COUNT) slot = live_index;
    render();
}

bool display_ui_simulated(void)
{
    return model.simulated;
}

bool display_ui_live_pressure(unsigned *position, int *pa)
{
    if (model.simulated || live_index >= UI_SLOT_COUNT) return false;
    *position = live_index + 1;
    *pa = model.slots[live_index].pressure_pa;
    return model.slots[live_index].state == UI_STREAMING;
}

void display_ui_poll(void)
{
    static uint32_t last_update;
    uint32_t now = lv_tick_get();
    if (now - last_update < 100) return;
    last_update = now;
    recorder_status_t current = recorder_status();
    bool change = current.sd != recording_status.sd || current.state != recording_status.state ||
                  (page == DIAGNOSTICS && current.drops != recording_status.drops);
    recording_status = current;
    receiver_status_t feed = receiver_status();
    change |= link_state != feed.state;
    link_state = feed.state;
    if (boot_live_pending && (link_state == RX_IDLE || link_state == RX_ERROR)) {
        boot_live_pending = false;
        if (link_state == RX_IDLE && !model.simulated && page == OVERVIEW) {
            request_live(first_live_binding());
            link_state = receiver_status().state;
        }
    }
    if (scan_after_disconnect && link_state == RX_IDLE) {
        scan_after_disconnect = false;
        if (!receiver_scan(false, 0)) binding_message = "SCAN FAILED";
        link_state = receiver_status().state;
        change = true;
    } else if (scan_after_disconnect && link_state == RX_ERROR) {
        scan_after_disconnect = false;
        binding_message = "SCAN FAILED";
        change = true;
    }
    if (verify_binding && link_state == RX_READY) {
        verify_binding = false;
        if (page == DISCOVERY && !model.simulated) consider_binding(feed.id);
        else receiver_disconnect();
    } else if (verify_binding && (link_state == RX_IDLE || link_state == RX_ERROR)) {
        verify_binding = false;
        binding_message = "COULD NOT VERIFY SENSOR";
        change = true;
    }
    if (end_live && link_state == RX_READY) {
        end_live = false;
        receiver_disconnect();
    } else if (end_live && (link_state == RX_ERROR || link_state == RX_IDLE)) {
        end_live = false;
    }
    if (auto_start && link_state == RX_READY) {
        auto_start = false;
        receiver_stream(true);
    } else if (auto_start && (link_state == RX_ERROR || link_state == RX_IDLE)) {
        auto_start = false;
    }
    if (!model.simulated) change |= update_live_model(feed, esp_timer_get_time());
    if (change && page != BINDING && page != BRIGHTNESS && page != RESEARCH) render();
}
