#pragma once

#include "lvgl.h"

#define UI_BG 0x0F1319
#define UI_PANEL 0x1A222B
#define UI_TEXT 0xF1F5F9
#define UI_SECONDARY 0xAAB4BE
#define UI_BORDER 0x34414B
#define UI_TRACK 0x3A444C
#define UI_GREEN 0x22C75D
#define UI_BLUE 0x055985
#define UI_CYAN 0x38B6DF
#define UI_ABSOLUTE 0xF6C453
#define UI_RED 0xEE4444
#define UI_RED_PANEL 0x641C20

static inline uint16_t ui_rgb565(uint32_t hex)
{
    unsigned red = (((hex >> 16) & 255) * 31 + 127) / 255;
    unsigned green = (((hex >> 8) & 255) * 63 + 127) / 255;
    unsigned blue = ((hex & 255) * 31 + 127) / 255;
    return (red << 11) | (green << 5) | blue;
}

static inline lv_color_t ui_color(uint32_t hex)
{
    uint16_t pixel = ui_rgb565(hex);
    return lv_color_make((pixel >> 8) & 0xf8, (pixel >> 3) & 0xfc, (pixel << 3) & 0xf8);
}
