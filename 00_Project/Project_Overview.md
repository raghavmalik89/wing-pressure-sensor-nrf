# Project Overview

## Objective

Obtain reliable experimental pressure data from a paraglider wing. Defer
miniaturisation, power optimisation, and advanced detection algorithms.

## Preliminary Design Inputs

The following proposals come from the project brief and follow-up discussion. The human engineer has
not approved them as requirements.

| Area | Proposal |
| --- | --- |
| Controller | Nordic nRF52832-QFAA-R microcontroller for the first prototype. See DEC-001. |
| Pressure sensing | Measure absolute pressure inside the wing with one sensor. Bosch BMP581 and BMP585 are candidates. A future experiment can use a second identified node outside the wing. |
| Wake-up | Automatic wake-up with an accelerometer |
| Power | Rechargeable single-cell lithium battery |
| Universal Serial Bus (USB) | Use USB-C for battery charging. Program and debug through Serial Wire Debug (SWD) pads. |
| Board | Flat printed circuit board (PCB) with two holes for attachment to the enclosure. See DEC-002. |
| Enclosure | Smooth, low-profile rounded rectangle. Size it around the finished battery pack. Use the EEMB 602030 for the first fit check. |
| Attachment | Retain small magnets in the enclosure for attachment to internal wing fabric. Keep magnets, metal backing, and fasteners outside the antenna clearance area. Verify radio performance with the enclosure assembled. |
| Transmission | Configurable Bluetooth Low Energy (BLE) transmission interval. Proposed initial interval is 1 s. |
| Buffering | Temporary random-access memory (RAM) buffer. No external flash memory. |
| Recording | External receiver records the data |

## Open Information

Test conditions, success criteria, and acceptance limits are to be determined
(TBD). Before layout, confirm the maximum assembled length, width, and height.
Confirm the finished battery dimensions, mounting-hole diameter and positions,
magnet retention, and USB plug clearance. Confirm the wing attachment on the ground.
Record approvals in the [Decision Log](Decision_Log.md).
