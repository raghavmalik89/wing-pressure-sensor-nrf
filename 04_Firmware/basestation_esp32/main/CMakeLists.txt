idf_component_register(SRCS "app_main.c" "capture.c" INCLUDE_DIRS "."
    REQUIRES board_waveshare ui_model display_ui receiver recorder esp_app_format esp_driver_usb_serial_jtag esp_timer)
