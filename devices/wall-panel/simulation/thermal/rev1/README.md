# Wall panel: room-sensor model, earlier layout (rev1) and design studies

This is the first run, on `wall-panel.kicad_pcb` of 23 Nov 2026 19:09 (md5 `c0956b33…`): chamber bottom left with a solid
top and an 8 × 2.1 mm throat. The current layout is in the folder above. Scripts are in the folder above; run them
with the `rev1` geometry and that board revision.

How well do the T/RH sensor (U1, GXHT30C) and the CO2 sensor (U3, STCC4) measure the room, given the panel's
geometry and its own heat? This is a 3D finite-volume model built from the KiCad boards and the enclosure
dimensions. The case is a panel on an **inner wall, in still room air**.

Generated 23 Nov 2026 from `wall-panel.kicad_pcb` and `front/front.kicad_pcb` (md5 `c0956b33…`, `6878959b…`) and
`enclosure/dimensions.scad`.

The results below describe the original lower-left chamber and the modeled variants. The current hardware puts U7
at the upper left and the sensor chamber at the lower right, with a wider room-air port. Its temperature offset and
humidity response still need verification. [Current enclosure](../../../enclosure/README.md)

![Cutaway](render_cutaway.png)

## Results

| What | Result |
|---|---|
| Average dissipation on the panel (24 V bus, 1.72 mA on 5 V) | **44 mW**: U7 regulator 25.6, MCU 5.5, R38 and R39 3.0 each, touch controller 3.0, R10 2.3, D2 1.2, R11 1.0 |
| T/RH sensor self-heating offset | **+1.04 K** (from +0.87 to +1.38 K across the sensitivity cases below) |
| Air in the sensor chamber | +1.00 K |
| CO2 sensor | +1.01 K |
| Hottest point (U7) | +3.2 K |
| Faceplate, room side, mean | +0.27 K, not noticeable to touch |
| RH error if the offset is not corrected | **−3.1 %RH** at 50 %RH, 22 °C |
| Room, wall and junction box all change by 1 K | 63 % after **13.5 min**, 90 % after **28 min** |
| Only the room air changes by 1 K (wall not yet followed) | reading settles at **34 %** of the change (63 % of that after 16 min) |
| Humidity step in the room, at the T/RH sensor | 63 % after **71 s**, 90 % after **159 s** (CO2 sensor: same 71 s) |

Where the 1.04 K offset at U1 comes from: U7 0.65 K, MCU 0.10, touch controller 0.08, R39 0.07, R38 0.06, R10 0.04,
D2 0.03, R11 0.02.

| Sensitivity case | U1 offset |
|---|---|
| Base (room 7.5, wall contact 10, junction box 6 W/m²K; radiation across internal gaps) | +1.04 K |
| Weak convection (5 / 5 / 3 W/m²K) | +1.38 K |
| Strong convection (10 / 20 / 10 W/m²K) | +0.87 K |
| No radiation across internal air gaps | +1.28 K |
| Poor heat path through the board-to-board headers | +1.23 K |

![Board](render_board.png)
![Section](render_section.png)
![Step responses](step_responses.png)
![Humidity](humidity_frames.png)

`humidity_spread.gif` / `.mp4` animate the humidity step.

## What it means

- **Self-heating needs a firmware correction of about 1 K.** It is steady, so it can be subtracted. Most of it comes
  from the regulator, whose loss is (bus voltage − 5 V) × current. At 20 V bus the U7 share falls by about a quarter.
  The firmware should scale the U7 share with the bus voltage it already measures through R10/R11. The RH value should be
  recalculated at the corrected temperature (constant dew point), not offset by a fixed amount. The final constants
  should come from a lab calibration against a reference sensor, because the model's heat-transfer coefficients are
  uncertain by about ±30 %.
- **Humidity response is good.** Water vapour reaches the sensor through the vent grooves in 1–2.5 minutes, even
  with no air movement. Any draught makes it faster.
- **Temperature is mostly coupled to the wall.** About two thirds of the thermal path from the sensor goes to the wall
  and junction box, not to the room. On an inner wall that is fine in the long run, because the wall follows the room,
  but the wall itself lags behind the room by hours. A fast room change (a window opened, heating starting) shows only
  partly at first. While the sensor's temperature lags, its RH reading is off by about 3 %RH per kelvin of lag.
  On an outer wall the reading would be pulled towards the wall temperature; that case was not simulated.
- If the offset should be smaller, the place to work on is U7: more distance from U1, a copper break or slot between
  the power area and the sensor corner, or less copper connecting them. Not simulated yet.

## Method

- Grid: 0.5 mm × 0.5 mm in plane over the 80 × 80 mm panel, 23 layers through the 22.5 mm stack (faceplate, front PCB,
  frame with grooves, rear-box roof, sensor chamber, main PCB, rear space, back plate); 311 000 cells.
- Copper: rasterised from both boards (zones, tracks, pads) at 0.1 mm and averaged into each cell as an in-plane
  conductivity; vias add vertical conductivity. Main board: 22 % top and 69 % bottom copper coverage.
- Materials: FR4 0.8 / 0.3 W/mK, copper 390, acrylic 0.19, printed PC 0.20 (treated as solid; infill would lower it),
  air 0.026 W/mK plus a radiation equivalent of 5 W/m²K across each gap.
- Boundaries: room side and panel edges 7.5 W/m²K (convection and radiation together); frame back against the wall
  10 W/m²K; rear box to the junction box 6 W/m²K, with the junction box at the wall temperature.
- Heat: each part's average dissipation spread over its pads on the main board.
- Transients: implicit Euler, time step growing from 1 s to 120 s, over 4 h.
- Humidity: water-vapour diffusion (2.5e-5 m²/s) in the vent air path only (two vent grooves open at the panel edges,
  throat, sensor chamber), with a concentration step at the open ends.
- Solver: conjugate gradient with Jacobi preconditioning (SciPy). Energy balance checked: the boundary heat flow
  equals the 44.4 mW input.

## Not modelled

- Air movement inside the enclosure. Natural convection in these mm-scale gaps is weak, so leaving it out makes the
  result slightly pessimistic.
- Moisture taken up and released by the plastics and FR4. This would slow the humidity response somewhat.
- The sensors' own response times (GXHT30C about 8 s).
- The wall's own thermal lag, and outer-wall or draughty mounting.
- Grid convergence was not checked separately. The sensitivity cases are larger than the likely grid error.

## Files and rerun

```
python3 run_thermal.py ../../wall-panel.kicad_pcb ../../front/front.kicad_pcb .     # about 8 min
python3 plot_thermal.py .                                                           # charts
python3 render_thermal.py ../../wall-panel.kicad_pcb ../../front/front.kicad_pcb .  # renders, animation
```

`wallthermal.py` contains the geometry, materials and matrix assembly, and uses `../scripts/kisch.py` to read the
KiCad files. Results are in `thermal_results.json`; `fields.npz` (the 3D fields, needed by the plot scripts) is git-ignored. Needs numpy, scipy, matplotlib and imageio (ffmpeg for the mp4).

## Placement and isolation variants (`variants.py`, results in `variants.json`)

Steady state, base parameters. "Island" = slot through the board around the chamber-wall footprint (outside the
chamber wall, so the chamber stays sealed from the box air), with a 2.5 mm bridge carrying four 0.15 mm traces and
no copper pour around the sensors.

| Variant | T/RH sensor offset | Humidity t63 / t90 |
|---|---|---|
| A. As designed (bottom left) | +1.04 K | 71 / 159 s |
| B. Chamber, sensors and vents mirrored to the bottom right | +0.95 K | 71 / 159 s |
| C. As designed, no pour around the chamber | +0.99 K | - |
| D. As designed, 1 mm slot island | +0.83 K | - |
| E. Bottom right, 1 mm slot island | +0.70 K | 71 / 159 s |
| F. Bottom right, 2 mm slot island | +0.64 K | - |
| G. Bottom right, island not connected at all (limit) | +0.68 K | - |

Conduction through the board accounts for only about 0.2-0.3 K. The remaining ~0.65 K comes through the air and the
printed plastic: the closed rear box holds the 44 mW, its air and walls run about 0.7-1 K warm, and the chamber walls
sit in that. Below about 0.65 K the levers are less dissipation inside the box or a better path from the chamber to
the room, not more board isolation. The room-only coupling stays at 33-34 % in every variant.

## Layout proposal and add-ons (`variants2.py`, results in `variants2.json`)

Proposal: chamber, U1, U3 and vents mirrored to the bottom right on a 1 mm slot island (2.5 mm bridge); U7, R38, R39,
D2 moved as a cluster to the top-left corner (U7 at about x -11, y 17.5).

| Variant | Dissipation | T/RH offset | Humidity t63 / t90 |
|---|---|---|---|
| P0. As designed today | 44 mW | +1.04 K | 71 / 159 s |
| P1. Proposal | 44 mW | **+0.64 K** | 71 / 159 s (same vent path, mirrored) |
| P1b. Proposal without moving the power parts | 44 mW | +0.70 K | - |
| P2. P1 + double chamber wall (1 mm PC, 1 mm air, 1 mm PC; slot under the gap) | 44 mW | +0.68 K (worse) | - |
| P3. P1 + throat 8 x 4.2 mm instead of 8 x 2.1 mm | 44 mW | +0.64 K | 80 / 181 s (slower) |
| P4. P1 + MCU sleeping (0.8 mA instead of 1.1 mA) | 37 mW | +0.54 K | - |
| P5. P1 + MCU stop mode and touch EMC off (5 V average 0.23 mA) | 9 mW | +0.13 K | - |

Every milliamp on the 5 V rail dissipates about 24 mW in the panel (the whole bus voltage drops on the board), worth
about 0.35 K at the sensor in the proposed layout. The 5 V current budget is the strongest lever. A double wall does
not help: the chamber is already coupled mostly through its solid roof to the frame. A larger throat adds dead volume
and slows the humidity response; the long, shallow vent groove is the bottleneck, so a shorter groove would help.
