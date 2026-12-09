# 8 W PWM LED driver (single channel): fault, surge and ESD simulations

Generated 2026-12-09 from `8W-led-driver.kicad_sch` with ngspice 47. The schematic netlist matched the PCB netlist (`production/netlist.ipc`) with no differences.

The project screens MCU pin injection at **3 mA during brief events** and **0.3 mA in sustained conditions**. These are project assumptions. The [current calculation](METHOD.md#mcu-pin-injection) separates diode conduction from junction charging.

**Input fuse breaking capacity** · The fitted F2 lacks a documented rating for the 160–176 A fault supply. See the [DC fault study](input-fault/README.md) for the IEC 61347-1:2024 clause 11.3 setup, individual fault results and fuse comparisons.

Board: 8 W PWM LED driver without an eFuse. HL2310A output FET with a transistor latch (Q1) that pulls the MCU reset line and turns the output off on a short; F3 (0.75 A) feeds LED+. Load in the output tests: a 72 ohm LED strip on 3 m of cable.

**C17 (NRST latch filter) must stay slow enough that the TIM1 break always wins.** In soft shorts (2...8 ohm) the break takes 5...10 us because of the R43 4.7 k / C18 1 nF sense filter. A C17 sweep with the HL2310A fitted to its datasheet (typical and low-threshold FET, hard and 2...8 ohm shorts, 25 and 85 degC):

| C17 | Q1 base, worst single fault | NRST, worst single fault | Q7 Tj rise in the double fault |
| --- | --- | --- | --- |
| 100 nF (as built) | 0.30 V | 5.0 V | 87 K |
| 47 nF | 0.44 V | 5.0 V | 62 K |
| 33 nF | 0.53 V | 4.99 V | 54 K |
| 22 nF | 0.68 V | 4.57 V | 46 K |
| 10 nF | 0.82 V | 0.44 V: the MCU resets | 43 K |

Keep 100 nF: the break wins with a wide margin and the double fault stays inside the limit (87 K against 90 K, using the datasheet 100 us SOA line; the datasheet transient thermal curve would give about half of that).

### Input capacitor and lamp surge

The fitted fuse model gives a 55.9 V bus peak in the higher clamp case. With the lamps off the voltage exceeds 50 V for about 10 µs. C10 and C11 are [Murata GRM21BR61H106KE43L](https://www.lcsc.com/product-detail/C440198.html). [Murata includes surge peaks](https://www.murata.com/en-eu/support/faqs/capacitor/ceramiccapacitor/char/0008) in the rated voltage limit. C19 is a [Samsung CL10A105KB8NNNC](https://media.digikey.com/pdf/Data%20Sheets/Samsung%20PDFs/CL10A105KB8NNNC_Spec.pdf) with the same restriction. The 125 V dielectric proof test is a separate qualification check.

In the negative lamp surge with the output on, the PWM clamp terminal current reached 3.89 mA at a 10 ns maximum time step. That spike charged the junction capacitance. Peak modeled injection was 0.44 mA on SENSE. Changing the maximum step from 50 to 10 to 5 ns gave peak injection of 0.447, 0.439 and 0.439 mA respectively, while peak terminal current varied from 0.45 to 5.90 mA. The pin model is approximate, especially during fast switching.

**Bus supply surge · Estimated.** With an estimated TVS resistance of 36 mΩ, the 50 V input capacitors reach 41.9 V, compared with 55.9 V in the higher-clamp model. The worst pulse uses 32% of the fuse’s nominal melting I²t. Hongda recommends at most 25%. Repeated surges need testing. See the [short-pulse comparison](short-pulse/README.md). The summary below uses the original TVS model.

In the −8 kV DATA ESD run, the current probe inside the SMAJ26 model gives 31.1 A and 2.06 kW peak at D4. The earlier multi-megawatt reading came from the simulator's reconstructed internal diode current and violated the series branch current balance.

## Summary

48 simulation runs, 2380 part checks in total. **3 part checks are exceeded or marginal**, listed under Findings.

| Group | Test | Runs | Result | Worst stress (percent of its limit) |
| --- | --- | --- | --- | --- |
| S1 | Bus power surge | 8 | C10 fail, C11 fail, C19 fail | C10 abs(V) max: 112 % |
| S2 | DATA surge | 4 | pass | U8 VDD max: 83 % |
| S3 | Output-port surge | 4 | pass | U8 VDD max: 83 % |
| E1 | ESD | 16 | pass | U8 VDD max: 86 % |
| H1 | Output hard shorts | 4 | pass | U8 VDD max: 85 % |
| H2 | Double faults (fast protection dead) | 3 | pass | Q7 Tj rise (Zth est.): 95 % |
| H3 | Output wires to 0 V / 24 V | 3 | pass (F3 expected) | Q7 Vgs max / min: 86 % |
| M1 | Reverse polarity | 1 | pass | C10 abs(V) max: 52 % |
| M2 | DATA shorted to +24 V while transmitting | 2 | pass | U8 VDD max: 83 % |
| M3 | 24 V and DATA swapped | 1 | pass | U8 VDD max: 83 % |
| M4 | DATA and 0 V swapped | 1 | pass | D3 Reverse V max: 26 % |
| P1 | Hot plug | 1 | pass | C10 abs(V) max: 74 % |

## Findings

- **C10 10uF 50V, |V| max: 55.9 V against 50.0 V (FAIL)** in 2 runs, worst `S1_bus_surge_+500V_loadon_pes`. 10 uF 50 V at 24 V counted as 3.5 uF (DC bias).
- **C11 10uF 50V, |V| max: 55.9 V against 50.0 V (FAIL)** in 2 runs, worst `S1_bus_surge_+500V_loadon_pes`. 10 uF 50 V at 24 V counted as 3.5 uF (DC bias).
- **C19 1uF 50V, |V| max: 55.8 V against 50.0 V (FAIL)** in 2 runs, worst `S1_bus_surge_+500V_loadon_pes`. 1 uF 0603 at 24 V counted as 0.35 uF (DC bias).
- **F3 0466.750NRHF, I2t in window: 0.03 A2s against 0.03 A2s (EXPECTED)** in 1 run, worst `H3_ledplus_to_0V`. limit = nominal melting I2t; fuse OPENED in the simulation; F3 is the LED+ fuse; it opens and isolates the short (board needs a new fuse).
- Pin injection current max (normal) on PY32F002BF15P6TR reached 0.25 mA against the project limit of 0.30 mA in `S2_data_surge_+1kV_idle` (from VSS pin 3 (RX)).
- Pin injection current max (transient) on PY32F002BF15P6TR reached 1.31 mA against the project limit of 3.00 mA in `E1_esd_OUT_+8kV` (to VDD pin 3 (RX)).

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

**Bus surge +500 V / 2 ohm line to line, outputs on, TVS PES, bus 26 V** (`S1_bus_surge_+500V_loadon_pes`)

![S1_bus_surge_+500V_loadon_pes](charts/S1_bus_surge_+500V_loadon_pes.png)

**Bus surge -500 V / 2 ohm line to line, outputs on, TVS PES, bus 26 V** (`S1_bus_surge_-500V_loadon_pes`)

![S1_bus_surge_-500V_loadon_pes](charts/S1_bus_surge_-500V_loadon_pes.png)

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
| C8 | 10uF 50V | abs(V) max | 25.7 V | 50.0 V | 51 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| C10 | 10uF 50V | abs(V) max | 55.9 V | 50.0 V | 112 | FAIL | `S1_bus_surge_+500V_loadon_pes` |
| C11 | 10uF 50V | abs(V) max | 55.9 V | 50.0 V | 112 | FAIL | `S1_bus_surge_+500V_loadon_pes` |
| C15 | 100nF 50V | abs(V) max | 5.18 V | 50.0 V | 10 | PASS | `E1_esd_OUT_+8kV` |
| C16 | 100nF 50V | abs(V) max | 5.00 V | 50.0 V | 10 | PASS | `H2_short_break_dead_low` |
| C17 | 100nF 50V | abs(V) max | 0.83 V | 50.0 V | 2 | PASS | `H2_short_break_dead_low` |
| C19 | 1uF 50V | abs(V) max | 55.8 V | 50.0 V | 112 | FAIL | `S1_bus_surge_+500V_loadon_pes` |
| D1 | 5.0SMDJ28CA | Peak power (sqrt-t rating) | 1.1e+04 W | 4.94e+04 W | 22 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| D2 | 1N4148WS | Reverse V max | 79.0 V | 100 V | 79 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| D3 | DSK110 | Forward I peak (pulse-scaled) | 5.63 A | 250 A | 2 | PASS | `E1_esd_DATA_+8kV` |
| D3 | DSK110 | Reverse V max | 84.2 V | 100 V | 84 | PASS | `E1_esd_DATA_-8kV` |
| D4 | SMAJ26CA | Peak power (sqrt-t rating) | 1.01e+03 W | 3.77e+03 W | 27 | PASS | `S2_data_surge_-1kV_tx` |
| D5 | SMAJ26CA | Peak power (sqrt-t rating) | 1.08e+03 W | 1.26e+04 W | 9 | PASS | `E1_esd_OUT_+8kV` |
| D8 | 1N4148WS | Forward I peak (pulse-scaled) | 6.00 A | 20.0 A | 30 | PASS | `E1_esd_OUT_+8kV` |
| D8 | 1N4148WS | Reverse V max | 23.9 V | 100 V | 24 | PASS | `H4_out_to_0V` |
| F2 | 1206T 3A63V | I2t in window | 0.47 A2s | 1.50 A2s | 31 | PASS | `S1_bus_surge_+500V_loadon_typ` |
| F3 | 0466.750NRHF | I2t in window | 0.03 A2s | 0.03 A2s | 120 | EXPECTED | `H3_ledplus_to_0V` |
| Q1 | MMBT3904-C20526 | abs(Ic) peak | 0.10 A | 0.20 A | 50 | PASS | `H2_short_break_dead_low` |
| Q1 | MMBT3904-C20526 | abs(Vce) max | 5.00 V | 40.0 V | 12 | PASS | `H2_short_break_dead_low` |
| Q6 | HL2310A | Id peak | 2.83 A | 22.3 A | 13 | PASS | `S2_data_surge_+1kV_tx` |
| Q6 | HL2310A | Tj rise (Zth est.) | 16.7 K | 90.0 K | 19 | PASS | `S2_data_surge_+1kV_tx` |
| Q6 | HL2310A | Vds max | 48.1 V | 60.0 V | 80 | PASS | `S2_data_surge_+1kV_idle` |
| Q6 | HL2310A | Vgs max / min | 6.17 V | 20.0 V | 31 | PASS | `E1_esd_DATA_+8kV` |
| Q7 | HL2310A | Id peak | 8.05 A | 10.5 A | 76 | PASS | `S3_lamp_surge_-500V_on` |
| Q7 | HL2310A | Tj rise (Zth est.) | 85.2 K | 90.0 K | 95 | PASS | `H2_short_break_dead_low` |
| Q7 | HL2310A | Vds max | 50.2 V | 60.0 V | 84 | PASS | `E1_esd_OUT_+8kV` |
| Q7 | HL2310A | Vgs max / min | 17.3 V | 20.0 V | 86 | PASS | `H4_out_to_0V` |
| U7 | LR8352A-T50 | VIN below 0 V | 0.00253 V | 0.30 V | 1 | PASS | `M1_reverse_polarity` |
| U7 | LR8352A-T50 | VIN max | 25.7 V | 50.0 V | 51 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| U8 | PY32F002BF15P6TR | Pin injection current max (normal) | 0.000254 A | 0.0003 A | 85 | EXC | `S2_data_surge_+1kV_idle` |
| U8 | PY32F002BF15P6TR | Pin injection current max (transient) | 0.00131 A | 0.003 A | 44 | EXC | `E1_esd_OUT_+8kV` |
| U8 | PY32F002BF15P6TR | VDD max | 5.18 V | 6.00 V | 86 | PASS | `E1_esd_OUT_+8kV` |
| U9 | 0603L005/48AR | abs(V) max | 31.9 V | 48.0 V | 66 | PASS | `E1_esd_DATA_+8kV` |

## Runs

| Run | Description | Result |
| --- | --- | --- |
| `S1_bus_surge_+500V_loadon_typ` | Bus surge +500 V / 2 ohm line to line, outputs on, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_+500V_loadon_pes` | Bus surge +500 V / 2 ohm line to line, outputs on, TVS PES, bus 26 V | C10 fail, C11 fail, C19 fail |
| `S1_bus_surge_+500V_loadoff_typ` | Bus surge +500 V / 2 ohm line to line, outputs off, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_+500V_loadoff_pes` | Bus surge +500 V / 2 ohm line to line, outputs off, TVS PES, bus 26 V | pass |
| `S1_bus_surge_-500V_loadon_typ` | Bus surge -500 V / 2 ohm line to line, outputs on, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_-500V_loadon_pes` | Bus surge -500 V / 2 ohm line to line, outputs on, TVS PES, bus 26 V | C10 fail, C11 fail, C19 fail |
| `S1_bus_surge_-500V_loadoff_typ` | Bus surge -500 V / 2 ohm line to line, outputs off, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_-500V_loadoff_pes` | Bus surge -500 V / 2 ohm line to line, outputs off, TVS PES, bus 26 V | pass |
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
| `H3_ledplus_to_0V` | LED+ terminal shorted to bus 0 V (lamp disconnected) | F3 expected |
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
