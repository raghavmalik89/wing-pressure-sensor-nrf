# Rev 1.3 two-piece enclosure

**Review prototype.** Dimensions are in millimetres. This enclosure is
not qualified for flight, water resistance or battery retention.

- Assembled size: **64.2 x 35.0 x 19.7**. Top and bottom STLs use
  print orientation. The lid prints outer face down.
- PCB: **60 x 25 x 0.8**. The lid supports all three 2.2 mm PCB
  mounting holes. Hole centres relative to the F.Cu outline origin
  (100, 100): H1 (14.5, 3.0), H2 (14.5, 22.0), H3 (35.825, 12.475).
  The screws install from below the PCB into blind lid bosses.
- USB-C: rear-facing cutout, **10.6 x 4.8**, with 0.8 corner radii.
  The **14.2 x 7.2** plug recess leaves a nominal 0.58 mm from the
  connector mouth to the recess face.
  Verify plug insertion and overmold clearance with the actual cable.
  A narrow plug housing may be necessary. Do not force the plug.
- Bottom: **35 x 22 x 8** battery reserve. Use a thin nonconductive
  pad and suitable retention tape. Do not compress the cell. Use
  low-profile insulated or nylon hardware near H3. The screw head
  can project 1.5 below the PCB and still leave 1.4 nominal clearance
  to the bare battery reserve, before the upper insulating sheet.
- Lid: recessed SW1 tool access, two LED apertures, and a side-facing
  pressure inlet near BMP581. The internal baffle prevents a straight
  path from the external inlet to the sensor. Verify pressure response.

## Assembly

1. Test the bare covers for registration and screw fit. The nominal
   slip fit has 0.27 radial clearance per straight wall.
2. Attach the PCB to the lid with three M2 x 4 screws. Use low-profile
   heads at the battery end. Test the 1.68 pilot diameter on a print
   coupon before assembling the PCB.
3. Fit the battery in the base with insulation and soft retention.
4. Connect J2. Keep the cable out of the joint and screw paths.
5. Join the covers with four nominal M2 x 14 screws from the bottom.
   Check actual screw length and head dimensions before tightening.

Start with a nonconductive, unfilled filament. Keep metal fasteners,
conductive fillers and mounting hardware out of the antenna nose.
Check cover retention, fabric contact, RF performance, and pressure
response before use on the wing. No gasket or waterproof rating is
specified.

## Files and verification

- `Top_Cover.stl` and `Bottom_Cover.stl`: print meshes.
- `Enclosure.scad`: constructive CAD for exact surfaces.
- `enclosure.py`: parameter source and mesh generator. Run it with
  the supplied KiCad Python, which includes NumPy.

The model passed board, battery, bore, USB blade path, pressure inlet
and cover registration checks. Both meshes are closed with positive
volume. It has not been printed or tested with physical parts. Check the
J2 harness, pouch dimensions, USB plug and finished screw fit first.
No PCB or schematic files were changed.
