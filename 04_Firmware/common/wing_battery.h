#ifndef WING_BATTERY_H
#define WING_BATTERY_H
#include "wing_device.h"
int wing_battery_init(struct wing_battery *reading);
int wing_battery_read(struct wing_battery *reading, uint16_t low_mv, uint16_t critical_mv);
#endif
