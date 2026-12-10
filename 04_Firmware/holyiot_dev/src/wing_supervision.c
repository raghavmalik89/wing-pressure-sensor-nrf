#include <errno.h>
#include <soc.h>
#include <hal/nrf_wdt.h>
#include <zephyr/init.h>
#include <zephyr/drivers/watchdog.h>
#include <zephyr/kernel.h>

#include "wing_ble.h"
#include "wing_supervision.h"

#define RETRY_LIMIT 3
#define WATCHDOG_MS 3000

struct register_step {
	uint8_t address, value, read_mask, settle_ms;
};

/* A zero mask writes one complete register transaction. */
static const struct register_step pressure_steps[] = {
	{0x01, 0x50, 0xff, 0}, /* CHIP_ID */
	{0x37, 0xbc, 0, 5},    /* Standby, 50 Hz, deep standby off */
	{0x7e, 0xb6, 0, 5},    /* SOFT_RESET */
	{0x28, 0x02, 0x06, 0}, /* NVM ready, no error */
	{0x36, 0x40, 0, 0},    /* Pressure enabled, both channels 1x */
	{0x15, 0x01, 0, 0},    /* Enable data-ready status */
	{0x37, 0xbd, 0, 0},    /* Normal mode, 50 Hz */
	{0x37, 0xbd, 0xff, 0},
	{0x15, 0x01, 0x01, 0},
};
static const struct register_step accel_steps[] = {
	{0x0f, 0x44, 0xff, 0}, /* WHO_AM_I */
	{0x21, 0x40, 0, 5},    /* Soft reset */
	{0x21, 0x0c, 0, 0},    /* Block-data update and address increment */
	{0x25, 0x00, 0, 0},    /* ±2 g and default bandwidth */
	{0x20, 0x54, 0, 0},    /* 100 Hz, high-performance mode */
	{0x20, 0x54, 0xfc, 0},
	{0x21, 0x0c, 0x0c, 0},
	{0x25, 0x00, 0x30, 0},
};
BUILD_ASSERT(DT_PROP(DT_NODELABEL(pressure), odr) == 15);
BUILD_ASSERT(DT_PROP(DT_NODELABEL(pressure), press_osr) == 0);
BUILD_ASSERT(DT_PROP(DT_NODELABEL(pressure), temp_osr) == 0);
BUILD_ASSERT(DT_PROP(DT_NODELABEL(pressure), press_iir) == 0);
BUILD_ASSERT(DT_PROP(DT_NODELABEL(pressure), temp_iir) == 0);
BUILD_ASSERT(DT_PROP(DT_NODELABEL(acceleration), odr) == 100);
BUILD_ASSERT(DT_PROP(DT_NODELABEL(acceleration), range) == 2);
BUILD_ASSERT(DT_PROP(DT_NODELABEL(acceleration), power_mode) == 4);
BUILD_ASSERT(DT_PROP(DT_NODELABEL(acceleration), bw_filt) == 0);

void wing_recovery_schedule(struct wing_recovery *r, struct wing_sensor_health *health,
			    int64_t now)
{
	health->available = false;
	r->pending = r->restarts_without_sample < RETRY_LIMIT;
	if (r->pending) {
		r->restarts_without_sample++;
	}
	r->attempts = 0;
	r->step = 0;
	r->due_ms = now + 250;
}

bool wing_recovery_service(struct wing_recovery *r, struct wing_sensor_health *health,
			   const struct i2c_dt_spec *bus, bool accel, int64_t now)
{
	if (!r->pending || now < r->due_ms) {
		return false;
	}
	const struct register_step *steps = accel ? accel_steps : pressure_steps;
	size_t count = accel ? ARRAY_SIZE(accel_steps) : ARRAY_SIZE(pressure_steps);
	const struct register_step *step = &steps[r->step];
	char tag = accel ? 'A' : 'P';
	int rc;

	if (!r->step) {
		r->attempts++;
		health->recovery_attempts++;
		printk("recovery %c attempt=%u\n", tag, r->attempts);
	}
	if (step->read_mask) {
		uint8_t actual;

		rc = i2c_reg_read_byte_dt(bus, step->address, &actual);
		if (!rc && (actual & step->read_mask) != step->value) {
			rc = -EBADMSG;
		}
	} else {
		rc = i2c_reg_write_byte_dt(bus, step->address, step->value);
	}

	if (rc) {
		health->i2c_errors += rc != -EBADMSG;
		health->recovery_failures++;
		r->pending = r->attempts < RETRY_LIMIT;
		r->step = 0;
		r->due_ms = now + 1000;
		printk("recovery %c failed rc=%d retry=%u\n", tag, rc, r->pending);
		return false;
	}
	r->due_ms = now + step->settle_ms;
	if (++r->step < count) {
		return false;
	}

	r->pending = false;
	r->consecutive_errors = 0;
	r->last_restart_us = wing_now_us();
	health->available = true;
	health->recoveries++;
	printk("recovery %c restored attempts=%llu restored=%llu failed=%llu\n", tag,
	       health->recovery_attempts, health->recoveries, health->recovery_failures);
	return true;
}

static const struct device *const watchdog = DEVICE_DT_GET(DT_NODELABEL(wdt0));
static int channel = -1;
static bool inherited;

static int refresh_inherited_watchdog(void)
{
	/* SYSRESETREQ leaves WDT configured on nRF52832. Refresh only our profile. */
	if (nrf_wdt_started_check(NRF_WDT) &&
	    (NRF_WDT->RREN & 0xffu) == BIT(0) &&
	    nrf_wdt_reload_value_get(NRF_WDT) >= (3u * 32768u - 1u) &&
	    nrf_wdt_reload_value_get(NRF_WDT) <= 3u * 32768u) {
		inherited = true;
		nrf_wdt_reload_request_set(NRF_WDT, NRF_WDT_RR0);
	}
	return 0;
}
SYS_INIT(refresh_inherited_watchdog, PRE_KERNEL_1, 1);

static bool feed_watchdog(void)
{
	if (inherited) {
		nrf_wdt_reload_request_set(NRF_WDT, NRF_WDT_RR0);
		return true;
	}
	return wdt_feed(watchdog, channel) == 0;
}

int wing_watchdog_start(void)
{
	struct wdt_timeout_cfg cfg = {
		.window = { .min = 0, .max = WATCHDOG_MS },
		.flags = WDT_FLAG_RESET_SOC,
	};

	if (inherited) {
		printk("watchdog adopted after system reset\n");
		return 0;
	}
	if (nrf_wdt_started_check(NRF_WDT)) {
		return -EBUSY;
	}
	if (!device_is_ready(watchdog)) {
		return -ENODEV;
	}
	channel = wdt_install_timeout(watchdog, &cfg);
	return channel < 0 ? channel : wdt_setup(watchdog, WDT_OPT_PAUSE_HALTED_BY_DBG);
}

bool wing_watchdog_service(int64_t now)
{
	static int64_t next_check, last_transport;
	static uint32_t prior;
	bool active;

#ifdef WING_FAULT_TEST
	if (now >= 14000 && !(wing_reset_reason() & POWER_RESETREAS_DOG_Msk)) {
		printk("TEST acquisition stalled for watchdog\n");
		k_sleep(K_FOREVER);
	}
#endif
	if (now < next_check) {
		return true;
	}
	next_check = now + 250;
	uint32_t progress = wing_ble_progress(&active);

	if (!active || progress != prior) {
		prior = progress;
		last_transport = now;
	}
	/* A failed sensor does not stop the responsive acquisition loop. */
	return now - last_transport >= 1500 || feed_watchdog();
}

bool wing_test_sensor_failure(bool accel, int64_t now)
{
#ifdef WING_FAULT_TEST
	static uint8_t errors_left[] = {3, 3};

	if (now >= (accel ? 9500 : 6500) && errors_left[accel] &&
	    !(wing_reset_reason() & POWER_RESETREAS_DOG_Msk)) {
		if (errors_left[accel] == 3) {
			printk("TEST inject three %c read errors\n", accel ? 'A' : 'P');
		}
		errors_left[accel]--;
		return true;
	}
#endif
	ARG_UNUSED(accel);
	ARG_UNUSED(now);
	return false;
}
