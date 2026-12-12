# Rear-loading back-box enclosures

Use the matching shell and cap for each PCB. The 27 × 28 mm 8 W LED driver
needs the deeper rear-loading shell. The 31 × 31 mm 18 W LED driver keeps
the previous rear-loading shell and uses the revised cap. Each enclosure has
a closed wire-entry face, a sticker recess and separate terminal screw holes.

Print the shell with its wire-entry face on the bed. Print the cap with its
U-shape on the bed, so the backplate edge, arms and roof tongue touch the
build plate. The supplied STL orientations are intended for printing without
supports.

The side windows add 0.42 mm at each diamond tip relative to the buttons.
The profile is constant through the wall.

1. Slide the PCB in flat, terminal block first, until it reaches the front
   stop.
2. Push the rear cap in until both diamond buttons latch. The pads under the
   cap hold the rear PCB edge down and the backstops carry wire insertion load.
3. To remove the PCB, use the release tool to press both buttons inward and
   pull the cap out using the notch at the bottom of the rear opening.

## Release tool

The same [release tool](release-tool.stl) fits the 8 W and 18 W LED drivers,
the contact relay and the four-channel contact input. Print it flat in PETG
with supports off. The ramps under the pads are part of the tool. Slip the
tool over the roof, line up the pads with the diamond buttons, and squeeze
until the jaws seat against the shell. Keep it squeezed while pulling the
cap out from the rear notch.

The editable model is [release-tool.scad](release-tool.scad). To rebuild it,
run this from `shared/junction-box-enclosures/`.

```sh
openscad --backend CGAL --export-format binstl -o release-tool.stl release-tool.scad
```

KiCad component envelopes were checked along the straight PCB feed and
sampled cap path, including ±0.29 mm sideways PCB drift. Both meshes per
device passed the watertightness and 45° overhang checks.

Check the first print with the populated PCB and the intended wire and
screwdriver. Exercise the cap and check pull-out retention before installation.

The 3.5 mm-pitch contact boxes have 2.5 mm-wide wire entries and 2.8 mm-wide
screw ports. This leaves 1.0 mm between wire entries and 0.7 mm between screw
ports.
The screw ports are sized for a 2.5 mm slotted terminal screwdriver with a
shaft up to 2.5 mm in diameter.

## Rebuild

Run from the device's `enclosure/rear-load/` directory.

```sh
openscad --backend CGAL --export-format binstl -o shell.stl enclosure.scad
openscad --backend CGAL --export-format binstl -D 'part="cap"' -o cap.stl enclosure.scad
```

Set `part="assembly"` for an assembled preview.
