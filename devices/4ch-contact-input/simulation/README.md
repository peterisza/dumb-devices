# 4-channel contact input: fault, surge and ESD simulations

Generated 2026-12-09 from `4ch-contact-input.kicad_sch`. The schematic netlist matched the PCB netlist (`production/netlist.ipc`) with no differences.

Simulator: ngspice 47. Method, models, generators and how limits are judged: [METHOD.md](METHOD.md). The results use estimated models.

The project screens MCU pin injection at **3 mA during brief events** and **0.3 mA in sustained conditions**. These are project assumptions. The [current calculation](METHOD.md#mcu-pin-injection) separates diode conduction from junction charging.

Each of the four contact inputs uses a 10 kΩ pull-up from the switched rail PU, a 100 nF capacitor and SMAJ26CA at the terminal, and a 200 kΩ / 100 kΩ divider into the MCU. Q1 and Q2 switch the pull-up rail. C10 and R18 slow its edges.

**Comparison variants.** The S3 and E1 input tests use three configurations of the same schematic. `_tvs` is the fitted SMAJ26CA. `_notvs` leaves D1 out to test the 100 nF capacitor alone. `_steer` uses two DSK110 diodes to steer the surge into the bus TVS D9 or ground. The report retains the failures for the TVS-omitted comparison.

**Fitted input protection.** C1–C4 are Samsung CL21B104KCFNNNE (C28233), 100 nF, 100 V, 0805 X7R capacitors. In the fitted circuit C1 reached 43.2 V at ±500 V, 54.5 V at ±1 kV and 52.6 V during ±8 kV contact ESD. The ±1 kV runs stayed within the modeled limits, including 0.260 mA of MCU pin injection against the project's 3 mA transient threshold. The DATA surge reached 0.430 mA. Every failed check in this report comes from the diode-omitted comparison. [Samsung capacitor specification](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/893/CL21B104KCFNNNE_Spec.pdf)

**Sensitivity.** The ±1 kV, 42 Ω tests cover 24 V and 26 V bus supply, pull-ups on and off, and 10, 100 and 140 nF effective capacitance at C1. The fitted ±8 kV ESD tests also include the 10 and 140 nF corners. Samsung’s typical DC-bias curve at 25 °C gives about 80 nF at 24 V, 78 nF at 26 V and 46 nF at 54 V. The test corners use fixed effective capacitance to screen a wider range. An [auxiliary mounting-inductance check](METHOD.md#input-capacitor-sensitivity-to-mounting-inductance) stayed within the modeled limits with up to 5 nH in the capacitor branch. [Samsung DC-bias curve](https://product.samsungsem.com/mlcc/CL21B104KCFNNN.do)

**Input scan.** With 140 nF plus 2.1 nF of cable capacitance, a 17 V pull-up rail and 1% resistor corners, a first-order RC calculation reaches the MCU's high threshold about 1.45 ms after the rail settles. The suggested sample window is 2.5 ms.

**Remaining margins.** The fitted 10 kΩ pull-up sees 77.9 V peak against a 78.7 V amplitude screen based on the manufacturer's 5 s overload test and low-resistance tolerance. D1 reaches 1.36 kW at the worst peak-power corner. The modeled current pulse widths at half peak are about 6.5–11 µs, where the datasheet gives approximately 2–3 kW for one pulse at 25 °C with the specified copper area. The generic power checks in the table use approximate pulse-width scaling. Measure the clamp and verify component stress on hardware, including temperature and repeated pulses. [UNI-ROYAL resistor datasheet](https://www.mantech.co.za/datasheets/products/0603waf249kt5e.pdf#page=5) · [GOODWORK TVS datasheet](https://datasheet.lcsc.com/datasheet/pdf/a80e1e10308b613a2995351971a1558c.pdf?productCode=C2922197#page=2)

**Bus supply surge · Lab check.** Both TVS models kept the modeled parts within their checked limits during a single pulse. The worst pulse uses 31% of the fuse’s nominal melting I²t. Hongda recommends at most 25%. Repeated surges need testing. See the [short-pulse comparison](short-pulse/README.md). The summary below uses the original TVS model.

## Summary

81 simulation runs, 4243 part checks in total. **3 part checks are exceeded or marginal**, listed under Findings.

| Group | Test | Runs | Result | Worst stress (percent of its limit) |
| --- | --- | --- | --- | --- |
| S1 | Bus power surge | 8 | pass | Q2 Vds max: 92 % |
| S2 | DATA surge | 4 | pass | U10 abs(V) max: 92 % |
| S3 | Input surge (IN1 to COM) | 36 | C1 fail, R1 fail, R5 fail | R1 R1 abs(V) max (V): 739 % |
| E1 | ESD | 24 | pass | R1 R1 abs(V) max (V): 88 % |
| H1 | Input miswiring | 2 | pass | U8 VDD max: 83 % |
| H2 | Input miswiring | 1 | pass | U8 VDD max: 83 % |
| M1 | Reverse polarity | 1 | pass | D2 Reverse V max: 26 % |
| M2 | DATA shorted to +24 V while transmitting | 2 | pass | U8 VDD max: 83 % |
| M3 | 24 V and DATA swapped | 1 | pass | U8 VDD max: 83 % |
| M4 | DATA and 0 V swapped | 1 | pass | D8 Reverse V max: 26 % |
| P1 | Hot plug | 1 | pass | U8 VDD max: 55 % |

## Findings

- **R1 chip resistor 0603, R1 |V| max (V): 581 V against 78.7 V (FAIL)** in 4 runs, worst `S3_in_surge_-1kV_puon_notvs`. short-time overload amplitude screen for a 0603 chip resistor (78.7 V; 31.5 V continuous working voltage).
- **C1 100nF 100V, |V| max: 604 V against 100 V (FAIL)** in 4 runs, worst `S3_in_surge_+1kV_puon_notvs`.
- **R5 chip resistor 0603, R5 |V| max (V): 598 V against 150 V (FAIL)** in 4 runs, worst `S3_in_surge_+1kV_puon_notvs`. short-time overload amplitude screen for a 0603 chip resistor (150 V; 75 V continuous working voltage).
- Pin injection current max (normal) on PY32F002BF15P6TR reached 0.25 mA against the project limit of 0.30 mA in `S2_data_surge_+1kV_tx` (from VSS pin 3 (RX)).
- Pin injection current max (transient) on PY32F002BF15P6TR reached 2.93 mA against the project limit of 3.00 mA in `S3_in_surge_+1kV_puon_notvs` (to VDD pin 19 (IN1_MCU)).

## Charts

**Surge +0.5 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF** (`S3_in_surge_+0.5kV_puon_tvs`)

![S3_in_surge_+0.5kV_puon_tvs](charts/S3_in_surge_+0.5kV_puon_tvs.png)

**Surge +1 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF** (`S3_in_surge_+1kV_puon_tvs`)

![S3_in_surge_+1kV_puon_tvs](charts/S3_in_surge_+1kV_puon_tvs.png)

**Surge -1 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF** (`S3_in_surge_-1kV_puon_tvs`)

![S3_in_surge_-1kV_puon_tvs](charts/S3_in_surge_-1kV_puon_tvs.png)

**Surge +0.5 kV / 42 ohm, IN1 to COM, pull-ups on, without the TVS: 100 nF only** (`S3_in_surge_+0.5kV_puon_notvs`)

![S3_in_surge_+0.5kV_puon_notvs](charts/S3_in_surge_+0.5kV_puon_notvs.png)

**Surge +0.5 kV / 42 ohm, IN1 to COM, pull-ups on, steering diodes to VBUS / 0 V instead of the TVS** (`S3_in_surge_+0.5kV_puon_steer`)

![S3_in_surge_+0.5kV_puon_steer](charts/S3_in_surge_+0.5kV_puon_steer.png)

**ESD +8 kV contact into IN1, return COM, pull-ups on, as drawn: SMAJ26CA + 100 nF** (`E1_esd_IN1_+8kV_tvs`)

![E1_esd_IN1_+8kV_tvs](charts/E1_esd_IN1_+8kV_tvs.png)

**ESD +8 kV contact into IN1, return COM, pull-ups on, without the TVS: 100 nF only** (`E1_esd_IN1_+8kV_notvs`)

![E1_esd_IN1_+8kV_notvs](charts/E1_esd_IN1_+8kV_notvs.png)

**ESD +8 kV contact into IN1, return COM, pull-ups on, steering diodes to VBUS / 0 V instead of the TVS** (`E1_esd_IN1_+8kV_steer`)

![E1_esd_IN1_+8kV_steer](charts/E1_esd_IN1_+8kV_steer.png)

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
| C1 | 100nF 100V | abs(V) max | 604 V | 100 V | 604 | FAIL | `S3_in_surge_+1kV_puon_notvs` |
| C2 | 100nF 100V | abs(V) max | 28.0 V | 100 V | 28 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| C3 | 100nF 100V | abs(V) max | 28.0 V | 100 V | 28 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| C4 | 100nF 100V | abs(V) max | 28.0 V | 100 V | 28 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| C5 | 100nF 50V | abs(V) max | 5.01 V | 50.0 V | 10 | PASS | `S3_in_surge_+1kV_puon_notvs` |
| C8 | 10uF 50V | abs(V) max | 22.3 V | 50.0 V | 45 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| C9 | 10uF 50V | abs(V) max | 5.01 V | 50.0 V | 10 | PASS | `S3_in_surge_+1kV_puon_notvs` |
| C10 | 4.7nF 50V | abs(V) max | 26.5 V | 50.0 V | 53 | PASS | `S1_bus_surge_+500V_loadoff_pes` |
| C16 | 100nF 50V | abs(V) max | 0.005 V | 50.0 V | 0 | PASS | `S3_in_surge_+1kV_puon_notvs` |
| C17 | 100nF 50V | abs(V) max | 5.01 V | 50.0 V | 10 | PASS | `S3_in_surge_+1kV_puon_notvs` |
| D1 | SMAJ26CA | Peak power (sqrt-t rating) | 1.54e+03 W | 4.6e+03 W | 33 | PASS | `S3_in_surge_-1kV_puoff_tvs_cap140n_bus26` |
| D2 | 1N4148WS T4 | Reverse V max | 74.7 V | 100 V | 75 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| D5 | SMAJ26CA | Peak power (sqrt-t rating) | 998 W | 3.75e+03 W | 27 | PASS | `S2_data_surge_-1kV_idle` |
| D8 | DSK110 | Forward I peak (pulse-scaled) | 7.38 A | 250 A | 3 | PASS | `S2_data_surge_+1kV_tx` |
| D8 | DSK110 | Reverse V max | 83.3 V | 100 V | 83 | PASS | `E1_esd_DATA_-8kV` |
| D9 | 5.0SMDJ28CA | Peak power (sqrt-t rating) | 1.11e+04 W | 4.66e+04 W | 24 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| DST1 | DSK110 | DST1 I2t (A2s) | 0.00284 A2s | 2.60 A2s | 0 | PASS | `S3_in_surge_+1kV_puon_steer` |
| DST2 | DSK110 | DST2 I2t (A2s) | 0.0026 A2s | 2.60 A2s | 0 | PASS | `S3_in_surge_-1kV_puon_steer` |
| F2 | 1206T 3A63V | I2t in window | 0.44 A2s | 1.50 A2s | 30 | PASS | `S1_bus_surge_+500V_loadon_typ` |
| Q1 | MMBT5401 | abs(Ic) peak | 0.06 A | 0.60 A | 10 | PASS | `S3_in_surge_-1kV_puon_notvs` |
| Q1 | MMBT5401 | abs(Vce) max | 41.1 V | 150 V | 27 | PASS | `S3_in_surge_+1kV_puon_notvs` |
| Q2 | HL2310A | Id peak | 0.00292 A | 10.0 A | 0 | PASS | `S3_in_surge_+1kV_puon_notvs` |
| Q2 | HL2310A | Tj rise (Zth est.) | 7.44e-07 K | 90.0 K | 0 | PASS | `H1_in1_to_24V_puon` |
| Q2 | HL2310A | Vds max | 55.2 V | 60.0 V | 92 | PASS | `S1_bus_surge_+500V_loadoff_pes` |
| Q2 | HL2310A | Vgs max / min | 4.95 V | 20.0 V | 25 | PASS | `S3_in_surge_+1kV_puon_notvs` |
| Q7 | HL2310A | Id peak | 7.38 A | 10.0 A | 74 | PASS | `S2_data_surge_+1kV_tx` |
| Q7 | HL2310A | Tj rise (Zth est.) | 14.3 K | 90.0 K | 16 | PASS | `S2_data_surge_+1kV_idle` |
| Q7 | HL2310A | Vds max | 48.1 V | 60.0 V | 80 | PASS | `S2_data_surge_+1kV_idle` |
| Q7 | HL2310A | Vgs max / min | 6.60 V | 20.0 V | 33 | PASS | `E1_esd_DATA_+8kV` |
| R1 | chip resistor 0603 | R1 abs(V) max (V) | 581 V | 78.7 V | 739 | FAIL | `S3_in_surge_-1kV_puon_notvs` |
| R5 | chip resistor 0603 | R5 abs(V) max (V) | 598 V | 150 V | 399 | FAIL | `S3_in_surge_+1kV_puon_notvs` |
| R14 | chip resistor 0402 | R14 abs(V) max (V) | 5.78 V | 100 V | 6 | PASS | `S3_in_surge_+1kV_puon_notvs` |
| U7 | LR8352A-T50 | VIN below 0 V | 0.00254 V | 0.30 V | 1 | PASS | `M1_reverse_polarity` |
| U7 | LR8352A-T50 | VIN max | 22.3 V | 50.0 V | 45 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| U8 | PY32F002BF15P6TR | Pin injection current max (normal) | 0.000254 A | 0.0003 A | 85 | EXC | `S2_data_surge_+1kV_tx` |
| U8 | PY32F002BF15P6TR | Pin injection current max (transient) | 0.00293 A | 0.003 A | 98 | EXC | `S3_in_surge_+1kV_puon_notvs` |
| U8 | PY32F002BF15P6TR | VDD max | 5.01 V | 6.00 V | 83 | PASS | `S3_in_surge_+1kV_puon_notvs` |
| U10 | 0603L005/48AR | abs(V) max | 44.3 V | 48.0 V | 92 | PASS | `S2_data_surge_+1kV_tx` |

## Runs

| Run | Description | Result |
| --- | --- | --- |
| `S1_bus_surge_+500V_loadon_typ` | Bus surge +500 V / 2 ohm line to line, outputs on, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_+500V_loadon_pes` | Bus surge +500 V / 2 ohm line to line, outputs on, TVS PES, bus 26 V | pass |
| `S1_bus_surge_+500V_loadoff_typ` | Bus surge +500 V / 2 ohm line to line, outputs off, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_+500V_loadoff_pes` | Bus surge +500 V / 2 ohm line to line, outputs off, TVS PES, bus 26 V | pass |
| `S1_bus_surge_-500V_loadon_typ` | Bus surge -500 V / 2 ohm line to line, outputs on, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_-500V_loadon_pes` | Bus surge -500 V / 2 ohm line to line, outputs on, TVS PES, bus 26 V | pass |
| `S1_bus_surge_-500V_loadoff_typ` | Bus surge -500 V / 2 ohm line to line, outputs off, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_-500V_loadoff_pes` | Bus surge -500 V / 2 ohm line to line, outputs off, TVS PES, bus 26 V | pass |
| `S2_data_surge_+1kV_idle` | DATA surge +1000 V / 42 ohm to 0 V, transmitter off, TVS PES | pass |
| `S2_data_surge_+1kV_tx` | DATA surge +1000 V / 42 ohm to 0 V, transmitter on, TVS PES | pass |
| `S2_data_surge_-1kV_idle` | DATA surge -1000 V / 42 ohm to 0 V, transmitter off, TVS PES | pass |
| `S2_data_surge_-1kV_tx` | DATA surge -1000 V / 42 ohm to 0 V, transmitter on, TVS PES | pass |
| `S3_in_surge_+0.5kV_puon_tvs` | Surge +0.5 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF | pass; R1 abs(V) max (V) = 56.9; R5 abs(V) max (V) = 37.7; R14 abs(V) max (V) = 5.63; C1 abs(V) max (V) = 43.3 |
| `S3_in_surge_-0.5kV_puon_tvs` | Surge -0.5 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF | pass; R1 abs(V) max (V) = 66.2; R5 abs(V) max (V) = 41.6; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 42.2 |
| `S3_in_surge_+1kV_puon_tvs` | Surge +1 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF | pass; R1 abs(V) max (V) = 57.8; R5 abs(V) max (V) = 48.5; R14 abs(V) max (V) = 5.65; C1 abs(V) max (V) = 54.2 |
| `S3_in_surge_-1kV_puon_tvs` | Surge -1 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF | pass; R1 abs(V) max (V) = 76.8; R5 abs(V) max (V) = 52.2; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 52.8 |
| `S3_in_surge_+0.5kV_puoff_tvs` | Surge +0.5 kV / 42 ohm, IN1 to COM, pull-ups off, as drawn: SMAJ26CA + 100 nF | pass; R1 abs(V) max (V) = 36.1; R5 abs(V) max (V) = 37.0; R14 abs(V) max (V) = 5.63; C1 abs(V) max (V) = 42.6 |
| `S3_in_surge_-0.5kV_puoff_tvs` | Surge -0.5 kV / 42 ohm, IN1 to COM, pull-ups off, as drawn: SMAJ26CA + 100 nF | pass; R1 abs(V) max (V) = 42.3; R5 abs(V) max (V) = 42.4; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 43.0 |
| `S3_in_surge_+1kV_puoff_tvs` | Surge +1 kV / 42 ohm, IN1 to COM, pull-ups off, as drawn: SMAJ26CA + 100 nF | pass; R1 abs(V) max (V) = 42.8; R5 abs(V) max (V) = 47.7; R14 abs(V) max (V) = 5.64; C1 abs(V) max (V) = 53.3 |
| `S3_in_surge_-1kV_puoff_tvs` | Surge -1 kV / 42 ohm, IN1 to COM, pull-ups off, as drawn: SMAJ26CA + 100 nF | pass; R1 abs(V) max (V) = 52.7; R5 abs(V) max (V) = 52.8; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 53.4 |
| `S3_in_surge_+0.5kV_puon_notvs` | Surge +0.5 kV / 42 ohm, IN1 to COM, pull-ups on, without the TVS: 100 nF only | C1 fail, R1 fail, R5 fail; R1 abs(V) max (V) = 271; R5 abs(V) max (V) = 308; R14 abs(V) max (V) = 5.73; C1 abs(V) max (V) = 313 |
| `S3_in_surge_-0.5kV_puon_notvs` | Surge -0.5 kV / 42 ohm, IN1 to COM, pull-ups on, without the TVS: 100 nF only | C1 fail, R1 fail, R5 fail; R1 abs(V) max (V) = 291; R5 abs(V) max (V) = 266; R14 abs(V) max (V) = 5.59; C1 abs(V) max (V) = 267 |
| `S3_in_surge_+1kV_puon_notvs` | Surge +1 kV / 42 ohm, IN1 to COM, pull-ups on, without the TVS: 100 nF only | C1 fail, R1 fail, R5 fail; R1 abs(V) max (V) = 539; R5 abs(V) max (V) = 598; R14 abs(V) max (V) = 5.78; C1 abs(V) max (V) = 604 |
| `S3_in_surge_-1kV_puon_notvs` | Surge -1 kV / 42 ohm, IN1 to COM, pull-ups on, without the TVS: 100 nF only | C1 fail, R1 fail, R5 fail; R1 abs(V) max (V) = 581; R5 abs(V) max (V) = 557; R14 abs(V) max (V) = 5.59; C1 abs(V) max (V) = 557 |
| `S3_in_surge_+0.5kV_puon_steer` | Surge +0.5 kV / 42 ohm, IN1 to COM, pull-ups on, steering diodes to VBUS / 0 V instead of the TVS | pass; R1 abs(V) max (V) = 24.4; R5 abs(V) max (V) = 30.4; R14 abs(V) max (V) = 5.63; C1 abs(V) max (V) = 36.1; DST1 peak current (A) = 12.6; DST1 I2t (A2s) = 0.000716; DST2 peak current (A) = 0.67; DST2 I2t (A2s) = 4.54e-05 |
| `S3_in_surge_-0.5kV_puon_steer` | Surge -0.5 kV / 42 ohm, IN1 to COM, pull-ups on, steering diodes to VBUS / 0 V instead of the TVS | pass; R1 abs(V) max (V) = 25.1; R5 abs(V) max (V) = 19.1; R14 abs(V) max (V) = 5.60; C1 abs(V) max (V) = 24.7; DST1 peak current (A) = 0.68; DST1 I2t (A2s) = 4.74e-05; DST2 peak current (A) = 9.73; DST2 I2t (A2s) = 0.000601 |
| `S3_in_surge_+1kV_puon_steer` | Surge +1 kV / 42 ohm, IN1 to COM, pull-ups on, steering diodes to VBUS / 0 V instead of the TVS | pass; R1 abs(V) max (V) = 24.5; R5 abs(V) max (V) = 31.6; R14 abs(V) max (V) = 5.63; C1 abs(V) max (V) = 37.2; DST1 peak current (A) = 23.4; DST1 I2t (A2s) = 0.00284; DST2 peak current (A) = 1.43; DST2 I2t (A2s) = 0.000207 |
| `S3_in_surge_-1kV_puon_steer` | Surge -1 kV / 42 ohm, IN1 to COM, pull-ups on, steering diodes to VBUS / 0 V instead of the TVS | pass; R1 abs(V) max (V) = 25.8; R5 abs(V) max (V) = 19.5; R14 abs(V) max (V) = 5.60; C1 abs(V) max (V) = 25.1; DST1 peak current (A) = 1.44; DST1 I2t (A2s) = 0.000211; DST2 peak current (A) = 19.9; DST2 I2t (A2s) = 0.0026 |
| `S3_in_surge_+1kV_puon_tvs_cap10n` | Surge +1 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF, 10 nF effective C1 | pass; R1 abs(V) max (V) = 57.8; R5 abs(V) max (V) = 48.2; R14 abs(V) max (V) = 5.64; C1 abs(V) max (V) = 53.9 |
| `S3_in_surge_+1kV_puon_tvs_cap140n` | Surge +1 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF, 140 nF effective C1 | pass; R1 abs(V) max (V) = 57.8; R5 abs(V) max (V) = 48.5; R14 abs(V) max (V) = 5.65; C1 abs(V) max (V) = 54.2 |
| `S3_in_surge_-1kV_puon_tvs_cap10n` | Surge -1 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF, 10 nF effective C1 | pass; R1 abs(V) max (V) = 76.7; R5 abs(V) max (V) = 52.1; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 52.7 |
| `S3_in_surge_-1kV_puon_tvs_cap140n` | Surge -1 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF, 140 nF effective C1 | pass; R1 abs(V) max (V) = 77.0; R5 abs(V) max (V) = 52.4; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 53.0 |
| `S3_in_surge_+1kV_puoff_tvs_cap10n` | Surge +1 kV / 42 ohm, IN1 to COM, pull-ups off, as drawn: SMAJ26CA + 100 nF, 10 nF effective C1 | pass; R1 abs(V) max (V) = 42.7; R5 abs(V) max (V) = 47.6; R14 abs(V) max (V) = 5.64; C1 abs(V) max (V) = 53.3 |
| `S3_in_surge_+1kV_puoff_tvs_cap140n` | Surge +1 kV / 42 ohm, IN1 to COM, pull-ups off, as drawn: SMAJ26CA + 100 nF, 140 nF effective C1 | pass; R1 abs(V) max (V) = 42.8; R5 abs(V) max (V) = 47.7; R14 abs(V) max (V) = 5.64; C1 abs(V) max (V) = 53.3 |
| `S3_in_surge_-1kV_puoff_tvs_cap10n` | Surge -1 kV / 42 ohm, IN1 to COM, pull-ups off, as drawn: SMAJ26CA + 100 nF, 10 nF effective C1 | pass; R1 abs(V) max (V) = 52.6; R5 abs(V) max (V) = 52.6; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 53.3 |
| `S3_in_surge_-1kV_puoff_tvs_cap140n` | Surge -1 kV / 42 ohm, IN1 to COM, pull-ups off, as drawn: SMAJ26CA + 100 nF, 140 nF effective C1 | pass; R1 abs(V) max (V) = 53.0; R5 abs(V) max (V) = 53.1; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 53.7 |
| `S3_in_surge_+1kV_puon_tvs_bus26` | Surge +1 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF, 26 V bus | pass; R1 abs(V) max (V) = 59.4; R5 abs(V) max (V) = 48.6; R14 abs(V) max (V) = 5.65; C1 abs(V) max (V) = 54.2 |
| `S3_in_surge_-1kV_puon_tvs_bus26` | Surge -1 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF, 26 V bus | pass; R1 abs(V) max (V) = 77.9; R5 abs(V) max (V) = 52.3; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 53.0 |
| `S3_in_surge_+1kV_puoff_tvs_bus26` | Surge +1 kV / 42 ohm, IN1 to COM, pull-ups off, as drawn: SMAJ26CA + 100 nF, 26 V bus | pass; R1 abs(V) max (V) = 42.8; R5 abs(V) max (V) = 47.7; R14 abs(V) max (V) = 5.64; C1 abs(V) max (V) = 53.3 |
| `S3_in_surge_-1kV_puoff_tvs_bus26` | Surge -1 kV / 42 ohm, IN1 to COM, pull-ups off, as drawn: SMAJ26CA + 100 nF, 26 V bus | pass; R1 abs(V) max (V) = 53.3; R5 abs(V) max (V) = 52.9; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 53.6 |
| `S3_in_surge_+1kV_puon_tvs_cap10n_bus26` | Surge +1 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF, 10 nF effective C1, 26 V bus | pass; R1 abs(V) max (V) = 59.4; R5 abs(V) max (V) = 48.4; R14 abs(V) max (V) = 5.64; C1 abs(V) max (V) = 54.0 |
| `S3_in_surge_+1kV_puon_tvs_cap140n_bus26` | Surge +1 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF, 140 nF effective C1, 26 V bus | pass; R1 abs(V) max (V) = 59.4; R5 abs(V) max (V) = 48.4; R14 abs(V) max (V) = 5.65; C1 abs(V) max (V) = 54.1 |
| `S3_in_surge_-1kV_puon_tvs_cap10n_bus26` | Surge -1 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF, 10 nF effective C1, 26 V bus | pass; R1 abs(V) max (V) = 77.7; R5 abs(V) max (V) = 52.1; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 52.8 |
| `S3_in_surge_-1kV_puon_tvs_cap140n_bus26` | Surge -1 kV / 42 ohm, IN1 to COM, pull-ups on, as drawn: SMAJ26CA + 100 nF, 140 nF effective C1, 26 V bus | pass; R1 abs(V) max (V) = 77.9; R5 abs(V) max (V) = 52.3; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 53.0 |
| `S3_in_surge_+1kV_puoff_tvs_cap10n_bus26` | Surge +1 kV / 42 ohm, IN1 to COM, pull-ups off, as drawn: SMAJ26CA + 100 nF, 10 nF effective C1, 26 V bus | pass; R1 abs(V) max (V) = 42.7; R5 abs(V) max (V) = 47.6; R14 abs(V) max (V) = 5.64; C1 abs(V) max (V) = 53.3 |
| `S3_in_surge_+1kV_puoff_tvs_cap140n_bus26` | Surge +1 kV / 42 ohm, IN1 to COM, pull-ups off, as drawn: SMAJ26CA + 100 nF, 140 nF effective C1, 26 V bus | pass; R1 abs(V) max (V) = 42.7; R5 abs(V) max (V) = 47.6; R14 abs(V) max (V) = 5.64; C1 abs(V) max (V) = 53.2 |
| `S3_in_surge_-1kV_puoff_tvs_cap10n_bus26` | Surge -1 kV / 42 ohm, IN1 to COM, pull-ups off, as drawn: SMAJ26CA + 100 nF, 10 nF effective C1, 26 V bus | pass; R1 abs(V) max (V) = 53.0; R5 abs(V) max (V) = 52.6; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 53.3 |
| `S3_in_surge_-1kV_puoff_tvs_cap140n_bus26` | Surge -1 kV / 42 ohm, IN1 to COM, pull-ups off, as drawn: SMAJ26CA + 100 nF, 140 nF effective C1, 26 V bus | pass; R1 abs(V) max (V) = 53.5; R5 abs(V) max (V) = 53.2; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 53.9 |
| `E1_esd_IN1_+8kV_tvs` | ESD +8 kV contact into IN1, return COM, pull-ups on, as drawn: SMAJ26CA + 100 nF | pass; R1 abs(V) max (V) = 10.8; R5 abs(V) max (V) = 29.2; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 34.8 |
| `E1_esd_IN1_-8kV_tvs` | ESD -8 kV contact into IN1, return COM, pull-ups on, as drawn: SMAJ26CA + 100 nF | pass; R1 abs(V) max (V) = 14.6; R5 abs(V) max (V) = 17.5; R14 abs(V) max (V) = 5.59; C1 abs(V) max (V) = 23.1 |
| `E1_esd_IN1_+4kV_tvs` | ESD +4 kV contact into IN1, return COM, pull-ups on, as drawn: SMAJ26CA + 100 nF | pass; R1 abs(V) max (V) = 5.92; R5 abs(V) max (V) = 24.3; R14 abs(V) max (V) = 5.61; C1 abs(V) max (V) = 29.9 |
| `E1_esd_IN1_-4kV_tvs` | ESD -4 kV contact into IN1, return COM, pull-ups on, as drawn: SMAJ26CA + 100 nF | pass; R1 abs(V) max (V) = 7.75; R5 abs(V) max (V) = 17.5; R14 abs(V) max (V) = 5.59; C1 abs(V) max (V) = 23.1 |
| `E1_esd_IN1_+8kV_notvs` | ESD +8 kV contact into IN1, return COM, pull-ups on, without the TVS: 100 nF only | pass; R1 abs(V) max (V) = 12.8; R5 abs(V) max (V) = 31.2; R14 abs(V) max (V) = 5.63; C1 abs(V) max (V) = 36.8 |
| `E1_esd_IN1_-8kV_notvs` | ESD -8 kV contact into IN1, return COM, pull-ups on, without the TVS: 100 nF only | pass; R1 abs(V) max (V) = 14.6; R5 abs(V) max (V) = 17.5; R14 abs(V) max (V) = 5.59; C1 abs(V) max (V) = 23.1 |
| `E1_esd_IN1_+4kV_notvs` | ESD +4 kV contact into IN1, return COM, pull-ups on, without the TVS: 100 nF only | pass; R1 abs(V) max (V) = 5.95; R5 abs(V) max (V) = 24.3; R14 abs(V) max (V) = 5.61; C1 abs(V) max (V) = 29.9 |
| `E1_esd_IN1_-4kV_notvs` | ESD -4 kV contact into IN1, return COM, pull-ups on, without the TVS: 100 nF only | pass; R1 abs(V) max (V) = 7.78; R5 abs(V) max (V) = 17.5; R14 abs(V) max (V) = 5.59; C1 abs(V) max (V) = 23.1 |
| `E1_esd_IN1_+8kV_steer` | ESD +8 kV contact into IN1, return COM, pull-ups on, steering diodes to VBUS / 0 V instead of the TVS | pass; R1 abs(V) max (V) = 20.6; R5 abs(V) max (V) = 29.4; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 35.0; DST1 peak current (A) = 4.33; DST1 I2t (A2s) = 7.74e-06; DST2 peak current (A) = 0.00334; DST2 I2t (A2s) = 2.78e-13 |
| `E1_esd_IN1_-8kV_steer` | ESD -8 kV contact into IN1, return COM, pull-ups on, steering diodes to VBUS / 0 V instead of the TVS | pass; R1 abs(V) max (V) = 14.7; R5 abs(V) max (V) = 17.5; R14 abs(V) max (V) = 5.59; C1 abs(V) max (V) = 23.1; DST1 peak current (A) = 0.01; DST1 I2t (A2s) = 1.14e-12; DST2 peak current (A) = 0.0034; DST2 I2t (A2s) = 3.13e-13 |
| `E1_esd_IN1_+4kV_steer` | ESD +4 kV contact into IN1, return COM, pull-ups on, steering diodes to VBUS / 0 V instead of the TVS | pass; R1 abs(V) max (V) = 8.96; R5 abs(V) max (V) = 23.5; R14 abs(V) max (V) = 5.61; C1 abs(V) max (V) = 29.1; DST1 peak current (A) = 1.94; DST1 I2t (A2s) = 1.56e-06; DST2 peak current (A) = 0.00167; DST2 I2t (A2s) = 6.92e-14 |
| `E1_esd_IN1_-4kV_steer` | ESD -4 kV contact into IN1, return COM, pull-ups on, steering diodes to VBUS / 0 V instead of the TVS | pass; R1 abs(V) max (V) = 7.80; R5 abs(V) max (V) = 17.5; R14 abs(V) max (V) = 5.59; C1 abs(V) max (V) = 23.1; DST1 peak current (A) = 0.00572; DST1 I2t (A2s) = 3.94e-13; DST2 peak current (A) = 0.0017; DST2 I2t (A2s) = 6.96e-14 |
| `E1_esd_IN1_+8kV_tvs_cap10n` | ESD +8 kV contact into IN1, return COM, pull-ups on, as drawn: SMAJ26CA + 100 nF, 10 nF effective C1 | pass; R1 abs(V) max (V) = 28.6; R5 abs(V) max (V) = 46.9; R14 abs(V) max (V) = 5.64; C1 abs(V) max (V) = 52.6 |
| `E1_esd_IN1_+8kV_tvs_cap140n` | ESD +8 kV contact into IN1, return COM, pull-ups on, as drawn: SMAJ26CA + 100 nF, 140 nF effective C1 | pass; R1 abs(V) max (V) = 8.67; R5 abs(V) max (V) = 27.0; R14 abs(V) max (V) = 5.62; C1 abs(V) max (V) = 32.7 |
| `E1_esd_IN1_-8kV_tvs_cap10n` | ESD -8 kV contact into IN1, return COM, pull-ups on, as drawn: SMAJ26CA + 100 nF, 10 nF effective C1 | pass; R1 abs(V) max (V) = 68.8; R5 abs(V) max (V) = 49.4; R14 abs(V) max (V) = 5.59; C1 abs(V) max (V) = 44.9 |
| `E1_esd_IN1_-8kV_tvs_cap140n` | ESD -8 kV contact into IN1, return COM, pull-ups on, as drawn: SMAJ26CA + 100 nF, 140 nF effective C1 | pass; R1 abs(V) max (V) = 10.7; R5 abs(V) max (V) = 17.5; R14 abs(V) max (V) = 5.59; C1 abs(V) max (V) = 23.1 |
| `E1_esd_DATA_+8kV` | ESD +8 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_-8kV` | ESD -8 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_+4kV` | ESD +4 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_-4kV` | ESD -4 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_24V_+8kV` | ESD +8 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_-8kV` | ESD -8 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_+4kV` | ESD +4 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_-4kV` | ESD -4 kV contact into 24V, return 0 V, outputs on | pass |
| `H1_in1_to_24V_puon` | IN1 wired to the bus +26 V wire, pull-ups on | pass |
| `H1_in1_to_24V_puoff` | IN1 wired to the bus +26 V wire, pull-ups off | pass |
| `H2_in1_to_DATA_tx` | IN1 wired to DATA, pull-ups on, transmitter holding DATA low | pass |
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
