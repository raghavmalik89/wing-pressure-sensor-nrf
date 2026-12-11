# Build and test

Use ESP-IDF 5.5.3 on Windows. The component manifest and lock pin LVGL 9.3.0 and the V2 panel and expander drivers. Use a build checkout path without spaces. The project repository path contains spaces, so synchronize this application directory to a local staging directory before building. Keep that directory for incremental builds.

```powershell
Set-ExecutionPolicy -Scope Process Bypass
& C:/Espressif/esp-idf-v5.5.3/export.ps1
python "$env:IDF_PATH/tools/idf.py" --version
python "$env:IDF_PATH/tools/idf.py" --ccache build
```

If the activation script rejects the installed `dfu-util`, use the existing IDF Python environment and add the installed CMake, Ninja, Xtensa and ccache binary directories to the process `Path`. Set `IDF_PATH`, `IDF_TOOLS_PATH` and `IDF_PYTHON_ENV_PATH` for that process. The board uses native USB Serial/JTAG and esptool.

Before flashing, confirm that COM8 has the expected MAC, that `flash_id` reports 16 MB and that the factory backup matches [the project development record](../../../reports/basestation/DEVELOPMENT_STATE.md). When all three checks pass, flash from the ESP-IDF build directory's parent and run the USB tests.

```powershell
python "$env:IDF_PATH/tools/idf.py" -p COM8 flash
python tools/basestation_test.py --port COM8 --evidence phase2-usb.jsonl
```

The USB interface accepts ASCII lines that begin with a decimal request ID and one space. Each response is a JSON line with that numeric `id` and a Boolean `ok`. Asynchronous messages use `event` without an ID. Boot logs can appear on the same USB connection.

| Command | Result |
| --- | --- |
| `sys info` | Board, firmware, ESP-IDF and LVGL versions, MAC and mode |
| `sys health` | Uptime, reset reason, heap and stack watermarks, frame and touch counters |
| `ui scenario NAME` | Select a deterministic fixture. Names are `healthy`, `critical`, `disconnected`, `stale`, `unused`, `invalid_ref`, `multiple`, `rec_off`, `trend_ref` and `extremes`. |
| `ui screen NAME` | Open `overview`, `trend`, `binding`, `discovery`, `menu`, `diagnostics`, `research` or `brightness`. |
| `ui status` | Report the active page for a hardware navigation check. |
| `ui capture` | Stream the LVGL snapshot as RGB565LE. Chunk lines have `capture` (request ID), byte `offset` and base64 `data`. The final response has the normal request ID, status and dimensions. |
| `ui brightness N` | Set backlight percentage, from 0 to 100 |
| `test self` | Check configured display dimensions and whether a frame has flushed |

Build binaries appear in `build/wing_basestation.bin` and `build/wing_basestation.elf`.

Use the [live sensor and recording guide](RECORDING.md) for the SD card, battery fields and physical stream test.

The host capture utility retransmits missing offsets with `ui capture chunk OFFSET` and frees the device-side snapshot with `ui capture release` after the last chunk is checked.
