# 18 W dual-white LED driver rear-loading enclosure

Print [shell.stl](shell.stl) and [cap.stl](cap.stl) as a pair.
If you have the earlier rear-loading shell, reprint just the cap.
See the [shared assembly and rebuild guide](../../../../shared/junction-box-enclosures/rear-load.md).
Earlier [slide-in files](../README.md) are available for reference.

- Assembled envelope including the buttons (width × depth × height): 34.70 × 35.65 × 18.70 mm.
- PCB underside to floor: 2.30 mm. Roof clearance above the measured 9.50 mm C2: 2.00 mm.
- The locally thickened roof leaves about 0.25 mm above the terminal block in CAD.
- A 12 mm wide rail on the cap fits behind J1 on both the original and
  revised 31 × 31 mm layouts. Its underside sits 0.24 mm above the nominal
  PCB top. The cap and front stops retain the board without a screw or
  side hold-downs.
- Sticker recess floor: 30.50 × 24.00 mm. Print the [label](../label.svg)
  at actual size (30 × 23.5 mm), with the terminal marks toward the wire entries.

## Fit check

Check the terminal block on each prototype before inserting the board.
The [DB126V family drawing](https://datasheet.lcsc.com/datasheet/pdf/24de7591554c0d2f68ba06232b334c85.pdf?productCode=C717432#page=1)
allows 3.80 ± 0.30 mm leads. A 4.10 mm lead can project 2.50 mm through
a 1.60 mm board, exceeding the 2.30 mm floor clearance. The terminal roof
is 12.05 mm above the PCB underside. The drawing's upper housing height
of 10.70 mm plus 1.60 mm of laminate also exceeds this limit. Check the
actual print, soldered tails and housing. Only use assemblies that clear
the floor and roof throughout insertion.

The CAD check with the nominal housing and 2.21 mm pin projection allowed
0.29 mm of sideways board movement. It swept the board and cap along the
insertion direction, checking the arms both relaxed and displaced 2.30 mm
inward at the buttons. The rail overlaps the rear edge by 0.68 mm. With
the cap pulled back 0.42 mm in its latch windows and the PCB pushed
forward 0.14 mm to the front stop, 0.12 mm of overlap remains in CAD.
With the PCB against the rear stops, the rail clears the 2.54 mm deep
J1 model by 0.21 mm.

On the first print, check retention with the PCB forward and the cap
pulled back. Reject a fit that lets the rear edge lift past the rail.
Check that the cap latches and releases freely, that the rail clears
J1 and that inserting and pulling wires leaves the PCB seated.
