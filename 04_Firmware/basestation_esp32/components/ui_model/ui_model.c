#include "ui_model.h"

#include <string.h>

const char *const ui_position[UI_SLOT_COUNT] = {"L TIP", "L MID", "R MID", "R TIP"};

static const char *const scenario_names[UI_SCENARIO_COUNT] = {
    "healthy", "critical", "disconnected", "stale", "unused", "invalid_ref", "multiple", "rec_off", "trend_ref", "extremes"
};

const char *ui_state_title(ui_sample_state_t state)
{
    const char *const names[] = {"", "UNUSED", "DISCONNECTED", "STALE", "INVALID REF", "STOPPED"};
    return names[state];
}

const char *ui_scenario_name(ui_scenario_t scenario)
{
    return scenario_names[scenario];
}

bool ui_scenario_parse(const char *name, ui_scenario_t *scenario)
{
    for (unsigned i = 0; i < UI_SCENARIO_COUNT; ++i) {
        if (strcmp(name, scenario_names[i]) == 0) {
            *scenario = i;
            return true;
        }
    }
    return false;
}

ui_model_t ui_model_simulate(ui_scenario_t scenario)
{
    ui_model_t model = {
        .slots = {{.pressure_pa = 52, .battery_valid = true, .battery_mv = 3190},
                  {.pressure_pa = 48, .battery_valid = true, .battery_mv = 3060},
                  {.pressure_pa = 50, .battery_valid = true, .battery_mv = 2980},
                  {.pressure_pa = 49}},
        .connected = 4, .expected = 4, .battery_percent = 86, .recording = true, .simulated = true,
    };
    switch (scenario) {
    case UI_CRITICAL:
        model.slots[2].pressure_pa = 18;
        model.slots[2].critical = true;
        break;
    case UI_MULTIPLE_ALERTS:
        model.slots[0].pressure_pa = 16;
        model.slots[0].critical = true;
        model.slots[2].pressure_pa = 18;
        model.slots[2].critical = true;
        break;
    case UI_DISCONNECTED_CASE:
        model.slots[3].state = UI_DISCONNECTED;
        model.connected = 3;
        break;
    case UI_STALE_CASE:
        model.slots[2].state = UI_STALE;
        break;
    case UI_UNUSED_CASE:
        model.slots[3].state = UI_UNUSED;
        model.connected = model.expected = 3;
        break;
    case UI_INVALID_REFERENCE_CASE:
        for (unsigned i = 0; i < UI_SLOT_COUNT; ++i) model.slots[i].state = UI_INVALID_REFERENCE;
        break;
    case UI_RECORDING_OFF:
        model.recording = false;
        break;
    case UI_TREND_REFERENCE:
        model.slots[2].pressure_pa = 48;
        break;
    case UI_EXTREMES:
        model.slots[0].pressure_pa = -10;
        model.slots[1].pressure_pa = 120;
        model.slots[2].pressure_pa = 0;
        model.slots[3].pressure_pa = 70;
        break;
    default:
        break;
    }
    return model;
}
