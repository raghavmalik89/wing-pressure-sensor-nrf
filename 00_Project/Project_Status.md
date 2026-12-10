# Project Status

Date: 2026-12-06 (Asia/Tokyo)

| Item | Status |
| --- | --- |
| Current phase | Rev 1.3 final CAM verification complete. Human approval pending. |
| Gate | Do not upload or order before human approval. Keep onboard charging disabled. See the [release register](../08_Release/Release_Register.md). |
| Requirements baseline | External-charge assembly. Onboard charging remains unreleased. C59 is fitted. |
| Design activity | Rev 1.3 metadata applied and TP22/TP23 associations restored. Final DRC: 0 errors, 0 opens and 0 parity issues. Seven clipping warnings are accepted; ten library warnings and two text-height warnings are documented. |

## Environment

| Check | Result |
| --- | --- |
| Git | Git for Windows 2.52.0 available |
| KiCad | Versions 10.0.8 and 9.0.2 installed |
| KiCad command-line interface (CLI) | Both versions return their version when run by full path. The CLI is not on the current PATH. |
| Konnect Model Context Protocol (MCP) | Installed version 0.13.0 verified. The local HTTP endpoint at `http://127.0.0.1:3000/mcp` completed MCP initialisation and listed 21 tools. The server uses the local `Konnect_HTTP.toml`. |
| KiCad inter-process communication (IPC) | Konnect resolved an IPC socket path. Live editor connectivity remains unverified. |

## Next Activity

Review the two thermistor-label height warnings and approve bare-board
manufacture. Obtain acceptance of the QFN via and stencil process before
assembly. Confirm the open physical fit and battery checks.

## Firmware milestone and hardware disposition

| Hardware | Disposition |
| --- | --- |
| Holyiot YJ-16013 with BMP581 and LIS2DW12 breakouts | Assembled bench system. Dual-sensor acquisition, BLE, cold boot and DC/DC electrically validated. |
| Wing Pressure Sensor Rev 1.3 custom PCB | Native schematic, PCB, BOM, CAM and STEP design outputs are available. Manufacturing approval remains pending. |
| Custom PCB orders and fabrication | No confirmed order, fabrication or assembled-board electrical validation is recorded here. |

Phase 2C release build `1914c199` uses DC/DC, TWIM runtime power
management and 1M BLE. It preserves continuous 50/100 Hz acquisition.
See [firmware progress](../reports/firmware_progress.md) and the
[power measurements](../reports/phase2c_optimisation.md).

Phase 2D motion standby has build-verified prototype images.
INT1, System OFF wake and standby current await bench validation.
The ESP32-S3 datalogger is identified in the firmware handover.
Receiver implementation has not started.
