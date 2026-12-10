# Verification Matrix

Assign activity identifiers in the form VER-001. Link each activity to one or
more requirement identifiers. Use Inspection, Analysis, Demonstration, or Test.
Record results as Not Run, Pass, Fail, or Inconclusive.

| Activity ID | Requirement ID | Method | Procedure or Reference | Acceptance Criterion | Configuration ID | Result | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| VER-001 | TBD | Inspection | Human check of the six-pin programming clip | Physical hardware identified and interface order accepted | Rev 1.2 | Pass | Human confirmation, 2026-12-03; see [placement review](Reports/Rev1.2_Placement_Review.md#physical-checks). PCB fit is separate. |
| VER-002 | TBD | Inspection | Human check of the stocked horizontal battery connector | Stocked connector and harness accepted for J2 | Rev 1.2 | Pass | Human confirmation, 2026-12-03; see [placement review](Reports/Rev1.2_Placement_Review.md#physical-checks). Enclosure extraction is separate. |
| VER-003 | TBD | Inspection | Human check of the stocked tactile switch | Physical switch accepted for SW1 | Rev 1.2 | Pass | Human confirmation, 2026-12-03; see [placement review](Reports/Rev1.2_Placement_Review.md#physical-checks). CAD land mapping is separate. |
| VER-004 | TBD | Analysis | Check J3 pad number, pitch, layers and net | Match approved order in the bottom view; no paste | Rev 1.2 placement | Pass | KiCad pad check; see [placement review](Reports/Rev1.2_Placement_Review.md#programming-and-battery-fit). |
| VER-005 | TBD | Demonstration | Dry-fit the real pack, plug and clip | Remove pack without PCB removal; attach clip without obstruction; no battery contact with conductive or sharp features | Rev 1.2 placement | Not Run | Do not use a live pack for initial fit. See [placement review](Reports/Rev1.2_Placement_Review.md#programming-and-battery-fit). |

## Experiment Records

Create a record for each run. Record the date, hardware revision, firmware
revision, test configuration, equipment, and relevant conditions. Use a unique
run identifier. Link the raw data and report to the run record.

| Run ID | Date | Activity ID | Hardware Revision | Firmware Revision | Test Configuration | Raw Data Path | Report Path |
| --- | --- | --- | --- | --- | --- | --- | --- |

Store original files in `Test_Data/Raw`. Do not modify or overwrite them.
Store derived files in `Test_Data/Processed`. Record the source run and
processing method. Keep calculated and measured performance separate in reports.
