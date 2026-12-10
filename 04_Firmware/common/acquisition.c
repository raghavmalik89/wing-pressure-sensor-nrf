#include <zephyr/drivers/sensor.h>
#include <zephyr/kernel.h>

#include "acquisition.h"

int read_pressure(const struct device *sensor, struct pressure_sample *sample)
{
	struct sensor_value pressure;
	struct sensor_value temperature;
	int rc = sensor_sample_fetch(sensor);

	if (rc == 0) {
		rc = sensor_channel_get(sensor, SENSOR_CHAN_PRESS, &pressure);
	}
	if (rc == 0) {
		rc = sensor_channel_get(sensor, SENSOR_CHAN_AMBIENT_TEMP, &temperature);
	}
	if (rc == 0) {
		sample->uptime_ms = k_uptime_get();
		sample->pressure_pa = sensor_value_to_milli(&pressure);
		sample->temperature_uc = sensor_value_to_micro(&temperature);
	}
	return rc;
}
