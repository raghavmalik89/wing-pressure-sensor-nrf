# Base station visual acceptance

## Result

The ESP32-S3 application built with ESP-IDF 5.5.3 and LVGL 9.3.0. COM8 verified the flash writes. USB commands passed and returned five reference captures and five measurement-validity captures. Every capture is a 640 × 172 LVGL snapshot from the board.

The 0.95 masked SSIM target remains unmet. Review the reference and actual panels side by side in [review.png](gui/review.png). The per-screen evidence includes the reference, actual capture, 50% overlay and absolute difference image. The known differences are glyph rasterization and placement, and small differences at panel and trace edges.

| Reference | Unmasked SSIM | Masked SSIM |
| --- | ---: | ---: |
| Flight overview | 0.8924 | 0.8960 |
| Critical alert | 0.8812 | 0.8846 |
| Sensor trend | 0.8078 | 0.8509 |
| Sensor binding | 0.8045 | 0.8046 |
| Device discovery | 0.8778 | 0.8812 |

The masks cover mandatory simulation text, the disabled IDENTIFY label, and the synthetic waveform pixels where applicable. The luminance SSIM calculation uses an 11 × 11 Gaussian window with sigma 1.5. The JPEG reference bytes match the four corresponding PDF streams. The discovery reference comes from the lossless embedded raster on PDF page 3.

## Hardware and build evidence

- The manufacturer baseline passed physical display orientation, colours, backlight and touch. The vendor landscape callback needed the corrected axis mapping documented in the [development state](DEVELOPMENT_STATE.md).
- The base station GUI physical navigation check remains pending. No touch latency measurement or live sensor test is included.
- The final USB run measured 235,551 bytes free internal heap, 7,720,488 bytes free PSRAM, a 3,468-byte GUI stack watermark, and a 92,103 µs last LCD flush. It recorded 373 idle touch polls with no bus errors or invalid reports before the captures. See [serial result](phase3-final-usb-summary.json).
- Git base d116de3192ee08cf71c6bd9d3eb14efae2d4c15a. The receiver files are uncommitted. [Source hashes](firmware/source-sha256.txt) identify the files in the build. [Firmware hashes](phase3-final-build-sha256.txt) identify the final application and ELF. The application is 615,440 bytes.
- The next gate is correction or explicit approval of the remaining visual differences and completion of the GUI hardware checks. Physical BLE integration begins after GUI acceptance.
