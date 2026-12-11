#pragma once

#include <stdbool.h>
#include <stdint.h>

enum { UI_SLOT_COUNT = 4 };

typedef enum {
    UI_STREAMING, UI_UNUSED, UI_DISCONNECTED, UI_STALE, UI_INVALID_REFERENCE, UI_STOPPED
} ui_sample_state_t;

typedef struct {
    int pressure_pa;
    ui_sample_state_t state;
    bool critical;
    bool battery_valid;
    uint32_t battery_mv;
} ui_slot_t;

typedef struct {
    ui_slot_t slots[UI_SLOT_COUNT];
    unsigned connected;
    unsigned expected;
    unsigned battery_percent;
    bool recording;
    bool simulated;
} ui_model_t;

typedef enum {
    UI_HEALTHY, UI_CRITICAL, UI_DISCONNECTED_CASE, UI_STALE_CASE, UI_UNUSED_CASE,
    UI_INVALID_REFERENCE_CASE, UI_MULTIPLE_ALERTS, UI_RECORDING_OFF, UI_TREND_REFERENCE,
    UI_EXTREMES, UI_SCENARIO_COUNT
} ui_scenario_t;

extern const char *const ui_position[UI_SLOT_COUNT];
const char *ui_state_title(ui_sample_state_t state);
const char *ui_scenario_name(ui_scenario_t scenario);
bool ui_scenario_parse(const char *name, ui_scenario_t *scenario);
ui_model_t ui_model_simulate(ui_scenario_t scenario);
