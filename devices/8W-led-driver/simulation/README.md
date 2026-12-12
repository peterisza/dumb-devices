# 8 W PWM LED driver (single channel): fault, surge and ESD simulations

Generated 2026-12-12 from `8W-led-driver.kicad_sch`. The schematic netlist matched the PCB netlist (`production/netlist.ipc`) with no differences.

Simulator: ngspice 47. Method, models, generators and how limits are judged: [METHOD.md](METHOD.md). Results are simulations with estimated models. They do not establish conformity.

**Prototype** · See the [bus surge study](short-pulse/README.md), [PWM estimate](emc/README.md) and [DATA traffic estimate](emc/data/README.md). The S1 runs use the fitted TVS sample curves. S1ref shows sensitivity to the older estimates. The [DC fault study](input-fault/README.md) reports through the first nominal melting threshold. The main suite continues with reduced fuse conductance. Current can persist in this model, and safe interruption remains unverified.

**Input fuse breaking capacity** · The fitted 2 A 0452002.MRL is rated to interrupt 300 A at 32 V DC. This covers the 160–176 A prospective supply at up to 26 V without interpolation. See the [DC fault study](input-fault/README.md) for the IEC 61347-1:2024 clause 11.3 setup, individual fault results and fuse comparisons.

## Summary

64 simulation runs, 3191 part checks in total. **3 part checks are exceeded or marginal**, listed under Findings.

| Group | Test | Runs | Result | Worst stress (percent of its limit) |
| --- | --- | --- | --- | --- |
| S1nom | Bus surge, 24 V, 25 °C D1 fit | 4 | pass | U8 VDD max: 83 % |
| S1max | Supply check, 26 V, 25 °C D1 fit | 4 | pass | U8 VDD max: 83 % |
| S1hot | Sensitivity, 24/26 V, 85 °C D1 fit | 8 | pass | U8 VDD max: 83 % |
| S1ref | Bus surge sensitivity (older TVS curves) | 8 | C10 fail, C11 fail, C19 fail | C10 abs(V) max: 111 % |
| S2 | DATA surge | 4 | pass | U8 VDD max: 83 % |
| S3 | Output-port surge | 4 | pass | U8 VDD max: 83 % |
| E1 | ESD | 16 | pass | U8 VDD max: 86 % |
| H1 | Output hard shorts | 4 | pass | U8 VDD max: 85 % |
| H2 | Double faults (fast protection dead) | 3 | pass | Q7 Tj rise (Zth est.): 95 % |
| H3 | Output wires to 0 V / 24 V | 3 | F3 nominal melting I²t exceeded. Interruption unverified | Q7 Vgs max / min: 86 % |
| M1 | Reverse polarity | 1 | pass | C10 abs(V) max: 52 % |
| M2 | DATA shorted to +24 V while transmitting | 2 | pass | U8 VDD max: 83 % |
| M3 | 24 V and DATA swapped | 1 | pass | U8 VDD max: 83 % |
| M4 | DATA and 0 V swapped | 1 | pass | D3 Reverse V max: 26 % |
| P1 | Hot plug | 1 | pass | C19 abs(V) max: 74 % |

## Findings

- **C10 10uF 50V, |V| max: 55.7 V against 50.0 V (FAIL)** in 4 runs, worst `S1_bus_surge_+500V_loadoff_pes`. 10 uF 50 V at 24 V counted as 3.5 uF (DC bias).
- **C11 10uF 50V, |V| max: 55.7 V against 50.0 V (FAIL)** in 4 runs, worst `S1_bus_surge_+500V_loadoff_pes`. 10 uF 50 V at 24 V counted as 3.5 uF (DC bias).
- **C19 1uF 50V, |V| max: 55.7 V against 50.0 V (FAIL)** in 4 runs, worst `S1_bus_surge_+500V_loadoff_pes`. 1 uF 0603 at 24 V counted as 0.35 uF (DC bias).
- **F3 0466.750NRHF, I2t in window: 0.03 A2s against 0.03 A2s (EXPECTED)** in 1 run, worst `H3_ledplus_to_0V`. limit = nominal melting I2t; model crossed the nominal melting threshold (m > 1); F3 supplies LED+. Interruption remains unverified.
- Pin injection current max (normal) on PY32F002BF15P6TR reached 0.25 mA against the project limit of 0.30 mA in `S2_data_surge_+1kV_idle` (from VSS pin 3 (RX)).
- Pin injection current max (transient) on PY32F002BF15P6TR reached 1.42 mA against the project limit of 3.00 mA in `P1_hot_plug_26V` (to VDD pin 13 (TX_OFF)).

## Charts

**Hard short LED+ to OUT at the terminals, channel on, FET typ** (`H1_short_lamp_terminals_typ`)

![H1_short_lamp_terminals_typ](charts/H1_short_lamp_terminals_typ.png)

**Double fault: hard short LED+ to OUT with the TIM1 break dead; only the NRST latch (Q1) acts, FET typ** (`H2_short_break_dead_typ`)

![H2_short_break_dead_typ](charts/H2_short_break_dead_typ.png)

**LED+ terminal shorted to bus 0 V (lamp disconnected)** (`H3_ledplus_to_0V`)

![H3_ledplus_to_0V](charts/H3_ledplus_to_0V.png)

**OUT shorted to the bus 24 V terminal (bypasses F2 and F3), channel on** (`H5_out_to_24V`)

![H5_out_to_24V](charts/H5_out_to_24V.png)

**Surge +500 V / 42 ohm on the lamp wire OUT to 0 V, channel off** (`S3_lamp_surge_+500V_off`)

![S3_lamp_surge_+500V_off](charts/S3_lamp_surge_+500V_off.png)

**ESD +8 kV contact into OUT, return 0 V, outputs on** (`E1_esd_OUT_+8kV`)

![E1_esd_OUT_+8kV](charts/E1_esd_OUT_+8kV.png)

**Bus surge +500 V / 2 ohm line to line, outputs on, 26 V, D1 fit at 25 °C** (`S1_hjc_+500V_loadon_26V_25C`)

![S1_hjc_+500V_loadon_26V_25C](charts/S1_hjc_+500V_loadon_26V_25C.png)

**Bus surge -500 V / 2 ohm line to line, outputs on, 26 V, D1 fit at 25 °C** (`S1_hjc_-500V_loadon_26V_25C`)

![S1_hjc_-500V_loadon_26V_25C](charts/S1_hjc_-500V_loadon_26V_25C.png)

**DATA surge +1000 V / 42 ohm to 0 V, transmitter off, TVS PES** (`S2_data_surge_+1kV_idle`)

![S2_data_surge_+1kV_idle](charts/S2_data_surge_+1kV_idle.png)

**ESD +8 kV contact into DATA, return 0 V, outputs on** (`E1_esd_DATA_+8kV`)

![E1_esd_DATA_+8kV](charts/E1_esd_DATA_+8kV.png)

**DATA shorted to +24 V (1 uH), transmitter on, firmware releases after 50 us, PTC 3.8 ohm** (`M2_data_to_24V_tx_ptc3.8`)

![M2_data_to_24V_tx_ptc3.8](charts/M2_data_to_24V_tx_ptc3.8.png)

**Hot plug onto a live 26 V bus through 1 m of cable, TVS PES** (`P1_hot_plug_26V`)

![P1_hot_plug_26V](charts/P1_hot_plug_26V.png)

## Worst case per part

Highest value of each check over all runs. Full data: [worst_case.csv](worst_case.csv) and [results.csv](results.csv) (every check of every run).

| Part | Value | Check | Worst | Limit | % | Verdict | Run |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C8 | 10uF 50V | abs(V) max | 25.8 V | 50.0 V | 52 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| C10 | 10uF 50V | abs(V) max | 55.7 V | 50.0 V | 111 | FAIL | `S1_bus_surge_+500V_loadoff_pes` |
| C11 | 10uF 50V | abs(V) max | 55.7 V | 50.0 V | 111 | FAIL | `S1_bus_surge_+500V_loadoff_pes` |
| C15 | 100nF 50V | abs(V) max | 5.18 V | 50.0 V | 10 | PASS | `E1_esd_OUT_+8kV` |
| C16 | 100nF 50V | abs(V) max | 5.00 V | 50.0 V | 10 | PASS | `H2_short_break_dead_low` |
| C17 | 100nF 50V | abs(V) max | 0.82 V | 50.0 V | 2 | PASS | `H2_short_break_dead_low` |
| C19 | 1uF 50V | abs(V) max | 55.7 V | 50.0 V | 111 | FAIL | `S1_bus_surge_+500V_loadoff_pes` |
| D1 | 5.0SMDJ28CA | Peak power (sqrt-t rating) | 1.1e+04 W | 4.88e+04 W | 22 | PASS | `S1_bus_surge_+500V_loadoff_pes` |
| D2 | 1N4148WS | Reverse V max | 79.0 V | 100 V | 79 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| D3 | DSK110 | Forward I peak (pulse-scaled) | 5.36 A | 250 A | 2 | PASS | `E1_esd_DATA_+8kV` |
| D3 | DSK110 | Reverse V max | 82.5 V | 100 V | 83 | PASS | `E1_esd_DATA_-8kV` |
| D4 | SMAJ26CA | Peak power (sqrt-t rating) | 1.01e+03 W | 3.77e+03 W | 27 | PASS | `S2_data_surge_-1kV_tx` |
| D5 | SMAJ26CA | Peak power (sqrt-t rating) | 1.06e+03 W | 1.26e+04 W | 8 | PASS | `E1_esd_OUT_+8kV` |
| D8 | 1N4148WS | Forward I peak (pulse-scaled) | 1.82 A | 2.00 A | 91 | PASS | `H2_short_break_dead_low` |
| D8 | 1N4148WS | Reverse V max | 23.9 V | 100 V | 24 | PASS | `H4_out_to_0V` |
| F2 | 0452002.MRL | I2t in window | 0.48 A2s | 8.20 A2s | 6 | PASS | `S1_hjc_+500V_loadon_26V_25C` |
| F3 | 0466.750NRHF | I2t in window | 0.03 A2s | 0.03 A2s | 120 | EXPECTED | `H3_ledplus_to_0V` |
| Q1 | MMBT3904-C20526 | abs(Ic) peak | 0.10 A | 0.20 A | 49 | PASS | `H2_short_break_dead_low` |
| Q1 | MMBT3904-C20526 | abs(Vce) max | 5.00 V | 40.0 V | 12 | PASS | `H2_short_break_dead_low` |
| Q6 | HL2310A | Id peak | 2.84 A | 22.4 A | 13 | PASS | `S2_data_surge_+1kV_tx` |
| Q6 | HL2310A | Tj rise (Zth est.) | 16.6 K | 90.0 K | 18 | PASS | `S2_data_surge_+1kV_tx` |
| Q6 | HL2310A | Vds max | 48.1 V | 60.0 V | 80 | PASS | `S2_data_surge_+1kV_idle` |
| Q6 | HL2310A | Vgs max / min | 6.47 V | 20.0 V | 32 | PASS | `E1_esd_DATA_+8kV` |
| Q7 | HL2310A | Id peak | 8.05 A | 10.5 A | 76 | PASS | `S3_lamp_surge_-500V_on` |
| Q7 | HL2310A | Tj rise (Zth est.) | 85.3 K | 90.0 K | 95 | PASS | `H2_short_break_dead_low` |
| Q7 | HL2310A | Vds max | 49.9 V | 60.0 V | 83 | PASS | `E1_esd_OUT_+8kV` |
| Q7 | HL2310A | Vgs max / min | 17.3 V | 20.0 V | 86 | PASS | `H4_out_to_0V` |
| U7 | LR8352A-T50 | VIN below 0 V | 0.00253 V | 0.30 V | 1 | PASS | `M1_reverse_polarity` |
| U7 | LR8352A-T50 | VIN max | 25.8 V | 50.0 V | 52 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| U8 | PY32F002BF15P6TR | Pin injection current max (normal) | 0.000254 A | 0.0003 A | 85 | EXC | `S2_data_surge_+1kV_idle` |
| U8 | PY32F002BF15P6TR | Pin injection current max (transient) | 0.00142 A | 0.003 A | 47 | EXC | `P1_hot_plug_26V` |
| U8 | PY32F002BF15P6TR | VDD max | 5.18 V | 6.00 V | 86 | PASS | `E1_esd_OUT_+8kV` |
| U9 | 0603L005/48AR | abs(V) max | 31.7 V | 48.0 V | 66 | PASS | `E1_esd_DATA_+8kV` |

## Runs

| Run | Description | Result |
| --- | --- | --- |
| `S1_bus_surge_+500V_loadon_typ` | Bus surge +500 V / 2 ohm line to line, outputs on, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_+500V_loadon_pes` | Bus surge +500 V / 2 ohm line to line, outputs on, TVS PES, bus 26 V | C10 fail, C11 fail, C19 fail |
| `S1_bus_surge_+500V_loadoff_typ` | Bus surge +500 V / 2 ohm line to line, outputs off, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_+500V_loadoff_pes` | Bus surge +500 V / 2 ohm line to line, outputs off, TVS PES, bus 26 V | C10 fail, C11 fail, C19 fail |
| `S1_bus_surge_-500V_loadon_typ` | Bus surge -500 V / 2 ohm line to line, outputs on, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_-500V_loadon_pes` | Bus surge -500 V / 2 ohm line to line, outputs on, TVS PES, bus 26 V | C10 fail, C11 fail, C19 fail |
| `S1_bus_surge_-500V_loadoff_typ` | Bus surge -500 V / 2 ohm line to line, outputs off, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_-500V_loadoff_pes` | Bus surge -500 V / 2 ohm line to line, outputs off, TVS PES, bus 26 V | C10 fail, C11 fail, C19 fail |
| `S2_data_surge_+1kV_idle` | DATA surge +1000 V / 42 ohm to 0 V, transmitter off, TVS PES | pass |
| `S2_data_surge_+1kV_tx` | DATA surge +1000 V / 42 ohm to 0 V, transmitter on, TVS PES | pass |
| `S2_data_surge_-1kV_idle` | DATA surge -1000 V / 42 ohm to 0 V, transmitter off, TVS PES | pass |
| `S2_data_surge_-1kV_tx` | DATA surge -1000 V / 42 ohm to 0 V, transmitter on, TVS PES | pass |
| `S3_lamp_surge_+500V_on` | Surge +500 V / 42 ohm on the lamp wire OUT to 0 V, channel on | pass |
| `S3_lamp_surge_+500V_off` | Surge +500 V / 42 ohm on the lamp wire OUT to 0 V, channel off | pass |
| `S3_lamp_surge_-500V_on` | Surge -500 V / 42 ohm on the lamp wire OUT to 0 V, channel on | pass |
| `S3_lamp_surge_-500V_off` | Surge -500 V / 42 ohm on the lamp wire OUT to 0 V, channel off | pass |
| `E1_esd_OUT_+8kV` | ESD +8 kV contact into OUT, return 0 V, outputs on | pass |
| `E1_esd_OUT_-8kV` | ESD -8 kV contact into OUT, return 0 V, outputs on | pass |
| `E1_esd_OUT_+4kV` | ESD +4 kV contact into OUT, return 0 V, outputs on | pass |
| `E1_esd_OUT_-4kV` | ESD -4 kV contact into OUT, return 0 V, outputs on | pass |
| `E1_esd_LEDplus_+8kV` | ESD +8 kV contact into LEDplus, return 0 V, outputs on | pass |
| `E1_esd_LEDplus_-8kV` | ESD -8 kV contact into LEDplus, return 0 V, outputs on | pass |
| `E1_esd_LEDplus_+4kV` | ESD +4 kV contact into LEDplus, return 0 V, outputs on | pass |
| `E1_esd_LEDplus_-4kV` | ESD -4 kV contact into LEDplus, return 0 V, outputs on | pass |
| `E1_esd_DATA_+8kV` | ESD +8 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_-8kV` | ESD -8 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_+4kV` | ESD +4 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_-4kV` | ESD -4 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_24V_+8kV` | ESD +8 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_-8kV` | ESD -8 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_+4kV` | ESD +4 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_-4kV` | ESD -4 kV contact into 24V, return 0 V, outputs on | pass |
| `H1_short_lamp_terminals_typ` | Hard short LED+ to OUT at the terminals, channel on, FET typ | pass |
| `H1_short_lamp_terminals_low` | Hard short LED+ to OUT at the terminals, channel on, FET low | pass |
| `H1_short_lamp_terminals_high` | Hard short LED+ to OUT at the terminals, channel on, FET high | pass |
| `H1_short_lamp_farend_typ` | Hard short at the far end of 3 m of lamp cable, channel on | pass |
| `H2_short_break_dead_typ` | Double fault: hard short LED+ to OUT with the TIM1 break dead; only the NRST latch (Q1) acts, FET typ | pass |
| `H2_short_break_dead_low` | Double fault: hard short LED+ to OUT with the TIM1 break dead; only the NRST latch (Q1) acts, FET low | pass |
| `H2_short_break_dead_high` | Double fault: hard short LED+ to OUT with the TIM1 break dead; only the NRST latch (Q1) acts, FET high | pass |
| `H3_ledplus_to_0V` | LED+ terminal shorted to bus 0 V (lamp disconnected) | F3 nominal melting I²t exceeded. Interruption unverified |
| `H4_out_to_0V` | OUT shorted to bus 0 V (FET bypassed): lamp runs at full current | pass |
| `H5_out_to_24V` | OUT shorted to the bus 24 V terminal (bypasses F2 and F3), channel on | pass |
| `M1_reverse_polarity` | Reverse polarity: bus 0 V on the 24 V terminal, bus +26 V on the 0 V terminal (steady state, 1 ms) | pass |
| `M2_data_to_24V_tx_ptc3.8` | DATA shorted to +24 V (1 uH), transmitter on, firmware releases after 50 us, PTC 3.8 ohm | pass |
| `M2_data_to_24V_tx_ptc30` | DATA shorted to +24 V (1 uH), transmitter on, firmware releases after 50 us, PTC 30 ohm | pass |
| `M3_24V_DATA_swapped` | 24 V and DATA wires swapped (26 V supply) (steady state, 1 ms) | pass |
| `M4_DATA_0V_swapped` | DATA and 0 V wires swapped (26 V supply) (steady state, 1 ms) | pass |
| `P1_hot_plug_26V` | Hot plug onto a live 26 V bus through 1 m of cable, TVS PES | pass |

## Files

| Path | Contents |
| --- | --- |
| `results.csv` | every check of every run |
| `worst_case.csv` | worst value of every check |
| `runs.json` | every run: test definition, all checks with notes, model notes, solver settings |
| `charts/*.png` | charts shown above |
| `waveforms/*.csv` | waveforms behind the charts (decimated) |
| `netlist/*.cir` | complete ngspice netlist of every run; `cd netlist && ngspice -b <run>.cir` reruns one |
| `models/` | part and IC models used by the netlists |
| `scripts/` | netlister, test bench, test definitions and checks; `python3 scripts/run.py [test-id prefixes]` reruns the tests from the schematic into `_build/` (needs ngspice, numpy, matplotlib) |
