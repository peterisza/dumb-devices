# 24 V heating valve controller (8 channels): fault, surge and ESD simulations

Generated 2026-12-12 from `24V-heating-valve-controller.kicad_sch` with ngspice 47. The schematic netlist matched the current `24V-heating-valve-controller.kicad_pcb` with no differences.

The project screens MCU pin injection at **3 mA during brief events** and **0.3 mA in sustained conditions**. These are project assumptions. The [current calculation](METHOD.md#mcu-pin-injection) separates diode conduction from junction charging.

**Design changes from 20 November 2026**
- **F5 return fuse** (Hongda 1206T3A63V, C46628515, 47 mΩ typical, 1.5 A²s nominal melting integral) sits between GNDPWR and current-sense shunt R41/R42. R52 senses the fuse–shunt junction.
- **LDO LR8352A-T50** (C51949441) now simulated with its model (100 mA limit, 4 uA quiescent); no LDO row changes its verdict.
- **Junction heating check fixed** (`scripts/checks.py`, `tj_rise`): it now integrates on a 10 ns grid. The old check resampled each window to 1500 points and misread sub-microsecond pulses (H1 hard shorts showed 9...14 K, the real figure was about 50 K; H2 showed 0.3 K). All Q1 heating figures in this folder use the new check.
- **Decision (user, 20 Nov): bus +24 V wired to an output is specified as user error** ("connecting bus +24 V or any external supply to an output terminal can permanently damage that output; a fuse prevents further damage"). The bus plug (5.08 mm, 3 pins) and the output plugs (3.5 mm, 8 pins) differ, so this needs a wire moved by hand. In H5 with a 1 m bus cable, Q1 is close to its 150 °C junction limit using the [AOS single-pulse curve](https://www.aosmd.com/sites/default/files/res/datasheets/AON7264E.pdf#page=4) and the assumed 60 °C case temperature (about 91 K nominal rise, 110 K at the low-threshold corner). The extrapolation below the plotted curve affects that result. The table uses the more conservative thermal screen.

Board: 8-channel thermal actuator controller. TPS26600 eFuse on the bus input, eight AON7264E low-side FETs (R33...R48 1k / C1...C14 22 nF gate network, 51k pull-downs), and a shared break comparator (PY32 COMP2 on the PWR_BREAK sense) that turns all channels off on a short. Load in the output tests: 80 ohm actuators on 5 m of cable on all eight outputs.

**Firmware rule from these results: switch the outputs on one at a time, at least 100 us apart.** At turn-on each FET discharges its 100 nF output capacitor through the shunt (about 1.1 A per channel at the peak, with the slow 1k / 22 nF gate edge). Four channels switched on at the same instant reach 133–158 mV on PWR_BREAK, overlapping the comparator’s 141–235 mV trip window (188 mV nominal). Staggering them by 100 µs lowers the peak to 85–94 mV (runs `N1_switch_4ch_*`).

Tests beyond the harmonised list: N1 normal switching; the rail-to-0 V short through a 20 nH dead short, 30 cm and 1 m of wire; D9 at its maximum forward voltage; ESD into OUT1 with 5 and 10 nH of source-path inductance for Q1 (layout estimate from the PCB re-check); B1 burst. Models fitted to datasheets: AON7264E (AOS Rev 2.1, output and transfer curves within about 8 %, VGS(th) corners 1.4 / 1.8 / 2.4 V, 72 V / 10 us VDS spike rating; Ciss 1.03 nF, Crss 31 pF, Qg(4.5 V) 6.2 nC against the datasheet's 1.1 nF / 28 pF / 7 nC), HL2310A, SS56 (typical and maximum forward voltage). The independent re-check with the Python model is in [recheck-2026-11-09/](recheck-2026-11-09/README.md) (9 Nov schematic, before C25...C32).

**Output capacitor history** (ESD into OUT1 with 5...10 nH source path; same tests on each schematic):

| Check | none (9 Nov) | 10 nF 50 V (10 Nov 09:46) | 100 nF 100 V (since 10 Nov 20:31) |
| --- | --- | --- | --- |
| ESD +/-4 kV: Q1 gate-source | 22...37 V | <= 8 V | about 0 V |
| ESD +/-8 kV: Q1 gate-source | 45...76 V | 21...29 V | about 0 V |
| Output capacitor voltage, ESD / output surge | - | 70...83 V / 67 V (50 V part) | 37 V / 67 V (100 V part) |
| Burst +/-1 kV: gate blips past threshold | 3...12 ns | 3...12 ns | none |

**Burst (B1, IEC 61000-4-4).** EN IEC 63044-5-2 Table 3 asks for it on signal ports with cables over 3 m (+/-0.5 kV criterion A, +/-1 kV criterion B). Set-up and assumptions: 5/50 ns pulses from 50 ohm (generator checked: 5.0 ns rise, 50 ns width open circuit), two pulses 200 us apart (5 kHz), capacitive clamp with 100 pF coupling onto both wires of one actuator cable at the board end; the board floats 0.1 m above the reference plane (20 pF); the bus cable is 1 uH common mode back to the bus supply, whose 0 V is earthed (worst case) or has 2 nF to earth; Q1 and Q5 have 5 nH of source-path inductance; channel 1 on and channel 5 off, each injected separately. Not modelled: burst on the bus port, the clamp further along the cable, 100 kHz bursts.

**U7 input divider.** R54 (1 MΩ) now connects VBUS to UVLO. R55 (100 kΩ) and C33 (100 pF) connect UVLO to U7 RTN. The [isolated 1 V/ms ramp](METHOD.md#u7-undervoltage-sensing) switches the model’s filtered undervoltage state at 13.08 V rising and 12.11 V falling. A pin 2–3 bridge bypasses R54 and disables this lockout, leaving power-on reset at about 4 V. At 26 V the bridge puts 26 V across C33 and dissipates 6.76 mW in nominal R55. The new connection avoids the previous direct path from IN to RTN. Check brownout recovery and unintended output during a bridged startup on a prototype.

**Bus supply surge.** At 26 V with ±500 V, 2 Ω pulses, the [measured 8/20 µs TVS fits](short-pulse/README.md) put C19 at 38.87 / 41.42 V and U7 IN–OUT at −59.37 / −61.86 V for 25 / 85 °C TVS temperature. The warm sensitivity exceeds the −60 V across-temperature rating. OUT–RTN reaches 59.37 / 61.86 V against its separate +62 V limit assuming instantaneous RTN tracking. The input fuse exceeds the recommended pulse integral. Use these sample fits for S1. The tables below retain the original TYP and PES clamp assumptions for comparison, including the higher PES stress on R54, C19 and U7.

**Output shorts.** D9 clamps the terminal rail. U7 still crosses the −0.30 V OUT–RTN limit in seven H1/H3 short cases. A direct 20 nH rail short gives −4.66 V and a peak D9 current of 229 A in the standard suite. This extrapolates the diode curve far beyond its fit. The pulse-scaled diode check cannot establish survival. Its negative OUT path with positive IN uses the heating-controller TI fit described below. The simulation applies the shift to the circuit RTN node once.

**Historical calibration and variant studies.** The following TI traces, 2 ns comparisons and damping trials predate the divider. They document the powered negative-OUT fit. They do not validate the revised UVLO circuit or reverse-input behavior.

**TI model check, 2026-12-09.** In the reported TINA-TI run, IN was at 24 V, SHDN was tied to RTN, and a −3 V source pulled OUT through 10 Ω. At 20.02 ms, OUT had settled at about −0.735 V and 226.55 mA flowed out of OUT. The current stayed steady through 30 ms, with input current in the µA range. The fitted local branch gives −0.736 V at that current relative to board ground. [TI model and reference design](https://www.ti.com/product/TPS2660#design-development) · [TI absolute maximum ratings](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=6)

### TI TPS26600 hot-short comparison

The TINA-TI 9 runs use TI's encrypted transient model (SLVMBX6) and the existing typical SS56 fit. They retain the 24 V bus source, cable impedance, derated output capacitance and four energized actuators. SHDN is driven through the board's divider and the macro's RTN and GND pins are separate. The fault was applied at 20 ms after the output had settled at **23.73 V** with approximately **1.17 A** through the eFuse. The exported window ends 100 µs after the fault command.

Positive I(OUT) flows out of the IC. Positive I(IN) flows from the bus into the IC. Positive I(D9) flows from board 0 V through the SS56 toward OUT. Currents in the table are simultaneous samples at the OUT–RTN minimum. Times are relative to the 20 ms fault command.

| Test | OUT–RTN minimum | Time of minimum | I(D9) | I(OUT) | I(IN) |
| --- | ---: | ---: | ---: | ---: | ---: |
| H3, 1 m, 1 µH + 30 mΩ | −1.335 V | 3.403 µs | +42.77 A | +1.45 A | −0.42 mA |
| H3, direct, 20 nH + 10 mΩ | −4.618 V | 0.676 µs | +226.08 A | +8.02 A | +1.51 mA |
| H1, 5 m, short across actuator 1 | −0.688 V | 9.857 µs | +9.19 A | +0.159 A | +0.53 mA |

| Test | OUT–RTN below −0.30 V | I(D9) above +10 mA | I(OUT) above +10 mA while OUT–RTN below −0.30 V and abs(I(IN)) below 50 mA | Early I(OUT) peak and simultaneous I(IN) |
| --- | ---: | ---: | ---: | --- |
| H3, 1 m | 34.53 µs | 35.79 µs | 23.70 µs | +5.31 A at 1.155 µs, with +5.39 A into IN |
| H3, direct | 1.98 µs | 2.12 µs | 1.65 µs | +26.08 A at 0.268 µs, with +26.23 A into IN |
| H1, 5 m | 10.96 µs | 11.65 µs | 2.98 µs | +4.62 A at 2.885 µs, with +4.69 A into IN |

Durations sum intervals within the exported window. At the two H3 voltage minima the current at IN is in the mA range. The SS56 carries about 97% of the combined positive D9 and IC OUT current at those instants. During the earlier positive-OUT peaks the input carries nearly the same current as OUT, consistent with current passing from the supply. I(IN) exceeds +2 A for 0.79 µs in H3 1 m, 0.26 µs in direct H3 and 1.48 µs in H1. For H1, the gate-off command asserts 4.45 µs after the short. At the voltage minimum the SS56 carries 98.3% of the combined positive D9 and IC OUT current, with 0.53 mA at IN.

The H1 deck includes the low-side gate and COMP2 timing and the 100 pF C22 on the fitted schematic, plus 5 pF input capacitance. It uses a Level 1 NMOS, a separate body diode and fixed gate capacitances for AON7264E. Estimated H1 timing therefore depends on the FET approximation and comparator model. The direct-H3 export has 0.5 ns spacing around its minimum. The SS56 fit is based on the typical forward curve through 5 A and both H3 cases extrapolate it. All three simulations cross the TI OUT–RTN stress limit. The current through the IC comes from the encrypted model, and TI does not publish a negative OUT pulse-current limit. [TI absolute maximum ratings](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=6)

Reproduce the tests by placing the vendor's `TPS26600_TRANS.LIB` at `C:\TPS26600_TRANS.LIB` or updating the library path in the deck. Open the CIR as a PSpice circuit in TINA-TI, choose Transient and Use initial conditions, then export the diagram as text. The exports are tab-separated with decimal commas. The first column is time in seconds, `V12_20` is OUT–RTN and the remaining units are volts and amperes. [H3 1 m deck](tina-tps26600/h3-1m.cir) · [H3 1 m export](tina-tps26600/h3-1m.txt) · [Direct H3 deck](tina-tps26600/h3-direct.cir) · [Direct H3 export](tina-tps26600/h3-direct.txt) · [H1 deck](tina-tps26600/h1-far-end.cir) · [H1 export](tina-tps26600/h1-far-end.txt)

### Local model calibration and output damping

In the TI export, when pass current is near zero, the current out of OUT follows a 0.610 V knee and 0.500 Ω slope resistance relative to RTN. RTN falls about 57 mV per ampere relative to board 0 V. The local model uses this fit for the negative branch and keeps its existing positive pass-current model. With a 2 ns maximum time step and the typical SS56, the local short-circuit results are as follows.

| Fault | Previous local OUT–RTN | Fitted local OUT–RTN | TI OUT–RTN | Fitted / TI IC clamp current at minimum |
| --- | ---: | ---: | ---: | ---: |
| H3, direct | −5.135 V | −4.583 V | −4.618 V | 7.95 / 8.02 A |
| H3, 1 m | −1.421 V | −1.317 V | −1.335 V | 1.41 / 1.45 A |
| H1, 5 m | −0.675 V | −0.667 V | −0.688 V | 0.114 / 0.159 A |

The direct fault still has a forward pass peak of about 22.5 A locally versus 26.1 A in the TI model. The fit describes the TI model over these cases. The negative-OUT absolute maximum remains −0.30 V.

The present low-ESR 3.5 µF effective output capacitor shares the terminal rail with the eFuse. It stores about 1 mJ at 24 V and discharges into a short before the eFuse can interrupt it. Damping only the capacitor branch traded part of the negative spike for a larger eFuse pass-current spike. The tested series-resistor variant keeps C16, C23 and C24 on the eFuse side and the SS56 and actuator connections on the terminal side. For the variant, split `_24V` at the eFuse OUT pin in the existing H1/H3 netlists, connect C16/C23/C24 to the pin side, bridge the two nets with the series resistor and measure the pin against the modeled RTN. The small ceramics total 160 nF in the model.

| Series resistor | Worst OUT–RTN at 24 V, 3.5 µF, typical SS56 | Worst OUT–RTN across the corner runs |
| --- | ---: | ---: |
| 0.68 Ω | +0.83 V | −0.25 V |
| 0.82 Ω | +1.19 V | +0.24 V |

The 140 µs windows covered H3 shorts from 20 nH at the terminals through 40 m of wire (1 µH/m and 30 mΩ/m in the extended cases) and H1 at the terminals and at 5 m. The corner runs used 20 V and 26 V, 2.5 and 5.6 µF effective bulk capacitance, a 5% low resistor, and the maximum-forward-drop SS56 model. The 0.82 Ω variant displaces the first negative spike from the eFuse pin to the terminal rail. In 6.1 ms runs with eight 105 Ω loads, the breaker turns off at about 4 ms and produces a second spike. With a 5% low 0.82 Ω resistor and 2.5 µF, OUT–RTN reaches −0.36 V at 2 m, −0.44 V at 5 m, and −0.48 V at 40 m. At the specified 2 A combined load, the nominal resistor drops 1.64 V and dissipates 3.28 W. [TPS26600 breaker timing](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=23)

A lower-loss variant uses 0.39 Ω nominal and a 47 µF class bulk capacitor on the eFuse side. With a 5% low resistor, 35–57 µF, 80–250 mΩ ESR, 15 nH ESL and the maximum-forward-drop SS56 model, all 64 long H1/H3 corner runs stayed above −0.30 V. The worst was −0.106 V. The resistor costs 0.78 V and 1.56 W at 2 A. With 47 µF and 150 mΩ ESR, the 24 V, −500 V bus surge run reaches −78.2 V IN–OUT with the pessimistic TVS model and −68.2 V with the typical TVS model. The existing circuit gives −69.6 V and −59.2 V, respectively, in the same unloaded runs. The larger reservoir therefore needs coordinated input surge protection. It also raised H1 pulse energy in the actuator MOSFET in this sweep. An output switch specified for negative load transients is the alternative worth evaluating with the existing input protections retained.

## Summary

82 simulation runs, 8661 part checks in total. **6 part checks are exceeded or marginal**, listed under Findings.

| Group | Test | Runs | Result | Worst stress (percent of its limit) |
| --- | --- | --- | --- | --- |
| S1 | Bus power surge | 8 | C19 fail, R54 fail, U7 fail, U7 marginal | U7 IN-OUT reverse: 116 % |
| S2 | DATA surge | 4 | pass | U14 abs(V) max: 92 % |
| S3 | Output-port surge | 4 | pass (Q1 avalanche) | Q1 Vds max: 111 % |
| E1 | ESD | 24 | pass | U8 VDD max: 83 % |
| B1 | Burst (EFT) on an actuator cable | 12 | pass | U8 VDD max: 83 % |
| H1 | Output hard shorts | 7 | U7 fail | U7 OUT-RTN below 0 V: 268 % |
| H2 | Double faults (fast protection dead) | 3 | pass | U8 VDD max: 83 % |
| H3 | Output wires to 0 V / 24 V | 8 | Q1 fail, U7 fail | U7 OUT-RTN below 0 V: 1552 % |
| N | Normal operation | 6 | pass | U8 VDD max: 83 % |
| M1 | Reverse polarity | 1 | pass | C19 abs(V) max: 52 % |
| M2 | DATA shorted to +24 V while transmitting | 2 | pass | U8 VDD max: 83 % |
| M3 | 24 V and DATA swapped | 1 | pass | U8 VDD max: 83 % |
| M4 | DATA and 0 V swapped | 1 | pass | D7 Reverse V max: 26 % |
| P1 | Hot plug | 1 | pass | C19 abs(V) max: 74 % |

## Findings

For the S1 rows, see the [measured TVS fit](short-pulse/README.md) before interpreting the TYP/PES checks below.

- **U7 TPS26600PWPR, OUT-RTN below 0 V: 4.66 V against 0.30 V (FAIL)** in 7 runs, worst `H3_rail_to_0V_dead_short`. RTN tracks negative IN ideally, powered negative OUT uses TI model fit.
- **Q1 AON7264E, Tj rise (Zth est.): 103 K against 90.0 K (FAIL)** in 1 run, worst `H5_out1_to_bus24V_1m`. E = 4.94 mJ, Ppk = 721 W; case 60 degC assumed.
- **U7 TPS26600PWPR, OUT-RTN max: 69.6 V against 62.0 V (FAIL)** in 3 runs, worst `S1_bus_surge_-500V_loadoff_pes`. RTN tracks negative IN ideally, powered negative OUT uses TI model fit.
- **C19 1uF 50V, |V| max: 56.1 V against 50.0 V (FAIL)** in 4 runs, worst `S1_bus_surge_+500V_loadon_pes`. 1 uF at 24 V counted as 0.5 uF (DC bias).
- **R54 1M, |V| max: 52.4 V against 50.0 V (FAIL)** in 2 runs, worst `S1_bus_surge_+500V_loadon_pes`. UNI-ROYAL 0402 maximum working voltage used as a pulse screen.
- **U7 TPS26600PWPR, IN-OUT reverse: 69.6 V against 60.0 V (MARGINAL)** in 4 runs, worst `S1_bus_surge_-500V_loadoff_pes`. min -69.6 V; beyond the -60 V rating for 14.1 us; inside -70 V (10 ms, 25 degC only).
- **Q1 AON7264E, Vds max: 66.7 V against 60.0 V (AVALANCHE)** in 2 runs, worst `S3_actuator_surge_+500V_off`. avalanche energy 1.54e-21 mJ vs EAS 43 mJ.
- Pin injection current max (normal) on PY32F002BF15P6TR reached 0.25 mA against the project limit of 0.30 mA in `S2_data_surge_+1kV_tx` (from VSS pin 3 (RX)).
- Pin injection current max (transient) on PY32F002BF15P6TR reached 0.75 mA against the project limit of 3.00 mA in `P1_hot_plug_26V` (to VDD pin 13 (TX_INV)).

## Charts

**Hard short across actuator 1 at the terminals (rail + to OUT1), channels 1-4 on, FET typ** (`H1_short_actuator_terminals_typ`)

![H1_short_actuator_terminals_typ](charts/H1_short_actuator_terminals_typ.png)

**Double fault: hard short across actuator 1 with COMP2/ISR dead (gates stay on); eFuse only, FET typ** (`H2_short_break_dead_typ`)

![H2_short_break_dead_typ](charts/H2_short_break_dead_typ.png)

**Actuator + terminal (eFuse output rail) shorted to bus 0 V through 1 m of wire** (`H3_rail_to_0V_1m`)

![H3_rail_to_0V_1m](charts/H3_rail_to_0V_1m.png)

**OUT1 shorted to the bus 24 V terminal (bypasses the eFuse), channel on, 1m bus cable, stiff supply** (`H5_out1_to_bus24V_1m`)

![H5_out1_to_bus24V_1m](charts/H5_out1_to_bus24V_1m.png)

**Surge +500 V / 42 ohm on actuator wire OUT1 to 0 V, channel off** (`S3_actuator_surge_+500V_off`)

![S3_actuator_surge_+500V_off](charts/S3_actuator_surge_+500V_off.png)

**ESD +8 kV contact into OUT1, return 0 V, outputs on** (`E1_esd_OUT1_+8kV`)

![E1_esd_OUT1_+8kV](charts/E1_esd_OUT1_+8kV.png)

**ESD +8 kV contact into OUT1, channel off, Q1 source path 10 nH (layout estimate)** (`E1_esd_OUT1_+8kV_Ls10nH`)

![E1_esd_OUT1_+8kV_Ls10nH](charts/E1_esd_OUT1_+8kV_Ls10nH.png)

**Normal switching: channels 1-4 (cold actuators) switched on one at a time 100 us apart (firmware rule), off 3 ms later, FET typ corner** (`N1_switch_4ch_staggered_typ`)

![N1_switch_4ch_staggered_typ](charts/N1_switch_4ch_staggered_typ.png)

**Normal switching: channels 1-4 (cold actuators) switched on at the same instant, off 3 ms later, FET typ corner (not allowed by the firmware rule; shown for reference)** (`N1_switch_4ch_together_typ`)

![N1_switch_4ch_together_typ](charts/N1_switch_4ch_together_typ.png)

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

**Burst +1 kV on the actuator cable of channel 1 (output on), bus supply 0 V earthed** (`B1_burst_+1kV_ch1_on`)

![B1_burst_+1kV_ch1_on](charts/B1_burst_+1kV_ch1_on.png)

## Worst case per part

Highest value of each check over all runs. Full data: [worst_case.csv](worst_case.csv) and [results.csv](results.csv) (every check of every run).

| Part | Value | Check | Worst | Limit | % | Verdict | Run |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C12 | 10uF 50V | abs(V) max | 25.7 V | 50.0 V | 51 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| C15 | 100nF 50V | abs(V) max | 5.00 V | 50.0 V | 10 | PASS | `H1_short_actuator_terminals_refmin` |
| C16 | 10uF 50V | abs(V) max | 41.9 V | 50.0 V | 84 | PASS | `S3_actuator_surge_-500V_off` |
| C17 | 100nF 50V | abs(V) max | 0.99 V | 50.0 V | 2 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| C18 | 100nF 50V | abs(V) max | 0.005 V | 50.0 V | 0 | PASS | `H1_short_actuator_terminals_refmin` |
| C19 | 1uF 50V | abs(V) max | 56.1 V | 50.0 V | 112 | FAIL | `S1_bus_surge_+500V_loadon_pes` |
| C23 | 100nF 50V | abs(V) max | 41.9 V | 50.0 V | 84 | PASS | `S3_actuator_surge_-500V_off` |
| C24 | 100nF 50V | abs(V) max | 41.9 V | 50.0 V | 84 | PASS | `S3_actuator_surge_-500V_off` |
| C25 | 100nF 100V | abs(V) max | 67.6 V | 100 V | 68 | PASS | `S3_actuator_surge_+500V_off` |
| C26 | 100nF 100V | abs(V) max | 41.5 V | 100 V | 41 | PASS | `S3_actuator_surge_-500V_off` |
| C27 | 100nF 100V | abs(V) max | 41.5 V | 100 V | 41 | PASS | `S3_actuator_surge_-500V_off` |
| C28 | 100nF 100V | abs(V) max | 41.5 V | 100 V | 41 | PASS | `S3_actuator_surge_-500V_off` |
| C29 | 100nF 100V | abs(V) max | 41.5 V | 100 V | 41 | PASS | `S3_actuator_surge_-500V_off` |
| C30 | 100nF 100V | abs(V) max | 41.5 V | 100 V | 41 | PASS | `S3_actuator_surge_-500V_off` |
| C31 | 100nF 100V | abs(V) max | 41.5 V | 100 V | 41 | PASS | `S3_actuator_surge_-500V_off` |
| C32 | 100nF 100V | abs(V) max | 41.5 V | 100 V | 41 | PASS | `S3_actuator_surge_-500V_off` |
| C33 | 100pF 50V | abs(V) max | 4.28 V | 50.0 V | 9 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| D1 | 5.0SMDJ28CA | Peak power (sqrt-t rating) | 1.12e+04 W | 4.67e+04 W | 24 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| D6 | SMAJ26CA | Peak power (sqrt-t rating) | 1.01e+03 W | 3.77e+03 W | 27 | PASS | `S2_data_surge_-1kV_idle` |
| D7 | DSK110 | Forward I peak (pulse-scaled) | 7.38 A | 250 A | 3 | PASS | `S2_data_surge_+1kV_tx` |
| D7 | DSK110 | Reverse V max | 83.0 V | 100 V | 83 | PASS | `E1_esd_DATA_-8kV` |
| D8 | 1N4148WS | Reverse V max | 78.3 V | 100 V | 78 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| D9 | SS56 | Forward I peak (pulse-scaled) | 229 A | 1.2e+03 A | 19 | PASS | `H3_rail_to_0V_dead_short` |
| D9 | SS56 | Reverse V max | 41.9 V | 60.0 V | 70 | PASS | `S3_actuator_surge_-500V_off` |
| D11 | 1N4148WS | Reverse V max | 3.38 V | 100 V | 3 | PASS | `E1_esd_DATA_-8kV` |
| F4 | 1206T 3A63V | I2t in window | 0.45 A2s | 1.50 A2s | 30 | PASS | `S1_bus_surge_+500V_loadon_typ` |
| F5 | 1206T 3A63V | I2t in window | 0.02 A2s | 1.50 A2s | 1 | PASS | `H2_short_break_dead_low` |
| Q1 | AON7264E | Id peak | 31.9 A | 80.0 A | 40 | PASS | `H2_short_break_dead_low` |
| Q1/Q5 | AON7264E | Output state disturbed, longest (us) | 0 us | 1.00 us | 0 | PASS | `B1_burst_+0.5kV_ch1_on` |
| Q1 | AON7264E | Tj rise (Zth est.) | 103 K | 90.0 K | 115 | FAIL | `H5_out1_to_bus24V_1m` |
| Q1 | AON7264E | Vds max | 66.7 V | 60.0 V | 111 | AVALANCHE | `S3_actuator_surge_+500V_off` |
| Q1 | AON7264E | Vgs max / min | 5.99 V | 20.0 V | 30 | PASS | `E1_esd_OUT1_-8kV` |
| Q2 | AON7264E | Id peak | 1.31 A | 80.0 A | 2 | PASS | `N1_switch_4ch_staggered_low` |
| Q2 | AON7264E | Tj rise (Zth est.) | 2.47 K | 90.0 K | 3 | PASS | `H4_out1_to_0V` |
| Q2 | AON7264E | Vds max | 41.5 V | 60.0 V | 69 | PASS | `S3_actuator_surge_-500V_off` |
| Q2 | AON7264E | Vgs max / min | 5.99 V | 20.0 V | 30 | PASS | `E1_esd_OUT1_-8kV` |
| Q3 | AON7264E | Id peak | 1.29 A | 80.0 A | 2 | PASS | `N1_switch_4ch_staggered_low` |
| Q3 | AON7264E | Tj rise (Zth est.) | 2.47 K | 90.0 K | 3 | PASS | `H4_out1_to_0V` |
| Q3 | AON7264E | Vds max | 41.5 V | 60.0 V | 69 | PASS | `S3_actuator_surge_-500V_off` |
| Q3 | AON7264E | Vgs max / min | 5.99 V | 20.0 V | 30 | PASS | `E1_esd_OUT1_-8kV` |
| Q4 | AON7264E | Id peak | 1.29 A | 80.0 A | 2 | PASS | `N1_switch_4ch_staggered_low` |
| Q4 | AON7264E | Tj rise (Zth est.) | 2.47 K | 90.0 K | 3 | PASS | `H4_out1_to_0V` |
| Q4 | AON7264E | Vds max | 41.5 V | 60.0 V | 69 | PASS | `S3_actuator_surge_-500V_off` |
| Q4 | AON7264E | Vgs max / min | 5.99 V | 20.0 V | 30 | PASS | `E1_esd_OUT1_-8kV` |
| Q5 | AON7264E | Id peak | 3.51 A | 240 A | 1 | PASS | `H4_out1_to_0V` |
| Q5 | AON7264E | Tj rise (Zth est.) | 2.47 K | 90.0 K | 3 | PASS | `H4_out1_to_0V` |
| Q5 | AON7264E | Vds max | 41.5 V | 60.0 V | 69 | PASS | `S3_actuator_surge_-500V_off` |
| Q5 | AON7264E | Vgs max / min | 2.89 V | 20.0 V | 14 | PASS | `H4_out1_to_0V` |
| Q6 | HL2310A | Id peak | 7.38 A | 10.0 A | 74 | PASS | `S2_data_surge_+1kV_tx` |
| Q6 | HL2310A | Tj rise (Zth est.) | 16.6 K | 90.0 K | 18 | PASS | `S2_data_surge_+1kV_idle` |
| Q6 | HL2310A | Vds max | 47.2 V | 60.0 V | 79 | PASS | `S2_data_surge_+1kV_idle` |
| Q6 | HL2310A | Vgs max / min | 6.65 V | 20.0 V | 33 | PASS | `E1_esd_DATA_+8kV` |
| Q7 | AON7264E | Id peak | 3.51 A | 240 A | 1 | PASS | `H4_out1_to_0V` |
| Q7 | AON7264E | Tj rise (Zth est.) | 2.47 K | 90.0 K | 3 | PASS | `H4_out1_to_0V` |
| Q7 | AON7264E | Vds max | 41.5 V | 60.0 V | 69 | PASS | `S3_actuator_surge_-500V_off` |
| Q7 | AON7264E | Vgs max / min | 2.89 V | 20.0 V | 14 | PASS | `H4_out1_to_0V` |
| Q8 | AON7264E | Id peak | 3.51 A | 240 A | 1 | PASS | `H4_out1_to_0V` |
| Q8 | AON7264E | Tj rise (Zth est.) | 2.47 K | 90.0 K | 3 | PASS | `H4_out1_to_0V` |
| Q8 | AON7264E | Vds max | 41.5 V | 60.0 V | 69 | PASS | `S3_actuator_surge_-500V_off` |
| Q8 | AON7264E | Vgs max / min | 2.89 V | 20.0 V | 14 | PASS | `H4_out1_to_0V` |
| Q9 | AON7264E | Id peak | 3.51 A | 240 A | 1 | PASS | `H4_out1_to_0V` |
| Q9 | AON7264E | Tj rise (Zth est.) | 2.47 K | 90.0 K | 3 | PASS | `H4_out1_to_0V` |
| Q9 | AON7264E | Vds max | 41.5 V | 60.0 V | 69 | PASS | `S3_actuator_surge_-500V_off` |
| Q9 | AON7264E | Vgs max / min | 2.89 V | 20.0 V | 14 | PASS | `H4_out1_to_0V` |
| R54 | 1M | Peak power | 0.00274 W | 0.06 W | 4 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| R54 | 1M | abs(V) max | 52.4 V | 50.0 V | 105 | FAIL | `S1_bus_surge_+500V_loadon_pes` |
| R55 | 100k | Peak power | 0.000183 W | 0.06 W | 0 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| R55 | 100k | abs(V) max | 4.28 V | 50.0 V | 9 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| U7 | TPS26600PWPR | IN-GND below 0 V | 53.1 V | 60.0 V | 89 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| U7 | TPS26600PWPR | IN-GND max | 56.1 V | 62.0 V | 90 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| U7 | TPS26600PWPR | IN-OUT max | 36.8 V | 62.0 V | 59 | PASS | `P1_hot_plug_26V` |
| U7 | TPS26600PWPR | IN-OUT reverse | 69.6 V | 60.0 V | 116 | MARGINAL | `S1_bus_surge_-500V_loadoff_pes` |
| U7 | TPS26600PWPR | OUT-RTN below 0 V | 4.66 V | 0.30 V | 1552 | FAIL | `H3_rail_to_0V_dead_short` |
| U7 | TPS26600PWPR | OUT-RTN max | 69.6 V | 62.0 V | 112 | FAIL | `S1_bus_surge_-500V_loadoff_pes` |
| U7 | TPS26600PWPR | UVLO-RTN below 0 V | 0 V | 0.30 V | 0 | PASS | `H1_short_actuator_terminals_typ` |
| U7 | TPS26600PWPR | UVLO-RTN max | 4.28 V | 62.0 V | 7 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| U8 | PY32F002B COMP2 | Break latch tripped (1 = all outputs off) | 0 | 0.50 | 0 | PASS | `N1_switch_4ch_staggered_typ` |
| U8 | PY32F002B COMP2 | PWR_BREAK peak (mV, trip 141...235 mV) | 93.9 mV | 141 mV | 67 | PASS | `N1_switch_4ch_staggered_low` |
| U8 | PY32F002BF15P6TR | Pin injection current max (normal) | 0.000254 A | 0.0003 A | 85 | EXC | `S2_data_surge_+1kV_tx` |
| U8 | PY32F002BF15P6TR | Pin injection current max (transient) | 0.000747 A | 0.003 A | 25 | EXC | `P1_hot_plug_26V` |
| U8 | PY32F002BF15P6TR | VDD max | 5.00 V | 6.00 V | 83 | PASS | `H1_short_actuator_terminals_refmin` |
| U14 | 0603L005/48AR | abs(V) max | 44.3 V | 48.0 V | 92 | PASS | `S2_data_surge_+1kV_tx` |
| U16 | LR8352A-T50 | VIN below 0 V | 0.00253 V | 0.30 V | 1 | PASS | `M1_reverse_polarity` |
| U16 | LR8352A-T50 | VIN max | 25.7 V | 50.0 V | 51 | PASS | `S1_bus_surge_-500V_loadon_pes` |

## Runs

| Run | Description | Result |
| --- | --- | --- |
| `S1_bus_surge_+500V_loadon_typ` | Bus surge +500 V / 2 ohm line to line, outputs on, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_+500V_loadon_pes` | Bus surge +500 V / 2 ohm line to line, outputs on, TVS PES, bus 26 V | C19 fail, R54 fail |
| `S1_bus_surge_+500V_loadoff_typ` | Bus surge +500 V / 2 ohm line to line, outputs off, TVS TYP, bus 24 V | U7 marginal |
| `S1_bus_surge_+500V_loadoff_pes` | Bus surge +500 V / 2 ohm line to line, outputs off, TVS PES, bus 26 V | C19 fail, R54 fail, U7 fail, U7 marginal |
| `S1_bus_surge_-500V_loadon_typ` | Bus surge -500 V / 2 ohm line to line, outputs on, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_-500V_loadon_pes` | Bus surge -500 V / 2 ohm line to line, outputs on, TVS PES, bus 26 V | C19 fail, U7 fail, U7 marginal |
| `S1_bus_surge_-500V_loadoff_typ` | Bus surge -500 V / 2 ohm line to line, outputs off, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_-500V_loadoff_pes` | Bus surge -500 V / 2 ohm line to line, outputs off, TVS PES, bus 26 V | C19 fail, U7 fail, U7 marginal |
| `S2_data_surge_+1kV_idle` | DATA surge +1000 V / 42 ohm to 0 V, transmitter off, TVS PES | pass |
| `S2_data_surge_+1kV_tx` | DATA surge +1000 V / 42 ohm to 0 V, transmitter on, TVS PES | pass |
| `S2_data_surge_-1kV_idle` | DATA surge -1000 V / 42 ohm to 0 V, transmitter off, TVS PES | pass |
| `S2_data_surge_-1kV_tx` | DATA surge -1000 V / 42 ohm to 0 V, transmitter on, TVS PES | pass |
| `S3_actuator_surge_+500V_on` | Surge +500 V / 42 ohm on actuator wire OUT1 to 0 V, channel on | pass |
| `S3_actuator_surge_+500V_off` | Surge +500 V / 42 ohm on actuator wire OUT1 to 0 V, channel off | Q1 avalanche |
| `S3_actuator_surge_-500V_on` | Surge -500 V / 42 ohm on actuator wire OUT1 to 0 V, channel on | pass |
| `S3_actuator_surge_-500V_off` | Surge -500 V / 42 ohm on actuator wire OUT1 to 0 V, channel off | Q1 avalanche |
| `E1_esd_OUT1_+8kV` | ESD +8 kV contact into OUT1, return 0 V, outputs on | pass |
| `E1_esd_OUT1_-8kV` | ESD -8 kV contact into OUT1, return 0 V, outputs on | pass |
| `E1_esd_OUT1_+4kV` | ESD +4 kV contact into OUT1, return 0 V, outputs on | pass |
| `E1_esd_OUT1_-4kV` | ESD -4 kV contact into OUT1, return 0 V, outputs on | pass |
| `E1_esd_ACTplus_+8kV` | ESD +8 kV contact into ACTplus, return 0 V, outputs on | pass |
| `E1_esd_ACTplus_-8kV` | ESD -8 kV contact into ACTplus, return 0 V, outputs on | pass |
| `E1_esd_ACTplus_+4kV` | ESD +4 kV contact into ACTplus, return 0 V, outputs on | pass |
| `E1_esd_ACTplus_-4kV` | ESD -4 kV contact into ACTplus, return 0 V, outputs on | pass |
| `E1_esd_OUT1_+4kV_Ls5nH` | ESD +4 kV contact into OUT1, channel off, Q1 source path 5 nH (layout estimate) | pass |
| `E1_esd_OUT1_-4kV_Ls5nH` | ESD -4 kV contact into OUT1, channel off, Q1 source path 5 nH (layout estimate) | pass |
| `E1_esd_OUT1_+8kV_Ls5nH` | ESD +8 kV contact into OUT1, channel off, Q1 source path 5 nH (layout estimate) | pass |
| `E1_esd_OUT1_-8kV_Ls5nH` | ESD -8 kV contact into OUT1, channel off, Q1 source path 5 nH (layout estimate) | pass |
| `E1_esd_OUT1_+4kV_Ls10nH` | ESD +4 kV contact into OUT1, channel off, Q1 source path 10 nH (layout estimate) | pass |
| `E1_esd_OUT1_-4kV_Ls10nH` | ESD -4 kV contact into OUT1, channel off, Q1 source path 10 nH (layout estimate) | pass |
| `E1_esd_OUT1_+8kV_Ls10nH` | ESD +8 kV contact into OUT1, channel off, Q1 source path 10 nH (layout estimate) | pass |
| `E1_esd_OUT1_-8kV_Ls10nH` | ESD -8 kV contact into OUT1, channel off, Q1 source path 10 nH (layout estimate) | pass |
| `E1_esd_DATA_+8kV` | ESD +8 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_-8kV` | ESD -8 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_+4kV` | ESD +4 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_DATA_-4kV` | ESD -4 kV contact into DATA, return 0 V, outputs on | pass |
| `E1_esd_24V_+8kV` | ESD +8 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_-8kV` | ESD -8 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_+4kV` | ESD +4 kV contact into 24V, return 0 V, outputs on | pass |
| `E1_esd_24V_-4kV` | ESD -4 kV contact into 24V, return 0 V, outputs on | pass |
| `B1_burst_+0.5kV_ch1_on` | Burst +0.5 kV on the actuator cable of channel 1 (output on), bus supply 0 V earthed | pass; Break latch tripped (1 = all outputs off) = 0; Output state disturbed, longest (us) = 0; On-channel Vgs minimum (V) = 4.66; Off-channel Vgs maximum (V) = -0.04; Off-channel drain current peak (A) = 4.35e-22; RX minimum (V, bus idle high; VIL 1.5 V) = 5.41; VDD minimum (V) = 5.00 |
| `B1_burst_+0.5kV_ch5_off` | Burst +0.5 kV on the actuator cable of channel 5 (output off), bus supply 0 V earthed | pass; Break latch tripped (1 = all outputs off) = 0; Output state disturbed, longest (us) = 0; On-channel Vgs minimum (V) = 4.88; Off-channel Vgs maximum (V) = -0.11; Off-channel drain current peak (A) = 1.09e-22; RX minimum (V, bus idle high; VIL 1.5 V) = 5.41; VDD minimum (V) = 5.00 |
| `B1_burst_-0.5kV_ch1_on` | Burst -0.5 kV on the actuator cable of channel 1 (output on), bus supply 0 V earthed | pass; Break latch tripped (1 = all outputs off) = 0; Output state disturbed, longest (us) = 0; On-channel Vgs minimum (V) = 4.57; Off-channel Vgs maximum (V) = -0.06; Off-channel drain current peak (A) = 3.34e-22; RX minimum (V, bus idle high; VIL 1.5 V) = 5.43; VDD minimum (V) = 5.00 |
| `B1_burst_-0.5kV_ch5_off` | Burst -0.5 kV on the actuator cable of channel 5 (output off), bus supply 0 V earthed | pass; Break latch tripped (1 = all outputs off) = 0; Output state disturbed, longest (us) = 0; On-channel Vgs minimum (V) = 4.88; Off-channel Vgs maximum (V) = -0.11; Off-channel drain current peak (A) = 1.08e-22; RX minimum (V, bus idle high; VIL 1.5 V) = 5.43; VDD minimum (V) = 5.00 |
| `B1_burst_+1kV_ch1_on` | Burst +1 kV on the actuator cable of channel 1 (output on), bus supply 0 V earthed | pass; Break latch tripped (1 = all outputs off) = 0; Output state disturbed, longest (us) = 0; On-channel Vgs minimum (V) = 4.43; Off-channel Vgs maximum (V) = 0.03; Off-channel drain current peak (A) = 1.8e-21; RX minimum (V, bus idle high; VIL 1.5 V) = 5.26; VDD minimum (V) = 5.00 |
| `B1_burst_+1kV_ch1_on_supply2nF` | Burst +1 kV on the actuator cable of channel 1 (output on), bus supply 2 nF to earth | pass; Break latch tripped (1 = all outputs off) = 0; Output state disturbed, longest (us) = 0; On-channel Vgs minimum (V) = 4.47; Off-channel Vgs maximum (V) = 0.02; Off-channel drain current peak (A) = 1.49e-21; RX minimum (V, bus idle high; VIL 1.5 V) = 5.18; VDD minimum (V) = 5.00 |
| `B1_burst_+1kV_ch5_off` | Burst +1 kV on the actuator cable of channel 5 (output off), bus supply 0 V earthed | pass; Break latch tripped (1 = all outputs off) = 0; Output state disturbed, longest (us) = 0; On-channel Vgs minimum (V) = 4.88; Off-channel Vgs maximum (V) = -0.11; Off-channel drain current peak (A) = 1.12e-22; RX minimum (V, bus idle high; VIL 1.5 V) = 5.26; VDD minimum (V) = 5.00 |
| `B1_burst_+1kV_ch5_off_supply2nF` | Burst +1 kV on the actuator cable of channel 5 (output off), bus supply 2 nF to earth | pass; Break latch tripped (1 = all outputs off) = 0; Output state disturbed, longest (us) = 0; On-channel Vgs minimum (V) = 4.88; Off-channel Vgs maximum (V) = -0.11; Off-channel drain current peak (A) = 1.12e-22; RX minimum (V, bus idle high; VIL 1.5 V) = 5.18; VDD minimum (V) = 5.00 |
| `B1_burst_-1kV_ch1_on` | Burst -1 kV on the actuator cable of channel 1 (output on), bus supply 0 V earthed | pass; Break latch tripped (1 = all outputs off) = 0; Output state disturbed, longest (us) = 0; On-channel Vgs minimum (V) = 4.27; Off-channel Vgs maximum (V) = 0.00152; Off-channel drain current peak (A) = 1.06e-21; RX minimum (V, bus idle high; VIL 1.5 V) = 5.09; VDD minimum (V) = 5.00 |
| `B1_burst_-1kV_ch1_on_supply2nF` | Burst -1 kV on the actuator cable of channel 1 (output on), bus supply 2 nF to earth | pass; Break latch tripped (1 = all outputs off) = 0; Output state disturbed, longest (us) = 0; On-channel Vgs minimum (V) = 4.29; Off-channel Vgs maximum (V) = -0.00326; Off-channel drain current peak (A) = 9.61e-22; RX minimum (V, bus idle high; VIL 1.5 V) = 5.18; VDD minimum (V) = 5.00 |
| `B1_burst_-1kV_ch5_off` | Burst -1 kV on the actuator cable of channel 5 (output off), bus supply 0 V earthed | pass; Break latch tripped (1 = all outputs off) = 0; Output state disturbed, longest (us) = 0; On-channel Vgs minimum (V) = 4.88; Off-channel Vgs maximum (V) = -0.11; Off-channel drain current peak (A) = 1.1e-22; RX minimum (V, bus idle high; VIL 1.5 V) = 5.09; VDD minimum (V) = 5.00 |
| `B1_burst_-1kV_ch5_off_supply2nF` | Burst -1 kV on the actuator cable of channel 5 (output off), bus supply 2 nF to earth | pass; Break latch tripped (1 = all outputs off) = 0; Output state disturbed, longest (us) = 0; On-channel Vgs minimum (V) = 4.88; Off-channel Vgs maximum (V) = -0.11; Off-channel drain current peak (A) = 1.1e-22; RX minimum (V, bus idle high; VIL 1.5 V) = 5.18; VDD minimum (V) = 5.00 |
| `H1_short_actuator_terminals_typ` | Hard short across actuator 1 at the terminals (rail + to OUT1), channels 1-4 on, FET typ | pass |
| `H1_short_actuator_terminals_low` | Hard short across actuator 1 at the terminals (rail + to OUT1), channels 1-4 on, FET low | pass |
| `H1_short_actuator_terminals_high` | Hard short across actuator 1 at the terminals (rail + to OUT1), channels 1-4 on, FET high | pass |
| `H1_short_actuator_terminals_refmin` | Hard short across actuator 1, COMP2 internal reference at its minimum (141 mV) | pass |
| `H1_short_actuator_terminals_refmax` | Hard short across actuator 1, COMP2 internal reference at its maximum (235 mV) | pass |
| `H1_short_actuator_farend_typ` | Hard short at the far end of 5 m of actuator cable, channels 1-4 on | U7 fail |
| `H1_short_actuator_farend_D9max` | Hard short at the far end of 5 m of actuator cable, channels 1-4 on, D9 at its maximum forward voltage | U7 fail |
| `H2_short_break_dead_typ` | Double fault: hard short across actuator 1 with COMP2/ISR dead (gates stay on); eFuse only, FET typ | pass |
| `H2_short_break_dead_low` | Double fault: hard short across actuator 1 with COMP2/ISR dead (gates stay on); eFuse only, FET low | pass |
| `H2_short_break_dead_high` | Double fault: hard short across actuator 1 with COMP2/ISR dead (gates stay on); eFuse only, FET high | pass |
| `H3_rail_to_0V_dead_short` | Actuator + terminal (eFuse output rail) shorted to bus 0 V through a dead short at the terminal (20 nH) | U7 fail |
| `H3_rail_to_0V_30cm` | Actuator + terminal (eFuse output rail) shorted to bus 0 V through 30 cm of wire | U7 fail |
| `H3_rail_to_0V_30cm_D9max` | Actuator + terminal (eFuse output rail) shorted to bus 0 V through 30 cm of wire, D9 at its maximum forward voltage | U7 fail |
| `H3_rail_to_0V_1m` | Actuator + terminal (eFuse output rail) shorted to bus 0 V through 1 m of wire | U7 fail |
| `H3_rail_to_0V_1m_D9max` | Actuator + terminal (eFuse output rail) shorted to bus 0 V through 1 m of wire, D9 at its maximum forward voltage | U7 fail |
| `H4_out1_to_0V` | OUT1 shorted to bus 0 V (FET bypassed): actuator 1 runs | pass |
| `H5_out1_to_bus24V_1m` | OUT1 shorted to the bus 24 V terminal (bypasses the eFuse), channel on, 1m bus cable, stiff supply | Q1 fail |
| `H5_out1_to_bus24V_40m` | OUT1 shorted to the bus 24 V terminal (bypasses the eFuse), channel on, 40m bus cable, stiff supply | pass |
| `N1_switch_4ch_staggered_typ` | Normal switching: channels 1-4 (cold actuators) switched on one at a time 100 us apart (firmware rule), off 3 ms later, FET typ corner | pass; Break latch tripped (1 = all outputs off) = 0; PWR_BREAK peak (mV, trip 141...235 mV) = 90.8; Shunt current peak, four FETs (A) = 2.03; eFuse current peak (A, limit 2.14 A) = 1.26; Q1 energy per on/off cycle (mJ) = 0.03 |
| `N1_switch_4ch_staggered_low` | Normal switching: channels 1-4 (cold actuators) switched on one at a time 100 us apart (firmware rule), off 3 ms later, FET low corner | pass; Break latch tripped (1 = all outputs off) = 0; PWR_BREAK peak (mV, trip 141...235 mV) = 93.9; Shunt current peak, four FETs (A) = 2.17; eFuse current peak (A, limit 2.14 A) = 1.26; Q1 energy per on/off cycle (mJ) = 0.03 |
| `N1_switch_4ch_staggered_high` | Normal switching: channels 1-4 (cold actuators) switched on one at a time 100 us apart (firmware rule), off 3 ms later, FET high corner | pass; Break latch tripped (1 = all outputs off) = 0; PWR_BREAK peak (mV, trip 141...235 mV) = 84.6; Shunt current peak, four FETs (A) = 1.83; eFuse current peak (A, limit 2.14 A) = 1.25; Q1 energy per on/off cycle (mJ) = 0.04 |
| `N1_switch_4ch_together_typ` | Normal switching: channels 1-4 (cold actuators) switched on at the same instant, off 3 ms later, FET typ corner (not allowed by the firmware rule; shown for reference) | pass; Break latch tripped (1 = all outputs off) = 0; PWR_BREAK peak (mV, trip 141...235 mV) = 148; Shunt current peak, four FETs (A) = 3.34; eFuse current peak (A, limit 2.14 A) = 1.45; Q1 energy per on/off cycle (mJ) = 0.04 |
| `N1_switch_4ch_together_low` | Normal switching: channels 1-4 (cold actuators) switched on at the same instant, off 3 ms later, FET low corner (not allowed by the firmware rule; shown for reference) | pass; Break latch tripped (1 = all outputs off) = 0; PWR_BREAK peak (mV, trip 141...235 mV) = 158; Shunt current peak, four FETs (A) = 3.66; eFuse current peak (A, limit 2.14 A) = 1.47; Q1 energy per on/off cycle (mJ) = 0.04 |
| `N1_switch_4ch_together_high` | Normal switching: channels 1-4 (cold actuators) switched on at the same instant, off 3 ms later, FET high corner (not allowed by the firmware rule; shown for reference) | pass; Break latch tripped (1 = all outputs off) = 0; PWR_BREAK peak (mV, trip 141...235 mV) = 133; Shunt current peak, four FETs (A) = 2.82; eFuse current peak (A, limit 2.14 A) = 1.40; Q1 energy per on/off cycle (mJ) = 0.04 |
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
| `scripts/check_uvlo.py` | nominal and bridged U7 ramp test using the saved divider |
| [short-pulse/](short-pulse/README.md) | measured 8/20 µs sample fits and sensitivity runs for S1 |
| `scripts/` | netlister, test bench, test definitions and checks; `python3 scripts/run.py [test-id prefixes]` reruns the tests from the schematic into `_build/` (needs ngspice, numpy, matplotlib) |
