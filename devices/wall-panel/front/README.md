# Wall-panel touch PCB

Order the 80 × 80 mm touch PCB as 2-layer FR-4 with a nominal finished thickness of 0.8 mm. Mount the two Hanxia `HX PM2.54-1x10P TP H8.5-ZQ` surface-mount sockets (`C48641757`) on `F.Cu` facing the main PCB, with pin 1 of both sockets toward the top of the enclosure. The sockets mate to the 2.54 mm through-hole pin headers on the main board. All sensing copper is on `F.Cu` and the room-facing `B.Cu` is empty. The electrodes spread out past the ends of the sockets and extend to within 0.75 mm of the board edges. The active height is 78.5 mm. The `TP` symbols in the schematic represent the etched electrodes.

| Column from the room | Header pair | Electrodes top to bottom | CY8CMBR3116 channels top to bottom |
| --- | --- | --- | --- |
| 1, outer left | Front U1 ↔ main U5 | CS0, CS2, CS4, CS6 | 8, 6, 4, 1 |
| 2, inner left | Front U1 ↔ main U5 | CS1, CS3, CS5, CS7 | 7, 5, 0, 2 |
| 3, inner right | Front U2 ↔ main U4 | CS8, CS10, CS12, CS14 | 9, 11, 13, 15 |
| 4, outer right | Front U2 ↔ main U4 | CS9, CS11, CS13, CS15 | 10, 12, 14, 3 |

Pins 1 and 3 share `CS1` on front U1 and `CS9` on front U2. Pins 8 and 10 share `CS6` on front U1 and `CS14` on front U2. Pair this front PCB with the main board fitted with male headers and the matching [guide frame](../enclosure/README.md).

The CY8CMBR3116 reads all 16 electrodes as independent button channels and leaves position calculation to the host. In host firmware, enable all channels and disable flanking-sensor suppression (`FSS_EN`). Start polling on the touch interrupt. While a finger is down, read the difference counts about every 20–30 ms, keeping only samples with matching sync counters. The interrupt alone can miss motion within a region where button states stay the same. [Infineon register reference](https://www.infineon.com/assets/row/public/documents/30/57/infineon-cy8cmbr3xxx-capsense-express-controllers-registers-trm-additionaltechnicalinformation-en.pdf)

For each column, calibrate the segment gains and noise thresholds, then interpolate between the strongest pair of adjacent electrodes. Use the resulting Y position for a slider, assign a stationary touch to a virtual button on release, or use signed Y travel for an up or down swipe. For a whole-panel button, combine touch activity from all 16 electrodes. Track one finger per column in slider mode. Check adjacent-column crosstalk and multiple touches on the assembled panel.

Verify touch detection and interpolation through the assembled 0.8 mm PCB and 2.0 mm faceplate with no air gap. The resulting dielectric stack is thicker than Infineon’s 2 mm plastic-overlay guideline for native sliders. Measure channel parasitic capacitance and signal-to-noise ratio on the prototype. [Infineon CapSense design guide](https://www.infineon.com/assets/row/public/documents/30/42/infineon-an90071-cy8cmbr3xxx-capsenser-design-guide-applicationnotes-en.pdf)
