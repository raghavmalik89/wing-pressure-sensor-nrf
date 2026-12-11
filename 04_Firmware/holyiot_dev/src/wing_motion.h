#ifndef WING_MOTION_H
#define WING_MOTION_H

#include <stdbool.h>
#include <stdint.h>

void wing_motion_start(int64_t now);
void wing_motion_service(int64_t now, bool healthy);

#endif
