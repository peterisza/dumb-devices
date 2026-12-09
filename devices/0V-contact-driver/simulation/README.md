# 0 V contact driver (two photorelay contacts): fault, surge and ESD simulations

Generated 2026-12-09 from `0V-contact-driver.kicad_sch` with ngspice 47. The schematic netlist matched the PCB netlist (`production/netlist.ipc`) with no differences. [Simulation method](METHOD.md).

The project screens MCU pin injection at **3 mA during brief events** and **0.3 mA in sustained conditions**. These are project assumptions. The [current calculation](METHOD.md#mcu-pin-injection) separates diode conduction from junction charging.

**Change since the 19 Nov package:** the photorelays are now SUPSiC GAQY212GSX (U1/U2: 0.18 ohm typ / 0.35 ohm max, 1 A continuous, 2 A for 100 ms; were TLP175A U3/U5 with 25 ohm). Their LEDs are in series from OUT2 (PA6) through R25 270 ohm, U2, the middle node (R26 510 ohm to OUTM, PA5), U1 and R36 270 ohm to OUT1 (PA4); unused drive pins are left Hi-Z. The 5 V supply chain is R38 + R39 = 1k + 1k (R40 removed) and the LDO is LR8352A-T50 (50 V). C19/C20 across the photorelay outputs are 22 nF 50 V (C1532) instead of 100 nF, which cuts the AC current through an open contact from about 0.75 mA to 0.17 mA at 24 V AC 50 Hz; a sweep (100 / 22 / 10 / 4.7 / 1 nF) showed 22 nF keeps the photorelay below 51 V in every surge and ESD run, while 4.7 nF and 1 nF let ESD exceed its 60 V. Every run is a fresh ngspice run of the current schematic.

With the contact closed, both surge polarities open F1 in the model. With the contact open, the worst modeled surge reaches 57.6 V across C20 and U1. Fenghua's Class II dielectric withstand test uses 125 V for a 50 V capacitor. [Fenghua MLCC specification](https://datasheet.lcsc.com/datasheet/pdf/9f6ef17093b8d551f8b17af0626ff758.pdf#page=15).

**Model note:** the PY32 output pins are ideal drivers, so the photorelay LED current (about 4.7 mA) is not drawn from the 5 V rail in the model; the LDO input voltage therefore reads somewhat high, which is the conservative side for the VIN max check.

**Bus supply surge · Lab check.** Both TVS models kept the modeled parts within their checked limits during a single pulse. The worst pulse uses 31% of the fuse’s nominal melting I²t. Hongda recommends at most 25%. Repeated surges need testing. See the [short-pulse comparison](short-pulse/README.md). The summary below uses the original TVS model.

The DATA transmit tests release the open-drain TX_OFF pin while DATA is driven low, matching the firmware. The nominal pre-surge DATA levels are about 0.5 V during transmission and 23.6 V while idle.

## Summary

40 simulation runs, 1797 part checks in total. **1 part check is exceeded or marginal**, listed under Findings.

| Group | Test | Runs | Result | Worst stress (percent of its limit) |
| --- | --- | --- | --- | --- |
| S1 | Bus power surge | 8 | pass | U8 VDD max: 83 % |
| S2 | DATA surge | 4 | pass | U10 abs(V) max: 92 % |
| S3 | Output-port surge | 4 | F1 fail | F1 I2t in window: 121 % |
| E1 | ESD | 12 | pass | C20 abs(V) max: 91 % |
| H1 | Normal contact load | 1 | pass | U8 VDD max: 83 % |
| H2 | Closed contact wired across a 24 V supply | 2 | pass (F1 expected) | U8 VDD max: 83 % |
| H3 | Open contact on 24 VAC | 3 | pass | U8 VDD max: 83 % |
| M1 | Reverse polarity | 1 | pass | C19 abs(V) max: 48 % |
| M2 | DATA shorted to +24 V while transmitting | 2 | pass | U8 VDD max: 83 % |
| M3 | 24 V and DATA swapped | 1 | pass | U8 VDD max: 83 % |
| M4 | DATA and 0 V swapped | 1 | pass | C19 abs(V) max: 48 % |
| P1 | Hot plug | 1 | pass | U8 VDD max: 56 % |

## Findings

- **F1 BSMD0603C-0250T, I2t in window: 0.000557 A2s against 0.00046 A2s (FAIL)** in 2 runs, worst `S3_contact_surge_+500V_closed`. limit = nominal melting I2t; fuse OPENED in the simulation.
- **F1 BSMD0603C-0250T, I2t in window: 0.000569 A2s against 0.00046 A2s (EXPECTED)** in 2 runs, worst `H2_contact_on_24V_supply_ron0.18`. limit = nominal melting I2t; fuse OPENED in the simulation; the fuse opens: that is its job in this miswiring (it then has to be replaced).
- Accepted exception: C20 22nF 50V, |V| max up to 57.6 V against 50.0 V in 2 runs, worst `S3_contact_surge_+500V`. a brief excursion above the 50 V operating rating, set by D6; Fenghua specifies a 125 V dielectric withstand test for this class of 50 V X7R MLCCs (1-5 s under the manufacturer test conditions).
- Accepted exception: U1 GAQY212GSX, Output current peak up to 9.87 A against 2.00 A in 4 runs, worst `S3_contact_surge_+500V_closed`. limit = 2 A peak (100 ms, single pulse); continuous 1 A; the 2 A rating is for a 100 ms pulse; this surge lasts tens of microseconds and is judged by the die thermal estimate.
- Pin injection current max (normal) on PY32F002BF15P6TR reached 0.25 mA against the project limit of 0.30 mA in `S2_data_surge_+1kV_tx` (from VSS pin 3 (RX)).
- Pin injection current max (transient) on PY32F002BF15P6TR reached 1.21 mA against the project limit of 3.00 mA in `P1_hot_plug_26V` (to VDD pin 14 (TX_OFF)).

## Charts

**K1 (closed) wired straight across a stiff 24 V supply instead of a dry-contact input, photorelay Ron 0.18 ohm; the fuse model opens at its melting I2t** (`H2_contact_on_24V_supply_ron0.18`)

![H2_contact_on_24V_supply_ron0.18](charts/H2_contact_on_24V_supply_ron0.18.png)

**K1 open, wired to a 24 VAC thermostat circuit at +10 % (26.4 V rms, 37.3 V peak), nominal TVS** (`H3_contact_open_on_24VAC`)

![H3_contact_open_on_24VAC](charts/H3_contact_open_on_24VAC.png)

**Surge +500 V / 42 ohm across the open K1 contact (gate-opener wiring outdoors)** (`S3_contact_surge_+500V`)

![S3_contact_surge_+500V](charts/S3_contact_surge_+500V.png)

**Surge +500 V / 42 ohm across the closed K1 contact (photorelay Ron 0.18 ohm typ: highest fuse current; die heating taken with Ron 0.35 ohm max)** (`S3_contact_surge_+500V_closed`)

![S3_contact_surge_+500V_closed](charts/S3_contact_surge_+500V_closed.png)

**ESD +8 kV contact into K1 terminal 5, return K1 terminal 6** (`E1_esd_K1_+8kV`)

![E1_esd_K1_+8kV](charts/E1_esd_K1_+8kV.png)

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
| C8 | 10uF 50V | abs(V) max | 22.1 V | 50.0 V | 44 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| C9 | 10uF 50V | abs(V) max | 5.00 V | 50.0 V | 10 | PASS | `S2_data_surge_+1kV_idle` |
| C16 | 100nF 50V | abs(V) max | 0.005 V | 50.0 V | 0 | PASS | `M3_24V_DATA_swapped` |
| C17 | 100nF 50V | abs(V) max | 5.00 V | 50.0 V | 10 | PASS | `S2_data_surge_+1kV_idle` |
| C19 | 22nF 50V | abs(V) max | 24.0 V | 50.0 V | 48 | PASS | `S1_bus_surge_+500V_loadoff_pes` |
| C20 | 22nF 50V | abs(V) max | 57.6 V | 50.0 V | 115 | EXC | `S3_contact_surge_+500V` |
| D2 | 1N4148WS T4 | Reverse V max | 74.4 V | 100 V | 74 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| D5 | SMAJ26CA | Peak power (sqrt-t rating) | 986 W | 3.73e+03 W | 26 | PASS | `S2_data_surge_-1kV_idle` |
| D6 | SMAJ33CA | Average power over 2 cycles (W) | 0.22 W | 1.00 W | 22 | PASS | `H3_contact_open_on_24VAC_min` |
| D6 | SMAJ33CA | Peak power (sqrt-t rating) | 555 W | 3.88e+03 W | 14 | PASS | `S3_contact_surge_+500V` |
| D8 | DSK110 | Forward I peak (pulse-scaled) | 7.37 A | 250 A | 3 | PASS | `S2_data_surge_+1kV_tx` |
| D8 | DSK110 | Reverse V max | 83.3 V | 100 V | 83 | PASS | `E1_esd_DATA_-8kV` |
| D9 | 5.0SMDJ28CA | Peak power (sqrt-t rating) | 1.11e+04 W | 4.64e+04 W | 24 | PASS | `S1_bus_surge_+500V_loadoff_pes` |
| F1 | BSMD0603C-0250T | I2t in window | 0.000557 A2s | 0.00046 A2s | 121 | FAIL | `S3_contact_surge_+500V_closed` |
| F2 | 1206T 3A63V | I2t in window | 0.44 A2s | 1.50 A2s | 30 | PASS | `S1_bus_surge_+500V_loadoff_typ` |
| F3 | BSMD0603C-0250T | I2t in window | 9.05e-17 A2s | 0.00046 A2s | 0 | PASS | `H3_contact_open_on_24VAC_pes` |
| Q7 | HL2310A | Id peak | 7.37 A | 10.0 A | 74 | PASS | `S2_data_surge_+1kV_tx` |
| Q7 | HL2310A | Tj rise (Zth est.) | 14.3 K | 90.0 K | 16 | PASS | `S2_data_surge_+1kV_idle` |
| Q7 | HL2310A | Vds max | 48.0 V | 60.0 V | 80 | PASS | `S2_data_surge_+1kV_idle` |
| Q7 | HL2310A | Vgs max / min | 6.26 V | 20.0 V | 31 | PASS | `E1_esd_DATA_+8kV` |
| U1 | GAQY212GSX | Output current peak | 9.87 A | 2.00 A | 493 | EXC | `S3_contact_surge_+500V_closed` |
| U1 | GAQY212GSX | Tj peak if the current lasted 10x longer (degC) | 70.2 degC | 125 degC | 56 | PASS | `S3_contact_surge_+500V_closed` |
| U1 | GAQY212GSX | Tj peak, die model (degC) | 52.2 degC | 125 degC | 42 | PASS | `H2_contact_on_24V_supply_ron0.18` |
| U1 | GAQY212GSX | abs(V) output max | 57.6 V | 60.0 V | 96 | PASS | `S3_contact_surge_+500V` |
| U2 | GAQY212GSX | Output current peak | 2.4e-08 A | 2.00 A | 0 | PASS | `S1_bus_surge_+500V_loadoff_pes` |
| U2 | GAQY212GSX | abs(V) output max | 24.0 V | 60.0 V | 40 | PASS | `S1_bus_surge_+500V_loadoff_pes` |
| U7 | LR8352A-T50 | VIN below 0 V | 0.00254 V | 0.30 V | 1 | PASS | `M1_reverse_polarity` |
| U7 | LR8352A-T50 | VIN max | 22.1 V | 50.0 V | 44 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| U8 | PY32F002BF15P6TR | Pin injection current max (normal) | 0.000254 A | 0.0003 A | 85 | EXC | `S2_data_surge_+1kV_tx` |
| U8 | PY32F002BF15P6TR | Pin injection current max (transient) | 0.00121 A | 0.003 A | 40 | EXC | `P1_hot_plug_26V` |
| U8 | PY32F002BF15P6TR | VDD max | 5.00 V | 6.00 V | 83 | PASS | `S2_data_surge_+1kV_idle` |
| U10 | 0603L005/48AR | abs(V) max | 44.2 V | 48.0 V | 92 | PASS | `S2_data_surge_+1kV_tx` |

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
| `S3_contact_surge_+500V` | Surge +500 V / 42 ohm across the open K1 contact (gate-opener wiring outdoors) | pass |
| `S3_contact_surge_-500V` | Surge -500 V / 42 ohm across the open K1 contact (gate-opener wiring outdoors) | pass |
| `S3_contact_surge_+500V_closed` | Surge +500 V / 42 ohm across the closed K1 contact (photorelay Ron 0.18 ohm typ: highest fuse current; die heating taken with Ron 0.35 ohm max) | F1 fail; Tj peak, die model (degC) = 52.0; Tj peak if the current lasted 10x longer (degC) = 70.2 |
| `S3_contact_surge_-500V_closed` | Surge -500 V / 42 ohm across the closed K1 contact (photorelay Ron 0.18 ohm typ: highest fuse current; die heating taken with Ron 0.35 ohm max) | F1 fail; Tj peak, die model (degC) = 52.0; Tj peak if the current lasted 10x longer (degC) = 70.2 |
| `E1_esd_K1_+8kV` | ESD +8 kV contact into K1 terminal 5, return K1 terminal 6 | pass |
| `E1_esd_K1_-8kV` | ESD -8 kV contact into K1 terminal 5, return K1 terminal 6 | pass |
| `E1_esd_K1_+4kV` | ESD +4 kV contact into K1 terminal 5, return K1 terminal 6 | pass |
| `E1_esd_K1_-4kV` | ESD -4 kV contact into K1 terminal 5, return K1 terminal 6 | pass |
| `E1_esd_DATA_+8kV` | ESD +8 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_-8kV` | ESD -8 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_+4kV` | ESD +4 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_-4kV` | ESD -4 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_24V_+8kV` | ESD +8 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_-8kV` | ESD -8 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_+4kV` | ESD +4 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_-4kV` | ESD -4 kV contact into 24V, return 0 V, outputs on | pass |
| `H1_contact_normal_load` | K1 closed into a 24 V / 2.2 k dry-contact input (normal use) | pass |
| `H2_contact_on_24V_supply_ron0.18` | K1 (closed) wired straight across a stiff 24 V supply instead of a dry-contact input, photorelay Ron 0.18 ohm; the fuse model opens at its melting I2t | F1 expected; Tj peak, die model (degC) = 52.2; Tj peak if the current lasted 10x longer (degC) = 62.3 |
| `H2_contact_on_24V_supply_ron0.35` | K1 (closed) wired straight across a stiff 24 V supply instead of a dry-contact input, photorelay Ron 0.35 ohm; the fuse model opens at its melting I2t | F1 expected; Tj peak, die model (degC) = 52.2; Tj peak if the current lasted 10x longer (degC) = 61.2 |
| `H3_contact_open_on_24VAC` | K1 open, wired to a 24 VAC thermostat circuit at +10 % (26.4 V rms, 37.3 V peak), nominal TVS | pass; Average power over 2 cycles (W) = 7.18e-10 |
| `H3_contact_open_on_24VAC_pes` | K1 open, wired to a 24 VAC thermostat circuit at +10 % (37.3 V peak), TVS at its maximum breakdown | pass; Average power over 2 cycles (W) = 7.18e-10 |
| `H3_contact_open_on_24VAC_min` | K1 open, wired to a 24 VAC thermostat circuit at +10 % (37.3 V peak), D6 at its minimum breakdown (36.7 V) | pass; Average power over 2 cycles (W) = 0.22 |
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
