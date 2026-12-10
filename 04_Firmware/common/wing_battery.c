#include <errno.h>
#include <zephyr/device.h>
#include <zephyr/drivers/adc.h>
#include <zephyr/kernel.h>

#include "wing_battery.h"

#define INPUT DT_ALIAS(wing_voltage)
#if DT_NODE_HAS_STATUS_OKAY(INPUT)
static const struct adc_dt_spec adc = ADC_DT_SPEC_GET(INPUT);
static bool calibrate = true;

int wing_battery_init(struct wing_battery *reading)
{
	int rc = adc_is_ready_dt(&adc) ? adc_channel_setup_dt(&adc) : -ENODEV;

	reading->available = rc == 0;
	reading->valid = false;
	reading->errors += rc != 0;
	calibrate = true;
	return rc;
}

int wing_battery_read(struct wing_battery *reading, uint16_t low_mv, uint16_t critical_mv)
{
	struct adc_sequence sequence = { .buffer = &reading->raw,
					 .buffer_size = sizeof(reading->raw) };
	int rc;

	if (!reading->available) {
		return -ENODEV;
	}
	reading->valid = false;
	reading->low = false;
	reading->critical = false;
	rc = adc_sequence_init_dt(&adc, &sequence);
	if (rc == 0) {
		sequence.calibrate = calibrate;
		rc = adc_read_dt(&adc, &sequence);
	}
	if (rc == 0) {
		calibrate = false;
		if (reading->raw < 0 || reading->raw >= (1 << sequence.resolution) - 1) {
			rc = -ERANGE;
		}
	}
	if (rc == 0) {
		reading->input_mv = reading->raw;
		rc = adc_raw_to_millivolts_dt(&adc, &reading->input_mv);
	}
	if (rc != 0) {
		reading->errors++;
		return rc;
	}

	reading->sys_in_mv = DIV_ROUND_CLOSEST((int64_t)reading->input_mv *
					     DT_PROP(INPUT, full_ohms), DT_PROP(INPUT, output_ohms));
	reading->sample_us = wing_now_us();
	reading->valid = true;
	reading->low = low_mv != 0 && reading->sys_in_mv < low_mv;
	reading->critical = critical_mv != 0 && reading->sys_in_mv < critical_mv;
	return 0;
}
#else
int wing_battery_init(struct wing_battery *reading)
{
	*reading = (struct wing_battery){0};
	return -ENOTSUP;
}

int wing_battery_read(struct wing_battery *reading, uint16_t low_mv, uint16_t critical_mv)
{
	ARG_UNUSED(reading);
	ARG_UNUSED(low_mv);
	ARG_UNUSED(critical_mv);
	return -ENOTSUP;
}
#endif
