# Foundation architecture

`board_waveshare` owns the V2 reset, expander, panel, backlight, touch and display buffers. It reuses the Waveshare V2 example at `1c157e6e8e68b89fd4dc400f46bf1724cb64a57e`, path `ESP-IDF/10_LVGL_V9_Test`. The I²C setup, pin definitions and PWM driver under `vendor` are copied from that example. `board.c` adapts its panel reset, SPI3 setup and display strip transfers. The supplier's Apache 2.0 license is in `vendor/LICENSE`.

The LVGL canvas is 640 × 172. Two RGB565 framebuffers and one rotation buffer are in PSRAM. A 64-line DMA buffer is in internal memory. LVGL draws in landscape. The board converts the frame to native panel orientation and sends it in strips. Touch reports enter LVGL in native panel coordinates, and LVGL applies the matching rotation.

The main task owns LVGL and the current UI state. It reads bounded USB input between LVGL timer passes. The board reports aggregate touch and render counters. The `ui_model` component provides deterministic simulator states.

The NimBLE host task enqueues complete notification frames with their arrival timestamps. The main task decodes bounded batches, tracks sequence and session data, and updates the live snapshot. A PSRAM pressure ring retains up to 30,000 samples for the live graph. The SD worker owns mount, write, flush and close operations. Its independent bounded FIFO holds raw samples and reports overflows.
