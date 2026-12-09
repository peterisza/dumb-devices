# 8 W LED driver rear-loading enclosure

Print [shell.stl](shell.stl) and [cap.stl](cap.stl) with supports off.
Use the supplied orientations. The shell's **wire-entry face** goes on the
bed. Print the cap **U-side down**, with the backplate edge, both arms,
and the roof tongue flat on the bed. Use the matching shell and cap STLs.

## Assembly

1. Slide the PCB in flat from the rear, terminal block first, until it
   reaches the front stops.
2. Push the cap straight into the rear opening until both diamond buttons
   click into the side windows. The cap's rigid pads slide over the PCB
   beside J1.
3. For removal, squeeze both diamond buttons inward and use the notch under
   the backplate to pull the cap out. Slide the PCB out.

Pushing a wire into the terminal block transfers rearward load through the
PCB into the cap's two broad backstops, then through the diamond buttons
into the shell walls. A continuous ledge molded into the front face stops
forward movement when pulling the wires. The cap pads limit rear PCB lift,
with a tongue under the shell roof to brace the cap vertically.

## Dimensions and fit

- Assembled envelope including the buttons is 31.50 × 31.15 × 17.75 mm.
  The shell is 31.00 mm wide, with 1.65 mm sidewalls and 0.345 mm nominal
  clearance at each edge of the centred PCB. The spring arms run above
  the PCB edges.
- The 2.10 mm backplate seats inside the rear opening with its outer face
  recessed 0.35 mm and nominal clearance of 0.22 mm per side.
  The rail ends limit how far it can be pushed in.
- The 1.10 mm front wall has five 3.60 mm wire entries on 5 mm centres.
  Their centres are 3.90 mm above the PCB underside, matching the 18 W
  terminal's wire-entry height.
  The terminal screw access ports are on the roof.
- The roof has a 27 × 20 mm sticker recess behind the screw ports.
  The recess is 0.30 mm deep with 1.20 mm corner radii at its floor.
  Print the [label](../label.svg) at actual size (26.5 × 19.5 mm).
- Each arm extends 18.15 mm from the inside of the cap and has a 1.70 mm
  thick beam, a flared root, and a diamond button. The leading edge cams
  the arm inward during insertion. The full-depth rear flank catches the
  shell window, and the button stands 0.25 mm proud of the shell.
- The cap's upper edge sits 0.55 mm below the underside of the shell roof.
- PCB underside clearance is 2.30 mm above the 1.35 mm floor. Five
  0.15 mm-deep tracks leave 0.24 mm below the measured 2.21 mm terminal
  pins along their insertion path.
- The two cap pads have 0.24 mm nominal clearance above the PCB and overlap
  the rear edge by 0.62 mm and 0.55 mm.
- The five-position DB126V STEP model places the top of the connector
  about 0.25 mm below the roof and the pin tips about 0.15 mm above the
  bottoms of the tracks.

Both STLs are closed single solids. CAD interference checks used the current
PCB outline, KiCad component bounds, a conservative envelope from the
five-position terminal STEP model, and prescribed clip deflection. They
covered board seating, its straight insertion sweep, seated cap fit,
sampled cap insertion, and button release. The mesh check found no
downward faces steeper than 45 degrees from vertical. The load checks
verified contact at the backstops, the cap insertion stop, and both
latch windows.
The first print needs a physical fit, wire insertion, and wire-pull test.

## Rebuild

```sh
openscad --backend CGAL --export-format binstl -o shell.stl enclosure.scad
openscad --backend CGAL --export-format binstl -D 'part="cap"' -o cap.stl enclosure.scad
```

Set `part="assembly"` to preview both parts in their assembled orientation.
