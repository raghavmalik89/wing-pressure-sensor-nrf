#include "board.h"


#include <stdio.h>
#include <string.h>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"
#include "esp_heap_caps.h"
#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "esp_timer.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_vendor.h"
#include "esp_lcd_panel_ops.h"
#include "esp_err.h"
#include "esp_log.h"
#include "esp_io_expander_tca9554.h"

#include "lvgl.h"
#include "esp_lcd_axs15231b.h"
#include "user_config.h"
#include "i2c_bsp.h"
#include "lcd_bl_pwm_bsp.h"



static const char *TAG = "board_v2";
static SemaphoreHandle_t flush_done_semaphore;
static uint8_t *rotate_buffer;
static uint8_t *dma_buffer;
static esp_io_expander_handle_t io_expander;
static board_stats_t stats;
static bool touch_pressed;

enum {
    DMA_STRIP_LINES = 64,
    FRAME_BYTES = EXAMPLE_LCD_H_RES * EXAMPLE_LCD_V_RES * 2,
    DMA_STRIP_BYTES = EXAMPLE_LCD_H_RES * DMA_STRIP_LINES * 2,
};
_Static_assert(EXAMPLE_LCD_H_RES == BOARD_HEIGHT && EXAMPLE_LCD_V_RES == BOARD_WIDTH,
               "V2 panel dimensions must match landscape canvas");

static const axs15231b_lcd_init_cmd_t lcd_init_cmds[] = 
{
  	{0x11, (uint8_t []){0x00}, 0, 100},
    {0x29, (uint8_t []){0x00}, 0, 100},
};

static bool example_notify_lvgl_flush_ready(esp_lcd_panel_io_handle_t panel_io, esp_lcd_panel_io_event_data_t *edata, void *user_ctx)
{
  	BaseType_t high_task_awoken = pdFALSE;
  	xSemaphoreGiveFromISR(flush_done_semaphore, &high_task_awoken);
  	return false;
}

static void init_expander(void)
{
    i2c_master_bus_handle_t tca9554_i2c_bus = NULL;
    ESP_ERROR_CHECK(i2c_master_get_bus_handle(0, &tca9554_i2c_bus));
    ESP_ERROR_CHECK(esp_io_expander_new_i2c_tca9554(tca9554_i2c_bus, ESP_IO_EXPANDER_I2C_TCA9554_ADDRESS_000, &io_expander));
    ESP_ERROR_CHECK(esp_io_expander_set_dir(io_expander, EXAMPLE_EXIO_PIN_TOUCH_INT, IO_EXPANDER_INPUT));
    ESP_ERROR_CHECK(esp_io_expander_set_dir(io_expander, EXAMPLE_EXIO_PIN_BL_EN | EXAMPLE_EXIO_PIN_LCD_RST, IO_EXPANDER_OUTPUT));
    ESP_ERROR_CHECK(esp_io_expander_set_level(io_expander, EXAMPLE_EXIO_PIN_BL_EN, 0));
    ESP_ERROR_CHECK(esp_io_expander_set_level(io_expander, EXAMPLE_EXIO_PIN_LCD_RST, 1));
}

static void reset_panel(void)
{
    ESP_ERROR_CHECK(esp_io_expander_set_level(io_expander, EXAMPLE_EXIO_PIN_LCD_RST, 1));
    vTaskDelay(pdMS_TO_TICKS(30));
    ESP_ERROR_CHECK(esp_io_expander_set_level(io_expander, EXAMPLE_EXIO_PIN_LCD_RST, 0));
    vTaskDelay(pdMS_TO_TICKS(250));
    ESP_ERROR_CHECK(esp_io_expander_set_level(io_expander, EXAMPLE_EXIO_PIN_LCD_RST, 1));
    vTaskDelay(pdMS_TO_TICKS(30));
}

static void set_backlight_enable(bool enable)
{
    ESP_ERROR_CHECK(esp_io_expander_set_level(io_expander, EXAMPLE_EXIO_PIN_BL_EN, enable ? 1 : 0));
}


static void wait_for_dma(void)
{
    ESP_ERROR_CHECK(xSemaphoreTake(flush_done_semaphore, pdMS_TO_TICKS(250)) == pdTRUE
                    ? ESP_OK : ESP_ERR_TIMEOUT);
}

static void flush_display(lv_display_t *display, const lv_area_t *area, uint8_t *pixels)
{
    int64_t start_us = esp_timer_get_time();
    esp_lcd_panel_handle_t panel = lv_display_get_user_data(display);
    lv_area_t rotated = *area;
    lv_display_rotate_area(display, &rotated);
    int32_t width = lv_area_get_width(area);
    int32_t height = lv_area_get_height(area);

    lv_draw_sw_rgb565_swap(pixels, width * height);
    lv_draw_sw_rotate(pixels, rotate_buffer, width, height,
                      lv_draw_buf_width_to_stride(width, LV_COLOR_FORMAT_RGB565),
                      lv_draw_buf_width_to_stride(lv_area_get_width(&rotated), LV_COLOR_FORMAT_RGB565),
                      LV_DISPLAY_ROTATION_90, LV_COLOR_FORMAT_RGB565);

    // FULL mode supplies the entire frame. The RGB565 wire data goes through one DMA buffer.
    for (int y = 0; y < EXAMPLE_LCD_V_RES; y += DMA_STRIP_LINES) {
        memcpy(dma_buffer, rotate_buffer + y * EXAMPLE_LCD_H_RES * 2, DMA_STRIP_BYTES);
        ESP_ERROR_CHECK(esp_lcd_panel_draw_bitmap(panel, 0, y, EXAMPLE_LCD_H_RES,
                                                   y + DMA_STRIP_LINES, dma_buffer));
        wait_for_dma();
    }

    ++stats.frames;
    stats.last_flush_us = esp_timer_get_time() - start_us;
    lv_display_flush_ready(display);
}

static void read_touch(lv_indev_t *indev, lv_indev_data_t *data)
{
    static const uint8_t command[] = {0xb5, 0xab, 0xa5, 0x5a, 0, 0, 0, 0x0e, 0, 0, 0};
    uint8_t response[32] = {0};
    esp_err_t status = i2c_master_transmit_receive(disp_touch_dev_handle, command, sizeof(command),
                                                   response, sizeof(response), 25);
    ++stats.touch_polls;
    data->state = LV_INDEV_STATE_RELEASED;
    if (status != ESP_OK) {
        ++stats.touch_errors;
    } else if (response[1] != 0) {
        unsigned x = ((response[2] & 0x0fU) << 8) | response[3];
        unsigned y = ((response[4] & 0x0fU) << 8) | response[5];
        // This exact out-of-range idle report was measured on the V2 bench unit.
        if (response[1] == 0x29 && (response[2] >> 6) == 0 && x == 0x929 && y == 0x929) {
            ++stats.touch_idle;
        } else if (response[1] > 4 || x >= BOARD_WIDTH || y >= BOARD_HEIGHT) {
            ++stats.touch_invalid;
        } else {
            // Give LVGL portrait pixels. LVGL performs the display rotation.
            data->point.x = y;
            data->point.y = BOARD_WIDTH - 1 - x;
            data->state = LV_INDEV_STATE_PRESSED;
            if (!touch_pressed) ++stats.touch_presses;
        }
    }
    touch_pressed = data->state == LV_INDEV_STATE_PRESSED;
}

static uint32_t tick_ms(void)
{
    return esp_timer_get_time() / 1000;
}

void board_init(void)
{
    lcd_bl_pwm_bsp_init(LCD_PWM_MODE_255);
    flush_done_semaphore = xSemaphoreCreateBinary();
    assert(flush_done_semaphore);
    touch_i2c_master_Init();
    init_expander();
    ESP_LOGI(TAG, "Initialize SPI bus");

    spi_bus_config_t buscfg = {};
    buscfg.sclk_io_num =  EXAMPLE_PIN_NUM_LCD_PCLK;  
    buscfg.data0_io_num = EXAMPLE_PIN_NUM_LCD_DATA0;            
    buscfg.data1_io_num = EXAMPLE_PIN_NUM_LCD_DATA1;             
    buscfg.data2_io_num = EXAMPLE_PIN_NUM_LCD_DATA2;
    buscfg.data3_io_num = EXAMPLE_PIN_NUM_LCD_DATA3;
    buscfg.max_transfer_sz = DMA_STRIP_BYTES;
    ESP_ERROR_CHECK(spi_bus_initialize(LCD_HOST, &buscfg, SPI_DMA_CH_AUTO));  
    
	ESP_LOGI(TAG, "Install panel IO");
	esp_lcd_panel_io_handle_t panel_io = NULL;
    esp_lcd_panel_handle_t panel = NULL;
    
    esp_lcd_panel_io_spi_config_t io_config = {};
		io_config.cs_gpio_num = EXAMPLE_PIN_NUM_LCD_CS;                 
        io_config.dc_gpio_num = -1;          
        io_config.spi_mode = 3;              
        io_config.pclk_hz = 40 * 1000 * 1000;
        io_config.trans_queue_depth = 10;    
        io_config.on_color_trans_done = example_notify_lvgl_flush_ready; 
        //io_config.user_ctx = &disp_drv,         
        io_config.lcd_cmd_bits = 32;         
        io_config.lcd_param_bits = 8;        
        io_config.flags.quad_mode = true;                         
	ESP_ERROR_CHECK(esp_lcd_new_panel_io_spi(LCD_HOST, &io_config, &panel_io));
    
	axs15231b_vendor_config_t vendor_config = {};
    vendor_config.flags.use_qspi_interface = 1;
    vendor_config.init_cmds = lcd_init_cmds;
    vendor_config.init_cmds_size = sizeof(lcd_init_cmds) / sizeof(lcd_init_cmds[0]);
    
    esp_lcd_panel_dev_config_t panel_config = {};
    panel_config.reset_gpio_num = -1;
    panel_config.rgb_ele_order = LCD_RGB_ELEMENT_ORDER_RGB;
    panel_config.bits_per_pixel = 16;
    panel_config.vendor_config = &vendor_config;
    
    ESP_LOGI(TAG, "Install panel driver");
    ESP_ERROR_CHECK(esp_lcd_new_panel_axs15231b(panel_io, &panel_config, &panel));
    
    reset_panel();
    ESP_ERROR_CHECK(esp_lcd_panel_init(panel));


    lv_init();
    lv_tick_set_cb(tick_ms);
    lv_display_t *display = lv_display_create(EXAMPLE_LCD_H_RES, EXAMPLE_LCD_V_RES);
    assert(display);
    lv_display_set_color_format(display, LV_COLOR_FORMAT_RGB565);
    void *frame_1 = heap_caps_malloc(FRAME_BYTES, MALLOC_CAP_SPIRAM);
    void *frame_2 = heap_caps_malloc(FRAME_BYTES, MALLOC_CAP_SPIRAM);
    rotate_buffer = heap_caps_malloc(FRAME_BYTES, MALLOC_CAP_SPIRAM);
    dma_buffer = heap_caps_malloc(DMA_STRIP_BYTES, MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL);
    assert(frame_1 && frame_2 && rotate_buffer && dma_buffer);
    lv_display_set_buffers(display, frame_1, frame_2, FRAME_BYTES, LV_DISPLAY_RENDER_MODE_FULL);
    lv_display_set_user_data(display, panel);
    lv_display_set_rotation(display, LV_DISPLAY_ROTATION_90);
    lv_display_set_flush_cb(display, flush_display);

    lv_indev_t *touch = lv_indev_create();
    assert(touch);
    lv_indev_set_type(touch, LV_INDEV_TYPE_POINTER);
    lv_indev_set_display(touch, display);
    lv_indev_set_read_cb(touch, read_touch);
    board_set_brightness(100);
}

void board_set_brightness(unsigned percent)
{
    assert(percent <= 100);
    setUpduty(255 - (percent * 255 + 50) / 100);
    set_backlight_enable(percent > 0);
}

board_stats_t board_stats(void)
{
    return stats;
}
