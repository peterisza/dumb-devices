# Wall panel (touch controls, room sensors): fault, surge and ESD simulations

Generated 2026-12-09 from `wall-panel.kicad_sch` with ngspice 47. The schematic netlist matched the PCB netlist (`production/netlist.ipc`) with 0 differing pin groups.

The project screens MCU pin injection at **3 mA during brief events** and **0.3 mA in sustained conditions**. These are project assumptions. The [current calculation](METHOD.md#mcu-pin-injection) separates diode conduction from junction charging.

### What this board adds to METHOD.md

**Models** (in `scripts/dev_wall.py`). The touch controller (CY8CMBR3116), humidity sensor (GXHT30C) and CO2 sensor (STCC4): clamp diodes from every I/O pin to their 5 V supply and to 0 V, 5 pF per pin, and a supply current by operating mode that is negligible below 1.5 V (power-on reset) and full from 2.5 V. The touch controller's core regulator gives 1.8 V on VCC (pin 6). Piezo BUZZER1: 12 nF (15.6 nF, +30 %, in the click and tone tests). Each front-PCB electrode: 15 pF to 0 V (project target 10...20 pF). The PY32 output pins draw their sourced current from the 5 V rail (the shared model takes it from an ideal source), so the piezo charge and the gate drive load the supply as on the board. C9 (10 uF on 5 V) counts as 6 uF (DC bias).

**5 V loads (mA).** CO2 sensor: 0.001 asleep, 0.055 idle, 3.7 typical / 4.2 maximum while measuring (datasheet). Touch controller: 0.2 idle, 0.6 typical, 1.5 worst case (hardware reference). PY32: 1.1 typical, 1.4 worst case. Humidity sensor: 0.8 only while measuring, which the staggering rule keeps outside the CO2 measurement. Surge, ESD and wiring-fault runs use the worst case with the CO2 sensor measuring ("outputs on") or everything asleep ("outputs off").

**New checks.**

| Check | Limit | Source |
| --- | --- | --- |
| VDD of each sensor IC | 6.0 V (GXHT30C, CY8CMBR3116), 5.8 V (STCC4) | datasheets (SHT3x for the GXHT30C copy) |
| Pin clamp current, ESD-scale peak (100 ns average) | peak current of the part's human-body-model rating, V_HBM / 1500 ohm: 2.67 A (4 kV), 1.47 A (2.2 kV), 1.33 A (2 kV) | equivalent-pulse estimate |
| Pin clamp current, 10 us average (runs longer than 20 us) | 100 mA (GXHT30C), 25 mA per GPIO (CY8CMBR3116), 100 mA (STCC4 latch-up test level, no continuous rating) | datasheets |
| 5 V rise time 0.5 -> 4.5 V (power-up with the controller soft start) | 4 ms or less, i.e. at least 1 V/ms | touch controller power-up ramp, datasheet Table 9 |
| 5 V steepest rise over 50 us | 20 V/ms | humidity sensor slew limit, hardware reference |
| 5 V ripple, peak to peak | 30 mV | CO2 sensor, datasheet (specified unloaded; measured here with the board loaded) |
| Lowest bus voltage with 5 V regulated (>= 4.9 V) | 20 V, staggered loads | hardware reference target |
| PY32 buzzer pin current | 20 mA | PY32F002B datasheet Table 5-2 |

**New tests.** N1 power-up with the bus controller's soft start (2.5 V/ms); N2 slow supply sag, a 20 ms dip to 12 V and a drop-out with restart; N3 piezo click and 4 kHz tone at 24 V and 20 V with the CO2 sensor idle (firmware rule: no buzzer during a CO2 measurement), plus two runs at 20 V that break the rule to show why it exists; E1 discharges at the faceplate seam onto an electrode, onto the middle of the faceplate, and through the sensor air port; H1 DATA shorted to 0 V.

The air discharges are modelled with the contact-discharge waveform. This overstates the peak current but carries the same charge (172 pF x voltage), so the rise of the 5 V rail is representative. The seam and air-port runs assume that a spark reaches copper. The project does not expect that: at the seam the spark would have to get around the 2 mm acrylic faceplate and onto solder-masked electrodes 0.75 mm from the front PCB edge, and the sensor copper sits 8 to 10 mm behind the air port, beyond the reach of an 8 kV spark (about 3 mm in air). These runs show what would happen if it did; air discharge at the seams and the port is checked on the prototype.

### Design changes made after the first package (23 Nov 2026)

| Change | Reason (simulated) |
| --- | --- |
| R61 330 ohm -> 1 k | buzzer pin current 23.7 -> 9.3 mA (limit 20 mA); the 1 k x 12 nF time constant costs about 0.6 dB at 4 kHz (pure-capacitor piezo model; check by ear) |
| C9 1 uF -> 10 uF 25 V 0805 | an 8 kV spark on the 5 V copper lifts the rail to 5.87 V instead of 6.15 V; click during a CO2 measurement at 20 V: ripple 96 -> 37 mV |
| TOUCH_XRES: PA0 -> U2 XRES | the 5 V ramp is below the touch controller's 1 V/ms minimum (0.8 V/ms with 1 uF, 0.6 V/ms with 10 uF); firmware resets the touch controller after power-up |

Not taken: an SRV05-4 I2C ESD array at the sensors (cut the sensor pin current from 4.2 A to 0.56 A when a spark lands on SDA) - not needed with 8 to 10 mm between the air port and the sensor copper. R38 / R39 750 ohm would regulate the worst-case 5 V down to a 16.4 V bus (19.7 V with 1 k).

**Bus supply surge · Lab check.** Both TVS models kept the modeled parts within their checked limits during a single pulse. The worst pulse uses 31% of the fuse’s nominal melting I²t. Hongda recommends at most 25%. Repeated surges need testing. See the [short-pulse comparison](short-pulse/README.md). The summary below uses the original TVS model.

## Summary

51 simulation runs, 2262 part checks in total. **5 part checks are exceeded or marginal**, listed under Findings.

| Group | Test | Runs | Result | Worst stress (percent of its limit) |
| --- | --- | --- | --- | --- |
| S1 | Bus power surge | 8 | pass | U3 VDD max: 86 % |
| S2 | DATA surge | 4 | pass | U3 VDD max: 86 % |
| E1 | ESD | 19 | U1 fail, U2 fail, U3 fail, U8 fail | U8 Pin injection current max (transient): 337062 % |
| H1 | DATA shorted to 0 V | 2 | pass | U3 VDD max: 86 % |
| N | Normal operation: power-up, supply sag, click | 12 | pass (5V rail expected) | 5V rail Lowest bus voltage with 5 V regulated (>= 4.9 V): 99 % |
| M1 | Reverse polarity | 1 | pass | D2 Reverse V max: 26 % |
| M2 | DATA shorted to +24 V while transmitting | 2 | pass | U3 VDD max: 86 % |
| M3 | 24 V and DATA swapped | 1 | pass | U3 VDD max: 86 % |
| M4 | DATA and 0 V swapped | 1 | pass | D8 Reverse V max: 26 % |
| P1 | Hot plug | 1 | pass | U3 VDD max: 72 % |

## Findings

- **U8 PY32F002BF15P6TR, Pin injection current max (transient): 10.1 A against 0.003 A (FAIL)** in 4 runs, worst `E1_sensor_port_SDA_+8kV`. to VDD pin 11 (I2C_SDA). Project limit 3 mA. Peak including junction charging 1.011e+04 mA to VDD pin 11 (I2C_SDA).
- **U2 CY8CMBR3116, pin clamp current, ESD-scale peak (100 ns average): 13.1 A against 1.47 A (FAIL)** in 5 runs, worst `E1_seam_CS0_+15kV`. limit = peak current of its 2200 V human-body-model rating (estimate); CY8CMBR3xxx datasheet 001-85330 Rev *G: VDD -0.5...6 V, 25 mA per GPIO, latch-up +/-140 mA, ESD HBM 2.2 kV.
- **U3 STCC4-D-R3, pin clamp current, ESD-scale peak (100 ns average): 4.19 A against 1.33 A (FAIL)** in 2 runs, worst `E1_sensor_port_SDA_-8kV`. limit = peak current of its 2000 V human-body-model rating (estimate); STCC4 datasheet (June 2025): VDD -0.3...5.8 V, pins -0.3...VDD+0.3 V, latch-up +/-100 mA (JESD78 test level, no continuous pin rating), ESD HBM 2 kV.
- **U1 GXHT30C, pin clamp current, ESD-scale peak (100 ns average): 4.19 A against 2.67 A (FAIL)** in 2 runs, worst `E1_sensor_port_SDA_-8kV`. limit = peak current of its 4000 V human-body-model rating (estimate); SHT3x-DIS datasheet (the GXHT30C is a pin-compatible copy): VDD -0.5...6 V, input current on any pin +/-100 mA, ESD HBM 4 kV.
- **U3 STCC4-D-R3, VDD max: 5.87 V against 5.80 V (FAIL)** in 2 runs, worst `E1_sensor_port_5V_+8kV`. STCC4 datasheet (June 2025): VDD -0.3...5.8 V, pins -0.3...VDD+0.3 V, latch-up +/-100 mA (JESD78 test level, no continuous pin rating), ESD HBM 2 kV.
- **5V rail STCC4-D-R3, 5 V ripple (peak to peak): 0.33 V against 0.03 V (EXPECTED)** in 2 runs, worst `N3_buzzer_tone_4kHz_20V_during_CO2`. limit: 30 mV peak to peak supply ripple for the CO2 sensor (datasheet Table 3, specified unloaded; measured here with the board loaded); this run breaks the firmware rule on purpose: no buzzer during a CO2 measurement.
- Accepted exception: 5V rail CY8CMBR3116, 5 V rise time 0.5 -> 4.5 V (ms) up to 6.58 ms against 4.00 ms in 1 run, worst `N1_power_up_2.5Vms`. limit: the touch controller needs a power-up ramp of at least 1 V/ms (datasheet Table 9), i.e. 4 V in 4 ms or less; the firmware resets the touch controller through XRES (U2 pin 24, from PA0) once the 5 V rail is up.
- Pin injection current max (normal) on PY32F002BF15P6TR reached 0.25 mA against the project limit of 0.30 mA in `S2_data_surge_+1kV_idle` (from VSS pin 3 (RX)).
- Pin injection current max (transient) on PY32F002BF15P6TR reached 2.66 mA against the project limit of 3.00 mA in `E1_seam_CS0_+15kV` (to VDD pin 3 (RX)).

## Charts

**Power-up from 0 V with the bus controller soft start (2.5 V/ms to 24 V); touch controller scanning (1.5 mA), MCU 1.4 mA, CO2 sensor idle** (`N1_power_up_2.5Vms`)

![N1_power_up_2.5Vms](charts/N1_power_up_2.5Vms.png)

**Bus voltage falling slowly from 24 V to 10 V (0.05 V/ms), worst-case staggered load (CO2 4.2 mA, touch 1.5 mA, MCU 1.4 mA)** (`N2_supply_sag_max`)

![N2_supply_sag_max](charts/N2_supply_sag_max.png)

**Bus dip from 24 V to 12 V for 20 ms, worst-case 5 V load** (`N2_dip_12V_20ms`)

![N2_dip_12V_20ms](charts/N2_dip_12V_20ms.png)

**Piezo one click: PA5 high for 500 us, then PA6 high for 500 us, then both low at a 24 V bus, CO2 sensor idle (firmware rule), touch and MCU at worst case, piezo at +30 % (15.6 nF)** (`N3_buzzer_click_24V`)

![N3_buzzer_click_24V](charts/N3_buzzer_click_24V.png)

**Air discharge +8 kV at the faceplate seam reaching the top outer-left electrode (CS0) at the faceplate seam; contact-discharge waveform as a pessimistic stand-in** (`E1_seam_CS0_+8kV`)

![E1_seam_CS0_+8kV](charts/E1_seam_CS0_+8kV.png)

**Discharge +8 kV through the sensor air port onto I2C_SDA at the sensors; contact-discharge waveform** (`E1_sensor_port_SDA_+8kV`)

![E1_sensor_port_SDA_+8kV](charts/E1_sensor_port_SDA_+8kV.png)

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
| 5V rail | STCC4-D-R3 | 5 V ripple (peak to peak) | 0.33 V | 0.03 V | 1105 | EXPECTED | `N3_buzzer_tone_4kHz_20V_during_CO2` |
| 5V rail | CY8CMBR3116 | 5 V rise time 0.5 -> 4.5 V (ms) | 6.58 ms | 4.00 ms | 165 | EXC | `N1_power_up_2.5Vms` |
| 5V rail | GXHT30C | 5 V steepest rise (V/ms, 50 us window) | 1.63 V/ms | 20.0 V/ms | 8 | PASS | `P1_hot_plug_26V` |
| 5V rail | LR8352A-T50 | Lowest bus voltage with 5 V regulated (>= 4.9 V) | 19.7 V | 20.0 V | 99 | PASS | `N2_supply_sag_max` |
| C1 | 100nF 50V | abs(V) max | 5.87 V | 50.0 V | 12 | PASS | `E1_sensor_port_5V_+8kV` |
| C2 | 100nF 50V | abs(V) max | 5.87 V | 50.0 V | 12 | PASS | `E1_sensor_port_5V_+8kV` |
| C4 | 100nF 50V | abs(V) max | 1.80 V | 50.0 V | 4 | PASS | `N1_power_up_2.5Vms` |
| C5 | 1uF 50V | abs(V) max | 5.87 V | 50.0 V | 12 | PASS | `E1_sensor_port_5V_+8kV` |
| C8 | 1uF 50V | abs(V) max | 26.8 V | 50.0 V | 54 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| C9 | 10uF 25V | abs(V) max | 5.87 V | 25.0 V | 23 | PASS | `E1_sensor_port_5V_+8kV` |
| C10 | 100nF 50V | abs(V) max | 5.87 V | 50.0 V | 12 | PASS | `E1_sensor_port_5V_+8kV` |
| C16 | 100nF 50V | abs(V) max | 0.005 V | 50.0 V | 0 | PASS | `E1_sensor_port_5V_+8kV` |
| C17 | 100nF 50V | abs(V) max | 5.87 V | 50.0 V | 12 | PASS | `E1_sensor_port_5V_+8kV` |
| D2 | 1N4148WS T4 | Reverse V max | 75.2 V | 100 V | 75 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| D5 | SMAJ26CA | Peak power (sqrt-t rating) | 984 W | 3.73e+03 W | 26 | PASS | `S2_data_surge_-1kV_idle` |
| D8 | DSK110 | Forward I peak (pulse-scaled) | 5.35 A | 250 A | 2 | PASS | `E1_esd_DATA_+8kV` |
| D8 | DSK110 | Reverse V max | 83.3 V | 100 V | 83 | PASS | `E1_esd_DATA_-8kV` |
| D9 | 5.0SMDJ28CA | Peak power (sqrt-t rating) | 1.11e+04 W | 4.66e+04 W | 24 | PASS | `S1_bus_surge_+500V_loadoff_pes` |
| F2 | 1206T 3A63V | I2t in window | 0.44 A2s | 1.50 A2s | 30 | PASS | `S1_bus_surge_+500V_loadoff_typ` |
| Q7 | HL2310A | Id peak | 2.83 A | 22.5 A | 13 | PASS | `S2_data_surge_+1kV_tx` |
| Q7 | HL2310A | Tj rise (Zth est.) | 16.1 K | 90.0 K | 18 | PASS | `S2_data_surge_+1kV_tx` |
| Q7 | HL2310A | Vds max | 48.1 V | 60.0 V | 80 | PASS | `S2_data_surge_+1kV_idle` |
| Q7 | HL2310A | Vgs max / min | 6.69 V | 20.0 V | 33 | PASS | `E1_esd_DATA_+8kV` |
| U1 | GXHT30C | VDD max | 5.87 V | 6.00 V | 98 | PASS | `E1_sensor_port_5V_+8kV` |
| U1 | GXHT30C | pin clamp current, 10 us average | 7.89e-10 A | 0.10 A | 0 | PASS | `N3_buzzer_click_20V_during_CO2` |
| U1 | GXHT30C | pin clamp current, ESD-scale peak (100 ns average) | 4.19 A | 2.67 A | 157 | FAIL | `E1_sensor_port_SDA_-8kV` |
| U2 | CY8CMBR3116 | VDD max | 5.87 V | 6.00 V | 98 | PASS | `E1_sensor_port_5V_+8kV` |
| U2 | CY8CMBR3116 | pin clamp current, 10 us average | 7.05e-10 A | 0.03 A | 0 | PASS | `N3_buzzer_click_20V_during_CO2` |
| U2 | CY8CMBR3116 | pin clamp current, ESD-scale peak (100 ns average) | 13.1 A | 1.47 A | 895 | FAIL | `E1_seam_CS0_+15kV` |
| U3 | STCC4-D-R3 | VDD max | 5.87 V | 5.80 V | 101 | FAIL | `E1_sensor_port_5V_+8kV` |
| U3 | STCC4-D-R3 | pin clamp current, 10 us average | 7.06e-10 A | 0.10 A | 0 | PASS | `N3_buzzer_click_20V_during_CO2` |
| U3 | STCC4-D-R3 | pin clamp current, ESD-scale peak (100 ns average) | 4.19 A | 1.33 A | 314 | FAIL | `E1_sensor_port_SDA_-8kV` |
| U7 | LR8352A-T50 | VIN below 0 V | 0.00254 V | 0.30 V | 1 | PASS | `M1_reverse_polarity` |
| U7 | LR8352A-T50 | VIN max | 26.8 V | 50.0 V | 54 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| U8 | PY32F002BF15P6TR | PY32 buzzer pin current peak | 9.27 mA | 20.0 mA | 46 | PASS | `N3_buzzer_click_20V` |
| U8 | PY32F002BF15P6TR | Pin injection current max (normal) | 0.000254 A | 0.0003 A | 85 | EXC | `S2_data_surge_+1kV_idle` |
| U8 | PY32F002BF15P6TR | Pin injection current max (transient) | 10.1 A | 0.003 A | 337062 | FAIL | `E1_sensor_port_SDA_+8kV` |
| U8 | PY32F002BF15P6TR | VDD max | 5.87 V | 6.00 V | 98 | PASS | `E1_sensor_port_5V_+8kV` |
| U10 | 0603L005/48AR | abs(V) max | 31.7 V | 48.0 V | 66 | PASS | `E1_esd_DATA_+8kV` |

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
| `E1_seam_CS0_+8kV` | Air discharge +8 kV at the faceplate seam reaching the top outer-left electrode (CS0) at the faceplate seam; contact-discharge waveform as a pessimistic stand-in | U2 fail |
| `E1_seam_CS0_-8kV` | Air discharge -8 kV at the faceplate seam reaching the top outer-left electrode (CS0) at the faceplate seam; contact-discharge waveform as a pessimistic stand-in | U2 fail |
| `E1_seam_CS15_+8kV` | Air discharge +8 kV at the faceplate seam reaching the outer-right electrode CS15 at the faceplate seam; contact-discharge waveform as a pessimistic stand-in | U2 fail |
| `E1_seam_CS15_-8kV` | Air discharge -8 kV at the faceplate seam reaching the outer-right electrode CS15 at the faceplate seam; contact-discharge waveform as a pessimistic stand-in | U2 fail |
| `E1_seam_CS0_+15kV` | Air discharge +15 kV (IEC 61000-4-2 level 4) at the faceplate seam reaching electrode CS0; contact-discharge waveform | U2 fail |
| `E1_faceplate_centre_+15kV` | Air discharge +15 kV onto the middle of the faceplate, coupled to electrode CS5 through 3 pF (2 mm acrylic and 1 mm board over a full electrode) | pass |
| `E1_faceplate_centre_-15kV` | Air discharge -15 kV onto the middle of the faceplate, coupled to electrode CS5 through 3 pF (2 mm acrylic and 1 mm board over a full electrode) | pass |
| `E1_sensor_port_SDA_+8kV` | Discharge +8 kV through the sensor air port onto I2C_SDA at the sensors; contact-discharge waveform | U1 fail, U3 fail, U8 fail |
| `E1_sensor_port_SDA_-8kV` | Discharge -8 kV through the sensor air port onto I2C_SDA at the sensors; contact-discharge waveform | U1 fail, U3 fail, U8 fail |
| `E1_sensor_port_5V_+8kV` | Discharge +8 kV through the sensor air port onto 5V at the sensors; contact-discharge waveform | U3 fail, U8 fail |
| `E1_sensor_port_5V_-8kV` | Discharge -8 kV through the sensor air port onto 5V at the sensors; contact-discharge waveform | U8 fail |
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
| `N1_power_up_2.5Vms` | Power-up from 0 V with the bus controller soft start (2.5 V/ms to 24 V); touch controller scanning (1.5 mA), MCU 1.4 mA, CO2 sensor idle | pass; 5 V rise time 0.5 -> 4.5 V (ms) = 6.58; 5 V steepest rise (V/ms, 50 us window) = 0.83 |
| `N2_supply_sag_typ` | Bus voltage falling slowly from 24 V to 10 V (0.05 V/ms), typical load (CO2 measurement 3.7 mA, touch 0.6 mA, MCU 1.1 mA) | pass; Lowest bus voltage with 5 V regulated (>= 4.9 V) = 16.3; 5 V at a 20 V bus = 5.00; Lowest bus voltage with 5 V >= 4.5 V = 15.6 |
| `N2_supply_sag_max` | Bus voltage falling slowly from 24 V to 10 V (0.05 V/ms), worst-case staggered load (CO2 4.2 mA, touch 1.5 mA, MCU 1.4 mA) | pass; Lowest bus voltage with 5 V regulated (>= 4.9 V) = 19.7; 5 V at a 20 V bus = 4.98; Lowest bus voltage with 5 V >= 4.5 V = 18.9 |
| `N2_supply_sag_fwerr` | Bus voltage falling slowly from 24 V to 10 V (0.05 V/ms), firmware error: worst-case load plus LED4 on, I2C traffic and a humidity measurement during the CO2 measurement | pass; Lowest bus voltage with 5 V regulated (>= 4.9 V) = 24.0; 5 V at a 20 V bus = 2.87; Lowest bus voltage with 5 V >= 4.5 V = 24.0 |
| `N2_dip_12V_20ms` | Bus dip from 24 V to 12 V for 20 ms, worst-case 5 V load | pass; 5 V minimum during the dip = 2.17 |
| `N2_dropout_restart` | Bus drop-out for 4 ms, then the controller soft start (2.5 V/ms) back to 24 V, worst-case 5 V load | pass; 5 V steepest rise (V/ms, 50 us window) = 0.44 |
| `N3_buzzer_click_24V` | Piezo one click: PA5 high for 500 us, then PA6 high for 500 us, then both low at a 24 V bus, CO2 sensor idle (firmware rule), touch and MCU at worst case, piezo at +30 % (15.6 nF) | pass; 5 V ripple (peak to peak) = 0.00306; PY32 buzzer pin current peak = 8.96 |
| `N3_buzzer_tone_4kHz_24V` | Piezo 4 kHz tone for 2.5 ms (10 cycles), bridged drive at a 24 V bus, CO2 sensor idle (firmware rule), touch and MCU at worst case, piezo at +30 % (15.6 nF) | pass; 5 V ripple (peak to peak) = 0.00307; PY32 buzzer pin current peak = 9.27 |
| `N3_buzzer_click_20V` | Piezo one click: PA5 high for 500 us, then PA6 high for 500 us, then both low at a 20 V bus, CO2 sensor idle (firmware rule), touch and MCU at worst case, piezo at +30 % (15.6 nF) | pass; 5 V ripple (peak to peak) = 0.00307; PY32 buzzer pin current peak = 9.27 |
| `N3_buzzer_tone_4kHz_20V` | Piezo 4 kHz tone for 2.5 ms (10 cycles), bridged drive at a 20 V bus, CO2 sensor idle (firmware rule), touch and MCU at worst case, piezo at +30 % (15.6 nF) | pass; 5 V ripple (peak to peak) = 0.00307; PY32 buzzer pin current peak = 9.27 |
| `N3_buzzer_click_20V_during_CO2` | Piezo one click at a 20 V bus DURING a CO2 measurement (breaks the firmware rule), piezo at +30 % (15.6 nF) | 5V rail expected; 5 V ripple (peak to peak) = 0.04; PY32 buzzer pin current peak = 8.88 |
| `N3_buzzer_tone_4kHz_20V_during_CO2` | Piezo 4 kHz tone for 2.5 ms at a 20 V bus DURING a CO2 measurement (breaks the firmware rule), piezo at +30 % (15.6 nF) | 5V rail expected; 5 V ripple (peak to peak) = 0.33; PY32 buzzer pin current peak = 8.82 |
| `M1_reverse_polarity` | Reverse polarity: bus 0 V on the 24 V terminal, bus +26 V on the 0 V terminal (steady state, 1 ms) | pass |
| `M2_data_to_24V_tx_ptc3.8` | DATA shorted to +24 V (1 uH), transmitter on, firmware releases after 50 us, PTC 3.8 ohm | pass |
| `M2_data_to_24V_tx_ptc30` | DATA shorted to +24 V (1 uH), transmitter on, firmware releases after 50 us, PTC 30 ohm | pass |
| `M3_24V_DATA_swapped` | 24 V and DATA wires swapped (26 V supply) (steady state, 1 ms) | pass |
| `M4_DATA_0V_swapped` | DATA and 0 V wires swapped (26 V supply) (steady state, 1 ms) | pass |
| `P1_hot_plug_26V` | Hot plug onto a live 26 V bus through 1 m of cable, TVS PES | pass; 5 V steepest rise (V/ms, 50 us window) = 1.63 |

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
