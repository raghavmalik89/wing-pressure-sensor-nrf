idf_component_register(SRCS "display_ui.c" "trend.c" INCLUDE_DIRS "include"
    REQUIRES ui_model board_waveshare PRIV_REQUIRES nvs_flash receiver recorder esp_timer
    EMBED_FILES "fonts/DejaVuSans.ttf" "fonts/DejaVuSans-Bold.ttf")
