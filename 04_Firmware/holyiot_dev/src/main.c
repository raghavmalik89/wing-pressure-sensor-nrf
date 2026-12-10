#include <errno.h>
#include <zephyr/kernel.h>
#include <zephyr/drivers/i2c.h>

#ifdef CONFIG_SENSOR
#include "wing_device.h"

#define CAPABILITIES ((DT_NODE_HAS_STATUS_OKAY(DT_NODELABEL(pressure)) ? \
		       WING_PRESSURE | WING_TEMPERATURE : 0) | \
		      (DT_NODE_HAS_STATUS_OKAY(DT_NODELABEL(acceleration)) ? WING_ACCEL : 0))
void run_acquisition(struct wing_diagnostics *diag, const struct wing_info *info);
static struct wing_diagnostics diagnostics;
#endif

static const struct device *const bus = DEVICE_DT_GET(DT_ALIAS(sensor_bus));

static uint8_t identify(const char *name, uint8_t addr, uint8_t reg, uint8_t expected)
{
	uint8_t id = 0;
	int rc = i2c_reg_read_byte(bus, addr, reg, &id);

	printk("%s addr=0x%02x id=0x%02x expected=0x%02x rc=%d\n", name, addr, id, expected, rc);
	return rc == 0 ? id : 0;
}

int main(void)
{
	printk("Holyiot YJ-16013 RTT0 start\n");
#ifdef CONFIG_SENSOR
	struct wing_info info;
	struct wing_config config;
	struct wing_config invalid;

	wing_info_init(&info, CONFIG_BOARD, CAPABILITIES);
	wing_config_read(&config);
	invalid = config;
	invalid.pressure_hz = 49;
	int rejected_rate = wing_config_update(&invalid);
	invalid = config;
	invalid.battery_ms = 0;
	int rejected_interval = wing_config_update(&invalid);
	wing_config_read(&config);
	diagnostics.firmware = info.firmware;
	diagnostics.reset_reason = wing_reset_reason();
	diagnostics.config_valid = wing_config_validate(&config);
	printk("identity id=%016llX name=%s manufacturer=%s product=%s hw=%s fw=%u.%u.%u "
	       "protocol=%u.%u capabilities=0x%08x reset=0x%08x\n",
	       info.id, info.name, info.manufacturer, info.product, info.hardware,
	       info.firmware.major, info.firmware.minor, info.firmware.patch,
	       info.protocol_major, info.protocol_minor, info.capabilities, diagnostics.reset_reason);
	printk("post INITIALISING config=%u schema=%u requested=%u/%u reject_rate=%d "
	       "reject_interval=%d batch_ms=%u battery_ms=%u mode=%u filter=%u\n",
	       diagnostics.config_valid, config.schema, config.pressure_hz, config.accel_hz,
	       rejected_rate, rejected_interval, config.batch_ms, config.battery_ms,
	       config.mode, config.filter);
	if (info.id == 0 || info.id == UINT64_MAX) {
		diagnostics.faults |= WING_FAULT_ID;
	}
	if (!diagnostics.config_valid || rejected_rate != -EINVAL || rejected_interval != -EINVAL) {
		diagnostics.faults |= WING_FAULT_CONFIG;
	}
	if (!device_is_ready(bus)) {
		diagnostics.faults |= WING_FAULT_BUS;
	}
	if (diagnostics.faults != 0) {
		diagnostics.state = WING_FAULT;
		printk("post FAULT faults=0x%08x\n", diagnostics.faults);
		return 0;
	}
#else
	if (!device_is_ready(bus)) {
		printk("I2C controller unavailable\n");
		return 0;
	}
#endif
	k_msleep(10);
	uint8_t pressure = identify("BMP581", 0x47, 0x01, 0x50);
	uint8_t accel = identify("LIS2DW12", 0x19, 0x0f, 0x44);
#ifdef CONFIG_SENSOR
	diagnostics.pressure.id = pressure;
	diagnostics.accel.id = accel;
	run_acquisition(&diagnostics, &info);
#else
	printk("ID matches BMP581=%u LIS2DW12=%u\n", pressure == 0x50, accel == 0x44);
#endif
	return 0;
}
