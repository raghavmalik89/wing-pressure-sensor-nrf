#include <zephyr/drivers/i2c.h>
#include <zephyr/kernel.h>

#include "acquisition.h"

#define BMP581_INT_SOURCE 0x15
#define BMP581_INT_STATUS 0x27
#define BMP581_DRDY BIT(0)
#define BMP581_ODR_CONFIG 0x37
#define BMP581_MODE_MASK GENMASK(1, 0)
#define BMP581_MODE_NORMAL 1
#define BMP581_DEEP_DISABLE BIT(7)

static const struct device *const sensor = DEVICE_DT_GET(DT_NODELABEL(pressure));
static const struct i2c_dt_spec pressure_bus = I2C_DT_SPEC_GET(DT_NODELABEL(pressure));

int configure_pressure(void)
{
	int rc;

	rc = i2c_reg_update_byte_dt(&pressure_bus, BMP581_ODR_CONFIG,
				    BMP581_DEEP_DISABLE | BMP581_MODE_MASK,
				    BMP581_DEEP_DISABLE);
	if (rc != 0) {
		printk("BMP581 standby setup rc=%d\n", rc);
		return -EIO;
	}
	k_msleep(5);
	rc = device_init(sensor);
	if (rc != 0) {
		printk("BMP581 driver init rc=%d\n", rc);
		return -EIO;
	}
	rc = i2c_reg_update_byte_dt(&pressure_bus, BMP581_ODR_CONFIG,
				    BMP581_DEEP_DISABLE | BMP581_MODE_MASK,
				    BMP581_DEEP_DISABLE);
	if (rc != 0) {
		printk("BMP581 standby setup after init rc=%d\n", rc);
		return -EIO;
	}
	k_msleep(5);
	/* Poll the latched status bit. The module has no interrupt wire. */
	rc = i2c_reg_update_byte_dt(&pressure_bus, BMP581_INT_SOURCE, BMP581_DRDY,
				    BMP581_DRDY);
	if (rc != 0) {
		printk("BMP581 data-ready setup rc=%d\n", rc);
		return -EIO;
	}

	/* Enter normal mode after configuring data-ready in standby. */
	rc = i2c_reg_update_byte_dt(&pressure_bus, BMP581_ODR_CONFIG,
				    BMP581_DEEP_DISABLE | BMP581_MODE_MASK,
				    BMP581_DEEP_DISABLE | BMP581_MODE_NORMAL);
	if (rc != 0) {
		printk("BMP581 normal mode setup rc=%d\n", rc);
		return -EIO;
	}
	uint8_t odr = 0;
	uint8_t source = 0;
	rc = i2c_reg_read_byte_dt(&pressure_bus, BMP581_ODR_CONFIG, &odr);
	if (rc == 0) {
		rc = i2c_reg_read_byte_dt(&pressure_bus, BMP581_INT_SOURCE, &source);
	}
	if (rc != 0 || (source & BMP581_DRDY) == 0 ||
	    (odr & GENMASK(6, 0)) != 0x3d) {
		printk("BMP581 configuration readback failed rc=%d odr=0x%02x source=0x%02x\n",
		       rc, odr, source);
		return -EIO;
	}
	printk("BMP581 configured odr=0x%02x source=0x%02x\n", odr, source);
	return 0;
}
