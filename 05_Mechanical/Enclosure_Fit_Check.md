# Enclosure Fit Check

The [Rev 1 fit model](Rev1/fit.scad) supersedes the first mock-up below. It
removes the USB-C opening, adds a bottom battery-access hatch, and uses
hook-and-loop attachment without magnets. Keep the mounting strips off the
hatch. This is a packaging model, not an approved enclosure.

## First Mock-Up

Use a rounded rectangle of **46 x 28 x 13 mm** externally. Dimensions are
length x width x height. This is a fit-check proposal under DEC-002.
The size excludes the separate wing-side backing.

Use the EEMB LP602030-PCM-LD as the initial battery reference. Its drawing
shows a pack body up to **32 x 20.5 x 6.3 mm** and leads of **50 +/- 3 mm**.
Measure the delivered pack, plug, and lead routing before fixing the outline.

## Space Budget

| Axis | Assumption and available space |
| --- | --- |
| Length | Allow 1.2 mm per end wall. The straight internal span is 43.6 mm. The pack body leaves 11.6 mm total for lead routing and end features. The antenna region and end features still need a layout check. |
| Width | Allow 1.2 mm per side wall. The straight internal span is 25.6 mm. The pack body leaves 5.1 mm total before the corner radii and bosses. |
| Height | Allow 1.2 mm for the base, 6.3 mm for the pack, 0.8 mm for battery separation and assembly clearance, 1.0 mm for the PCB, 2.5 mm for top-side parts and clearance, and 1.2 mm for the lid. Total is 13.0 mm. Verify the tallest part and its clearances. |

The [USB-C side view](../07_References/Screenshot_20261128_231817.jpg) shows
3.16 mm across the shell height. If this is the installed height over the
battery, it exceeds the 2.5 mm allowance by 0.66 mm before lid clearance.
Check the seating plane and shell stakes on a sample. Try the receptacle in
the end space beyond the pack before increasing enclosure height.

Assume the battery sits below the PCB. The height budget assumes no component
projects into the battery space. Place the magnets in pockets clear of that
space. The wall and stack values are for the mock-up only.

## Fit Check

1. Make a full-size mock-up of the enclosure and battery volume.
2. Check the USB-C plug and lead bend space with the actual parts.
3. Place two PCB mounting bosses clear of the battery pouch.
4. Keep the battery, magnets, backing, and screws outside the antenna clearance area.
5. Check pressure opening and programming pad access.
6. Record conflicts before setting the PCB outline and hole positions.

Check the 802528 pack as a separate envelope if runtime requires it. Verify
the finished dimensions with the selected supplier.

## References

- [DEC-002](../00_Project/Decision_Log.md)
- [EEMB LP602030-PCM-LD drawing, section 7](https://macrogroup.ru/upload/iblock/949/sdw9fd7c7wn14aqfpszrj5vdsn760dz5/LP602030.pdf)
- [Johanson 2450AT18A100E antenna datasheet](https://www.johansontechnology.com/datasheets/antennas/2450AT18A100.pdf)
