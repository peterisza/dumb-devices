# 24 V AC irrigation valve driver (4 channels): fault, surge and ESD simulations

Generated 2026-12-06 from `24V-ac-valve-driver.kicad_sch` with ngspice 47. These are model estimates. See [simulation method](METHOD.md).

The project screens MCU pin injection at **3 mA during brief events** and **0.3 mA in sustained conditions**. These are project assumptions. The [current calculation](METHOD.md#mcu-pin-injection) separates diode conduction from junction charging.

Board: 4-channel irrigation valve driver (AT8236 H-bridges). **This is the older design generation and it is expected not to pass**: the DATA transmitter has no PTC, the 5 x 20 mm fuse holders have no fuse rating in the BOM (modelled as 50 mOhm links, so no fuse ever opens in these runs), and the valve outputs go out on up to 100 m of buried cable. The results show what the next revision has to fix. Load: 30 ohm / 0.15 H valves on 100 m of 2 x 1 mm2 cable. The operating point does not converge with an H-bridge driving the inductive valve, so valve 1 is switched on 1 us into each run; at the fault instant (100 us) its current is still about 15 mA instead of its 0.7 A steady value, which makes no difference for the short and surge results. The AT8236 model is behavioural and the least certain part of this package: after its over-current trip it shows a fast chatter of about 1...1.5 A in the output-short runs that is probably a model artifact; the peak values before the trip are the meaningful result.

## Summary

39 simulation runs, 2235 part checks in total. **20 part checks are exceeded or marginal**, listed under Findings.

| Group | Test | Runs | Result | Worst stress (percent of its limit) |
| --- | --- | --- | --- | --- |
| S1 | Bus power surge | 8 | C13 fail, C4 fail, C8 fail, D3 fail, D5 fail, Q1 fail, U1 fail, U2 fail, U3 fail, U5 fail, U7 fail | Q1 Id peak: 676 % |
| S2 | DATA surge | 4 | pass | U8 VDD max: 83 % |
| S3 | Output-port surge | 4 | U1 fail, U2 fail, U3 fail, U5 fail | U1 ISEN below 0 V: 682 % |
| E1 | ESD | 12 | U1 fail, U2 fail, U3 fail, U5 fail | U1 ISEN below 0 V: 642 % |
| H1 | Output hard shorts | 2 | U1 fail, U2 fail, U3 fail, U5 fail | U1 ISEN max: 244 % |
| H2 | Double faults (fast protection dead) | 2 | U1 fail, U2 fail, U3 fail, U5 fail | U1 ISEN max: 285 % |
| N | Normal operation | 1 | pass | U8 VDD max: 83 % |
| M1 | Reverse polarity | 1 | pass | C13 abs(V) max: 52 % |
| M2 | DATA shorted to +24 V while transmitting | 2 | pass | U8 VDD max: 83 % |
| M3 | 24 V and DATA swapped | 1 | pass | U8 VDD max: 83 % |
| M4 | DATA and 0 V swapped | 1 | pass | U8 VDD max: 83 % |
| P1 | Hot plug | 1 | Q1 fail | Q1 Id peak: 159 % |

## Findings

- **U1 AT8236, ISEN below 0 V: 2.05 V against 0.30 V (FAIL)** in 5 runs, worst `S3_valve_surge_-1kV_off`. min -2.05 V.
- **U2 AT8236, ISEN below 0 V: 2.05 V against 0.30 V (FAIL)** in 5 runs, worst `S3_valve_surge_-1kV_off`. min -2.05 V.
- **U3 AT8236, ISEN below 0 V: 2.05 V against 0.30 V (FAIL)** in 5 runs, worst `S3_valve_surge_-1kV_off`. min -2.05 V.
- **U5 AT8236, ISEN below 0 V: 2.05 V against 0.30 V (FAIL)** in 5 runs, worst `S3_valve_surge_-1kV_off`. min -2.05 V.
- **Q1 HL2309, Id peak: 33.8 A against 5.00 A (FAIL)** in 9 runs, worst `S1_bus_surge_+500V_loadoff_pes`. 100 ns average (instantaneous 33.8 A); IDM 5 A (10 us) scaled by equal I2t to 12.9 us width (max 3x).
- **U1 AT8236, Output current peak: 31.4 A against 6.00 A (FAIL)** in 11 runs, worst `E1_esd_VALVE1_+8kV`.
- **U1 AT8236, ISEN max: 1.43 V against 0.50 V (FAIL)** in 3 runs, worst `H3_valve_wire_to_bus24V`.
- **U2 AT8236, ISEN max: 1.43 V against 0.50 V (FAIL)** in 3 runs, worst `H3_valve_wire_to_bus24V`.
- **U3 AT8236, ISEN max: 1.43 V against 0.50 V (FAIL)** in 3 runs, worst `H3_valve_wire_to_bus24V`.
- **U5 AT8236, ISEN max: 1.43 V against 0.50 V (FAIL)** in 3 runs, worst `H3_valve_wire_to_bus24V`.
- **C13 100nF 50V, |V| max: 98.1 V against 50.0 V (FAIL)** in 8 runs, worst `S1_bus_surge_-500V_loadoff_pes`.
- **D3 SMBJ26CA, Peak power (sqrt-t rating): 1.03e+04 W against 6.2e+03 W (FAIL)** in 4 runs, worst `S1_bus_surge_-500V_loadoff_typ`. E = 140 mJ, eq. width 9.4 us.
- **D5 SS14, Reverse V max: 47.7 V against 40.0 V (FAIL)** in 8 runs, worst `S1_bus_surge_-500V_loadon_pes`.
- **C4 GRM21BR61H106KE43L 10uF 50V, |V| max: 55.6 V against 50.0 V (FAIL)** in 2 runs, worst `S1_bus_surge_+500V_loadoff_typ`. 10 uF 50 V at 24 V counted as 3.5 uF (DC bias).
- **C8 GRM21BR61H106KE43L 10uF 50V, |V| max: 55.6 V against 50.0 V (FAIL)** in 2 runs, worst `S1_bus_surge_+500V_loadoff_typ`. 10 uF 50 V at 24 V counted as 3.5 uF (DC bias).
- **U7 LR8352A-T50, VIN max: 55.6 V against 50.0 V (FAIL)** in 2 runs, worst `S1_bus_surge_+500V_loadoff_typ`.
- **U1 AT8236, VM max: 41.9 V against 40.0 V (FAIL)** in 2 runs, worst `S1_bus_surge_+500V_loadon_pes`.
- **U2 AT8236, VM max: 41.9 V against 40.0 V (FAIL)** in 2 runs, worst `S1_bus_surge_+500V_loadon_pes`.
- **U3 AT8236, VM max: 41.9 V against 40.0 V (FAIL)** in 2 runs, worst `S1_bus_surge_+500V_loadon_pes`.
- **U5 AT8236, VM max: 41.9 V against 40.0 V (FAIL)** in 2 runs, worst `S1_bus_surge_+500V_loadon_pes`.
- Pin injection current max (normal) on PY32F002BF15P6TR reached 0.19 mA against the project limit of 0.30 mA in `S3_valve_surge_-1kV_off` (to VDD pin 8 (OUTPUT_SENSE)).
- Pin injection current max (transient) on PY32F002BF15P6TR reached 0.57 mA against the project limit of 3.00 mA in `S1_bus_surge_-500V_loadoff_pes` (from VSS pin 15 (VBUS_SENSE)).

## Charts

**Normal operation: valve 1 driven with 60 Hz polarity reversal (120 Hz switching), 50 ms** (`N1_normal_120Hz`)

![N1_normal_120Hz](charts/N1_normal_120Hz.png)

**Valve 1 terminals shorted while driven** (`H1_valve_terminals_shorted`)

![H1_valve_terminals_shorted](charts/H1_valve_terminals_shorted.png)

**Surge +1000 V / 42 ohm on valve wire 1_O1 to 0 V (outdoor buried cable), valve off** (`S3_valve_surge_+1kV_off`)

![S3_valve_surge_+1kV_off](charts/S3_valve_surge_+1kV_off.png)

**ESD +8 kV contact into VALVE1, return 0 V, outputs on** (`E1_esd_VALVE1_+8kV`)

![E1_esd_VALVE1_+8kV](charts/E1_esd_VALVE1_+8kV.png)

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
| C2 | ERS1HM331G13OT | abs(V) max | 41.9 V | 50.0 V | 84 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| C4 | GRM21BR61H106KE43L 10uF 50V | abs(V) max | 55.6 V | 50.0 V | 111 | FAIL | `S1_bus_surge_+500V_loadoff_typ` |
| C8 | GRM21BR61H106KE43L 10uF 50V | abs(V) max | 55.6 V | 50.0 V | 111 | FAIL | `S1_bus_surge_+500V_loadoff_typ` |
| C9 | GRM21BR61H106KE43L 10uF 50V | abs(V) max | 5.00 V | 50.0 V | 10 | PASS | `S3_valve_surge_+1kV_on` |
| C13 | 100nF 50V | abs(V) max | 98.1 V | 50.0 V | 196 | FAIL | `S1_bus_surge_-500V_loadoff_pes` |
| C15 | 100nF 50V | abs(V) max | 5.00 V | 50.0 V | 10 | PASS | `S3_valve_surge_+1kV_on` |
| C16 | 100nF 50V | abs(V) max | 41.9 V | 50.0 V | 84 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| C17 | 100nF 50V | abs(V) max | 41.9 V | 50.0 V | 84 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| C18 | 100nF 50V | abs(V) max | 41.9 V | 50.0 V | 84 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| C19 | 100nF 50V | abs(V) max | 41.9 V | 50.0 V | 84 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| C20 | 100nF 50V | abs(V) max | 0.87 V | 50.0 V | 2 | PASS | `M3_24V_DATA_swapped` |
| C21 | 100nF 50V | abs(V) max | 0.87 V | 50.0 V | 2 | PASS | `M3_24V_DATA_swapped` |
| C22 | 100nF 50V | abs(V) max | 0.87 V | 50.0 V | 2 | PASS | `M3_24V_DATA_swapped` |
| C23 | 100nF 50V | abs(V) max | 0.87 V | 50.0 V | 2 | PASS | `M3_24V_DATA_swapped` |
| D1 | SMBJ26CA | Peak power (sqrt-t rating) | 772 W | 5.48e+03 W | 14 | PASS | `S2_data_surge_-1kV_idle` |
| D2 | SM4007PL | Forward I peak (pulse-scaled) | 27.6 A | 300 A | 9 | PASS | `S1_bus_surge_+500V_loadoff_pes` |
| D2 | SM4007PL | Reverse V max | 63.5 V | 1e+03 V | 6 | PASS | `S1_bus_surge_+500V_loadoff_pes` |
| D3 | SMBJ26CA | Peak power (sqrt-t rating) | 1.03e+04 W | 6.2e+03 W | 166 | FAIL | `S1_bus_surge_-500V_loadoff_typ` |
| D5 | SS14 | Forward I peak (pulse-scaled) | 164 A | 300 A | 55 | PASS | `S1_bus_surge_+500V_loadoff_pes` |
| D5 | SS14 | Reverse V max | 47.7 V | 40.0 V | 119 | FAIL | `S1_bus_surge_-500V_loadon_pes` |
| Q1 | HL2309 | Id peak | 33.8 A | 5.00 A | 676 | FAIL | `S1_bus_surge_+500V_loadoff_pes` |
| Q1 | HL2309 | Tj rise (Zth est.) | 0.000324 K | 90.0 K | 0 | PASS | `S1_bus_surge_+500V_loadoff_typ` |
| Q1 | HL2309 | Vds max | -26.0 V | 60.0 V | 43 | PASS | `M1_reverse_polarity` |
| Q1 | HL2309 | Vgs max / min | 9.37 V | 20.0 V | 47 | PASS | `E1_esd_24V_-8kV` |
| Q2 | HL2310A | Id peak | 2.05 A | 10.0 A | 21 | PASS | `S2_data_surge_-1kV_tx` |
| Q2 | HL2310A | Tj rise (Zth est.) | 1.39 K | 90.0 K | 2 | PASS | `M2_data_to_24V_tx_ptc3.8` |
| Q2 | HL2310A | Vds max | 47.2 V | 60.0 V | 79 | PASS | `S2_data_surge_+1kV_idle` |
| Q2 | HL2310A | Vgs max / min | 5.06 V | 20.0 V | 25 | PASS | `S2_data_surge_+1kV_tx` |
| U1 | AT8236 | ISEN below 0 V | 2.05 V | 0.30 V | 682 | FAIL | `S3_valve_surge_-1kV_off` |
| U1 | AT8236 | ISEN max | 1.43 V | 0.50 V | 285 | FAIL | `H3_valve_wire_to_bus24V` |
| U1 | AT8236 | Output current peak | 31.4 A | 6.00 A | 523 | FAIL | `E1_esd_VALVE1_+8kV` |
| U1 | AT8236 | VM max | 41.9 V | 40.0 V | 105 | FAIL | `S1_bus_surge_+500V_loadon_pes` |
| U2 | AT8236 | ISEN below 0 V | 2.05 V | 0.30 V | 682 | FAIL | `S3_valve_surge_-1kV_off` |
| U2 | AT8236 | ISEN max | 1.43 V | 0.50 V | 285 | FAIL | `H3_valve_wire_to_bus24V` |
| U2 | AT8236 | Output current peak | 0.15 A | 6.00 A | 3 | PASS | `E1_esd_VALVE1_-8kV` |
| U2 | AT8236 | VM max | 41.9 V | 40.0 V | 105 | FAIL | `S1_bus_surge_+500V_loadon_pes` |
| U3 | AT8236 | ISEN below 0 V | 2.05 V | 0.30 V | 682 | FAIL | `S3_valve_surge_-1kV_off` |
| U3 | AT8236 | ISEN max | 1.43 V | 0.50 V | 285 | FAIL | `H3_valve_wire_to_bus24V` |
| U3 | AT8236 | Output current peak | 0.15 A | 6.00 A | 3 | PASS | `E1_esd_VALVE1_-8kV` |
| U3 | AT8236 | VM max | 41.9 V | 40.0 V | 105 | FAIL | `S1_bus_surge_+500V_loadon_pes` |
| U5 | AT8236 | ISEN below 0 V | 2.05 V | 0.30 V | 682 | FAIL | `S3_valve_surge_-1kV_off` |
| U5 | AT8236 | ISEN max | 1.43 V | 0.50 V | 285 | FAIL | `H3_valve_wire_to_bus24V` |
| U5 | AT8236 | Output current peak | 0.15 A | 6.00 A | 3 | PASS | `E1_esd_VALVE1_-8kV` |
| U5 | AT8236 | VM max | 41.9 V | 40.0 V | 105 | FAIL | `S1_bus_surge_+500V_loadon_pes` |
| U7 | LR8352A-T50 | VIN below 0 V | 5.19e-06 V | 0.30 V | 0 | PASS | `P1_hot_plug_26V` |
| U7 | LR8352A-T50 | VIN max | 55.6 V | 50.0 V | 111 | FAIL | `S1_bus_surge_+500V_loadoff_typ` |
| U8 | PY32F002BF15P6TR | Pin injection current max (normal) | 0.000188 A | 0.0003 A | 63 | EXC | `S3_valve_surge_-1kV_off` |
| U8 | PY32F002BF15P6TR | Pin injection current max (transient) | 0.000566 A | 0.003 A | 19 | EXC | `S1_bus_surge_-500V_loadoff_pes` |
| U8 | PY32F002BF15P6TR | VDD max | 5.00 V | 6.00 V | 83 | PASS | `S3_valve_surge_+1kV_on` |

## Runs

| Run | Description | Result |
| --- | --- | --- |
| `S1_bus_surge_+500V_loadon_typ` | Bus surge +500 V / 2 ohm line to line, outputs on, TVS TYP, bus 24 V | C13 fail, D5 fail, Q1 fail |
| `S1_bus_surge_+500V_loadon_pes` | Bus surge +500 V / 2 ohm line to line, outputs on, TVS PES, bus 26 V | C13 fail, D5 fail, Q1 fail, U1 fail, U2 fail, U3 fail, U5 fail |
| `S1_bus_surge_+500V_loadoff_typ` | Bus surge +500 V / 2 ohm line to line, outputs off, TVS TYP, bus 24 V | C13 fail, C4 fail, C8 fail, D5 fail, Q1 fail, U7 fail |
| `S1_bus_surge_+500V_loadoff_pes` | Bus surge +500 V / 2 ohm line to line, outputs off, TVS PES, bus 26 V | C13 fail, C4 fail, C8 fail, D5 fail, Q1 fail, U1 fail, U2 fail, U3 fail, U5 fail, U7 fail |
| `S1_bus_surge_-500V_loadon_typ` | Bus surge -500 V / 2 ohm line to line, outputs on, TVS TYP, bus 24 V | C13 fail, D3 fail, D5 fail, Q1 fail |
| `S1_bus_surge_-500V_loadon_pes` | Bus surge -500 V / 2 ohm line to line, outputs on, TVS PES, bus 26 V | C13 fail, D3 fail, D5 fail, Q1 fail |
| `S1_bus_surge_-500V_loadoff_typ` | Bus surge -500 V / 2 ohm line to line, outputs off, TVS TYP, bus 24 V | C13 fail, D3 fail, D5 fail, Q1 fail |
| `S1_bus_surge_-500V_loadoff_pes` | Bus surge -500 V / 2 ohm line to line, outputs off, TVS PES, bus 26 V | C13 fail, D3 fail, D5 fail, Q1 fail |
| `S2_data_surge_+1kV_idle` | DATA surge +1000 V / 42 ohm to 0 V, transmitter off, TVS PES | pass |
| `S2_data_surge_+1kV_tx` | DATA surge +1000 V / 42 ohm to 0 V, transmitter on, TVS PES | pass |
| `S2_data_surge_-1kV_idle` | DATA surge -1000 V / 42 ohm to 0 V, transmitter off, TVS PES | pass |
| `S2_data_surge_-1kV_tx` | DATA surge -1000 V / 42 ohm to 0 V, transmitter on, TVS PES | pass |
| `S3_valve_surge_+1kV_on` | Surge +1000 V / 42 ohm on valve wire 1_O1 to 0 V (outdoor buried cable), valve driven | U1 fail |
| `S3_valve_surge_+1kV_off` | Surge +1000 V / 42 ohm on valve wire 1_O1 to 0 V (outdoor buried cable), valve off | U1 fail |
| `S3_valve_surge_-1kV_on` | Surge -1000 V / 42 ohm on valve wire 1_O1 to 0 V (outdoor buried cable), valve driven | U1 fail, U2 fail, U3 fail, U5 fail |
| `S3_valve_surge_-1kV_off` | Surge -1000 V / 42 ohm on valve wire 1_O1 to 0 V (outdoor buried cable), valve off | U1 fail, U2 fail, U3 fail, U5 fail |
| `E1_esd_VALVE1_+8kV` | ESD +8 kV contact into VALVE1, return 0 V, outputs on | U1 fail |
| `E1_esd_VALVE1_-8kV` | ESD -8 kV contact into VALVE1, return 0 V, outputs on | U1 fail, U2 fail, U3 fail, U5 fail |
| `E1_esd_VALVE1_+4kV` | ESD +4 kV contact into VALVE1, return 0 V, outputs on | U1 fail |
| `E1_esd_VALVE1_-4kV` | ESD -4 kV contact into VALVE1, return 0 V, outputs on | U1 fail, U2 fail, U3 fail, U5 fail |
| `E1_esd_DATA_+8kV` | ESD +8 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_-8kV` | ESD -8 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_+4kV` | ESD +4 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_-4kV` | ESD -4 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_24V_+8kV` | ESD +8 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_-8kV` | ESD -8 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_+4kV` | ESD +4 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_-4kV` | ESD -4 kV contact into 24V, return 0 V, outputs on | pass |
| `H1_valve_terminals_shorted` | Valve 1 terminals shorted while driven | U1 fail, U2 fail, U3 fail, U5 fail |
| `H1_valve_short_farend` | Valve 1 shorted at the far end of 100 m of cable while driven | pass |
| `H2_valve_wire_to_0V` | Valve 1 wire (driven high) shorted to bus 0 V | U1 fail, U2 fail, U3 fail, U5 fail |
| `H3_valve_wire_to_bus24V` | Valve 1 wire (driven low) shorted to the bus 24 V terminal | U1 fail, U2 fail, U3 fail, U5 fail |
| `N1_normal_120Hz` | Normal operation: valve 1 driven with 60 Hz polarity reversal (120 Hz switching), 50 ms | pass |
| `M1_reverse_polarity` | Reverse polarity: bus 0 V on the 24 V terminal, bus +26 V on the 0 V terminal (steady state, 1 ms) | pass |
| `M2_data_to_24V_tx_ptc3.8` | DATA shorted to +24 V (1 uH), transmitter on, firmware releases after 50 us, PTC 3.8 ohm | pass |
| `M2_data_to_24V_tx_ptc30` | DATA shorted to +24 V (1 uH), transmitter on, firmware releases after 50 us, PTC 30 ohm | pass |
| `M3_24V_DATA_swapped` | 24 V and DATA wires swapped (26 V supply) (steady state, 1 ms) | pass |
| `M4_DATA_0V_swapped` | DATA and 0 V wires swapped (26 V supply) (steady state, 1 ms) | pass |
| `P1_hot_plug_26V` | Hot plug onto a live 26 V bus through 1 m of cable, TVS PES | Q1 fail |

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
