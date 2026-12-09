# Isolated 0-10 V output: fault, surge and ESD simulations

**Revision scope.** These results describe the earlier circuit. The current schematic specifies Hongda C46628515 for F2 and F100. This report does not verify either replacement, including interruption on the separate field supply.

The surge results were recalculated on 6 December 2026 with ngspice 47. They supersede the earlier surge results. The original report date, schematic reference and simulator below apply to the retained non-surge results. See [generator checks and limitations](METHOD.md#generators).

**Revision C only.** These tests use the original Revision C schematic. The current field circuit differs. See the [3.3 V design study](production-3v3/README.md) for separate circuit variants. To regenerate this package, use the schematic in `Claude outputs/isolated-0-10v-output-rev-c/` as `$DD_SCH/isolated-0-10v-output/isolated-0-10v-output.kicad_sch`. The individual netlists run directly.

Generated 2026-12-04 from `isolated-0-10v-output.kicad_sch`. There is no PCB yet, so the schematic netlist was not compared with a PCB netlist.

Simulator: ngspice 45.2. Method, models, generators and how limits are judged: [METHOD.md](METHOD.md). The results use estimated models.

**What is new on this board** compared with the 4-channel contact input (whose bus side it copies, except R40 + R41 added to the 5 V feed): an isolated 0-10 V output, rev C for 24 V DC only. U101 CA-IS3721CLS carries the 5.86 kHz PWM (PA0) across and reports back that the isolated side is powered (PA1). The isolated side runs from the driven device's 24 V DC through D101 M7 (5 kW TVS D100 and 100 nF at the pin); the LM2904 runs straight from it and R103 + R112 (2 x 1k) feed the CJ431 reference (3.32 V, the isolator's output-side supply), the PWM is filtered (2 x 22 k / 100 nF) and amplified x4. R108 + R109 (2 x 2k 1206) inside the feedback loop limit the current when 24 V DC is wired onto OUT. SMAJ26CA + 100 nF at OUT.

**Isolated-side test groups.** N: normal operation (20.4-26.4 V, load, loop stability with up to 1 uF at the terminal). H1: miswiring of the isolated pins (+26.4 V DC on OUT with the isolated side powered and unpowered, OUT short, supply reversed, supply and OUT swapped). S3: surge +/-0.5 and +/-1 kV / 42 ohm on OUT; +/-0.5 kV / 2 ohm and +/-0.5, +/-1 kV / 42 ohm on 24V_ISO_IN (supply fed through a 1.5 mH decoupling inductor). E2: ESD +/-4 / +/-8 kV contact into OUT and 24V_ISO_IN. P2: hot plug of the isolated supply at 26.4 V.

**Models added for this board** (estimates, see `models/models.lib`): BAT54, M7, CJ431 (behavioural, not a stability model), LM2904 (behavioural: 100 dB, 0.7 MHz, VOH = VCC - 1.5 V) and the CA-IS3721 with both channels and datasheet supply currents. ngspice joins any node called `gnd` to node 0, also a subcircuit port, which is wrong on the isolated side: the LM2904 model uses `vee` and the LR8352A model now uses `vss`. MCU pin clamp diodes have no junction capacitance (`DCLAMPM`), so the displacement current of the PWM edge is not counted as injection. Surge runs on the isolated pins use a 50 ns maximum step; at 0.5 us the anti-series TVS model produced false kA spikes.


Revision C includes the CA-IS3721 supply current corners from the isolator datasheet.

## Summary

69 simulation runs, 4714 part checks in total. **1 part check is exceeded or marginal**, listed under Findings.

| Group | Test | Runs | Result | Worst stress (percent of its limit) |
| --- | --- | --- | --- | --- |
| S1 | Bus power surge | 8 | pass | D2 Reverse V max: 99 % |
| S2 | DATA surge | 4 | pass | U10 abs(V) max: 93 % |
| S3 | Surge on the isolated pins | 10 | C112 fail (C116 expected) | C112 abs(V) max: 107 % |
| E1 | ESD | 8 | pass | D8 Reverse V max: 83 % |
| E2 | ESD into the isolated pins | 8 | pass | U101 VDDA max: 83 % |
| H1 | Isolated-pin miswiring and faults | 6 | pass | U101 VDDA max: 83 % |
| N | Normal operation of the 0-10 V output | 18 | pass | U101 VDDA max: 83 % |
| M1 | Reverse polarity | 1 | pass | D104b Reverse V max: 74 % |
| M2 | DATA shorted to +24 V while transmitting | 2 | pass | U101 VDDA max: 83 % |
| M3 | 24 V and DATA swapped | 1 | pass | U101 VDDA max: 83 % |
| M4 | DATA and 0 V swapped | 1 | pass | D104b Reverse V max: 74 % |
| P1 | Hot plug | 1 | pass | U101 VDDA max: 83 % |
| P2 | Hot plug of the isolated supply | 1 | pass | U101 VDDA max: 83 % |

## Findings

- **C112 100nF 50V, abs(V) max: 53.5 V against 50.0 V (FAIL)** in 2 runs, worst `S3_OUT_surge_+1kV_42ohm`.
- **C116 100nF 50V, abs(V) max: 56.3 V against 50.0 V (EXPECTED)** in 2 runs, worst `S3_24Viso_surge_+0.5kV_2ohm`. follows the overloaded SMAJ40CA clamp at 2 ohm.
- Pin injection current max (normal) on PY32F002B reached 0.25 mA against the project limit of 0.30 mA in `S2_data_surge_+1kV_tx` (from VSS pin 3 (RX)).
- Pin injection current max (transient) on PY32F002B reached 1.39 mA against the project limit of 3.00 mA in `P1_hot_plug_26V` (to VDD pin 14 (TX_OFF)).

## Charts

**Normal: 24 V DC iso supply, duty 75.4 %, 10 k load on 20 m cable** (`N1_dc24_dutyFS`)

![N1_dc24_dutyFS](charts/N1_dc24_dutyFS.png)

**Loop stability: small step at the op-amp input (OUT 8.0 -> 8.8 V), load 10 k || none at the terminal** (`N5_step_small_cload_none`)

![N5_step_small_cload_none](charts/N5_step_small_cload_none.png)

**Loop stability: large step at the op-amp input (OUT 1.0 -> 11.0 V), load 10 k || none at the terminal** (`N5_step_large_cload_none`)

![N5_step_large_cload_none](charts/N5_step_large_cload_none.png)

**Loop stability: small step at the op-amp input (OUT 8.0 -> 8.8 V), load 10 k || 100nF at the terminal** (`N5_step_small_cload_100nF`)

![N5_step_small_cload_100nF](charts/N5_step_small_cload_100nF.png)

**Loop stability: large step at the op-amp input (OUT 1.0 -> 11.0 V), load 10 k || 100nF at the terminal** (`N5_step_large_cload_100nF`)

![N5_step_large_cload_100nF](charts/N5_step_large_cload_100nF.png)

**Loop stability: small step at the op-amp input (OUT 8.0 -> 8.8 V), load 10 k || 1uF at the terminal** (`N5_step_small_cload_1uF`)

![N5_step_small_cload_1uF](charts/N5_step_small_cload_1uF.png)

**Loop stability: large step at the op-amp input (OUT 1.0 -> 11.0 V), load 10 k || 1uF at the terminal** (`N5_step_large_cload_1uF`)

![N5_step_large_cload_1uF](charts/N5_step_large_cload_1uF.png)

**Surge +1 kV / 42 ohm, OUT_ISO to GND_ISO, output at 13.3 V (duty 100 %), TVS PES** (`S3_OUT_surge_+1kV_42ohm`)

![S3_OUT_surge_+1kV_42ohm](charts/S3_OUT_surge_+1kV_42ohm.png)

**Surge +1 kV / 42 ohm, 24V_ISO_IN to GND_ISO, output at 13.3 V (duty 100 %), TVS PES** (`S3_24Viso_surge_+1kV_42ohm`)

![S3_24Viso_surge_+1kV_42ohm](charts/S3_24Viso_surge_+1kV_42ohm.png)

**ESD +8 kV contact into OUT_ISO, return GND_ISO, output at 13.3 V** (`E2_esd_OUT_+8kV`)

![E2_esd_OUT_+8kV](charts/E2_esd_OUT_+8kV.png)

**ESD +8 kV contact into 24V_ISO_IN, return GND_ISO, output at 13.3 V** (`E2_esd_24Viso_+8kV`)

![E2_esd_24Viso_+8kV](charts/E2_esd_24Viso_+8kV.png)

**Isolated supply plugged in live (dc26.4), duty 0: OUT must stay near 0 V** (`P2_iso_hot_plug_dc26.4`)

![P2_iso_hot_plug_dc26.4](charts/P2_iso_hot_plug_dc26.4.png)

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
| C8 | 10uF 50V | abs(V) max | 22.0 V | 50.0 V | 44 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| C9 | 10uF 50V | abs(V) max | 5.00 V | 50.0 V | 10 | PASS | `S2_data_surge_-1kV_idle` |
| C16 | 100nF 50V | abs(V) max | 0.005 V | 50.0 V | 0 | PASS | `M3_24V_DATA_swapped` |
| C17 | 100nF 50V | abs(V) max | 5.00 V | 50.0 V | 10 | PASS | `S2_data_surge_-1kV_idle` |
| C100 | 10uF 50V | abs(V) max | 28.3 V | 50.0 V | 57 | PASS | `S3_24Viso_surge_-0.5kV_2ohm` |
| C105 | 100nF 50V | abs(V) max | 28.3 V | 50.0 V | 57 | PASS | `S3_24Viso_surge_-0.5kV_2ohm` |
| C106 | 10uF 25V | abs(V) max | 3.34 V | 25.0 V | 13 | PASS | `P2_iso_hot_plug_dc26.4` |
| C107 | 100nF 50V | abs(V) max | 3.34 V | 50.0 V | 7 | PASS | `P2_iso_hot_plug_dc26.4` |
| C108 | 100nF 50V | abs(V) max | 5.00 V | 50.0 V | 10 | PASS | `S2_data_surge_-1kV_idle` |
| C109 | 100nF 50V | abs(V) max | 3.32 V | 50.0 V | 7 | PASS | `E2_esd_24Viso_-8kV` |
| C110 | 100nF 50V | abs(V) max | 3.32 V | 50.0 V | 7 | PASS | `E2_esd_24Viso_-8kV` |
| C111 | 10nF 50V | abs(V) max | 21.2 V | 50.0 V | 42 | PASS | `S3_OUT_surge_+1kV_42ohm` |
| C112 | 100nF 50V | abs(V) max | 53.5 V | 50.0 V | 107 | FAIL | `S3_OUT_surge_+1kV_42ohm` |
| C116 | 100nF 50V | abs(V) max | 56.3 V | 50.0 V | 113 | EXPECTED | `S3_24Viso_surge_+0.5kV_2ohm` |
| D2 | 1N4148WS T4 | Reverse V max | 74.0 V | 75.0 V | 99 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| D5 | SMAJ26CA | Peak power (sqrt-t rating) | 997 W | 3.75e+03 W | 27 | PASS | `S2_data_surge_-1kV_idle` |
| D8 | DSK110 | Forward I peak (pulse-scaled) | 7.40 A | 250 A | 3 | PASS | `S2_data_surge_+1kV_tx` |
| D8 | DSK110 | Reverse V max | 83.4 V | 100 V | 83 | PASS | `E1_esd_DATA_-8kV` |
| D9 | 5.0SMDJ28CA | Peak power (sqrt-t rating) | 1.13e+04 W | 4.66e+04 W | 24 | PASS | `S1_bus_surge_+500V_loadoff_pes` |
| D100 | 5.0SMDJ28CA | Peak power (sqrt-t rating) | 1.14e+04 W | 5.1e+04 W | 22 | PASS | `S3_24Viso_surge_+0.5kV_2ohm` |
| D101 | M7 | Forward I peak (pulse-scaled) | 0.35 A | 160 A | 0 | PASS | `P2_iso_hot_plug_dc26.4` |
| D101 | M7 | Reverse V max | 76.1 V | 1e+03 V | 8 | PASS | `S3_24Viso_surge_-0.5kV_2ohm` |
| D104a | BAT54S | Reverse V max | 20.5 V | 30.0 V | 68 | PASS | `S3_OUT_surge_+1kV_42ohm` |
| D104b | BAT54S | Reverse V max | 24.6 V | 30.0 V | 82 | PASS | `P2_iso_hot_plug_dc26.4` |
| D105 | SMAJ40CA | D105 average power (W) | 7.2e-10 W | 0.50 W | 0 | PASS | `H1_unpowered_out_to_26V` |
| D105 | SMAJ26CA | Peak power (sqrt-t rating) | 1.04e+03 W | 3.8e+03 W | 27 | PASS | `S3_OUT_surge_+1kV_42ohm` |
| F2 | 1206T3A63V | I2t in window | 0.45 A2s | 2.33 A2s | 19 | PASS | `S1_bus_surge_+500V_loadon_typ` |
| Q7 | HL2310A | Id peak | 7.40 A | 10.0 A | 74 | PASS | `S2_data_surge_+1kV_tx` |
| Q7 | HL2310A | Tj rise (Zth est.) | 14.4 K | 90.0 K | 16 | PASS | `S2_data_surge_+1kV_idle` |
| Q7 | HL2310A | Vds max | 48.1 V | 60.0 V | 80 | PASS | `S2_data_surge_+1kV_idle` |
| Q7 | HL2310A | Vgs max / min | 6.62 V | 20.0 V | 33 | PASS | `E1_esd_DATA_+8kV` |
| R100 | chip resistor | R100 power (W) | 0.02 W | 0.17 W | 13 | PASS | `H1_out_short_FS` |
| R103 | chip resistor | R103 power (W) | 0.11 W | 0.17 W | 64 | PASS | `N2_dc26.4_FS` |
| R108 | chip resistor | R108 power (W) | 0.09 W | 0.17 W | 49 | PASS | `H1_out_to_26V_DC_dutyFS` |
| R109 | chip resistor | R109 power (W) | 0.09 W | 0.17 W | 49 | PASS | `H1_out_to_26V_DC_duty0` |
| R112 | chip resistor | R112 power (W) | 0.11 W | 0.17 W | 64 | PASS | `N2_dc26.4_FS` |
| U7 | LR8352A-T50 | VIN below 0 V | 0.00254 V | 0.30 V | 1 | PASS | `M1_reverse_polarity` |
| U7 | LR8352A-T50 | VIN max | 22.0 V | 50.0 V | 44 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| U8 | PY32F002BF15P6TR | Pin injection current max (normal) | 0.000254 A | 0.0003 A | 85 | EXC | `S2_data_surge_+1kV_tx` |
| U8 | PY32F002BF15P6TR | Pin injection current max (transient) | 0.00139 A | 0.003 A | 46 | EXC | `P1_hot_plug_26V` |
| U8 | PY32F002BF15P6TR | VDD max | 5.00 V | 6.00 V | 83 | PASS | `S2_data_surge_-1kV_idle` |
| U10 | 0603L005/48AR | abs(V) max | 44.4 V | 48.0 V | 93 | PASS | `S2_data_surge_+1kV_tx` |
| U100 | CJ431 | IKA max | 0.02 A | 0.10 A | 17 | PASS | `P2_iso_hot_plug_dc26.4` |
| U100 | CJ431 | VKA max | 3.34 V | 36.0 V | 9 | PASS | `P2_iso_hot_plug_dc26.4` |
| U101 | max(0, V(VREF_ISO,GND_ISO)) | VDDA max | 5.00 V | 6.00 V | 83 | PASS | `S2_data_surge_-1kV_idle` |
| U101 | max(0, V(VREF_ISO,GND_ISO)) | VDDB max | 3.34 V | 6.00 V | 56 | PASS | `P2_iso_hot_plug_dc26.4` |
| U101 | max(0, V(VREF_ISO,GND_ISO)) | VI1 above VDDA | 0.06 V | 0.50 V | 12 | PASS | `N4_load6.8k_dc20.4` |
| U101 | max(0, V(VREF_ISO,GND_ISO)) | VI1 below 0 V | 6.48e-05 V | 0.50 V | 0 | PASS | `P1_hot_plug_26V` |
| U101 | max(0, V(VREF_ISO,GND_ISO)) | VI2 above VDDB | 0 V | 0.50 V | 0 | PASS | `N1_dc24_duty0` |
| U101 | max(0, V(VREF_ISO,GND_ISO)) | VI2 below 0 V | 0 V | 0.50 V | 0 | PASS | `N1_dc24_duty0` |
| U102 | LM2904DR2G | Input pin 2 current below -0.3 V | 0.00105 A | 0.05 A | 2 | PASS | `S3_OUT_surge_+1kV_42ohm` |
| U102 | LM2904DR2G | Input pin 2 max | 6.60 V | 32.0 V | 21 | PASS | `H1_out_to_26V_DC_dutyFS` |
| U102 | LM2904DR2G | Input pin 3 current below -0.3 V | 2.33e-07 A | 0.05 A | 0 | PASS | `N5_step_large_cload_10nF` |
| U102 | LM2904DR2G | Input pin 3 max | 3.32 V | 32.0 V | 10 | PASS | `E2_esd_24Viso_-8kV` |
| U102 | LM2904DR2G | Output A pin diode to 0 V current peak | 1.14e-06 A | 0.01 A | 0 | PASS | `E2_esd_OUT_-8kV` |
| U102 | LM2904DR2G | Output A pin diode to VCC current peak | 2.91e-06 A | 0.01 A | 0 | PASS | `E2_esd_OUT_+8kV` |
| U102 | LM2904DR2G | VCC max | 28.3 V | 32.0 V | 88 | PASS | `S3_24Viso_surge_-0.5kV_2ohm` |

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
| `S3_OUT_surge_+0.5kV_42ohm` | Surge +0.5 kV / 42 ohm, OUT_ISO to GND_ISO, output at 13.3 V (duty 100 %), TVS PES | pass |
| `S3_OUT_surge_-0.5kV_42ohm` | Surge -0.5 kV / 42 ohm, OUT_ISO to GND_ISO, output at 13.3 V (duty 100 %), TVS PES | pass |
| `S3_OUT_surge_+1kV_42ohm` | Surge +1 kV / 42 ohm, OUT_ISO to GND_ISO, output at 13.3 V (duty 100 %), TVS PES | C112 fail |
| `S3_OUT_surge_-1kV_42ohm` | Surge -1 kV / 42 ohm, OUT_ISO to GND_ISO, output at 13.3 V (duty 100 %), TVS PES | C112 fail |
| `S3_24Viso_surge_+0.5kV_42ohm` | Surge +0.5 kV / 42 ohm, 24V_ISO_IN to GND_ISO, output at 13.3 V (duty 100 %), TVS PES | pass |
| `S3_24Viso_surge_-0.5kV_42ohm` | Surge -0.5 kV / 42 ohm, 24V_ISO_IN to GND_ISO, output at 13.3 V (duty 100 %), TVS PES | pass |
| `S3_24Viso_surge_+1kV_42ohm` | Surge +1 kV / 42 ohm, 24V_ISO_IN to GND_ISO, output at 13.3 V (duty 100 %), TVS PES | pass |
| `S3_24Viso_surge_-1kV_42ohm` | Surge -1 kV / 42 ohm, 24V_ISO_IN to GND_ISO, output at 13.3 V (duty 100 %), TVS PES | pass |
| `S3_24Viso_surge_+0.5kV_2ohm` | Surge +0.5 kV / 2 ohm (DC power port class), 24V_ISO_IN to GND_ISO | C116 expected |
| `S3_24Viso_surge_-0.5kV_2ohm` | Surge -0.5 kV / 2 ohm (DC power port class), 24V_ISO_IN to GND_ISO | C116 expected |
| `E1_esd_DATA_+8kV` | ESD +8 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_-8kV` | ESD -8 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_+4kV` | ESD +4 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_-4kV` | ESD -4 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_24V_+8kV` | ESD +8 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_-8kV` | ESD -8 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_+4kV` | ESD +4 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_-4kV` | ESD -4 kV contact into 24V, return 0 V, outputs on | pass |
| `E2_esd_OUT_+8kV` | ESD +8 kV contact into OUT_ISO, return GND_ISO, output at 13.3 V | pass |
| `E2_esd_OUT_-8kV` | ESD -8 kV contact into OUT_ISO, return GND_ISO, output at 13.3 V | pass |
| `E2_esd_OUT_+4kV` | ESD +4 kV contact into OUT_ISO, return GND_ISO, output at 13.3 V | pass |
| `E2_esd_OUT_-4kV` | ESD -4 kV contact into OUT_ISO, return GND_ISO, output at 13.3 V | pass |
| `E2_esd_24Viso_+8kV` | ESD +8 kV contact into 24V_ISO_IN, return GND_ISO, output at 13.3 V | pass |
| `E2_esd_24Viso_-8kV` | ESD -8 kV contact into 24V_ISO_IN, return GND_ISO, output at 13.3 V | pass |
| `E2_esd_24Viso_+4kV` | ESD +4 kV contact into 24V_ISO_IN, return GND_ISO, output at 13.3 V | pass |
| `E2_esd_24Viso_-4kV` | ESD -4 kV contact into 24V_ISO_IN, return GND_ISO, output at 13.3 V | pass |
| `H1_out_to_26V_DC_duty0` | OUT_ISO wired to +26.4 V DC (24 V +10 %), duty 0 | pass; OUT mean (V) = 26.4; OUT ripple p-p (mV) = 0; VREF_ISO mean (V) = 3.32; VCC_ISO min (V) = 22.3; VCC_ISO max (V) = 22.3; U100 IKA min (mA) = 6.73; R100 power (W) = 0.01; R103 power (W) = 0.09; R112 power (W) = 0.09; R108 power (W) = 0.09; R109 power (W) = 0.09; I(D105) rms over last 20 ms (mA) = 2.73e-08; I(R108) rms over last 20 ms (mA) = 6.55; D105 average power (W) = 7.2e-10 |
| `H1_out_to_26V_DC_dutyFS` | OUT_ISO wired to +26.4 V DC (24 V +10 %), duty full scale | pass; OUT mean (V) = 26.4; OUT ripple p-p (mV) = 0; VREF_ISO mean (V) = 3.32; VCC_ISO min (V) = 22.3; VCC_ISO max (V) = 22.3; U100 IKA min (mA) = 4.96; R100 power (W) = 0.01; R103 power (W) = 0.09; R112 power (W) = 0.09; R108 power (W) = 0.09; R109 power (W) = 0.09; I(D105) rms over last 20 ms (mA) = 2.73e-08; I(R108) rms over last 20 ms (mA) = 6.55; D105 average power (W) = 7.2e-10 |
| `H1_out_short_FS` | OUT_ISO shorted to GND_ISO at full scale | pass; OUT mean (V) = 0.000252; OUT ripple p-p (mV) = 5.41e-08; VREF_ISO mean (V) = 3.32; VCC_ISO min (V) = 21.8; VCC_ISO max (V) = 22.1; U100 IKA min (mA) = 4.73; R100 power (W) = 0.02; R103 power (W) = 0.09; R112 power (W) = 0.09; R108 power (W) = 0.05; R109 power (W) = 0.05; I(D105) rms over last 20 ms (mA) = 7.11e-10; I(R108) rms over last 20 ms (mA) = 5.03; D105 average power (W) = 1.79e-16 |
| `H1_unpowered_out_to_26V` | Isolated side unpowered, OUT_ISO wired to +26.4 V DC | pass; OUT mean (V) = 26.4; OUT ripple p-p (mV) = 0; VREF_ISO mean (V) = 0.19; VCC_ISO min (V) = 0.59; VCC_ISO max (V) = 0.59; U100 IKA min (mA) = 0; R100 power (W) = 2.6e-18; R103 power (W) = 3.98e-05; R112 power (W) = 3.98e-05; R108 power (W) = 0.08; R109 power (W) = 0.08; I(D105) rms over last 20 ms (mA) = 2.73e-08; I(R108) rms over last 20 ms (mA) = 6.38; D105 average power (W) = 7.2e-10 |
| `H1_iso_supply_reversed` | 24V_ISO_IN at -26.4 V DC (supply wires swapped), OUT loaded 10 k | pass; OUT mean (V) = -0.18; OUT ripple p-p (mV) = 5.65e-09; VREF_ISO mean (V) = 0.00595; VCC_ISO min (V) = 0.02; VCC_ISO max (V) = 0.02; U100 IKA min (mA) = 0; R100 power (W) = 1.09e-13; R103 power (W) = 5.32e-08; R112 power (W) = 5.32e-08; R108 power (W) = 1.05e-06; R109 power (W) = 1.05e-06; I(D105) rms over last 10 ms (mA) = 1.15e-09; I(R108) rms over last 10 ms (mA) = 0.02; D105 average power (W) = 2.1e-13 |
| `H1_iso_supply_on_out_and_in_swapped` | Supply wire on OUT_ISO, actuator input (10 k) on 24V_ISO_IN: iso side unpowered | pass; OUT mean (V) = 26.4; OUT ripple p-p (mV) = 0; VREF_ISO mean (V) = 0.17; VCC_ISO min (V) = 0.59; VCC_ISO max (V) = 0.59; U100 IKA min (mA) = 0; R100 power (W) = 5.11e-20; R103 power (W) = 4.41e-05; R112 power (W) = 4.41e-05; R108 power (W) = 0.08; R109 power (W) = 0.08; I(D105) rms over last 10 ms (mA) = 2.73e-08; I(R108) rms over last 10 ms (mA) = 6.38; D105 average power (W) = 7.2e-10 |
| `N1_dc24_duty0` | Normal: 24 V DC iso supply, duty 0.0 %, 10 k load on 20 m cable | pass; OUT mean (V) = 0.00333; OUT ripple p-p (mV) = 3.32e-09; VREF_ISO mean (V) = 3.32; VCC_ISO min (V) = 22.3; VCC_ISO max (V) = 22.3; U100 IKA min (mA) = 6.73; OUT error vs 4 x VREF x duty (mV) = 3.33; R100 power (W) = 0.01; R103 power (W) = 0.09; R112 power (W) = 0.09; R108 power (W) = 3.42e-10; R109 power (W) = 3.44e-10 |
| `N1_dc24_duty25` | Normal: 24 V DC iso supply, duty 25.0 %, 10 k load on 20 m cable | pass; OUT mean (V) = 3.32; OUT ripple p-p (mV) = 2.33; VREF_ISO mean (V) = 3.32; VCC_ISO min (V) = 22.2; VCC_ISO max (V) = 22.3; U100 IKA min (mA) = 4.99; OUT error vs 4 x VREF x duty (mV) = -3.23; R100 power (W) = 0.01; R103 power (W) = 0.09; R112 power (W) = 0.09; R108 power (W) = 0.000345; R109 power (W) = 0.000345 |
| `N1_dc24_duty50` | Normal: 24 V DC iso supply, duty 50.0 %, 10 k load on 20 m cable | pass; OUT mean (V) = 6.64; OUT ripple p-p (mV) = 4.64; VREF_ISO mean (V) = 3.32; VCC_ISO min (V) = 22.2; VCC_ISO max (V) = 22.3; U100 IKA min (mA) = 5.06; OUT error vs 4 x VREF x duty (mV) = -6.10; R100 power (W) = 0.01; R103 power (W) = 0.09; R112 power (W) = 0.09; R108 power (W) = 0.00138; R109 power (W) = 0.00138 |
| `N1_dc24_dutyFS` | Normal: 24 V DC iso supply, duty 75.4 %, 10 k load on 20 m cable | pass; OUT mean (V) = 10.0; OUT ripple p-p (mV) = 7.04; VREF_ISO mean (V) = 3.32; VCC_ISO min (V) = 22.2; VCC_ISO max (V) = 22.3; U100 IKA min (mA) = 5.36; OUT error vs 4 x VREF x duty (mV) = -8.36; R100 power (W) = 0.01; R103 power (W) = 0.09; R112 power (W) = 0.09; R108 power (W) = 0.00313; R109 power (W) = 0.00313 |
| `N2_dc20.4_FS` | Supply range: 20.4 V DC, full scale, 10 k load | pass; OUT mean (V) = 10.0; OUT ripple p-p (mV) = 7.03; VREF_ISO mean (V) = 3.32; VCC_ISO min (V) = 18.7; VCC_ISO max (V) = 18.9; U100 IKA min (mA) = 3.65; OUT error vs 4 x VREF x duty (mV) = -8.40; R100 power (W) = 0.00992; R103 power (W) = 0.06; R112 power (W) = 0.06; R108 power (W) = 0.00313; R109 power (W) = 0.00313 |
| `N2_dc26.4_FS` | Supply range: 26.4 V DC, full scale, 10 k load | pass; OUT mean (V) = 10.0; OUT ripple p-p (mV) = 7.02; VREF_ISO mean (V) = 3.32; VCC_ISO min (V) = 24.4; VCC_ISO max (V) = 24.6; U100 IKA min (mA) = 6.50; OUT error vs 4 x VREF x duty (mV) = -8.35; R100 power (W) = 0.02; R103 power (W) = 0.11; R112 power (W) = 0.11; R108 power (W) = 0.00313; R109 power (W) = 0.00313 |
| `N2_dc20.4_FS_isomax` | Supply 20.4 V DC, full scale, 10 k load, isolator supply current at datasheet maximum | pass; OUT mean (V) = 10.0; OUT ripple p-p (mV) = 7.03; VREF_ISO mean (V) = 3.32; VCC_ISO min (V) = 18.7; VCC_ISO max (V) = 18.9; U100 IKA min (mA) = 1.70; OUT error vs 4 x VREF x duty (mV) = -8.27; R100 power (W) = 0.00992; R103 power (W) = 0.06; R112 power (W) = 0.06; R108 power (W) = 0.00313; R109 power (W) = 0.00313 |
| `N4_load10k_dc20.4` | Load 10 k at full scale, 20.4 V DC | pass; OUT mean (V) = 10.0; OUT ripple p-p (mV) = 7.03; VREF_ISO mean (V) = 3.32; VCC_ISO min (V) = 18.7; VCC_ISO max (V) = 18.9; U100 IKA min (mA) = 3.65; OUT error vs 4 x VREF x duty (mV) = -8.40; R100 power (W) = 0.00992; R103 power (W) = 0.06; R112 power (W) = 0.06; R108 power (W) = 0.00313; R109 power (W) = 0.00313 |
| `N4_load6.8k_dc20.4` | Load 6.8 k at full scale, 20.4 V DC | pass; OUT mean (V) = 10.0; OUT ripple p-p (mV) = 7.11; VREF_ISO mean (V) = 3.32; VCC_ISO min (V) = 18.7; VCC_ISO max (V) = 18.9; U100 IKA min (mA) = 3.63; OUT error vs 4 x VREF x duty (mV) = -8.56; R100 power (W) = 0.01; R103 power (W) = 0.06; R112 power (W) = 0.06; R108 power (W) = 0.00593; R109 power (W) = 0.00593 |
| `N4_load4.7k_dc24` | Load 4.7 k at full scale, 24 V DC | pass; OUT mean (V) = 10.0; OUT ripple p-p (mV) = 7.20; VREF_ISO mean (V) = 3.32; VCC_ISO min (V) = 22.0; VCC_ISO max (V) = 22.3; U100 IKA min (mA) = 5.30; OUT error vs 4 x VREF x duty (mV) = -8.76; R100 power (W) = 0.02; R103 power (W) = 0.09; R112 power (W) = 0.09; R108 power (W) = 0.01; R109 power (W) = 0.01 |
| `N5_step_small_cload_none` | Loop stability: small step at the op-amp input (OUT 8.0 -> 8.8 V), load 10 k || none at the terminal | pass; step from (V) = 8.00; step to (V) = 8.80; overshoot (%) = 6.79; settling to 1 % (us) = 2.23e+03 |
| `N5_step_large_cload_none` | Loop stability: large step at the op-amp input (OUT 1.0 -> 11.0 V), load 10 k || none at the terminal | pass; step from (V) = 1.00; step to (V) = 11.0; overshoot (%) = 6.79; settling to 1 % (us) = 2.24e+03 |
| `N5_step_small_cload_10nF` | Loop stability: small step at the op-amp input (OUT 8.0 -> 8.8 V), load 10 k || 10nF at the terminal | pass; step from (V) = 8.00; step to (V) = 8.80; overshoot (%) = 8.52; settling to 1 % (us) = 2.33e+03 |
| `N5_step_large_cload_10nF` | Loop stability: large step at the op-amp input (OUT 1.0 -> 11.0 V), load 10 k || 10nF at the terminal | pass; step from (V) = 1.00; step to (V) = 10.9; overshoot (%) = 8.51; settling to 1 % (us) = 2.33e+03 |
| `N5_step_small_cload_100nF` | Loop stability: small step at the op-amp input (OUT 8.0 -> 8.8 V), load 10 k || 100nF at the terminal | pass; step from (V) = 8.00; step to (V) = 8.81; overshoot (%) = 18.0; settling to 1 % (us) = 3e+03 |
| `N5_step_large_cload_100nF` | Loop stability: large step at the op-amp input (OUT 1.0 -> 11.0 V), load 10 k || 100nF at the terminal | pass; step from (V) = 1.00; step to (V) = 11.2; overshoot (%) = 12.1; settling to 1 % (us) = 3e+03 |
| `N5_step_small_cload_1uF` | Loop stability: small step at the op-amp input (OUT 8.0 -> 8.8 V), load 10 k || 1uF at the terminal | pass; step from (V) = 8.00; step to (V) = 9.09; overshoot (%) = 5.95; settling to 1 % (us) = 3e+03 |
| `N5_step_large_cload_1uF` | Loop stability: large step at the op-amp input (OUT 1.0 -> 11.0 V), load 10 k || 1uF at the terminal | pass; step from (V) = 1.00; step to (V) = 8.25; overshoot (%) = 6.09; settling to 1 % (us) = 3e+03 |
| `M1_reverse_polarity` | Reverse polarity: bus 0 V on the 24 V terminal, bus +26 V on the 0 V terminal (steady state, 1 ms) | pass |
| `M2_data_to_24V_tx_ptc3.8` | DATA shorted to +24 V (1 uH), transmitter on, firmware releases after 50 us, PTC 3.8 ohm | pass |
| `M2_data_to_24V_tx_ptc30` | DATA shorted to +24 V (1 uH), transmitter on, firmware releases after 50 us, PTC 30 ohm | pass |
| `M3_24V_DATA_swapped` | 24 V and DATA wires swapped (26 V supply) (steady state, 1 ms) | pass |
| `M4_DATA_0V_swapped` | DATA and 0 V wires swapped (26 V supply) (steady state, 1 ms) | pass |
| `P1_hot_plug_26V` | Hot plug onto a live 26 V bus through 1 m of cable, TVS PES | pass |
| `P2_iso_hot_plug_dc26.4` | Isolated supply plugged in live (dc26.4), duty 0: OUT must stay near 0 V | pass; OUT max after plug-in (V) = 0.02; VCC_ISO max (V) = 24.6; R100 energy (mJ) = 1.75; R100 peak power (W) = 12.0 |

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
