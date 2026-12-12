# 8 W LED driver rear-loading enclosure

Print [shell.stl](shell.stl) and [cap.stl](cap.stl) with supports off.
Use the supplied orientations. The shell's **wire-entry face** goes on the
bed. Print the cap **U-side down**, with the backplate edge, both arms,
and the roof tongue flat on the bed. Use the matching shell and cap STLs
for the 27 × 28 mm PCB with square corners. The extra 1 mm is at the rear.
The latch windows and cap differ from those of the 27 × 27 mm prototype.

## Assembly

1. Slide the PCB in flat from the rear, terminal block first, until it
   reaches the front stops.
2. Push the cap straight into the rear opening until both diamond buttons
   click into the side windows. The cap's horizontal rail slides over the
   rear edge of the PCB.
3. For removal, squeeze both diamond buttons inward and use the notch under
   the backplate to pull the cap out. Slide the PCB out.

Pushing a wire into the terminal block transfers rearward load through the
PCB into the cap's two broad backstops, then through the diamond buttons
into the shell walls. A continuous ledge molded into the front face stops
forward movement when pulling the wires. The rail limits rear PCB lift,
with a tongue under the shell roof to brace the cap vertically.

## Dimensions and fit

- Assembled envelope including the buttons is 31.50 × 32.15 × 17.45 mm.
  The shell is 31.00 mm wide, with 1.65 mm sidewalls and about 0.35 mm
  clearance at each edge of the centred PCB. The spring arms run above
  the PCB edges.
- The 2.10 mm backplate seats inside the rear opening with its outer face
  recessed 0.35 mm and nominal clearance of 0.22 mm per side.
  The rail ends limit how far it can be pushed in.
- The 1.10 mm front wall has five 3.60 mm wire entries on 5 mm centres.
  Their centres are 3.90 mm above the PCB underside, matching the 18 W
  terminal's wire-entry height.
  A 0.20 mm contact strip above the wire entries supports the terminal face
  when the PCB is pushed forward. The terminal screw access ports are on the roof.
- The roof has a 27 × 21.3 mm sticker recess behind the screw ports.
  The recess is 0.30 mm deep with 1.20 mm corner radii at its floor.
  The roof is 1.20 mm thick and 0.90 mm thick under the recess.
  Print the [label](../label.svg) at actual size (26.5 × 20.8 mm).
  Centre it with the terminal marks facing the screws. Its edges sit 0.25 mm
  inside the recess on all sides. The recess ends 1.35 mm from the rear edge
  of the shell, leaving 1.60 mm from the label to that edge.
- Each arm extends 18.15 mm from the inside of the cap and has a 1.70 mm
  thick beam, a flared root, and a diamond button. The leading edge cams
  the arm inward during insertion. The full-depth rear flank catches the
  shell window, and the button stands 0.25 mm proud of the shell.
- The cap's upper edge sits 0.40 mm below the underside of the shell roof.
- The spring beams start 3.65 mm above the PCB top and the bottom tips of
  the buttons start 3.50 mm above it. The 3.10 mm fitted height allowance
  for F2 includes the [2.94 mm maximum fuse height](https://www.littelfuse.com/assetdocs/fuse-452-and-454-datasheet?assetguid=8c87aa93-80a7-4ea8-8749-a19ba03901c2#page=4)
  and 0.16 mm for solder and seating.
- PCB underside clearance is 2.30 mm above the 1.35 mm floor. Five
  0.45 mm deep grooves give 2.75 mm of pin clearance along the insertion
  path, leaving 0.54 mm below the measured 2.21 mm terminal pins.
- A 2.50 mm wide rail fits behind crystal Y1, clear of header J1. It sits
  0.24 mm above the nominal PCB top and overlaps the rear edge by 0.70 mm.
  The rail retains 0.15 mm of overlap after allowing 0.42 mm of latch
  travel and 0.13 mm at the front stop. No side hold-down lands are required.
- The board can move 0.14 mm toward the cap before hitting the rear stops.
  At those stops the rail clears Y1's courtyard envelope by 0.215 mm and
  its pads by 0.46 mm. The nominal J1 body sits 0.48 mm from the PCB edge
  and 0.74 mm from the backplate.
- The five-position DB126V STEP model places the top of the connector
  about 0.10 mm below the roof and the pin tips about 0.45 mm above the
  bottoms of the grooves.

## Checks

Both print meshes are closed single solids with no off-bed downward
faces steeper than 45° from vertical. CuraEngine sliced both without
supports at 0.20 mm layer height. The CAD check swept the PCB and cap
along the insertion direction with up to 0.34 mm of lateral PCB drift
and 0.22 mm of opposing cap travel. It used component envelopes and
checked the arms both relaxed and displaced inward 2.85 mm at the buttons.

On the first print, verify that the populated board reaches the front
stops without rubbing, both buttons latch and release, and the rail
passes over bare laminate behind Y1. Check screw access and wire insertion and
pull on the installed wires. Reject any fit that lifts the PCB out of
its stops or unlatches the cap.

## Rebuild

```sh
openscad --backend CGAL --export-format binstl -o shell.stl enclosure.scad
openscad --backend CGAL --export-format binstl -D 'part="cap"' -o cap.stl enclosure.scad
```

Set `part="assembly"` to preview both parts in their assembled orientation.
