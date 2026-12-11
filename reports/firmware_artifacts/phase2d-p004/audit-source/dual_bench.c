#include <zephyr/drivers/i2c.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/byteorder.h>

#include "wing_battery.h"
#include "wing_device.h"

#ifdef CONFIG_BT
#include "wing_ble.h"
#include "wing_supervision.h"
#include "wing_motion.h"
void wing_irq_audit(int64_t now);
#define WINDOW_MS 0
#else
#define WINDOW_MS 128000
#endif
#define POLL_MS 2

#ifdef WING_IDLE_AUDIT
#include <hal/nrf_clock.h>
#include <hal/nrf_power.h>
#include <hal/nrf_twim.h>

static void report_idle(int64_t now, k_thread_runtime_stats_t *previous)
{
	k_thread_runtime_stats_t current;
	const NRF_TWIM_Type *twim = (const NRF_TWIM_Type *)DT_REG_ADDR(DT_NODELABEL(i2c0));

	if (k_thread_runtime_stats_cpu_get(0, &current) != 0) {
		return;
	}
	printk("idle_audit uptime_ms=%lld idle_ticks=%llu all_ticks=%llu "
	       "twim_enable=0x%x hfclkstat=0x%x dcdcen=%u\n",
	       now, current.idle_cycles - previous->idle_cycles,
	       current.execution_cycles - previous->execution_cycles,
	       twim->ENABLE, NRF_CLOCK->HFCLKSTAT, NRF_POWER->DCDCEN);
	*previous = current;
}
#endif

struct sampler {
	struct i2c_dt_spec bus;
	char tag;
	uint8_t data_reg;
	uint32_t features, fault;
	int64_t next_poll, last_ready;
	struct wing_sensor_health *health;
#ifdef CONFIG_BT
	struct wing_recovery recovery;
#endif
};

static struct sampler pressure = {
	.bus = I2C_DT_SPEC_GET(DT_NODELABEL(pressure)), .tag = 'P', .data_reg = 0x1d,
	.features = WING_PRESSURE | WING_TEMPERATURE, .fault = WING_FAULT_PRESSURE,
	.last_ready = -1,
};
static struct sampler acceleration = {
	.bus = I2C_DT_SPEC_GET(DT_NODELABEL(acceleration)), .tag = 'A', .data_reg = 0x28,
	.features = WING_ACCEL, .fault = WING_FAULT_ACCEL, .last_ready = -1,
};

int configure_pressure(void);

static void sample_failure(struct sampler *s, int64_t now, struct wing_diagnostics *diag)
{
	s->health->i2c_errors++;
	diag->valid &= ~s->features;
	diag->faults |= s->fault;
#ifdef CONFIG_BT
	if (++s->recovery.consecutive_errors >= 3) {
		wing_recovery_schedule(&s->recovery, s->health, now);
	}
#endif
}

static void poll_sample(struct sampler *s, int64_t now, struct wing_diagnostics *diag)
{
	struct wing_sensor_health *h = s->health;
	uint8_t status;
	uint8_t raw[6];

	if (!h->available || now < s->next_poll) {
		return;
	}
	int64_t skipped = (now - s->next_poll) / POLL_MS;
	s->next_poll += POLL_MS * (skipped + 1);
	h->deadline_misses += skipped;
	bool failed = false;
#ifdef CONFIG_BT
	h->status_polls++;
	failed = wing_test_sensor_failure(s->tag == 'A', now);
#endif
	if (failed || i2c_reg_read_byte_dt(&s->bus, 0x27, &status) != 0) {
		sample_failure(s, now, diag);
		return;
	}
	if (!(status & BIT(0))) {
		return;
	}

	int64_t stamp = wing_now_us();
	if (s->last_ready >= 0) {
		int64_t period = 1000000 / h->actual_hz;
		int64_t intervals = (stamp - s->last_ready + period / 2) / period;

		if (intervals > 1) {
			h->missed_samples += intervals - 1;
		}
	}
	s->last_ready = stamp;

	if (i2c_burst_read_dt(&s->bus, s->data_reg, raw, sizeof(raw)) != 0) {
		h->failed_reads++;
		sample_failure(s, now, diag);
		return;
	}
#ifdef WING_POWER_POLL
	/* Sleep until before the next expected conversion. Keep 2 ms polling
	 * inside the guard window. Timestamp the observed ready event as before.
	 */
	int64_t period_ms = 1000 / h->actual_hz;
	int64_t guard_ms = s->tag == 'A' ? 4 : 5;

	s->next_poll = MAX(s->next_poll, now + period_ms - guard_ms);
#endif
	h->samples++;
	h->last_sample_us = stamp;
	diag->valid |= s->features;
#ifdef CONFIG_BT
	s->recovery.consecutive_errors = 0;
	s->recovery.restarts_without_sample = 0;
	diag->faults &= ~s->fault;
	wing_ble_sample(s->tag == 'A', h->samples, stamp, raw);
#if !defined(WING_VERBOSE_RTT) && !defined(WING_QUIET_RTT)
	if (h->samples % 64 != 0) {
		return;
	}
#endif
#endif

#ifndef WING_QUIET_RTT
	if (s->tag == 'P') {
		struct wing_pressure_sample record = {
			h->samples, stamp, sys_get_le24(raw), sys_get_le24(raw + 3)
		};
		printk("P %llu %lld %u %u\n", record.sequence, record.timestamp_us,
		       record.temperature_word, record.pressure_word);
	} else {
		struct wing_accel_sample record = {
			h->samples, stamp, (int16_t)sys_get_le16(raw),
			(int16_t)sys_get_le16(raw + 2), (int16_t)sys_get_le16(raw + 4)
		};
		printk("A %llu %lld %d %d %d\n", record.sequence, record.timestamp_us,
		       record.x, record.y, record.z);
	}
#endif
}

static void report(const struct sampler *s)
{
	const struct wing_sensor_health *h = s->health;

	printk("summary %c samples=%llu errors=%llu failed_reads=%llu missed=%llu "
	       "deadline_misses=%llu last_us=%lld id=0x%02x available=%u actual_hz=%u\n",
	       s->tag, h->samples, h->i2c_errors, h->failed_reads, h->missed_samples,
	       h->deadline_misses, h->last_sample_us, h->id, h->available, h->actual_hz);
}

static bool configure_acceleration(void)
{
	const struct device *accel = DEVICE_DT_GET(DT_NODELABEL(acceleration));
	uint8_t ctrl1;
	uint8_t ctrl2;
	uint8_t ctrl6;

	if (!device_is_ready(accel) ||
	    i2c_reg_read_byte_dt(&acceleration.bus, 0x20, &ctrl1) ||
	    i2c_reg_read_byte_dt(&acceleration.bus, 0x21, &ctrl2) ||
	    i2c_reg_read_byte_dt(&acceleration.bus, 0x25, &ctrl6)) {
		printk("LIS2DW12 initialization/readback failed\n");
		return false;
	}
	printk("LIS2DW12 CTRL1=0x%02x CTRL2=0x%02x CTRL6=0x%02x\n", ctrl1, ctrl2, ctrl6);
	return (ctrl1 & 0xfc) == 0x54 && (ctrl2 & 0x0c) == 0x0c && !(ctrl6 & 0x30);
}

static void check_progress(struct sampler *s, int64_t start_us, struct wing_diagnostics *diag)
{
	int64_t last = MAX(start_us, s->health->last_sample_us);
#ifdef CONFIG_BT
	last = MAX(last, s->recovery.last_restart_us);
#endif

	if (s->health->available && diag->acquisition_heartbeat_us - last >= 100000) {
		diag->valid &= ~s->features;
		diag->faults |= s->fault;
#ifdef CONFIG_BT
		wing_recovery_schedule(&s->recovery, s->health, diag->uptime_ms);
#endif
	}
}

static void report_supply(const struct wing_battery *b)
{
	printk("supply adc_available=%u valid=%u raw=%d input_mv=%d scaled_mv=%d "
	       "sample_us=%lld low=%u critical=%u errors=%llu\n", b->available, b->valid,
	       b->raw, b->input_mv, b->sys_in_mv, b->sample_us, b->low, b->critical, b->errors);
}

void run_acquisition(struct wing_diagnostics *diag, const struct wing_info *info)
{
	struct wing_battery diagnostic_supply = {0};
	bool supply_diagnostic = DT_NODE_HAS_STATUS_OKAY(DT_ALIAS(wing_voltage));
	bool pressure_ok = diag->pressure.id == 0x50 && configure_pressure() == 0;
	bool accel_ok = diag->accel.id == 0x44 && configure_acceleration();

	pressure.health = &diag->pressure;
	acceleration.health = &diag->accel;
	diag->pressure.available = pressure_ok;
	diag->accel.available = accel_ok;
	diag->pressure.actual_hz = pressure_ok ? 50 : 0;
	diag->accel.actual_hz = accel_ok ? DT_PROP(DT_NODELABEL(acceleration), odr) : 0;
	diag->enabled = (pressure_ok ? pressure.features : 0) | (accel_ok ? acceleration.features : 0);
	diag->faults |= (pressure_ok ? 0 : pressure.fault) | (accel_ok ? 0 : acceleration.fault);
	if (supply_diagnostic && wing_battery_init(&diagnostic_supply) != 0) {
		diag->faults |= WING_FAULT_ADC;
	}
	printk("battery status=unavailable adc_available=0 valid=0 diagnostic=%u\n", supply_diagnostic);
	if (diag->enabled == 0) {
		diag->state = WING_FAULT;
		printk("post FAULT faults=0x%08x\n", diag->faults);
		return;
	}

	diag->state = diag->faults ? WING_DEGRADED : WING_READY;
	printk("post %s enabled=0x%08x faults=0x%08x actual_hz=%u/%u\n",
	       diag->faults ? "DEGRADED" : "READY", diag->enabled, diag->faults,
	       diag->pressure.actual_hz, diag->accel.actual_hz);

#ifndef CONFIG_BT
	k_msleep(3000);
#endif
	int64_t start = k_uptime_get();
#ifdef CONFIG_BT
	int64_t end = INT64_MAX;
	int64_t health_update = start;
	wing_ble_health(diag);
	wing_ble_start(info, diag->pressure.actual_hz, diag->accel.actual_hz);
#ifdef WING_MOTION
	if (pressure_ok && accel_ok) {
		wing_motion_start(start);
	}
#endif
	int watchdog_rc = wing_watchdog_start();
	bool watchdog_ready = watchdog_rc == 0;

	printk("watchdog setup rc=%d reset=0x%08x\n", watchdog_rc, diag->reset_reason);
	if (!watchdog_ready) {
		diag->faults |= WING_FAULT_WATCHDOG;
	}
#else
	int64_t end = start + WINDOW_MS;
	ARG_UNUSED(info);
#endif
#ifdef WING_IDLE_AUDIT
	int64_t next_idle_report = start + 10000;
	k_thread_runtime_stats_t idle_previous = {0};
	(void)k_thread_runtime_stats_cpu_get(0, &idle_previous);
#endif
	int64_t next_battery = start;
	int64_t start_us = wing_now_us();

	pressure.next_poll = start;
	acceleration.next_poll = start + 1;
	diag->state = diag->faults ? WING_DEGRADED : WING_RUNNING;
	printk("state %s\n", diag->faults ? "DEGRADED" : "RUNNING");
	printk("dual_start uptime_ms=%lld target_ms=%d\n", start, WINDOW_MS);
	for (int64_t now = start; now < end; now = k_uptime_get()) {
		wing_irq_audit(now);
		poll_sample(&pressure, now, diag);
		poll_sample(&acceleration, k_uptime_get(), diag);
		diag->uptime_ms = now;
		diag->acquisition_heartbeat_us = wing_now_us();
		check_progress(&pressure, start_us, diag);
		check_progress(&acceleration, start_us, diag);
		if (supply_diagnostic && diagnostic_supply.available && now >= next_battery) {
			struct wing_config config;
			wing_config_read(&config);
			next_battery = now + config.battery_ms;
			if (wing_battery_read(&diagnostic_supply, 0, 0) != 0) {
				diag->faults |= WING_FAULT_ADC;
			}
			report_supply(&diagnostic_supply);
		}
		diag->state = diag->faults ? WING_DEGRADED : WING_RUNNING;
#ifdef CONFIG_BT
		if (wing_recovery_service(&pressure.recovery, pressure.health,
					  &pressure.bus, false, now)) {
			pressure.next_poll = now + POLL_MS;
			pressure.last_ready = -1;
		}
		if (wing_recovery_service(&acceleration.recovery, acceleration.health,
					  &acceleration.bus, true, now)) {
			acceleration.next_poll = now + POLL_MS;
			acceleration.last_ready = -1;
		}
		if (watchdog_ready && !wing_watchdog_service(now)) {
			diag->faults |= WING_FAULT_WATCHDOG;
		}
		if (now >= health_update) {
			wing_ble_health(diag);
			health_update = now + 100;
		}
#ifdef WING_MOTION_STANDBY
		wing_motion_service(now, watchdog_ready && !diag->faults && diag->valid == diag->enabled);
#endif
#endif
#ifdef WING_IDLE_AUDIT
		if (now >= next_idle_report) {
			report_idle(now, &idle_previous);
			next_idle_report += 10000;
		}
#endif
		int64_t wake = MIN(pressure.health->available ? pressure.next_poll : end,
				   acceleration.health->available ? acceleration.next_poll : end);
#ifdef CONFIG_BT
		wake = MIN(wake, now + 100);
		wake = MIN(wake, pressure.recovery.pending ? pressure.recovery.due_ms : end);
		wake = MIN(wake, acceleration.recovery.pending ? acceleration.recovery.due_ms : end);
		wake = MAX(wake, now + 1);
#endif
		k_sleep(K_TIMEOUT_ABS_MS(wake));
	}
	printk("dual_end elapsed_ms=%lld\n", k_uptime_get() - start);
	report(&pressure);
	report(&acceleration);
	printk("health state=%s uptime_ms=%lld heartbeat_us=%lld faults=0x%08x "
	       "enabled=0x%08x valid=0x%08x\n", diag->faults ? "DEGRADED" : "RUNNING",
	       diag->uptime_ms, diag->acquisition_heartbeat_us, diag->faults, diag->enabled, diag->valid);
}
