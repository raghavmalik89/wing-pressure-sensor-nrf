idf_component_register(SRCS "board.c" "vendor/i2c_bsp.c" "vendor/lcd_bl_pwm_bsp.c"
    INCLUDE_DIRS "include" PRIV_INCLUDE_DIRS "vendor"
    REQUIRES lvgl PRIV_REQUIRES esp_timer esp_driver_gpio esp_driver_i2c
    esp_driver_spi esp_driver_ledc esp_lcd)
