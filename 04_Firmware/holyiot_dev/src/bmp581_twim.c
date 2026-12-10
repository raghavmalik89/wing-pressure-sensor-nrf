#include <errno.h>
#include <string.h>
#include <zephyr/drivers/i2c.h>

#include "bmp581_bus.h"

/* Keep the register and payload in the same Nordic TWIM write transaction. */
int __wrap_bmp581_reg_write_rtio(const struct bmp581_bus *bus, uint8_t reg,
			       const uint8_t *payload, int size)
{
	uint8_t message[8] = {reg};
	const struct i2c_dt_spec *i2c = bus->rtio.iodev->data;

	if (size < 0 || size > sizeof(message) - 1) {
		return -EINVAL;
	}
	memcpy(&message[1], payload, size);
	return i2c_write_dt(i2c, message, size + 1);
}
