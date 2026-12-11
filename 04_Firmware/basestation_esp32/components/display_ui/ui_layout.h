#pragma once

typedef struct { short x, y, w, h; } ui_rect_t;
#define RECT(x, y, w, h) ((ui_rect_t){x, y, w, h})

enum {
    HEADER_H = 30, HEADER_CENTER = 15, OVERVIEW_TILE_Y = 31, TILE_W = 160,
    TILE_NAME_Y = 53, TILE_PRESSURE_Y = 89, TILE_UNIT_Y = 117, TILE_BAR_Y = 133,
    TILE_BAR_W = 130, TILE_BAR_H = 17,
    PLOT_X = 45, PLOT_Y = 42, PLOT_W = 441, PLOT_H = 81,
    BIND_PANEL_Y = 38, BIND_PANEL_W = 151, BIND_PANEL_H = 89, BIND_PANEL_STEP = 157,
    BIND_NAME_Y = 53, BIND_ID_Y = 79, BIND_STATUS_Y = 107,
};

#define MENU_RECT RECT(553, 2, 82, 26)
#define TREND_HOLD RECT(499, 42, 132, 40)
#define TREND_SCALE RECT(499, 88, 132, 40)
#define BIND_SCAN RECT(8, 134, 193, 34)
#define BIND_IDENTIFY RECT(209, 134, 193, 34)
#define BIND_SAVE RECT(410, 134, 222, 34)
