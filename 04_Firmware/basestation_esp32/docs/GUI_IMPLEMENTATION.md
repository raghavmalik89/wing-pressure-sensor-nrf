# Rev 0.1 GUI implementation

The canvas is 640 × 172 landscape. The overview, critical state, trend, binding and discovery use the shared style and geometry headers. A supporting menu provides binding, diagnostics, research-mode status and brightness. The SIM header marks synthetic measurements, connection count, recording state and battery percentage.

The pressure tiles share a 0–70 Pa display bar. Negative simulation values retain their signed reading. Values above the bar range show saturation. Missing or invalid readings show a dash and state text. Critical visuals are simulation fixtures. Historical pressure uses deterministic 50 Hz source samples. Each graph column preserves its minimum and maximum. The freeze control holds the graph while current status remains available. An unavailable sample state leaves a gap at the right of the graph.

Bindings use full 64-bit fixture IDs in a versioned nonvolatile storage record in the simulation namespace. A selection stages a change. Replacing an existing ID requires a separate confirmation. SAVE reports the result of the storage commit. IDENTIFY remains disabled. Discovery uses the three approved simulated devices.

The colour values are the Rev 0.1 RGB888 tokens. The renderer rounds each channel to the nearest native RGB565 level. The board uses the verified RGB wire order and swaps bytes for the LCD transfer.

The initial Montserrat rendering had lighter and narrower glyphs than the approved images. The font assets are subsets of DejaVu Sans and DejaVu Sans Bold, from Matplotlib's bundled DejaVu fonts. The fonts folder contains their license. Version 4.58.1 of fontTools retained U+0020–U+007E, U+2014, U+2039 and U+2212 and removed hint instructions. The embedded sizes are 11–13 px regular and 12, 13, 15, 16, 17 and 36 px bold.

Use the host tools to capture the running firmware and compare it with the wireframes. The captures are lossless PNGs assembled from RGB565 pixels rendered by LVGL on the ESP32-S3. The fixture JPEGs are byte-identical to the four corresponding PDF images. The discovery image is extracted from PDF page 3 at its native size.

## Acceptance commands

    python tools/basestation_test.py --port COM8 --evidence gui_usb.jsonl --capture-dir gui
    python tools/gui_compare.py --references "../GUI Wireframe" --evidence gui

The comparison requires ImageMagick. It produces reference, actual, overlay and difference images and an SSIM report. SSIM uses an 11 × 11 Gaussian window and 8-bit luminance. The masked result excludes windows that intersect the SIM indicator, the disabled IDENTIFY label, or the synthetic waveform pixels. Inspect geometry and text alignment in the image pairs. Verify navigation, colour, display orientation and physical touch on the device.
