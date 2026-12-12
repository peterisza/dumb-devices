# 8 W bus surge study

The nominal check uses **24 V and the 25 °C curve for D1**. The supply sweep to 26 V and the 85 °C TVS curve are additional design checks. Only the diode curve changes with temperature. There is no 85 °C chamber or full-board thermal simulation.

The circuit includes Littelfuse 0452002.MRL (C142852) at F2. Both polarities of the ±500 V combination wave use a 2 Ω source. The table takes the largest stress across both polarities and both lamp states. Numbers in a row can come from different runs.

| Supply | D1 curve | Peak input magnitude | F2 I²t | Share of 8.20 A²s |
|---:|---:|---:|---:|---:|
| 24 V | 25 °C | 38.73 V | 0.4777 A²s | 5.83% |
| 26 V | 25 °C | 38.77 V | 0.4836 A²s | 5.90% |
| 24 V | 85 °C | 41.28 V | 0.4708 A²s | 5.74% |
| 26 V | 85 °C | 41.32 V | 0.4766 A²s | 5.81% |

## Diode evidence

Hongjiacheng supplied 8/20 µs measurements for 5.0SMDJ28CA (C42371727) at 175 and 200 A. The larger reading at each current was 37.66 and 37.73 V at 25 °C, and 40.26 and 40.14 V at 85 °C. The symmetric fit uses 36.2406 mΩ and 4 nF. The knee is the largest measured voltage minus the slope times the corresponding current, 31.318 or 33.918 V. Peak currents slightly exceed the 200 A sampling range. Production spread and repetitive pulse endurance remain unknown.

The [S1 checks](checks.csv) use these fits. The [five-curve comparison](measured-clamp.csv) includes earlier estimates. The older PES model, based on a much longer pulse, reaches 55.75 V against the input capacitors’ 50 V rating. The [fuse study](../input-fault/README.md) covers fault current and the separate limits of the output fuse. The [event runs](input-events.csv) include hot plug and contact discharge. The 8/20 µs data do not characterize a nanosecond ESD edge.

Reproduce the sample-based runs with `python3 scripts/run.py S1_hjc_` in the simulation directory of a hardware checkout, or run the supplied S1_hjc decks inside `netlist/` with ngspice. The [comparison scripts](https://github.com/peterisza/dumb-devices/tree/main/simulations/led-driver-input-protection) generate the supplementary tables.
