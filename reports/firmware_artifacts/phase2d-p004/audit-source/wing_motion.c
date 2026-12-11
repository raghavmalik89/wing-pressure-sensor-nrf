#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/i2c.h>
#include <zephyr/drivers/sensor.h>
#include <zephyr/irq.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/atomic.h>
#include <zephyr/sys/poweroff.h>
#include <zephyr/sys/reboot.h>
#include <hal/nrf_gpio.h>
#include <hal/nrf_power.h>

#include "wing_ble.h"
#include "wing_motion.h"

#define ACCEL_NODE DT_NODELABEL(acceleration)
#define LIS2DW12_CTRL1 0x20
#define LIS2DW12_CTRL3 0x22
#define LIS2DW12_INT1_ROUTE 0x23
#define LIS2DW12_ALL_INT_SRC 0x3b
#define LIS2DW12_CTRL7 0x3f
#define LIS2DW12_INTERRUPTS_ENABLE BIT(5)
#define LIS2DW12_LATCH BIT(4)
#define LIS2DW12_ACTIVE_LOW BIT(3)
#define LIS2DW12_OPEN_DRAIN BIT(5)
#define LIS2DW12_ROUTE_WAKE BIT(5)
#define LIS2DW12_LP_12_5HZ_14BIT 0x21

static const struct device *const accel = DEVICE_DT_GET(ACCEL_NODE);
static const struct i2c_dt_spec accel_bus = I2C_DT_SPEC_GET(ACCEL_NODE);
static const struct gpio_dt_spec motion_pin = GPIO_DT_SPEC_GET(ACCEL_NODE, irq_gpios);
static const struct sensor_trigger motion_trigger = {
	.type = SENSOR_TRIG_MOTION,
	.chan = SENSOR_CHAN_ACCEL_XYZ,
};
static atomic_t motion_count;

#ifdef WING_MOTION_STANDBY
static int64_t last_activity_ms;
static atomic_val_t last_motion;
static bool ready;
#endif

static void motion_event(const struct device *dev, const struct sensor_trigger *trigger)
{
	ARG_UNUSED(dev);
	ARG_UNUSED(trigger);
	atomic_val_t count = atomic_inc(&motion_count) + 1;

#ifndef WING_MOTION_STANDBY
	printk("motion INT1 count=%ld\n", (long)count);
#else
	ARG_UNUSED(count);
#endif
}

static int64_t next_poll, drdy_until;
static bool wake_ready, drdy_high, drdy_low;

static int audit_reg(uint8_t address)
{
	uint8_t value;
	int rc=i2c_reg_read_byte_dt(&accel_bus,address,&value);
	return rc ? rc : value;
}

void wing_motion_start(int64_t now)
{
	int rc=gpio_pin_interrupt_configure_dt(&motion_pin,GPIO_INT_DISABLE);
	if (!rc) {
		rc=i2c_reg_write_byte_dt(&accel_bus,LIS2DW12_INT1_ROUTE,BIT(0));
	}
	printk("INT1 audit DRDY route rc=%d\n",rc);
	drdy_until=rc ? 0 : now+3000;
}

void wing_irq_audit(int64_t now)
{
	if (drdy_until) {
		int level=gpio_pin_get_dt(&motion_pin);
		drdy_high |= level==1;
		drdy_low |= level==0;
		if (now < drdy_until) {
			return;
		}
		drdy_until=0;
		printk("INT1 audit DRDY seen_low=%u seen_high=%u\n",drdy_low,drdy_high);
		const struct sensor_value threshold={.val1=1,.val2=225831};
		int rc=i2c_reg_write_byte_dt(&accel_bus,LIS2DW12_INT1_ROUTE,0);
		if (!rc) {
			rc=i2c_reg_update_byte_dt(&accel_bus,LIS2DW12_CTRL3,
					LIS2DW12_ACTIVE_LOW|LIS2DW12_OPEN_DRAIN|LIS2DW12_LATCH,
					LIS2DW12_LATCH);
		}
		if (!rc) {
			rc=sensor_attr_set(accel,SENSOR_CHAN_ACCEL_XYZ,SENSOR_ATTR_UPPER_THRESH,&threshold);
		}
		if (!rc) {
			rc=sensor_trigger_set(accel,&motion_trigger,motion_event);
		}
		int ctrl1=audit_reg(0x20),ctrl3=audit_reg(0x22),route=audit_reg(0x23);
		int ctrl7=audit_reg(0x3f),threshold_reg=audit_reg(0x34),duration=audit_reg(0x35);
		printk("INT1 audit wake armed rc=%d CTRL1=%x CTRL3=%x ROUTE=%x CTRL7=%x THS=%x DUR=%x\n",
		       rc,ctrl1,ctrl3,route,ctrl7,threshold_reg,duration);
		wake_ready=rc==0;
	}
	if (!wake_ready || now<next_poll) {
		return;
	}
	next_poll=now+20;
	int pre=gpio_pin_get_dt(&motion_pin);
	uint8_t status[4];
	int rc=i2c_burst_read_dt(&accel_bus,0x38,status,sizeof(status));
	int post=gpio_pin_get_dt(&motion_pin);
	if (!rc && ((status[0]&BIT(3)) || (status[3]&BIT(1)) || pre!=0 || post!=0)) {
		printk("INT1 audit wake t=%lld WU_SRC=%02x ALL=%02x GPIO=%d->%d\n",
		       now,status[0],status[3],pre,post);
	}
}

#ifdef WING_MOTION_STANDBY
#define BMP581_ODR_CONFIG 0x37
#define BMP581_FIFO_SEL 0x18
#define BMP581_DSP_IIR 0x31
#define BMP581_DEEP_DISABLE BIT(7)
#define BMP581_MODE_MASK GENMASK(1, 0)
#define BMP581_STANDBY_0_125HZ 0x7c
static const struct i2c_dt_spec pressure_bus = I2C_DT_SPEC_GET(DT_NODELABEL(pressure));

static void work_barrier(struct k_work *work)
{
	ARG_UNUSED(work);
}
K_WORK_DEFINE(motion_irq_barrier, work_barrier);

static int arm_motion_wake(void)
{
	struct k_work_sync sync;
	uint8_t source, ctrl1, ctrl3, ctrl7, route;
	int rc = sensor_trigger_set(accel, &motion_trigger, NULL);

	if (!rc) {
		rc = gpio_pin_interrupt_configure_dt(&motion_pin, GPIO_INT_DISABLE);
	}
	if (rc) {
		return rc;
	}
	/* The driver clears sources and rearms its GPIO in the system workqueue. */
	k_work_submit(&motion_irq_barrier);
	k_work_flush(&motion_irq_barrier, &sync);
	rc = gpio_pin_interrupt_configure_dt(&motion_pin, GPIO_INT_DISABLE);
	if (!rc) {
		rc = i2c_reg_write_byte_dt(&accel_bus, LIS2DW12_CTRL1, LIS2DW12_LP_12_5HZ_14BIT);
	}
	if (!rc) {
		k_msleep(100);
		rc = i2c_reg_read_byte_dt(&accel_bus, LIS2DW12_ALL_INT_SRC, &source);
	}
	if (!rc) {
		rc = sensor_trigger_set(accel, &motion_trigger, motion_event);
	}
	if (!rc) {
		rc = i2c_reg_read_byte_dt(&accel_bus, LIS2DW12_CTRL3, &ctrl3);
	}
	if (!rc) {
		rc = i2c_reg_read_byte_dt(&accel_bus, LIS2DW12_INT1_ROUTE, &route);
	}
	if (!rc) {
		rc = i2c_reg_read_byte_dt(&accel_bus, LIS2DW12_CTRL7, &ctrl7);
	}
	if (!rc) {
		rc = i2c_reg_read_byte_dt(&accel_bus, LIS2DW12_CTRL1, &ctrl1);
	}
	if (!rc && ((ctrl3 & (LIS2DW12_ACTIVE_LOW | LIS2DW12_LATCH)) != LIS2DW12_LATCH ||
		    !(route & LIS2DW12_ROUTE_WAKE) || !(ctrl7 & LIS2DW12_INTERRUPTS_ENABLE) ||
		    ctrl1 != LIS2DW12_LP_12_5HZ_14BIT)) {
		rc = -EIO;
	}
	return rc;
}

static int pressure_deep_standby(void)
{
	uint8_t odr;
	int rc = i2c_reg_update_byte_dt(&pressure_bus, BMP581_ODR_CONFIG,
				       BMP581_DEEP_DISABLE | BMP581_MODE_MASK,
				       BMP581_DEEP_DISABLE);
	if (rc) {
		return rc;
	}
	k_msleep(5);
	rc = i2c_reg_write_byte_dt(&pressure_bus, BMP581_FIFO_SEL, 0);
	if (!rc) {
		rc = i2c_reg_write_byte_dt(&pressure_bus, BMP581_DSP_IIR, 0);
	}
	if (!rc) {
		rc = i2c_reg_write_byte_dt(&pressure_bus, BMP581_ODR_CONFIG, BMP581_STANDBY_0_125HZ);
	}
	if (!rc) {
		rc = i2c_reg_read_byte_dt(&pressure_bus, BMP581_ODR_CONFIG, &odr);
	}
	return rc ? rc : (odr == BMP581_STANDBY_0_125HZ ? 0 : -EIO);
}

void wing_motion_service(int64_t now, bool healthy)
{
	if (!ready) {
		return;
	}
	atomic_val_t count = atomic_get(&motion_count);
	if (!healthy || count != last_motion || !wing_ble_can_sleep()) {
		last_motion = count;
		last_activity_ms = now;
		return;
	}
	if (now - last_activity_ms < (int64_t)WING_STANDBY_SECONDS * MSEC_PER_SEC) {
		return;
	}
	int rc = wing_ble_stop_idle();
	if (rc == -EBUSY) {
		last_activity_ms = now;
		return;
	}
	if (rc) {
		printk("standby BLE shutdown failed rc=%d\n", rc);
		sys_reboot(SYS_REBOOT_COLD);
		return;
	}

	rc = pressure_deep_standby();
	if (!rc) {
		rc = arm_motion_wake();
	}
	if (!rc) {
		unsigned int key = irq_lock();

		rc = gpio_pin_interrupt_configure_dt(&motion_pin, GPIO_INT_LEVEL_ACTIVE);
		if (!rc && nrf_gpio_pin_sense_get(NRF_GPIO_PIN_MAP(0, motion_pin.pin)) != NRF_GPIO_PIN_SENSE_HIGH) {
			rc = -EIO;
		}
		if (!rc && gpio_pin_get_dt(&motion_pin) == 0) {
			printk("standby entering System OFF, GPIO SENSE high\n");
			sys_poweroff();
		}
		irq_unlock(key);
	}
	printk("standby aborted rc=%d, restoring research mode\n", rc);
	sys_reboot(SYS_REBOOT_COLD);
}
#endif
