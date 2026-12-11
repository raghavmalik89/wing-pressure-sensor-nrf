idf_component_register(SRCS "recorder.c" INCLUDE_DIRS "include"
    REQUIRES wing_data PRIV_REQUIRES fatfs sdmmc esp_driver_sdmmc esp_hw_support)
