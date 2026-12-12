# Junction-box slide-in enclosures

The [two-piece rear-loading enclosures](rear-load.md) are the default
manufacturing files for the back-box devices.

These three earlier one-piece shells are generated
from [one OpenSCAD model](enclosure.scad). Use the supplied rear-face-down
orientation for a supportless FDM print trial.

Assembled dimensions are width × depth × height, including release tabs.

| Board | Previous enclosure | New slide-in enclosure | Print file |
| --- | --- | --- | --- |
| 8 W LED driver | 30.00 × 28.30 × 16.29 mm | 32.51 × 30.71 × 20.19 mm | [STL](../../devices/8W-led-driver/enclosure/slide-in-shell.stl) |
| 18 W dual-white LED driver | 34.80 × 34.80 × 18.30 mm | 36.50 × 34.97 × 20.36 mm | [STL](../../devices/18W-led-driver/enclosure/slide-in-shell.stl) |
| 2-channel contact relay | 32.60 × 29.90 × 15.55 mm | 35.00 × 31.62 × 18.74 mm | [STL](../../devices/0V-contact-driver/enclosure/slide-in-shell.stl) |

The first 18 W one-piece prototype
measured 35.30 × 34.90 × 19.45 mm.

![Front and rear of all 3 cases](comparison.png)

The side and rear walls are 1.70 mm thick. The floor and roof under the
sticker are 1.35 mm thick on the 8 W shell and 1.70 mm on the other shells.
All 3 have 6 rounded rear vents and a label recess with a 0.34 mm-deep rim.
The recess spans the screw row and runs from 0.9 mm
behind the screwdriver access ports to 0.9 mm from the rear edge.
Apply the label at actual size with the tick marks facing the wire entries.
Each mark lines up with its screw. Use thin matte label stock and check the
position with a paper print before applying the adhesive label.

| Board | Recess floor | Label artwork at print size |
| --- | --- | --- |
| 8 W LED driver | 27.5 × 19.72 mm | [26.5 × 19.5 mm](../../devices/8W-led-driver/enclosure/label-27mm.svg) |
| 18 W dual-white LED driver | 30.5 × 24.18 mm | [30 × 23.7 mm](../../devices/18W-led-driver/enclosure/label.svg) |
| 2-channel contact relay | 29.5 × 21.53 mm | [29 × 21.0 mm](../../devices/0V-contact-driver/enclosure/label.svg) |

## Load the board

The 8 W shell has two [slide-and-drop versions](../../devices/8W-led-driver/enclosure/README.md).
For the 18 W and relay shells, follow the steps below.

1. Hold the 2 tabs out. Slide the populated board rear edge first, level and
   approximately 1.55 mm above the seated position.
2. At the rear wall, lower the board onto the rails, then release both tabs.
   Check that the 2 toes return over the board and that the board is behind
   the front stops.
3. For removal, pull the tabs out and lift the board above the front stops
   before sliding it forward.

The back wall takes inward wire insertion force. The 2 ribs between cleared
lead paths support the PCB under the terminal during screw tightening.
The ramps at the front of those ribs carry outward load into the floor.
The clips limit upward travel so the PCB stays behind the ramps. The flexures
are 1.53 mm at the stem, thicken into the root, and flex within the layer plane.

## Rebuild

Run from the device’s `enclosure/` directory.

```sh
openscad --backend CGAL --export-format binstl -o slide-in-shell.stl enclosure.scad
```

## Verification

OpenSCAD 2025.10.21 generated 3 closed, consistently oriented meshes.
The rear-face-down meshes meet the 45° overhang target. The fit check used
fresh KiCad 10.0.3 mesh exports at board centres 101.605 × 52.15 mm,
99.95 × 97.40 mm and 58.50 × 60.05 mm respectively. Conservative mesh bounds
clear the ribs and the seated clips with ±0.12 mm sideways drift and up to
0.32 mm rearward play. The lowest modelled pin is at least 0.54 mm above
the floor with the board seated. The roof gap over the tallest component
is at least 0.61 mm during loading. The front stops are 1.16 mm high.

These are CAD fit and print geometry checks. Test samples in the intended
print material for clip operation, terminal screw access and retention while
tucking a fully populated wire bundle into the box. Repeat the retention
check after warming the assembled device. The 8 W and 18 W ports have a
4 mm circular width. The relay uses a 3 mm width to fit its closer screw pitch.
