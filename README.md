# Wing Pressure Sensor nRF

This project develops an experimental wireless pressure sensor for a paraglider
wing. The initial objective is to obtain reliable experimental pressure data.
The human engineer approves technical decisions and phase transitions.

Start with [Project Status](00_Project/Project_Status.md),
[Project Overview](00_Project/Project_Overview.md), and
[Development Plan](00_Project/Development_Plan.md).

| Directory | Contents |
| --- | --- |
| `00_Project` | Overview, plan, status, decisions, and risks |
| `01_Requirements` | System, hardware, firmware, mechanical, and interface requirements |
| `02_System_Design` | Architecture, interfaces, power budget, and component selection |
| `03_Hardware` | KiCad projects, symbol and footprint libraries, and manufacturing files |
| `04_Firmware` | Firmware source |
| `05_Mechanical` | Computer-aided design (CAD) files |
| `06_Verification` | Verification matrix, raw and processed test data, and reports |
| `07_References` | Manufacturer datasheets and other sources |
| `08_Release` | Approved release packages |

Git tracks files rather than directories. Empty working directories are present
in the initial workspace and can be recreated from this structure.

## Firmware and hardware status

The Holyiot YJ-16013 bench assembly validates the nRF52832 transmitter
with BMP581 pressure and temperature at 50 Hz and LIS2DW12 acceleration
at 100 Hz. Continuous acquisition is the default. The binary BLE
interface is documented in [shared_protocol](shared_protocol/README.md).
See the [firmware handover](reports/firmware_handover.md) and
[power results](reports/phase2c_optimisation.md).

Rev 1.3 is the custom PCB design milestone. The native project is
[Wing_Rev1.kicad_pro](03_Hardware/KiCad/Rev1/Wing_Rev1.kicad_pro).
The [release register](08_Release/Release_Register.md) records the
manufacturing review, files and approval status. The Holyiot bench
results apply to the module assembly. Custom PCB fabrication, orders
and electrical validation have no supporting record in this release.

The [repository contents and supplies](07_References/README.md) lists
upstream datasheets, dependencies and local-only materials.
