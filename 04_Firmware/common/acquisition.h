#ifndef WING_ACQUISITION_H
#define WING_ACQUISITION_H

#include <stdint.h>

struct device;

struct pressure_sample {
	int64_t uptime_ms;
	uint32_t sequence;
	int32_t pressure_pa;
	int32_t temperature_uc;
};

int read_pressure(const struct device *sensor, struct pressure_sample *sample);

#endif
