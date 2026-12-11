# Factory recovery

Use the project [development record](../../../reports/basestation/DEVELOPMENT_STATE.md) to verify the factory image path, size and SHA-256. Confirm the ESP32-S3 identity, COM port, flash capacity and security settings before restoring. The saved image covers the entire 16 MB flash.

Close other serial monitors. Open the ESP-IDF Python environment and run the write and verify commands from the development record. Inspect the flash log for a verified write. Check the display and touch in the factory application after the automatic reset.

Factory restoration has not been physically tested during this work.
