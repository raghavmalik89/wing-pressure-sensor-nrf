# Firmware Requirements

Apply the [Requirements Rules](README.md). Use FW identifiers. Link each
derived requirement to its source when available.

| Requirement ID | Parent ID | Requirement Statement | Rationale | Status | Verification Method | Verification Activity ID | Verification Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| FW-001 | DEC-006 | The Rev 1 firmware SHALL reserve P0.25 and P0.26. It SHALL leave both pins in high impedance without pulls and SHALL NOT select either pin for an output or peripheral. | Both pins are grounded for Nordic erratum 138. | Approved | Inspection of board pin control and configuration | TBD | Not run |
