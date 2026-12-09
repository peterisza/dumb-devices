# Dumb Devices radar presence sensor enclosure

The front is a flat **Ø80 × 2.0 mm acrylic disc** bonded to a printed carrier. Two hooks turn behind ramps in the base. The ramps draw the carrier against the recessed seat and finish on a flat section at the rotation stop. The printed parts take the clamping load.

The face projects **4.65 mm** when the flange bears on the finished wall. The bucket extends **14.6 mm** behind the mounting plane, for **19.25 mm** nominal overall depth. The acrylic overhangs the flange by 5 mm all around. Surface mounting leaves a shadow gap under the face. The prepared flush recess conceals the flange from grazing views.

The bucket fits the **49.0 × 35.0 mm PCB**. The north wall has a 12.0 × 5.4 mm cable slot aligned with the screw terminal.

![Exploded enclosure with acrylic face, carrier, PCB and wall base](https://www.dumbdevices.hu/assets/spec/devices/presence-sensor-exploded.png)

## Parts

| File | Function |
| --- | --- |
| [faceplate-cut-outline.dxf](faceplate-cut-outline.dxf) | Laser-cut one Ø80 mm disc from 2.0 mm clear acrylic for reverse printing or translucent white acrylic for a plain face. The DXF contains a single round perimeter. |
| [faceplate.step](faceplate.step) | Flat Ø80 × 2.0 mm solid for assembly reference. |
| [wall-base.stl](wall-base.stl) | Ø70 mm flange with four countersunk slots on 60 mm centres, two diagonal bayonet tracks, two flat 7 mm-wide PCB toes and a sideways-release tab. Check for a clear Ø58 mm wall-box opening. |
| [label.svg](label.svg) | Print at actual size, 36 × 20 mm, and apply to the outside back of the base. |
| [front-cover.stl](front-cover.stl) | Hidden bayonet carrier with two identical, opposite hooks, 2.2 mm radial lug necks with curved roots, 2.8 mm axial heads, a 1.6 mm internal web and a light passage tapering from Ø10 mm to Ø4 mm. |

![Wall base with four countersunk slots and a continuous seat over the PCB latch](wall-base.png)

Each bayonet stop has a solid backing that tapers into the bucket wall at 45°. The fixed end of the PCB latch joins the carrier seat directly.

![Rear view showing the tapered stop beside the cable opening and the PCB latch](wall-base-rear.png)

Use either opposite pair of slots, or all four. Fit 90° countersunk M3 screws with heads at most Ø5.6 mm, flush with or below the flange. All four slots are 3.4 mm wide, with 60 mm between opposite centres and ±6° of adjustment.

The diagonal hooks turn between the box bosses. The CAD fit check used Ø6.4 mm side bosses and Ø12 mm top and bottom bosses, flush with the mounting plane. The carrier seat bridges both bucket flats. Its underside is recessed over the larger bosses, leaving 0.55 mm locally between the mounting plane and the carrier. The latch moves beneath the seat.

![The two opposite hooks enter between the screws and turn clockwise behind the flange](bayonet-fit.png)

## Assembly

Before mounting, centre the label between the four engraved corners with the BUS strip toward the cable slot. With the slot at the top, the terminals read **+24 V, 0 V, DATA** from the back and **DATA, 0 V, +24 V** from the room. The diagram beside the radar shows the room view.

![Room-side terminal diagram and exterior label](label-placement.png)

1. Feed the bus wires through the upper-left slot as viewed from the room, then mount the base flat against the mounting surface.
2. Connect the wires. Tilt the PCB about 24° with the north edge toward the room. Angle a small flat plastic tool under the north rim and press the sloping face of the latch outwards. Slide the south edge under the two toes as you lower the PCB onto its ledge, then let the lip return over the board. For removal, hold the tab outward while lifting the north edge of the board.
3. Use the matching diagonal carrier and base together. Align the two grip notches with the rim marks, insert either hook into either opening and turn clockwise up to 15° as viewed from the room. The last few degrees should feel snug. Use the two edge notches to turn it back and lift it out. Clear any remaining support if it binds.
4. Centre the carrier on the acrylic. Use two **28 × 8 mm** strips of **0.5 mm acrylic foam tape** horizontally, centred 16.5 mm above and below the light opening with the carrier in its locked orientation. This leaves the sensor and antenna areas clear. On printed acrylic, leave a centred Ø12 mm clear window in both the artwork and white backing. Align any artwork with the locked position.
5. Insert and turn clockwise until snug. To remove, turn counterclockwise to the entry position and lift straight out. The carrier sits 0.20 mm above the rim, leaving a nominal 0.70 mm gap under the acrylic.

For a **flush round installation**, use a finished Ø82 mm recess with the mounting plane about 4.65 mm behind the wall. Set the final depth using the actual sheet and adhesive stack. The flange bears on the recessed mounting plane. The 1 mm nominal radial clearance allows rotation. A removable low-tack tape tab can pull the unlocked disc out of the recess.

## CAD and prototype checks

Open [radar-presence-enclosure.scad](radar-presence-enclosure.scad) and edit [dimensions.scad](dimensions.scad). Use `bayonet-entry` to see the entry position and `latch-release` to see the flexed tab with the PCB in place. Select `wall-base-print` and `front-cover-print` for the printed parts. Use `faceplate-2d` for the acrylic cut profile. The `square` option models an 80 × 80 mm face for surface mounting with the same printed parts.

For FDM, print the base with its rear floor flat on the bed, as oriented in the STL. The PCB tab has a 1.6 mm thick, 6.2 mm tall beam that flexes sideways in the print plane, a flared root with a fixed gusset and a 4.6 mm-wide jaw. The jaw overlaps the PCB by 1.5 mm nominally and at least 1.1 mm with the full 0.4 mm north–south tray play. The pad moves about 2.75 mm to release the board.

Pull support out sideways through the open side of the bucket. Clear the 1.35 mm gap between the arm and the carrier seat and the 1.8 mm gap between the arm and the PCB shelf. Clear both tracks from the outside and the fixed PCB toes from inside the bucket. Remove any support beneath the carrier hooks. Print the hooks and PCB tab solid.

With each hook centred in its opening, there is 0.86 mm of clearance on each side at the tip and 0.75 mm radially beyond it. The tracks start with 0.35 mm axial clearance. The ramp starts 11° before the stop and ends 4° before it. The final flat has 0.08 mm nominal interference. Adjust `bayonet_take_up` in the base to tune the fit. Check turning force, retention after repeated cycles, adhesion to the finished acrylic and sensor performance on the assembled unit.
