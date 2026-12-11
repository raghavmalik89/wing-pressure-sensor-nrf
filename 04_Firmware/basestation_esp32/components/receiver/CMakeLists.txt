idf_component_register(SRCS "receiver.c" INCLUDE_DIRS "include"
    REQUIRES wing_data PRIV_REQUIRES bt recorder esp_timer nvs_flash)
