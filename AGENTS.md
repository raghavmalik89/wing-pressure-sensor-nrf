# Engineering and Execution Instructions

- At the start of each session, read this file and
  [Project Status](00_Project/Project_Status.md).
- Read only the additional documents that apply to the task.
- Use manufacturer datasheets as primary technical references.
- Do not fabricate component specifications, pin assignments, or footprints.
- Identify uncertainties. Mark unresolved values as TBD (to be determined).
- Keep facts, assumptions, proposals, and approved decisions separate.
- Do not change approved requirements without the human engineer's authorisation.
- Obtain the human engineer's approval before starting the next phase.
- Do not modify unrelated files.
- Do not install software without approval.
- Do not commit or push to GitHub without approval.
- Minimise unnecessary tool calls and token use.
- Use one agent. Do not delegate or resume subagents.
- Execute tasks sequentially. Give accuracy and reliability priority over speed.
- Use the minimum reasoning effort necessary. Reuse verified research and calculations.
- Prefer deterministic scripts and KiCad CLI checks. Use Konnect when it adds value.
- Preserve valid work at logical checkpoints. Resume from the last valid checkpoint.
- Use letter suffixes for human schematic revisions (for example, Rev 1.a).
  Use numeric suffixes for AI edits (for example, Rev 1.1).
- Export a PDF before schematic edits. Preserve manual edits. Do not overwrite
  a manually edited schematic by regenerating it.
- Avoid redundant checks and records. Update only affected files.
- Refer to existing records instead of repeating their contents.
- Update affected documents after significant engineering changes.
- Preserve raw test data. Record hardware revision, firmware revision, and test configuration.
- At the end of each task, report changes, verification results, assumptions, and blockers.

## Firmware hardware targets

- `main` carries the validated continuous Holyiot YJ-16013 transmitter, exact DC/DC image `1914c199`. Use it as the ESP32-S3 receiver reference.
- `feature/motion-standby` preserves the experimental Holyiot P0.04 INT1 bench build and evidence. Keep its release status partial.
- `feature/custom-pcb-rev1.3` carries UNVALIDATED hardware preparation. Rev 1.3 uses P0.05 for accelerometer INT1 and P0.04 for the user button. Use its KiCad schematic as the pin authority.
- Match the physical board and image before connecting SWD. The project Holyiot programmer only writes the registered Holyiot FICR device ID. Use the [firmware handover](reports/firmware_handover.md) for recovery.

## PCB footprint and placement standard

- Use a native KiCad footprint for each component. Keep its pads, reference,
  fabrication geometry, and courtyard inside that footprint. Keep individual
  attributes editable. Do not replace the native reference with board text.
- Enable each native reference on the component-side silkscreen. Use
  0.8 x 0.8 mm text, a 0.15 mm stroke, and at least 0.15 mm clearance
  to exposed pads. Put the reference beside its component.
- Hide the normal value field. Keep fabrication and courtyard geometry
  on their respective layers. Use footprint-owned text for necessary
  pin, polarity, or orientation labels. Do not add duplicate board text.
- Place mechanically constrained connectors first. Place the IC and its
  decoupling capacitors next. Place power links, configuration components,
  and indicators in that order. Keep support parts near their associated pins.
- Use native KiCad groups for functional blocks where practical. Keep
  group members editable. Verify footprint and group transforms on a
  scratch copy before accepting placement.
- Use `03_Hardware/KiCad/Rev1/footprint_standard.py` for new native fields.
  Run KiCad DRC after placement. Separate new violations from existing
  violations and expected unconnected items.
- Do not regenerate a human-edited PCB. Back up the saved board and change
  only the authorized footprints and groups. Do not move or route other items.

## PCB copper zone and thermal relief standard

- Use solid connections on internal GND and power planes. Preserve antenna
  and mechanical keepouts. Do not convert the internal ground reference to
  thermal relief as a general hand-soldering measure.
- Use thermal relief on external pours for hand-soldered pads. Use
  0.25 mm minimum zone copper width as the Rev 1 baseline. Retain the
  verified geometry of unaffected zones. Keep at least two resolved
  spokes; do not reduce the check to accept a one-spoke connection.
- Use pad-level overrides only for verified exceptions. Retain the
  intentional solid connections at exposed ground pads. For Rev 1 J1.B1
  and the four SH pads, inherit the zone connection style and use a
  0.25 mm thermal gap and 0.30 mm spoke width. Retain the saved spoke angle.
- Review narrow or overlapping same-net zones before widening spokes or
  changing priorities. Preserve the intended copper outline and keepouts.
  Refill every zone and verify DRC, ERC, and schematic parity before release.

Use approximately 80% ASD-STE100 Simplified Technical English in engineering
documents, reports, requirements, code comments, and agent communications.
Use short sentences, consistent terms, and active voice where practical.
Write one instruction per procedural step. Define abbreviations on first use.
Use International System of Units (SI) units. Use tables where they improve clarity.
Give technical accuracy priority over formal compliance.

## Bench firmware

- Use this repository for application source and PCB requirements. Use
  [firmware progress](reports/firmware_progress.md) for the current test results.
- Build the Holyiot YJ-16013 target in `04_Firmware/holyiot_dev`. Put reusable
  sensor acquisition in `04_Firmware/common`. Use separate application directories
  under `04_Firmware` for the custom wing sensor and the base station when their
  hardware interfaces are verified. Keep shared protocol, tests, and tools at
  the repository root when needed.
- The previously validated standalone recovery application and its development
  environment handover are in the separate
  `C:/Users/ragha/Documents/ChatGPT/Agent Wiki` checkout. Keep its files intact.
- For the Holyiot bench setup, use nRF Connect SDK 3.4.0, J-Link SWD at 1 MHz,
  RTT channel 0, and the internal low-frequency RC oscillator. Check the
  flash image and capture fresh target output for each hardware test.
- Keep pin assignments in devicetree. Use native Zephyr sensor drivers. Keep
  acquisition independent of reporting and telemetry. Use monotonic time and
  sequence numbers. Preserve unfiltered readings and record any driver conversion.

## Product firmware architecture

- Keep separate hardware targets for the Holyiot YJ-16013 and the custom wing
  PCB. Share application, device management and protocol structures.
- Use one production image per hardware target. Identify each transmitter by
  the factory FICR DEVICEID with DEVICEID[1] as the high word and DEVICEID[0]
  as the low word. Keep the full 16-digit hexadecimal ID authoritative.
- The transmitter owns acquisition, monotonic timestamps, device configuration,
  health, voltage measurement, fault handling and wireless transport.
- The receiver owns device registration, wing and installation metadata,
  flight sessions, ambient pressure, storage, synchronization and analysis.
  Keep wing ID, installation position and flight ID out of transmitter settings.
- Represent hardware availability, enabled configuration and current data
  validity separately. Confirm board wiring before enabling an input. Treat
  SYS_IN as the measured node and keep voltage warnings disabled until limits
  are confirmed.

## Wireless firmware and protocol

- Use the Holyiot `-Ble` build profile for wireless validation. Keep the normal
  Phase 1C, ADC and probe-only profiles available for bench diagnosis.
- Keep the binary layouts and stable GATT UUIDs in
  [shared_protocol](shared_protocol/README.md). Reuse the same protocol for
  the future custom PCB and receiver. Validate each protocol change with raw
  and decoded central captures.
- Keep BLE work separate from acquisition. Bound each measurement queue and
  account for overflow, stream boundaries and stack acceptance. Compare
  central reception to the matching monotonic acquisition records.
- Use a true nRF52 system reset after a BLE image download in the J-Link
  bench tool. A debugger reset that leaves peripherals running can fault
  during initialization.
