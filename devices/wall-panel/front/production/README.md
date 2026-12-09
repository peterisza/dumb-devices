# Touch panel front manufacturing files

Hardware version 1 · Prototype evaluation

## Touch PCB

Order the 80 × 80 mm PCB as 2-layer FR-4 with a nominal finished thickness of 0.8 mm and white solder mask. The Gerber archive includes empty drill files because 0 drill holes is intentional; enter “No drill needed. Put tooling holes on break-away edge rails only — do not drill inside the board.” in the order notes. Assemble the top side using the included BOM and placement file. The populated side faces the base in the assembled panel. Pin 1 of each header faces the top of the enclosure.

JLCPCB lists green as its 0.8 mm Economic Assembly option. For a white assembled touch PCB, confirm the 0.8 mm configuration under Standard Assembly. [JLCPCB assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities)

## Acrylic faceplate

Laser-cut `faceplate-cut-outline.dxf` from 2 mm clear cast acrylic. The closed outline measures 80 × 80 mm. For a customized faceplate, export your print artwork from the front plate designer linked on the Touch panel front details page. Specify reverse printing on the back of the acrylic with an opaque white backing.
