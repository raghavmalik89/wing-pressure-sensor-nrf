#pragma once

#include <stdint.h>

enum { BOARD_WIDTH = 640, BOARD_HEIGHT = 172 };

typedef struct {
    uint32_t touch_polls;
    uint32_t touch_errors;
    uint32_t touch_invalid;
    uint32_t touch_presses;
    uint32_t touch_idle;
    uint32_t frames;
    uint32_t last_flush_us;
} board_stats_t;

void board_init(void);
void board_set_brightness(unsigned percent);
board_stats_t board_stats(void);
