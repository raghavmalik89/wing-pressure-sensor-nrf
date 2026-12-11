#pragma once

#include "lvgl.h"
#include "receiver.h"

lv_obj_t *trend_create(lv_obj_t *parent);
void trend_draw(lv_obj_t *plot, unsigned seconds, int min_pa, int max_pa,
                int base_pa, uint32_t end_sample, bool has_history, bool missing);
void trend_draw_live(lv_obj_t *plot, int low, int high, const receiver_bucket_t *buckets);
