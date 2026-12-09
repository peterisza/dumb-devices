# Presence sensor manufacturing files

Prototype evaluation

## Electronics

| PCB | Finished thickness | Assembly side |
| --- | --- | --- |
| 2-layer FR-4, 49.0 × 35.0 mm | 1.6 mm | Top |

- Upload [radar-presence-sensor.zip](radar-presence-sensor.zip) for PCB fabrication. Use [bom.csv](bom.csv) and [positions.csv](positions.csv) for assembly. The CPL contains 40 top-side placements. The IPC-D-356 netlist and reference list are for verification.
- U1 is the 20 × 20 mm Hi-Link HLK-LD2410S radar module with a 1 × 5, 2.54 mm through-hole header. The BOM uses the verified [JLCPCB part C39627308](https://jlcpcb.com/partdetail/HILINK-HLKLD2410S/C39627308). Check the supplier preview against the board's five plated holes and confirm the two boards are parallel with the antenna facing the acrylic. U1 pin 1 is nearest the cable-entry edge of the host PCB.
- Check the orientations of J1, U2, U3, U6, U7, the LED and the polarized diodes in the supplier preview. U6's wire entries face the enclosure's cable slot. Keep the ambient light sensor's optical window clear during assembly.

## Enclosure and faceplate

- Print the [wall base](../enclosure/wall-base.stl) and [bayonet carrier](../enclosure/front-cover.stl) in their supplied orientations. The [enclosure assembly guide](../enclosure/README.md) covers support removal, the twist lock, screws and PCB retention.
- Print the [36 × 20 mm label](../enclosure/label.svg) at actual size. Fit it between the corner marks on the outside back with the BUS strip toward the cable slot.
- Use the [Ø80 mm laser-cut outline](../enclosure/faceplate-cut-outline.dxf) for the 2 mm acrylic. Keep the central Ø12 mm light-sensor window transmissive and free of adhesive. Use a nonmetallic finish.

## Verification

KiCad 10.0.3 found zero PCB DRC errors, unconnected items or schematic-to-board mismatches. The PCB report includes 11 existing silkscreen and custom-footprint warnings. The schematic ERC reports 4 existing undriven-pin errors and 45 warnings. The JLCPCB assembly preview and physical prototype checks are pending.
