# Dumb Devices wall-panel enclosure

Open `wall-panel-enclosure.scad` in OpenSCAD. The default view shows the frame and rear box in their assembled positions. `show_front_stack` adds the removable front touch PCB and faceplate as preview geometry. The editable dimensions are in `dimensions.scad`.

`front-frame.stl` and `rear-box.stl` are the rigid enclosure parts. `frame-print` puts the outer face of the frame on the bed. `rear-print` puts the back of the box on the bed. Select the corresponding part in OpenSCAD, render, and export STL after changing dimensions.

Use the frame and rear-box exports from this revision together. Both use rigid filament. In the supplied frame print orientation, the groove floors bridge over the openings. The straight grooves are 7 mm wide at the floor and flare toward the front. Check the bridges at the crossings and clear any strands from the grooves before fitting the front PCB.

Print the [13.5 × 9 mm wiring label](label.svg) at actual size (100%) on thin stock. Fit it in the 0.24 mm-deep inset just below the screw-access holes. The pin names line up with the holes from the room side. Bridge across the short side of the inset, approximately 10 mm, in the supplied print orientation. Check that the bridge leaves a flat label seat and that the removable front seats fully.

The four wall-mount slots are 3.4 mm wide on a 60 mm pitch. They allow ±9.5° of adjustment and have 90° countersinks for M3 screws.

## Fitting the PCB

- The frame retains the IEC 80 × 80 mm face, curved wall-mount slots, and 38.6 mm socket spacing. It clamps the 42.2 × 42.2 mm main PCB against four rear supports at the corner reliefs.
- On the main PCB, `F.Fab` shows the four front clamp contact faces, `B.Fab` shows the rear support bases, and `User.Drawings` shows the front screw sleeves and pilot bores. Front-side placement keepouts reserve 0.50 mm around the clamps for component bodies and pads.
- Each of the four 8.9 mm-wide rear supports bears against about 19 mm² of the PCB back. The Ø4.5 mm front sleeves pass through the corner reliefs with at least 1.0 mm nominal clearance to the PCB. Seat the board on all four supports before tightening the screws.
- The rear box has 1.6 mm side walls and a 1.2 mm back plate. It is 46.0 mm across its flats, with a 42.8 mm internal span and 0.3 mm nominal clearance per side to the PCB. The frame's outer locating rails have 0.4 mm clearance per side to the shell and span 49.2 mm outside across the flats. Check the wall opening against the shell and any part of the rails that enters it.
- Assemble the rear box with four fully threaded countersunk universal screws, 2 × 6–12 mm. Choose heads that fit the Ø4.5 × 1.5 mm recesses. The Ø1.7 mm pilot starts 1.2 mm below the head seat. A 6 mm screw enters it by 4.8 mm, and a 12 mm screw leaves 2.4 mm before the blind bottom. Confirm the heads seat and the threads grip on the test print.
- The three Ø3.0 mm front bores align with the top-mounted U6 screws at 3.5 mm pitch. The 12.8 × 8.9 mm rear recess and stepped collar clear the modeled 1 mm envelope around the housing. The nearest components, D5 and D9, are about 1.10 mm away. The north rear wall is 1.11 mm away. Lift off the front touch PCB and faceplate for screwdriver access.
- The 11 × 5 mm north-wall opening is centred 3.25 mm above the component side of the PCB, in line with the three U6 wire entries. Feed the insulated wires through the opening and check the bend and insertion clearance before closing the case.

## Fitting the removable front

- The 3.0 × 26.4 mm guide openings leave 0.25 mm nominal clearance per side and end around the 2.5 × 25.9 mm Hanxia C48641757 socket housings. At maximum housing size, a centred socket has 0.175 mm per long side and 0.10 mm per end before print and assembly tolerances. The tapered entrance starts at a 6.4 × 28 mm recess, 0.65 mm deep, for each socket's surface-mount feet and solder joints.
- Behind the frame, 1.5 mm guide walls run along the inner sides and ends. The rear box surrounds the outboard sides. On the main PCB side, the guides overlap the XFCN male header housings by 0.8 mm nominally. A 0.4 mm lead-in helps locate the board during insertion. The guide tips stop 1.7 mm from the PCB. Seat both headers into their guides evenly before fitting the rear box.
- At the 11.9 mm board-to-board gap, the XFCN C492409 pins have 5.6 mm nominal insertion and 0.5 mm clearance between the connector housings. The connector tolerances give 5.05–6.15 mm of insertion and 0.15–0.85 mm of housing clearance at that fixed gap. On the first build, measure the board gap and check that both sockets enter the guides before touching the pins. Press and withdraw the front evenly. Check that the front sits flat, the housings clear each other, and every contact connects after repeated mating. [Socket drawing](https://datasheet.lcsc.com/datasheet/pdf/a1ee9fa663a338a0ab0604b01891a7bb.pdf?productCode=C48641757) · [Pin header drawing](https://datasheet.lcsc.com/datasheet/pdf/3b85a1cdf6ed945f2e278f00c1e42442.pdf?productCode=C492409)

## Air and sound paths

- The 1.5 mm rigid sensor wall meets the PCB on its 2.5 mm landing at the nominal hard-stop height. Check that the printed contact face is flat and the clamping surfaces seat without bowing the PCB. The rear case overlaps a stepped inner collar to reduce drafts around the joint. The rigid contact surfaces and cable opening allow some leakage in practice.
- The lower-right IEC grooves connect the right and bottom room openings to both sensors. The shared port spans the chamber's full 8.5 × 9.1 mm interior. Its 0.6 mm corner radii leave 77.0 mm² of open area. The port opens directly into the horizontal groove, and both edge openings retain their original profile.
- Six Ø2.2 mm holes connect the electronics cavity to the room-facing grooves. Three enter the lower electronics groove on the buzzer side and three enter the top groove, 37.6 mm higher. Each group has 11.4 mm² of nominal hole area. The front PCB covers the grooves and air moves to the openings at the edges of the frame. The dedicated holes let this path operate with the sockets fully seated.
- Air from behind the main PCB reaches the vented cavity through the nominal 0.3 mm board-edge clearance at the top and bottom flats. Print and PCB tolerances set the actual clearance.
- A 2.5 mm land below the right socket and a 5.6 mm divider beside the sound groove isolate the sensor corner. The three U6 screw bores have at least 1.8 mm of solid padding toward the grooves, and the four wall-mount slots have 3.5 mm. The upper groove widens gradually around the U6 screw bank. The grooves are 1.1 mm deep with a 1.3 mm floor away from the vent holes. Clear the holes and grooves after printing and keep the edge openings free of trim. Check fit, air paths and sensor readings on the assembled prototype.
- The Ø3.5 mm sound hole above BUZZER1 joins the lower-left electronics groove. Check buzzer audibility with the front installed.
- The PCB’s `Sensor thermal copper exclusion` rule area keeps both copper pours out of the pocket and landing. Keep sensor power, ground, and I²C traces narrow through this area. The PCB floor is continuous beneath the sensor cavity. Keep vias under the rigid wall or outside it, with their annuli and holes clear of the cavity.

The model uses the PCB socket midpoint at `(108.2, 87.24)` mm as its XY origin. In the exported assembly, `X = 108.2 − PCB X`, `Y = 87.24 − PCB Y`, and main PCB top copper is at Z = 10.7 mm. The room is on the negative Z side, so the terminal and sensor appear at their matching positions when viewed from the room. The front stack uses a 0.8 mm touch PCB and a 2.0 mm faceplate. The assembled depth from the faceplate to the back of the rear box is 22.5 mm nominal.

Derived from the IEC wall-panel `plastic2.scad` enclosure, copyright Peter Isza, 2025. The adapted enclosure is licensed under CERN-OHL-P-2.0. [License text](LICENSE-CERN-OHL-P-2.0.txt) · [U6 manufacturer drawing](https://atta.szlcsc.com/upload/public/pdf/source/20220704/B55982FCD9888484FA773053F2EF7F79.pdf)
