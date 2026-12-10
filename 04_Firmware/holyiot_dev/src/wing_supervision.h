#ifndef WING_SUPERVISION_H
#define WING_SUPERVISION_H
#include <zephyr/drivers/i2c.h>
#include "wing_device.h"

struct wing_recovery {
	int64_t due_ms, last_restart_us;
	uint8_t consecutive_errors, step, attempts, restarts_without_sample;
	bool pending;
};

void wing_recovery_schedule(struct wing_recovery *r, struct wing_sensor_health *health,
			    int64_t now);
bool wing_recovery_service(struct wing_recovery *r, struct wing_sensor_health *health,
			   const struct i2c_dt_spec *bus, bool accel, int64_t now);
int wing_watchdog_start(void);
bool wing_watchdog_service(int64_t now);
bool wing_test_sensor_failure(bool accel, int64_t now);
#endif
