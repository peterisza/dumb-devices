# Re-check of the 9 Nov 2026 schematic and PCB (Python model)

Checked files: `24V-heating-valve-controller.kicad_sch` and `.kicad_pcb`, both saved 9 Nov 2026 16:36, and `production/netlist.ipc` of the same time.

**Simulator:** ngspice was not available in the session that made this re-check, so the circuit was simulated with the project's own Python transient model (`model/engine.py`, `model/models.py`, the one used for the rev 0 / rev 1 design work). Board values were set by hand from the schematic below. The [parent ngspice report](../README.md) was subsequently regenerated using the revised schematic.

## What was checked

- **Schematic vs PCB:** `scripts/kisch.py` against `production/netlist.ipc`: 0 differing net groups, no parts only on one side.
- **Changes since the earlier board revision:** D9 SS56 (hongjiacheng C18199169, `D_SMA` footprint, pin 1 = cathode on +24V), C19 1 µF 50 V 0805 X7R (C28323), C22 100 pF 0603 C0G (C14858), C23/C24 100 nF 50 V 0603 on +24V at the terminal blocks, R49 5.6k, IMON → R50 10k to RTN and R26 100k to PB0 with C17, PWR_EN on PB1 with 22k/22k, FLT on PB5, OUT3 on PB6/SWDIO (R29 51k).
- **PCB (76.5 × 29 mm, 2 layers, all parts on top):**
  - +24V: the eFuse output zone on the top layer reaches U11 pin 4; the back-layer zone connects every terminal +24V pin.
  - RTN: exposed-pad zone with 10 vias to a 96 mm² back-layer RTN island, not tied to GND.
  - GNDPWR: each FET source has 2 vias to a 355 mm² back-layer plane; the shunt power side has 6 vias. R52 picks up the shunt voltage 2 mm from the R42 pad.
  - Distances: D9 cathode 3 mm from the eFuse OUT pin, C16 8 mm, C19 2.5 mm from the eFuse IN pin, C23 and C24 about 5 mm from the terminal +24V pins, crystal 2.9 mm, C15 2.1 mm.
  - Minor: C22 sits at the shunt end, about 20 mm of trace from PA3. It filters better right at the PA3 pin (keep R52 at the shunt).

## Board model used

eFuse TPS26600 behavioural (R_ILIM 5.6k ≈ 2.1 A, fast trip 250 ns or 1 µs, breaker, reverse block, UVLO/OVP); C19 0.5 µF effective at 24 V; C16 3.5 µF effective, 5 mΩ; C23 + C24 140 nF effective with 0.6 nH; D9 SS56 fitted to the typical curve (0.41 V at 0.5 A, 0.44 V at 0.88 A, 0.59 V at 5 A) and a "max" variant at the datasheet maximum (0.70 V at 5 A); 50 mΩ common-source shunt with 2 nH; 8 × AON7264E (typical, hot = low threshold and +63 % Rds, stiff = low threshold and high transconductance); gates 1k + 22 nF to GND; no freewheel diodes; comparator/ISR turns the gates off 2 µs after the trip. Bus: 24 V or 26 V, 1 m or 40 m of 3 × 1.5 mm², 5.0SMDJ28CA. Actuators: 80 Ω on 5 m of cable.

## Results (236 runs)

| Test | Runs | Worst result | Limit | Verdict |
| --- | --- | --- | --- | --- |
| Hard short at the actuator terminals | 48 | FET 50.6 A, 1.18 mJ, 1.06 kW for ≤ 2.8 µs; eFuse OUT ≥ −0.72 V; D9 ≤ 7 A | IDM 80 A; ≈ 80 % of the √t-scaled 10 µs SOA | pass |
| Hard short at the far end of 5 m of actuator cable | 48 | FET 24.7 A, 0.22 mJ; D9 23.4 A; eFuse OUT −1.51 V | IFSM 120 A | pass (OUT, see below) |
| Actuator +24V terminal to bus 0 V, 5 m wire | 4 per diode | SS56 24.8 A; OUT −1.05 V (typ) / −1.58 V (max) | | pass (OUT) |
| ... 1 m wire | | SS56 46.4 A; OUT −1.51 / −2.47 V | | pass (OUT) |
| ... 30 cm wire | | SS56 83.8 A; OUT −2.28 / −3.92 V | | pass (OUT) |
| ... dead short at the terminal (20 nH) | | SS56 239 A for < 2.5 µs; OUT −5.4 / −8.7 V; eFuse 41 A during the fast-trip delay | IFSM 120 A | exceeds (unrealistic: needs a wire touching the terminal) |
| Same short with DSK110 (reference) | | 1 m: 42 A, −3.98 V; 30 cm: 71 A, −6.30 V | IFSM 25 A | fail (why D9 changed) |
| Bus surge ±500 V / 2 Ω, powered and unpowered | 52 | eFuse IN–OUT −69.0 V, 78 µs below −60 V (26 V bus, pessimistic TVS); rail ≤ 31.4 V; D9 0 A | −60 V; −70 V for 10 ms at 25 °C | marginal, accepted per TI SLVA833D |
| OUTn wired to bus +24 V, 40 m bus | 4 | FET 1.89 mJ, 718 W peak | ≈ 80 % of SOA | pass |
| OUTn wired to bus +24 V, 1 m from a stiff supply | 4 | FET 7.7–13.1 mJ, up to 1.43 kW for 26 µs | SOA | **fail** (known since rev 1) |
| ESD ±4/±8 kV into the actuator +24V terminal, powered | 8 | eFuse OUT 23.3…24.7 V | | pass |
| ESD into the actuator +24V terminal, unpowered | 8 | ±4 kV: OUT −8.5…+13.1 V; ±8 kV: −16.9…+26.2 V (before C23/C24: −73…+120 V at 4 kV) | OUT 62 V | pass (ns, OUT below −0.3 V) |
| ESD ±4 kV into an OUTn terminal | 8 | FET avalanche 72 V, 18 µJ; **Vgs −20.8…+21.8 V** with a 2 nH source path | Vgs ±20 V; EAS 43 mJ | **fail, layout-dependent** (see below) |

Full per-run values: `results/all_runs.csv` (one row per run) and `results/pcb9nov_*.json`; value ranges per group: `results/summary_ranges.txt`.

### ESD into an output terminal: gate–source voltage vs. source-path inductance

The discharge avalanches the FET and returns through its source, the GNDPWR back-layer plane and the shunt. The 22 nF holds the gate at GND, so the inductance of that path appears as gate–source voltage. Estimated from the layout: 1–2 nH for the channels next to the shunt (Q8, Q9), 5–10 nH for Q1–Q3 at the far end of the plane. `results/esd_source_sweep.txt`, peak |Vgs|:

| Source path | ±4 kV as drawn | ±4 kV + 10 nF drain → GND | ±8 kV as drawn | ±8 kV + 10 nF |
| --- | --- | --- | --- | --- |
| 1 nH | 16.9 V | 16.0 V | 34.1 V | 19.4 V |
| 2 nH | 21.5 V | 14.9 V | 43.4 V | 18.9 V |
| 5 nH | 28.8 V | 16.4 V | 58.0 V | 22.9 V |
| 10 nH | 37.8 V | 19.5 V | 75.6 V | 26.5 V |

EN IEC 63044-5-2 asks for ±4 kV contact (±8 kV is the air-discharge level, with a slower edge). Proposed fix: 10 nF 50 V X7R 0402 (C15195, basic) from each OUTn terminal pin to GND, next to the terminal block. It keeps Vgs within ±20 V at 4 kV for every source-path estimate and does not change the short, surge or switching results.

### eFuse OUT below −0.3 V

In every case where D9 conducts (far-end short, rail to 0 V, unpowered ESD) the eFuse OUT pin goes 1–4 V below its −0.3 V absolute maximum for a few µs (ns for ESD). No Schottky can hold −0.3 V at tens of amps; TI's layout guidance recommends exactly this Schottky from OUT to GND. Open question for TI E2E, together with the eFuse's peak current during the 250 ns fast-trip delay (up to 41 A in the dead short).

## Rerun

```
cd model
python3 run_ss56.py esd      # also: short, rail, bus, surge  (writes ../results/pcb9nov_<mode>.json)
python3 check_ss56.py        # value ranges per test group
python3 esd_source_sweep.py  # Vgs vs. source-path inductance
```

Needs Python 3 with numpy. Runs use 2 processes; the full set takes about 20 minutes.
