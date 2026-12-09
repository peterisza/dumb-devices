# Presence sensor (24 GHz radar, ambient light): fault, surge and ESD simulations

Generated 2026-12-09 from `radar-presence-sensor.kicad_sch` with ngspice 47. The schematic netlist matched the PCB netlist (`production/netlist.ipc`) with no differences.

The project screens MCU pin injection at **3 mA during brief events** and **0.3 mA in sustained conditions**. These are project assumptions. The [current calculation](METHOD.md#mcu-pin-injection) separates diode conduction from junction charging.

U7 is the MST5633BTE with four 10 µF output capacitors. The fixed-capacitance runs use 14 µF at U7 input and 30 µF on the output. The 20 V burst uses the fitted input capacitors’ [typical Murata DC-bias curve](https://media.ret.hu/datasheet/GRM21BR61H106KE43.pdf#page=3) at 25 °C. The PI model uses a nominal 10 µs coefficient. The datasheet shows typical −220 mV and +180 mV excursions at 5 V input for the 0–90 mA load steps. The model approximates their amplitude. The 3 µs and 30 µs runs are sensitivity cases. [Milestone datasheet](https://atta.szlcsc.com/upload/public/pdf/source/20200430/C525415_D682A9F137754986D0D5CF94A9F22364.pdf#page=6)

On a 20 V bus, the Murata curve gives a U7 input minimum of **5.81 V** and an output range of **3.13–3.47 V**. The earlier fixed 14 µF run on the same bus reached 4.94 V at U7 input. In the fixed-capacitance runs at 24, 19 and 18 V, U7 input reaches 9.00, 3.94 and 3.49 V, respectively. The output predictions below 5 V input extrapolate the regulator model.

### What this board adds to METHOD.md

**Models** (in `scripts/dev_presence.py` and `models/models.lib`).
- PY32F003 (U3): the shared PY32 model (clamp diodes on every I/O, driven pins through 40 ohm), running from 2.0 V. TX_OFF is open-drain as in the firmware: released while transmitting, low for a fast turn-off. Output pins draw their sourced current from the 3.3 V rail.
- HLK-LD2410S radar (U1): clamp diodes on OT1, RX and OT2; idle current 0.12 mA typical / 0.6 mA maximum (module manual: 45...446 uA average by refresh rate, 0.6 mA maximum) plus transmit bursts of 118 mA for 0.75 ms at up to 8 Hz. The burst figures come from the hardware reference; the module manual gives no peak current, so they need a bench measurement.
- BH1730FVC light sensor (U2): SDA, SCL and INT are rated to 7 V with no diode to VCC, so only the clamps to 0 V are modelled; 150 uA while measuring.

**3.3 V loads.** PY32F003 at 16 MHz from the crystal: 1.7 mA typical (1.1 mA run, Table 5-7, plus about 0.6 mA for the crystal oscillator), 2.5 mA maximum. LED4: 0.68 mA. Background "maximum" = MCU 2.5 mA, LED on, radar idle 0.6 mA, light sensor measuring (about 3.9 mA); "typical" = MCU 1.7 mA, radar idle 0.12 mA (about 1.8 mA).

**New checks.**

| Check | Limit | Source |
| --- | --- | --- |
| U7 input minimum during a radar burst | 5 V | Milestone datasheet, operating input range |
| 3.3 V rail maximum (all runs) | 3.6 V | radar module supply range 3.0...3.6 V (no absolute maximum is published) |
| 3.3 V dip during a radar burst or a bus dip | 0.3 V below 3.3 V (radar minimum 3.0 V) | radar module manual |
| BH1730 VCC | 4.5 V | ROHM datasheet, absolute maximum |
| Pin clamp current, ESD-scale peak (100 ns average) | V_HBM / 1500 ohm; 2 kV HBM assumed for both modules (not published) | equivalent-pulse estimate |
| Pin clamp current, 10 us average | 5 mA radar (assumed), 7 mA BH1730 (SDA sink rating) | datasheets / estimate |
| PY32F003 VDD | 6.25 V | PY32F003 datasheet Rev 1.7, Table 5-1 |

**New tests.** N1 power-up with the bus controller's soft start (2.5 V/ms); N2 slow supply sag to 8 V (typical and maximum background), a 20 ms dip to 12 V with a radar burst in it, and a drop-out with restart; N3 radar bursts at 24, 20, 19 and 18 V, three bursts at 8 Hz at 19 V, and the LDO response-time sensitivity at 24 V; N4 transmitter edges into 1, 10 and 40 nF of cable capacitance at the three FET threshold corners; H1 DATA shorted to 0 V.

**Transmitter edges compared with a 5 V board.** On both boards R13 sits between the TX_INV pin and 0 V, not at the gate, so the gate is driven straight through R33: 5 V through 10 k on the wall panel, 3.3 V through R33 here. The same N4 bench applied to the wall panel gives a DATA fall time of 18.0 us (1 nF, low-threshold FET), 21.5 us (10 and 40 nF, typical) and 25.5 us (40 nF, high threshold). With R33 = 4.7 k this board gives 15.0 / 20.5-21.0 / about 32 us; the receiver sees the slowest edge 37.5 us after the bit starts, 13 us before the mid-bit check. With the earlier 5.6 k: 17.5 / 24.5-25.0 / 37.5 us (7 us of margin). The edges cannot match at every threshold corner: the gate current is (drive voltage - Miller plateau) / R33, and a higher threshold takes a larger share of 3.3 V than of 5 V. Modelling R13 as a gate pull-down on both boards (not how they are wired) makes the two boards match closely, which explains an earlier comparison.

**ESD at the faceplate.** Not simulated. The opal acrylic disc covers the board completely; the seam is at the 80 mm rim, about 14 mm outside the 49 x 35 mm board and behind the flange, beyond the reach of an 8 kV spark (about 3 mm in air). The light sensor sits behind the continuous acrylic, so there is no air path to it. Air discharge at the rim is checked on the prototype.

**Not covered here.** Radar performance through the faceplate (24 GHz attenuation and coverage) and the light path through the faceplate and the light bore; both are listed separately on the website.

**Bus supply surge · Lab check.** Both TVS models kept the modeled parts within their checked limits during a single pulse. The worst pulse uses 31% of the fuse’s nominal melting I²t. Hongda recommends at most 25%. Repeated surges need testing. See the [short-pulse comparison](short-pulse/README.md). The summary below uses the original TVS model.

## Summary

45 simulation runs, 2034 part checks in total. **4 part checks are exceeded or marginal**, listed under Findings.

| Group | Test | Runs | Result | Worst stress (percent of its limit) |
| --- | --- | --- | --- | --- |
| S1 | Bus power surge | 8 | pass | U1 VDD max: 92 % |
| S2 | DATA surge | 4 | pass | U10 abs(V) max: 92 % |
| E1 | ESD | 8 | pass | U1 VDD max: 92 % |
| H1 | DATA shorted to 0 V | 2 | pass | U1 VDD max: 92 % |
| N | Normal operation: power-up, supply sag, radar bursts, transmitter edges | 17 | 3.3V rail fail, U1 fail, U7 fail | 3.3V rail 3.3 V dip below 3.3 V during the radar bursts: 172 % |
| M1 | Reverse polarity | 1 | pass | D2 Reverse V max: 26 % |
| M2 | DATA shorted to +24 V while transmitting | 2 | pass | U1 VDD max: 92 % |
| M3 | 24 V and DATA swapped | 1 | pass | U1 VDD max: 92 % |
| M4 | DATA and 0 V swapped | 1 | pass | D8 Reverse V max: 26 % |
| P1 | Hot plug | 1 | pass | Q7 Vds max: 43 % |

## Findings

- **3.3V rail HLK-LD2410S, 3.3 V dip below 3.3 V during the radar bursts: 0.52 V against 0.30 V (FAIL)** in 1 run, worst `N3_radar_burst_24V_ldo30us`. limit: the radar module needs at least 3.0 V, i.e. a dip of at most 0.3 V below the nominal 3.3 V.
- **U7 MST5633BTE, LDO input minimum during the radar bursts: 3.49 V against 5.00 V (FAIL)** in 3 runs, worst `N3_radar_burst_18V`. Milestone MST56XXB p. 4 lists 5–60 V operating VIN. This is a regulation range check; the simulated rail below 5 V input is an extrapolation.
- **U1 HLK-LD2410S, VDD max: 3.95 V against 3.60 V (FAIL)** in 1 run, worst `N3_radar_burst_24V_ldo30us`. HLK-LD2410S user manual V1.2: supply 3.0...3.6 V (operating; no absolute maximum ratings are published), pins 0...3.3 V; pin current and ESD ratings not published: 5 mA and 2 kV HBM assumed (estimate).
- **3.3V rail HLK-LD2410S, 3.3 V maximum after the radar bursts: 3.95 V against 3.60 V (FAIL)** in 1 run, worst `N3_radar_burst_24V_ldo30us`. limit: 3.6 V maximum supply of the radar module; the LDO cannot sink current, so the rail overshoots when a burst ends.
- Pin injection current max (normal) on PY32F003F18P6TR reached 0.25 mA against the project limit of 0.30 mA in `S2_data_surge_+1kV_tx` (from VSS pin 4 (RX)).
- Pin injection current max (transient) on PY32F003F18P6TR reached 1.31 mA against the project limit of 3.00 mA in `P1_hot_plug_26V` (to VDD pin 20 (TX_OFF)).

## Charts

**Power-up from 0 V with the bus controller soft start (2.5 V/ms to 24 V); MCU 2.5 mA, LED on, radar idle 0.6 mA** (`N1_power_up_2.5Vms`)

![N1_power_up_2.5Vms](charts/N1_power_up_2.5Vms.png)

**Bus voltage falling slowly from 24 V to 8 V (0.05 V/ms), maximum background load (MCU 2.5 mA, LED on, radar idle 0.6 mA, light sensor measuring), no radar bursts** (`N2_supply_sag_max`)

![N2_supply_sag_max](charts/N2_supply_sag_max.png)

**Radar transmit burst (118 mA, 0.75 ms) at a 20 V bus, maximum background load, nominal LDO model coefficient 10 µs, Murata input reservoir DC-bias curve at 25 °C** (`N3_radar_burst_20V`)

![N3_radar_burst_20V](charts/N3_radar_burst_20V.png)

**Radar transmit burst (118 mA, 0.75 ms) at a 19 V bus, maximum background load, nominal LDO model coefficient 10 µs** (`N3_radar_burst_19V`)

![N3_radar_burst_19V](charts/N3_radar_burst_19V.png)

**Bus dip from 24 V to 12 V for 20 ms with a radar burst 10 ms into the dip, maximum background load** (`N2_dip_12V_20ms_burst`)

![N2_dip_12V_20ms_burst](charts/N2_dip_12V_20ms_burst.png)

**One 0 bit (100 us) sent into 10 nF of cable capacitance with the 20 mA controller pull-up, FET typ threshold** (`N4_tx_edges_10nF_typ`)

![N4_tx_edges_10nF_typ](charts/N4_tx_edges_10nF_typ.png)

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
| 3.3V rail | HLK-LD2410S | 3.3 V dip below 3.3 V during the bus dip | 0.17 V | 0.30 V | 58 | PASS | `N2_dip_12V_20ms_burst` |
| 3.3V rail | HLK-LD2410S | 3.3 V dip below 3.3 V during the radar bursts | 0.52 V | 0.30 V | 172 | FAIL | `N3_radar_burst_24V_ldo30us` |
| 3.3V rail | HLK-LD2410S | 3.3 V max | 3.31 V | 3.60 V | 92 | PASS | `N1_power_up_2.5Vms` |
| 3.3V rail | HLK-LD2410S | 3.3 V maximum after the radar bursts | 3.95 V | 3.60 V | 110 | FAIL | `N3_radar_burst_24V_ldo30us` |
| C1 | 100nF 50V | abs(V) max | 3.95 V | 50.0 V | 8 | PASS | `N3_radar_burst_24V_ldo30us` |
| C2 | 100nF 50V | abs(V) max | 3.95 V | 50.0 V | 8 | PASS | `N3_radar_burst_24V_ldo30us` |
| C3 | 100nF 50V | abs(V) max | 3.95 V | 50.0 V | 8 | PASS | `N3_radar_burst_24V_ldo30us` |
| C8 | 10uF 50V | abs(V) max | 21.9 V | 50.0 V | 44 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| C9 | 10uF 50V | abs(V) max | 3.95 V | 50.0 V | 8 | PASS | `N3_radar_burst_24V_ldo30us` |
| C10 | 10uF 50V | abs(V) max | 21.9 V | 50.0 V | 44 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| C11 | 10uF 50V | abs(V) max | 21.9 V | 50.0 V | 44 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| C12 | 10uF 50V | abs(V) max | 21.9 V | 50.0 V | 44 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| C13 | 10uF 50V | abs(V) max | 3.95 V | 50.0 V | 8 | PASS | `N3_radar_burst_24V_ldo30us` |
| C14 | 10uF 50V | abs(V) max | 3.95 V | 50.0 V | 8 | PASS | `N3_radar_burst_24V_ldo30us` |
| C15 | 10uF 50V | abs(V) max | 3.95 V | 50.0 V | 8 | PASS | `N3_radar_burst_24V_ldo30us` |
| C16 | 100nF 50V | abs(V) max | 0.00331 V | 50.0 V | 0 | PASS | `N3_radar_burst_24V_ldo30us` |
| C17 | 100nF 50V | abs(V) max | 3.95 V | 50.0 V | 8 | PASS | `N3_radar_burst_24V_ldo30us` |
| D2 | 1N4148WS T4 | Reverse V max | 74.7 V | 100 V | 75 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| D5 | SMAJ26CA | Peak power (sqrt-t rating) | 990 W | 3.74e+03 W | 26 | PASS | `S2_data_surge_-1kV_idle` |
| D8 | DSK110 | Forward I peak (pulse-scaled) | 7.36 A | 250 A | 3 | PASS | `S2_data_surge_+1kV_tx` |
| D8 | DSK110 | Reverse V max | 83.3 V | 100 V | 83 | PASS | `E1_esd_DATA_-8kV` |
| D9 | 5.0SMDJ28CA | Peak power (sqrt-t rating) | 1.11e+04 W | 4.66e+04 W | 24 | PASS | `S1_bus_surge_+500V_loadoff_pes` |
| F2 | 1206T 3A63V | I2t in window | 0.44 A2s | 1.50 A2s | 30 | PASS | `S1_bus_surge_+500V_loadoff_typ` |
| Q7 | HL2310A | Id peak | 7.36 A | 10.0 A | 74 | PASS | `S2_data_surge_+1kV_tx` |
| Q7 | HL2310A | Tj rise (Zth est.) | 13.7 K | 90.0 K | 15 | PASS | `S2_data_surge_+1kV_idle` |
| Q7 | HL2310A | Vds max | 48.5 V | 60.0 V | 81 | PASS | `S2_data_surge_+1kV_idle` |
| Q7 | HL2310A | Vgs max / min | 6.55 V | 20.0 V | 33 | PASS | `E1_esd_DATA_+8kV` |
| U1 | HLK-LD2410S | VDD max | 3.95 V | 3.60 V | 110 | FAIL | `N3_radar_burst_24V_ldo30us` |
| U1 | HLK-LD2410S | pin clamp current, 10 us average | 1.94e-07 A | 0.005 A | 0 | PASS | `N1_power_up_2.5Vms` |
| U1 | HLK-LD2410S | pin clamp current, ESD-scale peak (100 ns average) | 2.47e-07 A | 1.33 A | 0 | PASS | `N1_power_up_2.5Vms` |
| U2 | BH1730FVC | VDD max | 3.95 V | 4.50 V | 88 | PASS | `N3_radar_burst_24V_ldo30us` |
| U2 | BH1730FVC | pin clamp current, 10 us average | 3.72e-09 A | 0.007 A | 0 | PASS | `N3_radar_burst_24V_ldo30us` |
| U2 | BH1730FVC | pin clamp current, ESD-scale peak (100 ns average) | 3.73e-09 A | 1.33 A | 0 | PASS | `N3_radar_burst_24V_ldo30us` |
| U3 | PY32F003F18P6TR | Pin injection current max (normal) | 0.000245 A | 0.0003 A | 82 | EXC | `S2_data_surge_+1kV_tx` |
| U3 | PY32F003F18P6TR | Pin injection current max (transient) | 0.00131 A | 0.003 A | 44 | EXC | `P1_hot_plug_26V` |
| U3 | PY32F003F18P6TR | VDD max | 3.95 V | 6.25 V | 63 | PASS | `N3_radar_burst_24V_ldo30us` |
| U7 | MST5633BTE | LDO input minimum during the radar bursts | 3.49 V | 5.00 V | 143 | FAIL | `N3_radar_burst_18V` |
| U7 | MST5633BTE | VIN below 0 V | 0.00252 V | 0.30 V | 1 | PASS | `M1_reverse_polarity` |
| U7 | MST5633BTE | VIN max | 21.9 V | 80.0 V | 27 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| U10 | 0603L005/48AR | abs(V) max | 44.1 V | 48.0 V | 92 | PASS | `S2_data_surge_+1kV_tx` |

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
| `E1_esd_DATA_+8kV` | ESD +8 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_-8kV` | ESD -8 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_+4kV` | ESD +4 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_-4kV` | ESD -4 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_24V_+8kV` | ESD +8 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_-8kV` | ESD -8 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_+4kV` | ESD +4 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_-4kV` | ESD -4 kV contact into 24V, return 0 V, outputs on | pass |
| `H1_data_to_0V_idle` | DATA shorted to 0 V at the terminal (1 uH), transmitter off | pass |
| `H1_data_to_0V_tx` | DATA shorted to 0 V at the terminal (1 uH), transmitter on | pass |
| `N1_power_up_2.5Vms` | Power-up from 0 V with the bus controller soft start (2.5 V/ms to 24 V); MCU 2.5 mA, LED on, radar idle 0.6 mA | pass; 3.3 V max = 3.31; Time from bus power-on to 3.3 V >= 3.0 V (ms) = 20.3 |
| `N2_supply_sag_typ` | Bus voltage falling slowly from 24 V to 8 V (0.05 V/ms), typical background load (MCU 1.7 mA, radar idle 0.12 mA), no radar bursts | pass; Lowest bus voltage with 3.3 V regulated (>= 3.234 V) = 8.00; Lowest bus voltage with 3.3 V >= 3.0 V = 8.00 |
| `N2_supply_sag_max` | Bus voltage falling slowly from 24 V to 8 V (0.05 V/ms), maximum background load (MCU 2.5 mA, LED on, radar idle 0.6 mA, light sensor measuring), no radar bursts | pass; Lowest bus voltage with 3.3 V regulated (>= 3.234 V) = 10.7; Lowest bus voltage with 3.3 V >= 3.0 V = 9.98 |
| `N3_radar_burst_24V` | Radar transmit burst (118 mA, 0.75 ms) at a 24 V bus, maximum background load, nominal LDO model coefficient 10 µs | pass; 3.3 V dip below 3.3 V during the radar bursts = 0.17; 3.3 V maximum after the radar bursts = 3.47; LDO input minimum during the radar bursts = 9.00; LDO input before the first burst = 15.5; LDO input time below 5 V (µs) = 0 |
| `N3_radar_burst_20V` | Radar transmit burst (118 mA, 0.75 ms) at a 20 V bus, maximum background load, nominal LDO model coefficient 10 µs, Murata input reservoir DC-bias curve at 25 °C | pass; 3.3 V dip below 3.3 V during the radar bursts = 0.17; 3.3 V maximum after the radar bursts = 3.47; LDO input minimum during the radar bursts = 5.81; LDO input before the first burst = 11.5; LDO input time below 5 V (µs) = 0 |
| `N3_radar_burst_19V` | Radar transmit burst (118 mA, 0.75 ms) at a 19 V bus, maximum background load, nominal LDO model coefficient 10 µs | U7 fail; 3.3 V dip below 3.3 V during the radar bursts = 0.17; 3.3 V maximum after the radar bursts = 3.47; LDO input minimum during the radar bursts = 3.94; LDO input before the first burst = 10.5; LDO input time below 5 V (µs) = 2.14e+03 |
| `N3_radar_burst_18V` | Radar transmit burst (118 mA, 0.75 ms) at a 18 V bus, maximum background load, nominal LDO model coefficient 10 µs | U7 fail; 3.3 V dip below 3.3 V during the radar bursts = 0.17; 3.3 V maximum after the radar bursts = 3.35; LDO input minimum during the radar bursts = 3.49; LDO input before the first burst = 9.46; LDO input time below 5 V (µs) = 2.26e+03 |
| `N3_radar_burst_24V_ldo3us` | Radar transmit burst (118 mA, 0.75 ms) at 24 V, LDO model coefficient 3 µs (sensitivity case) | pass; 3.3 V dip below 3.3 V during the radar bursts = 0.05; 3.3 V maximum after the radar bursts = 3.35; LDO input minimum during the radar bursts = 9.26; LDO input before the first burst = 15.5; LDO input time below 5 V (µs) = 0 |
| `N3_radar_burst_24V_ldo30us` | Radar transmit burst (118 mA, 0.75 ms) at 24 V, LDO model coefficient 30 µs (sensitivity case) | 3.3V rail fail, U1 fail; 3.3 V dip below 3.3 V during the radar bursts = 0.52; 3.3 V maximum after the radar bursts = 3.95; LDO input minimum during the radar bursts = 7.98; LDO input before the first burst = 15.5; LDO input time below 5 V (µs) = 0 |
| `N3_radar_bursts_8Hz_19V` | Three radar bursts at 8 Hz (the fastest refresh) at a 19 V bus, maximum background load, nominal LDO model coefficient 10 µs | U7 fail; 3.3 V dip below 3.3 V during the radar bursts = 0.17; 3.3 V maximum after the radar bursts = 3.47; LDO input minimum during the radar bursts = 3.87; LDO input before the first burst = 10.5; LDO input time below 5 V (µs) = 9.42e+03 |
| `N2_dip_12V_20ms_burst` | Bus dip from 24 V to 12 V for 20 ms with a radar burst 10 ms into the dip, maximum background load | pass; 3.3 V dip below 3.3 V during the bus dip = 0.17 |
| `N2_dropout_restart` | Bus drop-out for 4 ms, then the controller soft start (2.5 V/ms) back to 24 V, maximum background load | pass; 3.3 V max = 3.30; 3.3 V minimum during the drop-out = 3.30 |
| `N4_tx_edges_1nF_typ` | One 0 bit (100 us) sent into 1 nF of cable capacitance with the 20 mA controller pull-up, FET typ threshold | pass; DATA fall time 90 -> 10 % (us) = 20.0; DATA rise time 10 -> 90 % (us) = 4.23; Delay TX_INV high -> DATA below 8.3 V (us) = 18.6; Delay TX release -> DATA above 8.3 V (us) = 2.24; Delay TX_INV high -> RX pin below VDD/2 (us) = 26.1; Delay TX release -> RX pin above VDD/2 (us) = 6.65; DATA low level while sending (V) = 0.37 |
| `N4_tx_edges_10nF_typ` | One 0 bit (100 us) sent into 10 nF of cable capacitance with the 20 mA controller pull-up, FET typ threshold | pass; DATA fall time 90 -> 10 % (us) = 20.5; DATA rise time 10 -> 90 % (us) = 14.5; Delay TX_INV high -> DATA below 8.3 V (us) = 19.0; Delay TX release -> DATA above 8.3 V (us) = 5.20; Delay TX_INV high -> RX pin below VDD/2 (us) = 26.5; Delay TX release -> RX pin above VDD/2 (us) = 11.2; DATA low level while sending (V) = 0.37 |
| `N4_tx_edges_40nF_typ` | One 0 bit (100 us) sent into 40 nF of cable capacitance with the 20 mA controller pull-up, FET typ threshold | pass; DATA fall time 90 -> 10 % (us) = 21.0; DATA rise time 10 -> 90 % (us) = 54.0; Delay TX_INV high -> DATA below 8.3 V (us) = 19.6; Delay TX release -> DATA above 8.3 V (us) = 17.7; Delay TX_INV high -> RX pin below VDD/2 (us) = 27.1; Delay TX release -> RX pin above VDD/2 (us) = 25.2; DATA low level while sending (V) = 0.37 |
| `N4_tx_edges_40nF_high` | One 0 bit (100 us) sent into 40 nF of cable capacitance with the 20 mA controller pull-up, FET high threshold | pass; DATA fall time 90 -> 10 % (us) = 31.5; DATA rise time 10 -> 90 % (us) = 54.0; Delay TX_INV high -> DATA below 8.3 V (us) = 29.5; Delay TX release -> DATA above 8.3 V (us) = 17.6; Delay TX_INV high -> RX pin below VDD/2 (us) = 37.5; Delay TX release -> RX pin above VDD/2 (us) = 25.1; DATA low level while sending (V) = 0.37 |
| `N4_tx_edges_1nF_low` | One 0 bit (100 us) sent into 1 nF of cable capacitance with the 20 mA controller pull-up, FET low threshold | pass; DATA fall time 90 -> 10 % (us) = 15.0; DATA rise time 10 -> 90 % (us) = 6.00; Delay TX_INV high -> DATA below 8.3 V (us) = 13.5; Delay TX release -> DATA above 8.3 V (us) = 3.39; Delay TX_INV high -> RX pin below VDD/2 (us) = 20.4; Delay TX release -> RX pin above VDD/2 (us) = 7.89; DATA low level while sending (V) = 0.37 |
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
