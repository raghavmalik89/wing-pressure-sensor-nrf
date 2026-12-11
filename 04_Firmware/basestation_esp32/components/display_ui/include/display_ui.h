#pragma once

#include <stdbool.h>
#include "ui_model.h"

void display_ui_init(void);
void display_ui_scenario(ui_scenario_t scenario);
bool display_ui_screen(const char *screen);
const char *display_ui_page(void);
void display_ui_brightness(unsigned value);
void display_ui_live(void);
void display_ui_poll(void);
bool display_ui_simulated(void);
bool display_ui_live_pressure(unsigned *position, int *pa);
bool display_ui_bind_scan(unsigned position);
bool display_ui_bind_select(unsigned result);
bool display_ui_bind_save(void);
void display_ui_bind_discard(void);
void display_ui_binding_status(unsigned *position, uint64_t *draft, uint64_t *saved);
