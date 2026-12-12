# 4-channel contact input enclosure

The default print is the [two-piece rear-loading enclosure](rear-load/README.md).

The current 30.05 × 30.05 mm PCB has square corners at the wire entries. The PCB fits the same rear-loading enclosure.

## Earlier slide-in version

[enclosure.scad](enclosure.scad) adapts the shared slide-in shell to the earlier
30.05 × 30.05 mm PCB with the inboard J1 header and two 2.00 mm, 45° corner
chamfers at the wire-entry end. The
[print-ready STL](slide-in-shell.stl) is oriented rear-face-down. The installed
shell is 35.55 × 33.92 × 18.74 mm, including the release tabs.

Use flame-retardant polycarbonate (PC-FR) rated UL 94 V-0 at 1.5 mm and HDT
of at least 100 °C. Print and check the case in the intended material before
installation. Confirm the clips release without cracking and retain the board
after repeated use and warming.

## Assembly

1. Hold the two side release tabs outward until their toes clear the board.
   Slide the board in rear-edge first, about 0.8 mm above its seated position.
2. Guide the rear-left corner under the rear keeper and lower the board onto
   the rails. Release both tabs. Check that the side toes returned and that
   the front edge is behind both stops.
3. For removal, hold the tabs outward and lift the board enough to clear
   the front stops. Slide it out toward the wire entries.

Print the [terminal label](label.svg) at actual size, 29 × 23 mm, on thin matte
stock. Apply it in the label pocket with the pin marks facing the wire
entries. From pin 1 to pin 8 the marks read +24 V, 0 V, DATA, COM, IN1, IN2,
IN3 and IN4. The rear-right vent should remain open when U1 is fitted.

## CAD fit check

The seated model uses the PCB centre at KiCad (127.975, 70.700) with the wire
entries at the negative Y end of the shell. The check used a KiCad 10.0.3
mesh export with all 61 component models from the routed board.

- The eight screwdriver openings align to the 3.50 mm U4 screw row. The
  label pocket floor is at Z = 18.40 mm.
- The lowest modelled terminal pin is 0.545 mm above the floor. The tallest
  component is 2.255 mm below the roof when seated. The U4 leads retain at
  least 0.345 mm lateral clearance to the support ribs with ±0.12 mm board
  drift.
- The left rib is relieved under the seated J1 leads. The lowest modelled
  tail clears that relief by 0.445 mm. The front stops still support the
  terminal side of the board.
- The chamfers leave the flat wire-entry edge engaged with both front stops.
  At least 28.05 mm of each PCB side length remains above its seat rail.
- Both side toes and the rear keeper sit in the three PCB hold-down rule
  areas with ±0.12 mm sideways drift and up to 0.32 mm rear play.
- The seated component meshes and sampled insertion positions at 0.80 mm of
  lift clear the shell in CAD. OpenSCAD CGAL exported a single watertight solid.

This is a CAD fit check. A physical PC-FR print, soldered board fit,
screwdriver access and wire insertion under load remain to be tested.

## Rebuild

Run from this directory.

```sh
openscad --backend CGAL --export-format binstl -o slide-in-shell.stl enclosure.scad
```

OpenSCAD's `-D 'output="seated"'` option exports the assembly orientation.
