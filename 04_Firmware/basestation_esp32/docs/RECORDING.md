# Live sensor and recording

The base station attempts to connect to a saved sensor after boot. Saving a verified binding also starts its stream. Use MENU then LIVE SENSOR to retry a connection. The receiver checks the full hardware ID with GATT and waits for the stream-start notification before showing live values.

With no ambient reference, live tiles show the sensor's absolute pressure in yellow, labeled ABS hPa. The trend shows the same absolute units, and the relative-pressure bar stays inactive. The CSV preserves the raw pressure and temperature counts and raw acceleration.

The overview shows a separate battery label for each used slot. BAT — means the transmitter reported no valid battery measurement or the last battery report has expired. A valid diagnostic shows voltage in volts. The receiver makes no conversion to battery percentage. SIM fixtures contain separate illustrative voltages and bindings.

## Scan and bind

Open MENU, then SENSOR BINDING. Tap a wing position to start an active scan. The list shows connectable devices advertising the Wing Sensor service, with their advertised names and signal strengths. Select a result to read and verify its full hardware ID over GATT. The receiver keeps the selected ID as a draft until you tap SAVE. A replacement needs confirmation. A device can occupy only one wing position.

Use BACK to leave the binding screen and discard drafts. To scan while live measurements are streaming, stop any recording and select END LIVE in the menu first.

The SD indicator shows SD OK for a mounted card, NO SD for an unavailable card, and SD ERR for a mount error. A card with a compatible FAT filesystem is required. The base station never formats a card.

Tap START REC on the overview when the SD card is ready and live pressure is fresh. The application creates a new CSV with a unique name in the root of the card. Tap STOP REC and wait for SAVING to clear before removing the card. The recorder drains its FIFO, synchronizes the file and closes it. Loss of the stream stops recording. The recorder reports storage errors and dropped samples through Diagnostics and USB. The asynchronous recorder uses a bounded 128-sample FIFO.

The CSV stores the full device ID, stream session, packet and sample sequence, sensor and arrival timestamps in microseconds, latest documented validity flags, sample type and raw sample values. The receiver does not save SIM measurements to the card.

## USB commands

| Command | Result |
| --- | --- |
| ui live | Switch the display from simulation to the physical receiver |
| ble scan | Scan for the Wing Sensor service for six seconds |
| ble result N | Show the advertised name and signal strength for a one-based scan result |
| ble connect | Find and validate the registered bench transmitter |
| ble connect HEXID | Find and validate the supplied 16-digit hardware ID |
| ble status | Show receiver state, identity, MTU, RSSI and diagnostic counters |
| stream start | Start the subscribed transmitter stream |
| stream stop | Stop transmission and wait for final counters |
| stream stats | Report physical sample rates, gaps, drops and count reconciliation |
| sd status | Report card state and last error |
| record start | Open a new file when the receiver and card are ready |
| record stop | Drain and close the file |
| record status | Show recorder state, sample count, drop count, error and filename |
| ui bind scan N | Start a real scan for one-based wing position N |
| ui bind select N | Verify the one-based result with GATT and stage its hardware ID |
| ui bind status | Show the target position, candidate count, draft and saved ID |
| ui bind save | Save staged assignments |
| ui bind discard | Discard unsaved assignments |

Stop the stream before transferring a USB screenshot. To preserve a live image, run ui capture latch during streaming and then ui capture saved after the stream has stopped.

    python tools/basestation_test.py --port COM8 --live-seconds 120 --evidence live_usb.jsonl

The following test verifies real scanning and stages a binding without saving it. It also creates one short CSV of live data on the inserted card.

    python tools/basestation_test.py --port COM8 --verify-discovery --live-seconds 6 --record-seconds 5 --evidence scan_usb.jsonl
