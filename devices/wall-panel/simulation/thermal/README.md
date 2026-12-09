# Wall panel: room-sensor thermal and humidity model

How well do the T/RH sensor (U1, GXHT30C) and the CO2 sensor (U3, STCC4) measure the room, given the panel's
geometry and its own heat? This is a 3D finite-volume model built from the KiCad boards and the enclosure files.
The case is a panel on an **inner wall, in still room air**.

**Current layout** (results in this folder): `wall-panel.kicad_pcb` saved 23 Nov 2026 22:40 (md5 `d84111d7…`),
`front/front.kicad_pcb` (md5 `6878959b…`), `enclosure/dimensions.scad` and `wall-panel-enclosure.scad` saved 22:46.
Sensor chamber bottom right (`sensor_landing_center = pcb_xy(115.80, 101.75)`), an open 8.5 × 9.1 mm port from the
front PCB down to the main PCB, vents in the lower-right grooves, U7 in the top-left corner. No slot around the
sensor area. The earlier layout (chamber bottom left, solid top, narrow throat) and the design studies are in `rev1/`.

![Cutaway](render_cutaway.png)

## Results, current layout

| What | Result | Earlier layout (`rev1/`) |
|---|---|---|
| Average dissipation on the panel (24 V bus, 1.72 mA on 5 V) | **44 mW**: U7 25.6, MCU 5.5, R38 and R39 3.0 each, touch controller 3.0, R10 2.3, D2 1.2, R11 1.0 | same |
| T/RH sensor self-heating offset | **+0.71 K** (from +0.55 to +1.03 K across the sensitivity cases) | +1.04 K |
| CO2 sensor | +0.85 K | +1.01 K |
| Hottest point (U7, now in a corner with little copper) | +6.4 K | +3.2 K |
| Faceplate, room side, mean | +0.27 K | +0.27 K |
| RH error if the offset is not corrected | **−2.1 %RH** at 50 %RH, 22 °C | −3.1 %RH |
| Room, wall and junction box all change by 1 K | 63 % after **13 min**, 90 % after **28 min** | 13.5 / 28 min |
| Only the room air changes by 1 K (wall not yet followed) | reading settles at **32 %** of the change | 34 % |
| Humidity step in the room, at the T/RH sensor | 63 % after **107 s**, 90 % after **244 s** | 71 / 159 s |

Where the 0.71 K offset at U1 comes from: U7 0.37 K, MCU 0.10, touch controller 0.07, R39 0.05, R38 0.05, R10 0.04,
D2 0.02, R11 0.02.

| Sensitivity case | U1 offset |
|---|---|
| Base (room 7.5, wall contact 10, junction box 6 W/m²K; radiation across internal gaps) | +0.71 K |
| Weak convection (5 / 5 / 3 W/m²K) | +1.03 K |
| Strong convection (10 / 20 / 10 W/m²K) | +0.55 K |
| No radiation across internal air gaps | +0.90 K |
| Poor heat path through the board-to-board headers | +0.87 K |

Slot around the sensor area (`variants4.py`, `variants4.json`): a routed slot outside the chamber-wall landing, with
a 2.5 mm bridge on the left side for the four sensor traces, gives **+0.57 K** (1 mm slot) or +0.53 K (2 mm slot)
instead of +0.71 K. The CO2 sensor goes from +0.85 to +0.67 K.

![Board](render_board.png)
![Section](render_section.png)
![Step responses](step_responses.png)
![Humidity](humidity_frames.png)

`humidity_spread.gif` / `.mp4` animate the humidity step.

## What it means

- **The new layout cuts the offset by a third (1.04 → 0.71 K).** Most of the gain comes from moving U7 away; its
  share at U1 fell from 0.65 to 0.37 K.
- **A slot around the sensor landing would take another 0.14 K off** at no cost at JLCPCB. Keep it outside the
  chamber wall so the chamber stays sealed from the box air.
- **Humidity is about 1.5 times slower than before (63 % at 107 s instead of 71 s)**, because the open-tube chamber
  holds about twice the air of the old chamber and throat. Still well under the time a room's humidity changes in.
- **Firmware still needs a correction of about 0.7 K**, scaled with the bus voltage (U7's share is
  (bus voltage − 5 V) × current) and RH recalculated at constant dew point. Calibrate in the lab against a reference
  sensor; the heat-transfer coefficients are uncertain by about ±30 %.
- **The 5 V current is still the strongest lever:** every mA on the 5 V rail dissipates about 24 mW in the panel.
  See the MCU sleep / stop cases in `rev1/` (variants 2).
- **Temperature is still mostly coupled to the wall** (only 32 % of a room-air-only change shows): fast room changes
  show partly until the wall follows. Outer-wall mounting was not simulated.

## Method

- Grid: 0.5 mm × 0.5 mm in plane over the 80 × 80 mm panel, 23 layers through the 22.5 mm stack (faceplate, front PCB,
  frame with grooves, rear-box space in front of the main PCB, main PCB, rear space, back plate); 311 000 cells.
- Copper: rasterised from both boards (zones, tracks, pads) at 0.1 mm and averaged into each cell as an in-plane
  conductivity; vias add vertical conductivity. Main board: 22 % top and 71 % bottom copper coverage; 15 % / 6 % under
  the chamber (the copper exclusion area).
- Materials: FR4 0.8 / 0.3 W/mK, copper 390, acrylic 0.19, printed PC 0.20 (treated as solid; infill would lower it),
  air 0.026 W/mK plus a radiation equivalent of 5 W/m²K across each gap.
- Boundaries: room side and panel edges 7.5 W/m²K (convection and radiation together); frame back against the wall
  10 W/m²K; rear box to the junction box 6 W/m²K, with the junction box at the wall temperature.
- Heat: each part's average dissipation spread over its pads on the main board.
- Transients: implicit Euler, time step growing from 1 s to 120 s, over 4 h.
- Humidity: water-vapour diffusion (2.5e-5 m²/s) in the vent air path only (vent grooves open at the panel edges,
  port, sensor chamber), with a concentration step at the open ends.
- Solver: conjugate gradient with Jacobi preconditioning (SciPy). Energy balance checked: the boundary heat flow
  equals the 44.4 mW input.
- Simplifications: groove taper, corner radii, the sound groove and the mounting-slot padding are not modelled; the
  rear box is treated as sealed (the cable opening and joint leakage are ignored).

## Not modelled

- Air movement inside the enclosure. Natural convection in these mm-scale gaps is weak, so leaving it out makes the
  result slightly pessimistic.
- Moisture taken up and released by the plastics and FR4. This would slow the humidity response somewhat.
- The sensors' own response times (GXHT30C about 8 s).
- The wall's own thermal lag, and outer-wall or draughty mounting.
- Grid convergence was not checked separately. The sensitivity cases are larger than the likely grid error.

## Files and rerun

```
python3 run_thermal.py ../../wall-panel.kicad_pcb ../../front/front.kicad_pcb . rev2     # about 8 min
python3 plot_thermal.py .                                                                # charts
python3 render_thermal.py ../../wall-panel.kicad_pcb ../../front/front.kicad_pcb .       # renders, animation
python3 variants4.py ../../wall-panel.kicad_pcb ../../front/front.kicad_pcb .            # slot variants
```

`wallthermal.py` contains the geometry (`use_geometry('rev1' | 'rev2')`), materials and matrix assembly, and uses
`../scripts/kisch.py` to read the KiCad files. Results are in `thermal_results.json`; `fields.npz` (the 3D fields,
needed by the plot scripts) is git-ignored. `variants.py`, `variants2.py` and `variants3.py` are the design studies
on the earlier layout (rev1 geometry; run them against the board of 23 Nov 19:09, md5 `c0956b33…`); their results
are in `rev1/`. Needs numpy, scipy, matplotlib and imageio (ffmpeg for the mp4).
