#pragma once

#include <stdbool.h>

bool capture_take(void);
void capture_send(const char *id);
void capture_send_saved(const char *id);
void capture_chunk(const char *id, const char *offset);
void capture_release(void);
