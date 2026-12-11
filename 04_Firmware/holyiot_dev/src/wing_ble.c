#include <zephyr/bluetooth/bluetooth.h>
#include <zephyr/bluetooth/conn.h>
#include <zephyr/bluetooth/gatt.h>
#include <zephyr/kernel.h>
#include <zephyr/random/random.h>
#include <zephyr/sys/byteorder.h>

#include "wing_ble.h"
#include "wing_protocol.h"

#define UUID_ENCODE(id) BT_UUID_128_ENCODE(id, WING_UUID_BASE, 0x42a1, 0x8bc9, 0x09735fcb7210)
#define UUID(id) BT_UUID_DECLARE_128(UUID_ENCODE(id))
#define STORED_SIZE 14
#define PAYLOAD_MAX (WING_MAX_MTU - 3)
#define BATCH_FRAMES ((PAYLOAD_MAX - WING_HEADER_SIZE) / WING_SAMPLE_SIZE)

static const struct bt_data adv[] = {
	BT_DATA_BYTES(BT_DATA_FLAGS, BT_LE_AD_GENERAL | BT_LE_AD_NO_BREDR),
	BT_DATA_BYTES(BT_DATA_UUID128_ALL, UUID_ENCODE(WING_UUID_SERVICE)),
};
static struct bt_data scan_response;
static struct k_spinlock guard;
static atomic_t heartbeat;
K_SEM_DEFINE(transport_wake, 0, 1);
#ifdef WING_MOTION_STANDBY
K_SEM_DEFINE(standby_done, 0, 1);
static bool standby_requested;
static int standby_result;
#endif
static struct wing_info info;
static struct wing_config config;
static struct wing_diagnostics health;
static char serial[17], version[12];
static uint16_t pressure_hz, accel_hz;
static struct bt_conn *peer;
static bool advertising;
static uint32_t generation, stream_id, packet, notifications, tx_errors;
static uint32_t total_overflows, boundary_discarded, stream_start[2];
static enum wing_stream stream;
static uint64_t cutoff, next_batch;
static bool opening;
static uint32_t start_polls[2];
static int64_t stream_started_us;
static k_tid_t acquisition_thread;

struct fifo {
	uint8_t (*data)[STORED_SIZE];
	uint16_t capacity, head, count;
	uint32_t head_sequence, latest, enqueued, sent, lost;
};

static uint8_t pressure_data[250][STORED_SIZE];
static uint8_t accel_data[500][STORED_SIZE];
static struct fifo queues[] = {
	{ .data = pressure_data, .capacity = ARRAY_SIZE(pressure_data) },
	{ .data = accel_data, .capacity = ARRAY_SIZE(accel_data) },
};

static void pop(struct fifo *q)
{
	q->head = (q->head + 1) % q->capacity;
	q->count--;
	q->head_sequence++;
}

void wing_ble_sample(bool acceleration, uint32_t sequence, uint64_t us, const uint8_t raw[6])
{
	struct fifo *q = &queues[acceleration];
	k_spinlock_key_t key = k_spin_lock(&guard);

	q->latest = sequence;
	if (stream != WING_DRAINING) {
		if (q->count == q->capacity) {
			pop(q);
			total_overflows++;
			if (stream == WING_STREAMING) {
				q->lost++;
			}
		}
		/* Successful acquisitions have consecutive sequence numbers. A
		 * closed drain never shares its queue with the next stream.
		 */
		if (q->count == 0) {
			q->head_sequence = sequence;
		}
		uint8_t *record = q->data[(q->head + q->count) % q->capacity];
		sys_put_le64(us, record);

		memcpy(record + 8, raw, 6);
		q->count++;
		if (stream == WING_STREAMING) {
			q->enqueued++;
		}
	}
	k_spin_unlock(&guard, key);
}

void wing_ble_health(const struct wing_diagnostics *diag)
{
	k_spinlock_key_t key = k_spin_lock(&guard);

	health = *diag;
	k_spin_unlock(&guard, key);
}

uint32_t wing_ble_progress(bool *active)
{
	k_spinlock_key_t key = k_spin_lock(&guard);

	*active = peer != NULL && stream != WING_STOPPED;
	k_spin_unlock(&guard, key);
	return (uint32_t)atomic_get(&heartbeat);
}

static void header(uint8_t *buf, uint8_t type, uint8_t flags, uint32_t seq,
		   uint32_t session, uint64_t time, uint16_t count, uint16_t length)
{
	buf[0] = WING_WIRE_MAJOR;
	buf[1] = WING_WIRE_MINOR;
	buf[2] = type;
	buf[3] = flags;
	sys_put_le32(seq, buf + 4);
	sys_put_le32(session, buf + 8);
	sys_put_le64(time, buf + 12);
	sys_put_le16(count, buf + 20);
	sys_put_le16(length, buf + 22);
}

static ssize_t read_info(struct bt_conn *conn, const struct bt_gatt_attr *attr,
			 void *buf, uint16_t len, uint16_t offset)
{
	uint8_t data[WING_HEADER_SIZE + 15];

	header(data, WING_MSG_INFO, 0, 0, 0, 0, 0, 15);
	sys_put_le64(info.id, data + 24);
	sys_put_le32(info.capabilities, data + 32);
	data[36] = info.firmware.major;
	data[37] = info.firmware.minor;
	data[38] = info.firmware.patch;
	return bt_gatt_attr_read(conn, attr, buf, len, offset, data, sizeof(data));
}

static ssize_t read_config(struct bt_conn *conn, const struct bt_gatt_attr *attr,
			   void *buf, uint16_t len, uint16_t offset)
{
	uint8_t data[WING_HEADER_SIZE + 20];

	header(data, WING_MSG_CONFIG, 0, 0, 0, 0, 0, 20);
	sys_put_le16(config.schema, data + 24);
	sys_put_le16(config.pressure_hz, data + 26);
	sys_put_le16(config.accel_hz, data + 28);
	sys_put_le16(pressure_hz, data + 30);
	sys_put_le16(accel_hz, data + 32);
	sys_put_le32(config.batch_ms, data + 34);
	sys_put_le32(config.battery_ms, data + 38);
	data[42] = config.mode;
	data[43] = config.filter;
	return bt_gatt_attr_read(conn, attr, buf, len, offset, data, sizeof(data));
}

static void diagnostics(uint8_t *data, bool final, bool read)
{
	uint32_t fields[] = {
		health.state, health.valid, health.reset_reason, health.battery.valid,
		health.battery.valid ? (uint32_t)health.battery.sys_in_mv : 0,
		queues[0].latest, queues[1].latest,
		health.pressure.deadline_misses, health.accel.deadline_misses,
		health.pressure.i2c_errors, health.accel.i2c_errors,
		queues[0].count, queues[1].count, total_overflows, boundary_discarded,
		notifications, tx_errors, queues[0].enqueued, queues[1].enqueued,
		queues[0].sent, queues[1].sent, queues[0].lost, queues[1].lost,
		health.faults, stream,
	};

	BUILD_ASSERT(ARRAY_SIZE(fields) == WING_DIAG_WORDS);
	header(data, WING_MSG_DIAG, final ? WING_FLAG_FINAL : 0, read ? 0 : packet,
	       stream_id, wing_now_us(), 0, WING_DIAG_SIZE);
	for (size_t i = 0; i < ARRAY_SIZE(fields); i++) {
		sys_put_le32(fields[i], data + WING_HEADER_SIZE + 4 * i);
	}
}

static ssize_t read_diag(struct bt_conn *conn, const struct bt_gatt_attr *attr,
			 void *buf, uint16_t len, uint16_t offset)
{
	uint8_t data[WING_HEADER_SIZE + WING_DIAG_SIZE];
	k_spinlock_key_t key = k_spin_lock(&guard);

	diagnostics(data, false, true);
	k_spin_unlock(&guard, key);
	return bt_gatt_attr_read(conn, attr, buf, len, offset, data, sizeof(data));
}

static ssize_t read_text(struct bt_conn *conn, const struct bt_gatt_attr *attr,
			 void *buf, uint16_t len, uint16_t offset)
{
	const char *const *value = attr->user_data;

	return bt_gatt_attr_read(conn, attr, buf, len, offset, *value, strlen(*value));
}

static const char *serial_text = serial, *version_text = version;
BT_GATT_SERVICE_DEFINE(device_information,
	BT_GATT_PRIMARY_SERVICE(BT_UUID_DIS),
	BT_GATT_CHARACTERISTIC(BT_UUID_DIS_MANUFACTURER_NAME, BT_GATT_CHRC_READ,
		BT_GATT_PERM_READ, read_text, NULL, &info.manufacturer),
	BT_GATT_CHARACTERISTIC(BT_UUID_DIS_MODEL_NUMBER, BT_GATT_CHRC_READ,
		BT_GATT_PERM_READ, read_text, NULL, &info.product),
	BT_GATT_CHARACTERISTIC(BT_UUID_DIS_SERIAL_NUMBER, BT_GATT_CHRC_READ,
		BT_GATT_PERM_READ, read_text, NULL, &serial_text),
	BT_GATT_CHARACTERISTIC(BT_UUID_DIS_HARDWARE_REVISION, BT_GATT_CHRC_READ,
		BT_GATT_PERM_READ, read_text, NULL, &info.hardware),
	BT_GATT_CHARACTERISTIC(BT_UUID_DIS_FIRMWARE_REVISION, BT_GATT_CHRC_READ,
		BT_GATT_PERM_READ, read_text, NULL, &version_text)
);

static ssize_t control(struct bt_conn *conn, const struct bt_gatt_attr *attr,
		       const void *buf, uint16_t len, uint16_t offset, uint8_t flags);

BT_GATT_SERVICE_DEFINE(wing_service,
	BT_GATT_PRIMARY_SERVICE(UUID(WING_UUID_SERVICE)),
	BT_GATT_CHARACTERISTIC(UUID(WING_UUID_INFO), BT_GATT_CHRC_READ,
		BT_GATT_PERM_READ, read_info, NULL, NULL),
	BT_GATT_CHARACTERISTIC(UUID(WING_UUID_DATA), BT_GATT_CHRC_NOTIFY,
		BT_GATT_PERM_NONE, NULL, NULL, NULL),
	BT_GATT_CCC(NULL, BT_GATT_PERM_READ | BT_GATT_PERM_WRITE),
	BT_GATT_CHARACTERISTIC(UUID(WING_UUID_DIAG), BT_GATT_CHRC_READ | BT_GATT_CHRC_NOTIFY,
		BT_GATT_PERM_READ, read_diag, NULL, NULL),
	BT_GATT_CCC(NULL, BT_GATT_PERM_READ | BT_GATT_PERM_WRITE),
	BT_GATT_CHARACTERISTIC(UUID(WING_UUID_CONFIG), BT_GATT_CHRC_READ,
		BT_GATT_PERM_READ, read_config, NULL, NULL),
	BT_GATT_CHARACTERISTIC(UUID(WING_UUID_CONTROL), BT_GATT_CHRC_WRITE,
		BT_GATT_PERM_WRITE, NULL, control, NULL)
);

#define DATA_ATTR (&wing_service.attrs[4])
#define DIAG_ATTR (&wing_service.attrs[7])

static ssize_t control(struct bt_conn *conn, const struct bt_gatt_attr *attr,
		       const void *buf, uint16_t len, uint16_t offset, uint8_t flags)
{
	if (offset || len != 1) {
		return BT_GATT_ERR(BT_ATT_ERR_INVALID_ATTRIBUTE_LEN);
	}
	uint8_t cmd = *(const uint8_t *)buf;

	if (cmd == WING_START &&
	    (bt_gatt_get_mtu(conn) < WING_MIN_MTU ||
	     !bt_gatt_is_subscribed(conn, DATA_ATTR, BT_GATT_CCC_NOTIFY) ||
	     !bt_gatt_is_subscribed(conn, DIAG_ATTR, BT_GATT_CCC_NOTIFY))) {
		return BT_GATT_ERR(BT_ATT_ERR_VALUE_NOT_ALLOWED);
	}
	k_spinlock_key_t key = k_spin_lock(&guard);
	int result = len;

	if (conn != peer) {
		result = BT_GATT_ERR(BT_ATT_ERR_VALUE_NOT_ALLOWED);
#ifdef WING_MOTION_STANDBY
	} else if (standby_requested && cmd == WING_START) {
		result = BT_GATT_ERR(BT_ATT_ERR_UNLIKELY);
#endif
	} else if (cmd == WING_START && stream == WING_STOPPED) {
		for (size_t i = 0; i < ARRAY_SIZE(queues); i++) {
			struct fifo *q = &queues[i];

			boundary_discarded += q->count;
			q->head = q->count = 0;
			q->enqueued = q->sent = q->lost = 0;
			stream_start[i] = q->latest;
		}
		packet = notifications = tx_errors = 0;
		stream_id++;
		generation++;
		opening = true;
		cutoff = 0;
		start_polls[0] = health.pressure.status_polls;
		start_polls[1] = health.accel.status_polls;
		stream_started_us = wing_now_us();
		next_batch = stream_started_us + (uint64_t)config.batch_ms * 1000;
		stream = WING_STREAMING;
	} else if (cmd == WING_STOP && stream == WING_STREAMING) {
		stream = WING_DRAINING;
	} else {
		result = BT_GATT_ERR(BT_ATT_ERR_VALUE_NOT_ALLOWED);
	}
	k_spin_unlock(&guard, key);
	k_sem_give(&transport_wake);
	return result;
}

static void connected(struct bt_conn *conn, uint8_t err)
{
	k_spinlock_key_t key = k_spin_lock(&guard);

	advertising = false;
	if (!err) {
		peer = bt_conn_ref(conn);
	}
	k_spin_unlock(&guard, key);
	k_sem_give(&transport_wake);
	if (!err) {
		struct bt_conn_info ci;

		if (!bt_conn_get_info(conn, &ci)) {
			printk("BLE connected interval_us=%u latency=%u timeout=%u\n",
			       ci.le.interval_us, ci.le.latency, ci.le.timeout);
		}
		bt_conn_le_param_update(conn, BT_LE_CONN_PARAM(24, 40, 0, 400));
		bt_conn_le_data_len_update(conn, BT_LE_DATA_LEN_PARAM_MAX);
	} else {
		printk("BLE connection error=%u\n", err);
	}
}

static void disconnected(struct bt_conn *conn, uint8_t reason)
{
	k_spinlock_key_t key = k_spin_lock(&guard);
	struct bt_conn *old = peer;

	peer = NULL;
	if (stream != WING_STOPPED) {
		for (size_t i = 0; i < ARRAY_SIZE(queues); i++) {
			boundary_discarded += queues[i].count;
			queues[i].head = queues[i].count = 0;
		}
	}
	stream = WING_STOPPED;
	generation++;
	k_spin_unlock(&guard, key);
	if (old) {
		bt_conn_unref(old);
	}
	k_sem_give(&transport_wake);
	printk("BLE disconnected reason=%u\n", reason);
}

static void parameters(struct bt_conn *conn, uint16_t interval, uint16_t latency, uint16_t timeout)
{
	printk("BLE parameters interval=%u latency=%u timeout=%u\n", interval, latency, timeout);
}

static void data_length(struct bt_conn *conn, struct bt_conn_le_data_len_info *len)
{
	printk("BLE data_length tx=%u rx=%u\n", len->tx_max_len, len->rx_max_len);
}

#ifdef CONFIG_BT_AUTO_PHY_PERIPHERAL_2M
static void phy_updated(struct bt_conn *conn, struct bt_conn_le_phy_info *phy)
{
	printk("BLE PHY tx=%u rx=%u\n", phy->tx_phy, phy->rx_phy);
}
#endif

static void mtu_changed(struct bt_conn *conn, uint16_t tx, uint16_t rx)
{
	printk("BLE MTU tx=%u rx=%u\n", tx, rx);
}

BT_CONN_CB_DEFINE(connection_callbacks) = {
	.connected = connected, .disconnected = disconnected,
	.le_param_updated = parameters, .le_data_len_updated = data_length,
#ifdef CONFIG_BT_AUTO_PHY_PERIPHERAL_2M
	.le_phy_updated = phy_updated,
#endif
};
static struct bt_gatt_cb gatt_callbacks = { .att_mtu_updated = mtu_changed };

struct pending_frame {
	uint8_t bytes[PAYLOAD_MAX];
	uint16_t length, count;
	uint8_t sensor;
	bool final;
	const struct bt_gatt_attr *attr;
};

static void prepare_frame(struct pending_frame *out, uint16_t mtu, uint64_t now)
{
	if (opening) {
		header(out->bytes, WING_MSG_STATE, 0, packet, stream_id, now, 0, 9);
		out->bytes[24] = WING_STREAMING;
		sys_put_le32(stream_start[0], out->bytes + 25);
		sys_put_le32(stream_start[1], out->bytes + 29);
		out->length = WING_HEADER_SIZE + 9;
		out->attr = DIAG_ATTR;
		opening = false;
		return;
	}

	static uint8_t first_queue;
	unsigned int limit = MIN(BATCH_FRAMES, (mtu - 3 - WING_HEADER_SIZE) / WING_SAMPLE_SIZE);
	for (unsigned int i = 0; i < 2; i++) {
		unsigned int index = (i + first_queue) % 2;
		struct fifo *q = &queues[index];
		uint64_t base = q->count ? sys_get_le64(q->data[q->head]) : 0;
		uint64_t end = stream == WING_DRAINING ? UINT64_MAX : cutoff;

		if (!q->count || base > end) {
			continue;
		}
		for (unsigned int n = 0; n < limit && q->count; n++) {
			const uint8_t *record = q->data[q->head];
			uint64_t time = sys_get_le64(record);
			uint8_t *to = out->bytes + WING_HEADER_SIZE + WING_SAMPLE_SIZE * n;

			if (time > end || time - base > UINT32_MAX) {
				break;
			}
			sys_put_le32(q->head_sequence, to);
			sys_put_le32(time - base, to + 4);
			memcpy(to + 8, record + 8, 6);
			pop(q);
			out->count++;
		}
		uint16_t payload = out->count * WING_SAMPLE_SIZE;
		header(out->bytes, index ? WING_MSG_ACCEL : WING_MSG_PRESSURE, 0,
		       packet, stream_id, base, out->count, payload);
		out->length = WING_HEADER_SIZE + payload;
		out->sensor = index;
		out->attr = DATA_ATTR;
		first_queue = 1 - index;
		return;
	}
	if (stream == WING_DRAINING || cutoff) {
		out->final = stream == WING_DRAINING;
		diagnostics(out->bytes, out->final, false);
		out->length = WING_HEADER_SIZE + WING_DIAG_SIZE;
		out->attr = DIAG_ATTR;
		cutoff = 0;
	}
}

#ifdef WING_MOTION_STANDBY
bool wing_ble_can_sleep(void)
{
	k_spinlock_key_t key = k_spin_lock(&guard);
	bool idle = (peer || advertising) && stream == WING_STOPPED;

	k_spin_unlock(&guard, key);
	return idle;
}

int wing_ble_stop_idle(void)
{
	k_spinlock_key_t key = k_spin_lock(&guard);
	if ((!peer && !advertising) || stream != WING_STOPPED) {
		k_spin_unlock(&guard, key);
		return -EBUSY;
	}
	standby_requested = true;
	k_spin_unlock(&guard, key);
	k_sem_give(&transport_wake);
	k_sem_take(&standby_done, K_FOREVER);
	return standby_result;
}

/* The transport thread owns advertising start and stop. */
static bool ble_enter_standby(void)
{
	k_spinlock_key_t key = k_spin_lock(&guard);
	bool requested = standby_requested;
	bool active = stream != WING_STOPPED;
	bool was_advertising = advertising;

	k_spin_unlock(&guard, key);
	if (!requested) {
		return false;
	}

	int rc = active ? -EBUSY : (was_advertising ? bt_le_adv_stop() : 0);
	if (!rc || rc == -EALREADY) {
		key = k_spin_lock(&guard);
		advertising = false;
		k_spin_unlock(&guard, key);
		rc = bt_disable();
	}
	key = k_spin_lock(&guard);
	standby_result = rc;
	if (rc) {
		standby_requested = false;
	}
	k_spin_unlock(&guard, key);
	k_sem_give(&standby_done);
	return rc == 0;
}
#endif

static void ble_worker(void *a, void *b, void *c)
{
	struct pending_frame pending = {0};
	uint32_t epoch = 0;

	printk("BLE init\n");
	int rc = bt_enable(NULL);
	if (!rc) {
		rc = bt_set_name(info.name);
	}
	if (rc) {
		printk("BLE init rc=%d\n", rc);
		return;
	}
	stream_id = sys_rand32_get();
	bt_gatt_cb_register(&gatt_callbacks);
	scan_response = (struct bt_data)BT_DATA(BT_DATA_NAME_COMPLETE, info.name, strlen(info.name));
	for (;;) {
#ifdef WING_MOTION_STANDBY
		if (ble_enter_standby()) {
			return;
		}
#endif
		atomic_inc(&heartbeat);
		k_spinlock_key_t key = k_spin_lock(&guard);
		struct bt_conn *conn = peer ? bt_conn_ref(peer) : NULL;
		bool start_advertising = !conn && !advertising;
		k_spin_unlock(&guard, key);

		if (start_advertising) {
			rc = bt_le_adv_start(BT_LE_ADV_PARAM(BT_LE_ADV_OPT_CONN, 400, 400, NULL),
					     adv, ARRAY_SIZE(adv), &scan_response, 1);
			if (!rc || rc == -EALREADY) {
				key = k_spin_lock(&guard);
				advertising = peer == NULL;
				k_spin_unlock(&guard, key);
				printk("BLE advertising %s\n", info.name);
			}
			k_sem_take(&transport_wake, (!rc || rc == -EALREADY) ? K_FOREVER : K_MSEC(250));
			continue;
		}
		if (conn) {
			uint16_t mtu = MIN(bt_gatt_get_mtu(conn), WING_MAX_MTU);
			key = k_spin_lock(&guard);
			if (epoch != generation) {
				boundary_discarded += pending.count;
				pending = (struct pending_frame){0};
				epoch = generation;
			}
			if (peer == conn && stream != WING_STOPPED && mtu >= WING_MIN_MTU && !pending.length) {
				uint64_t now = wing_now_us();

				if (now >= next_batch && !cutoff) {
					cutoff = now;
					next_batch = now + (uint64_t)config.batch_ms * 1000;
				}
				prepare_frame(&pending, mtu, now);
			}
			bool notify = peer == conn && stream != WING_STOPPED && pending.length;
			k_spin_unlock(&guard, key);

			if (notify) {
				rc = bt_gatt_notify(conn, pending.attr, pending.bytes, pending.length);
				bool completed = false;
				uint32_t pressure_polls = 0, accel_polls = 0;
				int64_t duration_us = 0;
				key = k_spin_lock(&guard);
				if (epoch == generation) {
					if (!rc) {
						packet++;
						notifications++;
						queues[pending.sensor].sent += pending.count;
						if (pending.final) {
							stream = WING_STOPPED;
							completed = true;
							pressure_polls = health.pressure.status_polls - start_polls[0];
							accel_polls = health.accel.status_polls - start_polls[1];
							duration_us = wing_now_us() - stream_started_us;
						}
						pending = (struct pending_frame){0};
					} else {
						tx_errors++;
					}
				}
				k_spin_unlock(&guard, key);
				if (completed) {
					printk("BLE status_polls pressure=%u accel=%u duration_us=%lld\n",
					       pressure_polls, accel_polls, duration_us);
					size_t acquisition_unused, ble_unused;

					if (!k_thread_stack_space_get(acquisition_thread, &acquisition_unused) &&
					    !k_thread_stack_space_get(k_current_get(), &ble_unused)) {
						printk("BLE stack_unused acquisition=%zu transport=%zu\n",
						       acquisition_unused, ble_unused);
					}
				}
			}
			bt_conn_unref(conn);
		}
		key = k_spin_lock(&guard);
		bool active = peer != NULL && stream != WING_STOPPED;
		bool work = pending.length || opening || cutoff || stream == WING_DRAINING;
		int64_t remaining_us = active ? (int64_t)next_batch - wing_now_us() : 0;
		k_spin_unlock(&guard, key);

		if (!active) {
			k_sem_take(&transport_wake, K_FOREVER);
		} else if (work) {
			k_sem_take(&transport_wake, K_MSEC(8));
		} else {
			k_sem_take(&transport_wake, K_USEC(MAX(1, remaining_us)));
		}
	}
}
K_THREAD_STACK_DEFINE(ble_stack, 1792);
static struct k_thread ble_thread;

void wing_ble_start(const struct wing_info *device, uint16_t p_hz, uint16_t a_hz)
{
	acquisition_thread = k_current_get();
	info = *device;
	pressure_hz = p_hz;
	accel_hz = a_hz;
	wing_config_read(&config);
	snprintk(serial, sizeof(serial), "%016llX", info.id);
	snprintk(version, sizeof(version), "%u.%u.%u", info.firmware.major,
		 info.firmware.minor, info.firmware.patch);
	k_thread_create(&ble_thread, ble_stack, K_THREAD_STACK_SIZEOF(ble_stack),
			ble_worker, NULL, NULL, NULL, 5, 0, K_NO_WAIT);
}
