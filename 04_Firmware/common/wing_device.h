#ifndef WING_DEVICE_H
#define WING_DEVICE_H

#include <stdbool.h>
#include <stdint.h>

enum wing_feature {
	WING_PRESSURE = 1u << 0, WING_TEMPERATURE = 1u << 1, WING_ACCEL = 1u << 2,
	WING_GYRO = 1u << 3, WING_BATTERY = 1u << 4, WING_BUTTON = 1u << 5,
	WING_LED = 1u << 6, WING_PRESSURE_IRQ = 1u << 7, WING_MOTION_IRQ = 1u << 8,
};

enum wing_state { WING_INITIALISING, WING_READY, WING_RUNNING, WING_DEGRADED, WING_FAULT };
enum wing_mode { WING_RESEARCH = 1 };
enum wing_fault {
	WING_FAULT_ID = 1u << 0, WING_FAULT_CONFIG = 1u << 1, WING_FAULT_BUS = 1u << 2,
	WING_FAULT_PRESSURE = 1u << 3, WING_FAULT_ACCEL = 1u << 4,
	WING_FAULT_ADC = 1u << 5, WING_FAULT_ACQUISITION = 1u << 6, WING_FAULT_WATCHDOG = 1u << 7,
};

struct wing_version { uint8_t major, minor, patch; };
struct wing_info {
	uint64_t id;
	char name[14];
	const char *manufacturer, *product, *hardware;
	struct wing_version firmware;
	uint8_t protocol_major, protocol_minor;
	uint32_t capabilities;
};
struct wing_config {
	uint16_t schema, pressure_hz, accel_hz;
	uint32_t batch_ms, battery_ms;
	enum wing_mode mode;
	bool filter;
};
struct wing_sensor_health {
	uint64_t samples, failed_reads, i2c_errors, missed_samples, deadline_misses;
#ifdef CONFIG_WATCHDOG
	uint64_t recovery_attempts, recoveries, recovery_failures;
	uint32_t status_polls;
#endif
	int64_t last_sample_us;
	uint16_t actual_hz;
	uint8_t id;
	bool available;
};
struct wing_battery {
	int16_t raw;
	int32_t input_mv, sys_in_mv;
	int64_t sample_us;
	uint64_t errors;
	bool available, valid, low, critical;
};
struct wing_diagnostics {
	int64_t uptime_ms, acquisition_heartbeat_us;
	uint32_t reset_reason, faults, enabled, valid;
	enum wing_state state;
	struct wing_version firmware;
	bool config_valid;
	struct wing_sensor_health pressure, accel;
	struct wing_battery battery;
};
/* A future transport owns and populates this structure after it is enabled. */
struct wing_telemetry_health {
	uint64_t packet_sequence, transmissions, failures, dropped_samples, overflows;
	bool connected;
};
struct wing_pressure_sample {
	uint64_t sequence;
	int64_t timestamp_us;
	uint32_t temperature_word, pressure_word;
};
struct wing_accel_sample {
	uint64_t sequence;
	int64_t timestamp_us;
	int16_t x, y, z;
};

/* Call from the application context. A future transport must enqueue updates there. */
void wing_info_init(struct wing_info *info, const char *hardware, uint32_t capabilities);
uint32_t wing_reset_reason(void);
int64_t wing_now_us(void);
void wing_config_read(struct wing_config *config);
bool wing_config_validate(const struct wing_config *config);
int wing_config_update(const struct wing_config *config);
#endif
