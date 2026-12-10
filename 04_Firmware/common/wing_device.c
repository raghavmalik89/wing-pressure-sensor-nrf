#include <errno.h>
#include <soc.h>
#include <zephyr/init.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>

#include "wing_device.h"

#ifndef WING_MANUFACTURER
#define WING_MANUFACTURER "Wing Sensor Project"
#endif
#ifndef WING_PRODUCT
#define WING_PRODUCT "Wing Pressure Sensor"
#endif

static const struct wing_version firmware = {
#ifdef CONFIG_BT
	0, 2, 0
#else
	0, 1, 2
#endif
};
static uint32_t reset_reason;
static struct wing_config requested = {
	.schema = 1, .pressure_hz = 50, .accel_hz = 100, .batch_ms = 1000,
	.battery_ms = 10000, .mode = WING_RESEARCH,
};

static int capture_reset_reason(void)
{
	reset_reason = NRF_POWER->RESETREAS;
	NRF_POWER->RESETREAS = reset_reason;
	return 0;
}
SYS_INIT(capture_reset_reason, PRE_KERNEL_1, 0);

uint32_t wing_reset_reason(void)
{
	return reset_reason;
}

int64_t wing_now_us(void)
{
	return k_ticks_to_us_floor64(k_uptime_ticks());
}

void wing_info_init(struct wing_info *info, const char *hardware, uint32_t capabilities)
{
	uint32_t low = NRF_FICR->DEVICEID[0];
	uint32_t high = NRF_FICR->DEVICEID[1];

	*info = (struct wing_info){
		.id = ((uint64_t)high << 32) | low, .manufacturer = WING_MANUFACTURER,
		.product = WING_PRODUCT, .hardware = hardware, .firmware = firmware,
		.protocol_major = 1, .capabilities = capabilities,
	};
	snprintk(info->name, sizeof(info->name), "WING-%08X", low);
}

void wing_config_read(struct wing_config *config)
{
	*config = requested;
}

bool wing_config_validate(const struct wing_config *config)
{
	return config && config->schema == 1 && config->pressure_hz == 50 &&
	       config->accel_hz == 100 && config->batch_ms >= 100 &&
	       config->batch_ms <= 60000 && config->battery_ms >= 1000 &&
	       config->battery_ms <= 600000 && config->mode == WING_RESEARCH && !config->filter;
}

int wing_config_update(const struct wing_config *config)
{
	if (!wing_config_validate(config)) {
		return -EINVAL;
	}
	requested = *config;
	return 0;
}
