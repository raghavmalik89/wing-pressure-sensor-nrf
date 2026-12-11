#ifndef WING_BLE_H
#define WING_BLE_H

#include "wing_device.h"

void wing_ble_start(const struct wing_info *info, uint16_t pressure_hz, uint16_t accel_hz);
void wing_ble_sample(bool acceleration, uint32_t sequence, uint64_t us, const uint8_t raw[6]);
uint32_t wing_ble_progress(bool *active);
void wing_ble_health(const struct wing_diagnostics *diag);

#ifdef WING_MOTION_STANDBY
bool wing_ble_can_sleep(void);
int wing_ble_stop_idle(void);
#endif

#endif
