# 8 W LED driver enclosure

Use the [two-piece rear-loading enclosure](rear-load/README.md) for the
27 × 28 mm PCB with square corners. Print the shell and rear cap as a matching pair.

## Earlier slide-and-drop versions

These versions fit the earlier 27 mm deep PCB.

| Version | Hold-down | Print file |
| --- | --- | --- |
| PCB edge | Two clips overlap the PCB beside the terminal block. | [slide-in-shell.stl](slide-in-shell.stl) |
| Connector step | The flipped clip arms mount to raised sidewall seats. Wide, square-edged toes overlap the molded rear shoulder on the terminal block. | [connector-step-shell.stl](connector-step-shell.stl) |

Both shells have a fixed PCB-shaped pocket with a 1.60 mm rim that comes level with
the PCB top. The rim is open
at the centre of the mouth for the connector and its pins. The chamfered
corners of the rim take pull-out load after the board seats. The connector-step
version has a closer fit at the front chamfers so the connector shoulder stays
under the hooks when the PCB moves forward. The shoulder dimensions come from
the DB126V six-position STEP model used by the 18 W board, shortened by one
5 mm pitch and aligned to the 8 W pin row.

Feed the square rear edge of the populated PCB in first, keeping the board
level about 1.75 mm above its seated position. On the PCB-edge version, slide
to the rear stop and press the board into the pocket until both clips return
inward.

On the connector-step version, hold both tabs outward. Lower the rear edge
first just before it reaches the small lip behind J1. Push the board back
under the lip, then lower the connector end into the pocket and release the
tabs. Reverse these movements for removal. On the PCB-edge version, spread
the tabs, lift the board above the rim, and slide it out.

Both versions are 20.19 mm tall with a 1.35 mm floor and roof. The PCB
underside sits 2.60 mm above the floor, leaving 0.39 mm below the measured
2.21 mm pins. Print rear-face-down using the supplied
orientation. Rebuild from [enclosure.scad](enclosure.scad) with OpenSCAD.

```sh
openscad --backend CGAL --export-format binstl -o slide-in-shell.stl enclosure.scad
openscad --backend CGAL --export-format binstl -D 'retainer="connector"' -o connector-step-shell.stl enclosure.scad
```

For these earlier shells use the [short label](label-27mm.svg) at actual size
(26.5 × 19.5 mm). Face the terminal marks toward the wire entries.

[Shared enclosure guide](../../../shared/junction-box-enclosures/README.md)
