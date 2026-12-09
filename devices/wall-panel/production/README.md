# Wall panel manufacturing files

Hardware version 1 · Prototype evaluation

## Electronics

Place two separate PCB orders. Each board folder contains its own Gerber ZIP, component BOM, and placement CPL.

| Folder | PCB | Nominal finished thickness | Assembly side |
| --- | --- | --- | --- |
| `main-pcb/` | 2-layer FR-4, 42.2 × 42.2 mm | 1.6 mm | Top |
| `touch-pcb/` | 2-layer FR-4, 80 × 80 mm | 0.8 mm | Top |

- Order the touch PCB with white solder mask. The touch PCB has no drilled holes (empty drill files are included in the Gerber archive). Enter “No drill needed. Put tooling holes on break-away edge rails only — do not drill inside the board.” in its order notes. Its populated side faces the main PCB in the assembled panel. The two headers face the same way, with pin 1 toward the top of the enclosure.
- JLCPCB lists green as its 0.8 mm Economic Assembly option. For a white assembled touch PCB, confirm the 0.8 mm configuration under Standard Assembly. [JLCPCB assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities)
- The main PCB BOM lists the optional U3 CO₂ sensor. Deselect U3 in the assembly order for the version without CO₂ sensing.
- Use no-clean flux and omit board washing for the main PCB. Keep the sensor openings clear. Check the main PCB’s polarized parts and connector orientations in the supplier’s assembly preview. The screw terminal’s wire entries face the enclosure’s cable opening.

## Enclosure and acrylic

- Print `enclosure-3d-print-front-frame.stl` and `enclosure-3d-print-rear-box.stl` in their supplied orientations. Clear the air grooves and check connector and screw fit on the prototype. Use four fully threaded low-head M2 screws, 6–12 mm long under the head. Prefer 6 mm. Each head must fit a Ø4.5 × 1.5 mm recess.
- The rear plate has 1.2 mm sections and the frame has 1.3 mm groove floors. IN3DTEC lists a PC-FR base-resin V-0 rating at 1.5 mm. Use the actual printed thicknesses when specifying the material and assessing flammability. [PC-FR material data](https://www.in3dtec.com/wp-content/uploads/2020/09/IN3DTEC-FR-PC-DATA-SHEET.pdf)
- Laser-cut `faceplate-cut-outline.dxf` from 2 mm clear cast acrylic. The closed outline is 80 × 80 mm in millimetres. For a customized faceplate, export the print artwork from the front plate designer linked on the wall panel’s details page. Specify reverse printing on the back of the acrylic with an opaque white backing.
