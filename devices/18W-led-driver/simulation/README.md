# 20 W PWM LED driver (two channels, 18 W rated): fault, surge and ESD simulations

Generated 2026-12-09 from `20W-led-driver.kicad_sch` with ngspice 47. The schematic netlist matched the PCB netlist (`production/netlist.ipc`) with no differences.

The project screens MCU pin injection at **3 mA during brief events** and **0.3 mA in sustained conditions**. These are project assumptions. The [current calculation](METHOD.md#mcu-pin-injection) separates diode conduction from junction charging.

**Input fuse breaking capacity** · The fitted F2 lacks a documented rating for the 160–176 A fault supply. See the [DC fault study](input-fault/README.md) for the IEC 61347-1:2024 clause 11.3 setup, individual fault results and fuse comparisons.

Board: 20 W PWM LED driver. TPS26600 eFuse on the bus input, AONR62818 low-side output FET with a hardware comparator that switches the FET off within about 2 us of a short (the break path), F1 on the LED+ output. Load in the output tests: a 32 ohm LED strip on 3 m of cable.

### Negative bus surge

[TI SLVA833D, figures 3-1 and 4-3](https://www.ti.com/lit/pdf/slva833#page=3) shows a 24 V supply, 16 Ω load and SMCJ28CA. TI reports a clamp magnitude up to 44 V and automatic recovery. Our board uses a 5.0SMDJ28CA and 100 µF output reservoir. When IN goes negative, OUT stays positive. The [TPS26600](https://www.ti.com/lit/ds/symlink/tps2660.pdf) specifies a 70 V absolute differential limit for a 10 ms transient at 25 °C.

The table shows peak OUT minus IN for a −500 V surge with the Hongda input fuse. The 16 Ω case uses TI's load across the protected rail. Both TVS curves are estimates.

| Supply and load | Nominal TVS | Higher clamp |
| --- | ---: | ---: |
| 20 V, lamps off | 65.0 V | 73.2 V |
| 24 V, 16 Ω | 68.2 V | 76.2 V |
| 24 V, lamps off | 68.9 V | 77.0 V |
| 26 V, lamps off | 70.8 V | 78.9 V |
| 26.4 V, lamps off | 71.2 V | 79.2 V |

At 26 V with the lamps off, IN reaches −53.0 V while OUT remains at +25.8 V in the higher clamp model. The result depends strongly on the assumed short-pulse TVS resistance. Changing the combined series resistance from 104 to 50 mΩ at the same breakdown setting gives 69.9 V. The fitted part's clamp at roughly 170–175 A needs independent verification. Run `python3 scripts/compare_clamp.py` to reproduce this sensitivity check. The model cannot predict permanent damage or verify automatic recovery.

At 26 V the 70 V limit leaves about 44.2 V for the negative clamp, before allowing any margin. The [fitted TVS](https://datasheet.lcsc.com/datasheet/pdf/ed3360aace4eaeedc72c81f1296b57e1.pdf?productCode=C42371727) specifies 45.4 V maximum at 110.1 A with a much longer 10/1000 µs pulse. Figure 1 shows roughly 18 kW at 20 µs and 25 °C, compared with about 7.9–9.0 kW peak in the two 26 V simulations. This supports single-pulse survival as an estimate. The graph cannot establish the short-pulse clamp voltage or guarantee eFuse margin. The 20–26 V rows cover the specified supply range. The 26.4 V row is an extra sensitivity check.

The lamp surge runs use a 10 ns maximum step. In `S3_lamp_surge_+500V_on`, the 2.22 mA PWM clamp spike was junction charging. Peak modeled injection across the lamp surge cases was 0.041 mA.

**Bus supply surge · Estimated.** With an estimated TVS resistance of 36 mΩ, the input capacitor reaches 41.9 V and the eFuse reaches 66.4 V. The higher-clamp model exceeds the 50 V capacitor and 70 V eFuse transient limits. The eFuse transient rating applies at 25 °C. The worst pulse uses 31% of the fuse’s nominal melting I²t. Hongda recommends at most 25%. Repeated surges need testing. See the [short-pulse comparison](short-pulse/README.md). The summary below uses the original TVS model.

## Summary

54 simulation runs, 3578 part checks in total. **2 part checks are exceeded or marginal**, listed under Findings.

| Group | Test | Runs | Result | Worst stress (percent of its limit) |
| --- | --- | --- | --- | --- |
| S1 | Bus power surge | 8 | C19 fail, U2 fail, U2 marginal | U2 IN-OUT reverse: 131 % |
| S2 | DATA surge | 4 | pass | U8 VDD max: 83 % |
| S3 | Output-port surge | 10 | pass | U8 VDD max: 83 % |
| E1 | ESD | 16 | pass | U8 VDD max: 83 % |
| H1 | Output hard shorts | 4 | pass | U8 VDD max: 84 % |
| H2 | Double faults (fast protection dead) | 3 | pass (F1 expected) | U8 VDD max: 84 % |
| H3 | Output wires to 0 V / 24 V | 3 | pass (F1 expected) | U8 VDD max: 84 % |
| M1 | Reverse polarity | 1 | pass | C19 abs(V) max: 52 % |
| M2 | DATA shorted to +24 V while transmitting | 2 | pass | U8 VDD max: 83 % |
| M3 | 24 V and DATA swapped | 1 | pass | U8 VDD max: 83 % |
| M4 | DATA and 0 V swapped | 1 | pass | D3 Reverse V max: 26 % |
| P1 | Hot plug | 1 | pass | C19 abs(V) max: 73 % |

## Findings

- **U2 TPS26600PWPR, IN-OUT reverse: 78.6 V against 60.0 V (FAIL)** in 2 runs, worst `S1_bus_surge_-500V_loadoff_pes`. min -78.6 V.
- **C19 1uF 50V, |V| max: 56.0 V against 50.0 V (FAIL)** in 4 runs, worst `S1_bus_surge_+500V_loadon_pes`. 1 uF 0603 at 24 V counted as 0.35 uF (DC bias).
- **U2 TPS26600PWPR, IN-OUT reverse: 68.7 V against 60.0 V (MARGINAL)** in 4 runs, worst `S1_bus_surge_-500V_loadoff_typ`. min -68.7 V; beyond the -60 V rating for 16.7 us; inside -70 V (10 ms, 25 degC only).
- **F1 04661.25NRHF, I2t in window: 0.08 A2s against 0.06 A2s (EXPECTED)** in 4 runs, worst `H3_ledplus_to_0V`. limit = nominal melting I2t; fuse OPENED in the simulation; F1 opens from C2 charge; board needs a new fuse (accepted in the design).
- Pin injection current max (normal) on PY32F002BF15P6TR reached 0.25 mA against the project limit of 0.30 mA in `S2_data_surge_+1kV_tx` (from VSS pin 3 (RX)).
- Pin injection current max (transient) on PY32F002BF15P6TR reached 1.34 mA against the project limit of 3.00 mA in `P1_hot_plug_26V` (to VDD pin 2 (TX_OFF)).

### H3 LED+ short to bus 0 V · output ringing

The TPS26600 output has a 100 µF electrolytic before the 1.25 A LED+ fuse. The capacitor's ESR and the fuse's 57 mΩ cold resistance damp the short circuit. In focused ngspice reruns at 24 V with 100 µF and 80 mΩ, the OUT–RTN minimum was +5.54 V for the original 10 nH direct short, +8.24 V for 20 nH, +8.19 V for a 1 m fault path and +5.45 V for a 5 m fault path. The H1 reruns (LED+ to LED−) stayed at or above +18.52 V at the terminals and +21.83 V with the 3 m lamp cable. [TPS26600 ratings](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=6)

A capacitor corner used 80 µF (the −20% tolerance) and 180 mΩ lumped ESR, using the listed 100 kHz impedance at 25 °C as an approximation. In the 24 V, 5 m case the negative excursion began while the LED+ fuse was still conducting. The rail was at −0.276 V as the fuse reached its nominal melting I²t, then bottomed at −0.384 V with 8.3 A still flowing through the fuse. The rail spent 18 µs below the −0.30 V limit. Keeping the fuse at its cold resistance gave a similar minimum of −0.392 V. This puts the 5 m result close to the limit and makes it sensitive to cable impedance, the capacitor and fuse behavior. [C2 specifications](https://www.lcsc.com/product-detail/C442996.html)

| Supply | Short path | C2 model | F1 model | Minimum OUT–RTN |
| --- | --- | --- | --- | ---: |
| 24 V | 1 m · 1 µH, 30 mΩ | 80 µF, 180 mΩ | Nominal | +2.15 V |
| 26 V | 1 m · 1 µH, 30 mΩ | 80 µF, 180 mΩ | Nominal | +3.04 V |
| 24 V | 3 m · 3 µH, 90 mΩ | 80 µF, 180 mΩ | Nominal | +0.537 V |
| 26 V | 3 m · 3 µH, 90 mΩ | 80 µF, 180 mΩ | Nominal | +1.93 V |
| 26 V | 3 m · 3 µH, 90 mΩ | 80 µF, 180 mΩ | Cold resistance held | −0.282 V |
| 24 V | 5 m · 5 µH, 150 mΩ | 80 µF, 180 mΩ | Nominal | −0.384 V |
| 24 V | 5 m · 5 µH, 150 mΩ | 80 µF, 180 mΩ | Cold resistance held | −0.392 V |
| 26 V | 5 m · 5 µH, 150 mΩ | 80 µF, 180 mΩ | Nominal | +0.448 V |
| 26 V | 5 m · 5 µH, 150 mΩ | 80 µF, 180 mΩ | Cold resistance held | −0.464 V |

To reproduce, copy [`netlist/H3_ledplus_to_0V.cir`](netlist/H3_ledplus_to_0V.cir) alongside the original deck or update its model include paths. Change `CC2` and `RCC2` for the capacitor, `LSHT` and `RSHT` for the short path, and use a maximum transient step of 1–2 ns. The 24 V, 3 m case used `method=trap` with a 1 ns maximum step. For 26 V set `VSUP`, the `CSUP` initial voltage, and the initial `VBUS`, `_24V`, `N_F1_2` and `n24V_CONN` voltages to 26 V. Set `XF1`'s `i2t` to `1e6` for the cold-resistance comparison. Read `v(_24V)-v(RTN)` while `VBUS` is positive. This local eFuse model approximates RTN as ground and omits the internal negative clamp. The fuse model varies resistance with melting I²t and omits the arc. Use these results for the eFuse-side voltage.

## Charts

**Hard short LED+ to OUT1 at the terminals, channel 1 on, FET typ** (`H1_short_lamp_terminals_typ`)

![H1_short_lamp_terminals_typ](charts/H1_short_lamp_terminals_typ.png)

**Double fault: hard short LED+ to OUT1 with comparators/break dead (gate held on), FET typ** (`H2_short_break_dead_typ`)

![H2_short_break_dead_typ](charts/H2_short_break_dead_typ.png)

**LED+ terminal shorted to bus 0 V (lamp disconnected)** (`H3_ledplus_to_0V`)

![H3_ledplus_to_0V](charts/H3_ledplus_to_0V.png)

**OUT1 shorted to the bus 24 V terminal (bypasses F2, eFuse and F1), channel on** (`H5_out1_to_24V`)

![H5_out1_to_24V](charts/H5_out1_to_24V.png)

**Surge +500 V / 42 ohm on the lamp wire OUT1 to 0 V, channel off** (`S3_lamp_surge_+500V_off`)

![S3_lamp_surge_+500V_off](charts/S3_lamp_surge_+500V_off.png)

**Surge +500 V / 42 ohm line to line, OUT1 to LED+ (lamp wires), channel on** (`S3_lamp_surge_OUT1-LEDplus_+500V_on`)

![S3_lamp_surge_OUT1-LEDplus_+500V_on](charts/S3_lamp_surge_OUT1-LEDplus_+500V_on.png)

**Surge -500 V / 42 ohm line to line, OUT1 to LED+ (lamp wires), channel on** (`S3_lamp_surge_OUT1-LEDplus_-500V_on`)

![S3_lamp_surge_OUT1-LEDplus_-500V_on](charts/S3_lamp_surge_OUT1-LEDplus_-500V_on.png)

**ESD +8 kV contact into OUT1, return 0 V, outputs on** (`E1_esd_OUT1_+8kV`)

![E1_esd_OUT1_+8kV](charts/E1_esd_OUT1_+8kV.png)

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
| C2 | LKMD0901H101MF | abs(V) max | 34.0 V | 50.0 V | 68 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| C8 | 10uF 50V | abs(V) max | 25.7 V | 50.0 V | 51 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| C15 | 100nF 50V | abs(V) max | 5.06 V | 50.0 V | 10 | PASS | `H1_short_lamp_terminals_high` |
| C16 | 100nF 50V | abs(V) max | 0.005 V | 50.0 V | 0 | PASS | `H1_short_lamp_terminals_high` |
| C18 | 100nF 50V | abs(V) max | 5.06 V | 50.0 V | 10 | PASS | `H1_short_lamp_terminals_high` |
| C19 | 1uF 50V | abs(V) max | 56.0 V | 50.0 V | 112 | FAIL | `S1_bus_surge_+500V_loadon_pes` |
| C24 | 1uF 50V | abs(V) max | 34.0 V | 50.0 V | 68 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| D1 | 5.0SMDJ28CA | Peak power (sqrt-t rating) | 1.12e+04 W | 4.67e+04 W | 24 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| D2 | 1N4148WS T4 | Reverse V max | 78.4 V | 100 V | 78 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| D3 | DSK110 | Forward I peak (pulse-scaled) | 5.37 A | 250 A | 2 | PASS | `E1_esd_DATA_+8kV` |
| D3 | DSK110 | Reverse V max | 83.3 V | 100 V | 83 | PASS | `E1_esd_DATA_-8kV` |
| D4 | SMAJ26CA | Peak power (sqrt-t rating) | 1.01e+03 W | 3.78e+03 W | 27 | PASS | `S2_data_surge_-1kV_tx` |
| D5 | 1N4148WS | Forward I peak (pulse-scaled) | 1.42 A | 20.0 A | 7 | PASS | `H1_short_lamp_terminals_high` |
| D5 | 1N4148WS | Reverse V max | 11.4 V | 100 V | 11 | PASS | `H4_out1_to_0V` |
| D6 | DSK110 | Forward I peak (pulse-scaled) | 17.9 A | 250 A | 7 | PASS | `H2_short_break_dead_high` |
| D6 | DSK110 | Reverse V max | 33.3 V | 100 V | 33 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| D7 | 1N4148WS | Reverse V max | 4.30 V | 100 V | 4 | PASS | `H4_out1_to_0V` |
| D8 | 1N4148WS | Reverse V max | 8.97 V | 100 V | 9 | PASS | `S3_lamp_surge_OUT1-OUT2_+500V_on` |
| D9 | 1N4148WS | Reverse V max | 3.91 V | 100 V | 4 | PASS | `S3_lamp_surge_OUT1-OUT2_+500V_on` |
| D10 | DSK110 | Forward I peak (pulse-scaled) | 10.1 A | 250 A | 4 | PASS | `S3_lamp_surge_OUT1-OUT2_-500V_on` |
| D10 | DSK110 | Reverse V max | 24.5 V | 100 V | 24 | PASS | `S3_lamp_surge_OUT1-OUT2_+500V_on` |
| F1 | 04661.25NRHF | I2t in window | 0.08 A2s | 0.06 A2s | 121 | EXPECTED | `H3_ledplus_to_0V` |
| F2 | 1206T 3A63V | I2t in window | 0.45 A2s | 1.50 A2s | 30 | PASS | `S1_bus_surge_+500V_loadon_typ` |
| Q1 | AONR62818 | Id peak | 47.7 A | 175 A | 27 | PASS | `H2_short_break_dead_low` |
| Q1 | AONR62818 | Tj rise (Zth est.) | 51.4 K | 90.0 K | 57 | PASS | `H2_short_break_dead_low` |
| Q1 | AONR62818 | Vds max | 34.2 V | 80.0 V | 43 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| Q1 | AONR62818 | Vgs max / min | 6.12 V | 20.0 V | 31 | PASS | `H4_out1_to_0V` |
| Q2 | AONR62818 | Id peak | 1.33e-09 A | 353 A | 0 | PASS | `S3_lamp_surge_OUT1-OUT2_+500V_on` |
| Q2 | AONR62818 | Tj rise (Zth est.) | 3.6e-10 K | 90.0 K | 0 | PASS | `S3_lamp_surge_OUT1-OUT2_+500V_on` |
| Q2 | AONR62818 | Vds max | 26.2 V | 80.0 V | 33 | PASS | `S3_lamp_surge_OUT1-OUT2_-500V_on` |
| Q2 | AONR62818 | Vgs max / min | 4.03 V | 20.0 V | 20 | PASS | `S3_lamp_surge_OUT1-OUT2_+500V_on` |
| Q6 | HL2310A | Id peak | 2.85 A | 22.4 A | 13 | PASS | `S2_data_surge_+1kV_tx` |
| Q6 | HL2310A | Tj rise (Zth est.) | 16.8 K | 90.0 K | 19 | PASS | `S2_data_surge_+1kV_tx` |
| Q6 | HL2310A | Vds max | 48.1 V | 60.0 V | 80 | PASS | `S2_data_surge_+1kV_idle` |
| Q6 | HL2310A | Vgs max / min | 6.42 V | 20.0 V | 32 | PASS | `E1_esd_DATA_+8kV` |
| U2 | TPS26600PWPR | IN-GND below 0 V | 53.1 V | 60.0 V | 88 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| U2 | TPS26600PWPR | IN-GND max | 56.0 V | 62.0 V | 90 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| U2 | TPS26600PWPR | IN-OUT max | 36.6 V | 62.0 V | 59 | PASS | `P1_hot_plug_26V` |
| U2 | TPS26600PWPR | IN-OUT reverse | 78.6 V | 60.0 V | 131 | FAIL | `S1_bus_surge_-500V_loadoff_pes` |
| U2 | TPS26600PWPR | OUT-RTN below 0 V | 1.05e-09 V | 0.30 V | 0 | PASS | `H2_short_break_dead_high` |
| U7 | LR8352A-T50 | VIN below 0 V | 0.00253 V | 0.30 V | 1 | PASS | `M1_reverse_polarity` |
| U7 | LR8352A-T50 | VIN max | 25.7 V | 50.0 V | 51 | PASS | `S1_bus_surge_-500V_loadon_pes` |
| U8 | PY32F002BF15P6TR | Pin injection current max (normal) | 0.000254 A | 0.0003 A | 85 | EXC | `S2_data_surge_+1kV_tx` |
| U8 | PY32F002BF15P6TR | Pin injection current max (transient) | 0.00134 A | 0.003 A | 45 | EXC | `P1_hot_plug_26V` |
| U8 | PY32F002BF15P6TR | VDD max | 5.06 V | 6.00 V | 84 | PASS | `H1_short_lamp_terminals_high` |
| U9 | 0603L005/48AR | abs(V) max | 31.7 V | 48.0 V | 66 | PASS | `E1_esd_DATA_+8kV` |

## Runs

| Run | Description | Result |
| --- | --- | --- |
| `S1_bus_surge_+500V_loadon_typ` | Bus surge +500 V / 2 ohm line to line, outputs on, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_+500V_loadon_pes` | Bus surge +500 V / 2 ohm line to line, outputs on, TVS PES, bus 26 V | C19 fail, U2 marginal |
| `S1_bus_surge_+500V_loadoff_typ` | Bus surge +500 V / 2 ohm line to line, outputs off, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_+500V_loadoff_pes` | Bus surge +500 V / 2 ohm line to line, outputs off, TVS PES, bus 26 V | C19 fail, U2 marginal |
| `S1_bus_surge_-500V_loadon_typ` | Bus surge -500 V / 2 ohm line to line, outputs on, TVS TYP, bus 24 V | U2 marginal |
| `S1_bus_surge_-500V_loadon_pes` | Bus surge -500 V / 2 ohm line to line, outputs on, TVS PES, bus 26 V | C19 fail, U2 fail |
| `S1_bus_surge_-500V_loadoff_typ` | Bus surge -500 V / 2 ohm line to line, outputs off, TVS TYP, bus 24 V | U2 marginal |
| `S1_bus_surge_-500V_loadoff_pes` | Bus surge -500 V / 2 ohm line to line, outputs off, TVS PES, bus 26 V | C19 fail, U2 fail |
| `S2_data_surge_+1kV_idle` | DATA surge +1000 V / 42 ohm to 0 V, transmitter off, TVS PES | pass |
| `S2_data_surge_+1kV_tx` | DATA surge +1000 V / 42 ohm to 0 V, transmitter on, TVS PES | pass |
| `S2_data_surge_-1kV_idle` | DATA surge -1000 V / 42 ohm to 0 V, transmitter off, TVS PES | pass |
| `S2_data_surge_-1kV_tx` | DATA surge -1000 V / 42 ohm to 0 V, transmitter on, TVS PES | pass |
| `S3_lamp_surge_+500V_on` | Surge +500 V / 42 ohm on the lamp wire OUT1 to 0 V, channel on | pass |
| `S3_lamp_surge_+500V_off` | Surge +500 V / 42 ohm on the lamp wire OUT1 to 0 V, channel off | pass |
| `S3_lamp_surge_-500V_on` | Surge -500 V / 42 ohm on the lamp wire OUT1 to 0 V, channel on | pass |
| `S3_lamp_surge_-500V_off` | Surge -500 V / 42 ohm on the lamp wire OUT1 to 0 V, channel off | pass |
| `S3_lamp_surge_OUT1-LEDplus_+500V_on` | Surge +500 V / 42 ohm line to line, OUT1 to LED+ (lamp wires), channel on | pass |
| `S3_lamp_surge_OUT1-LEDplus_+500V_off` | Surge +500 V / 42 ohm line to line, OUT1 to LED+ (lamp wires), channel off | pass |
| `S3_lamp_surge_OUT1-OUT2_+500V_on` | Surge +500 V / 42 ohm line to line, OUT1 to OUT2 (two lamps), channel 1 on, channel 2 off | pass |
| `S3_lamp_surge_OUT1-LEDplus_-500V_on` | Surge -500 V / 42 ohm line to line, OUT1 to LED+ (lamp wires), channel on | pass |
| `S3_lamp_surge_OUT1-LEDplus_-500V_off` | Surge -500 V / 42 ohm line to line, OUT1 to LED+ (lamp wires), channel off | pass |
| `S3_lamp_surge_OUT1-OUT2_-500V_on` | Surge -500 V / 42 ohm line to line, OUT1 to OUT2 (two lamps), channel 1 on, channel 2 off | pass |
| `E1_esd_OUT1_+8kV` | ESD +8 kV contact into OUT1, return 0 V, outputs on | pass |
| `E1_esd_OUT1_-8kV` | ESD -8 kV contact into OUT1, return 0 V, outputs on | pass |
| `E1_esd_OUT1_+4kV` | ESD +4 kV contact into OUT1, return 0 V, outputs on | pass |
| `E1_esd_OUT1_-4kV` | ESD -4 kV contact into OUT1, return 0 V, outputs on | pass |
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
| `H1_short_lamp_terminals_typ` | Hard short LED+ to OUT1 at the terminals, channel 1 on, FET typ | pass |
| `H1_short_lamp_terminals_low` | Hard short LED+ to OUT1 at the terminals, channel 1 on, FET low | pass |
| `H1_short_lamp_terminals_high` | Hard short LED+ to OUT1 at the terminals, channel 1 on, FET high | pass |
| `H1_short_lamp_farend_typ` | Hard short at the far end of 3 m of lamp cable, channel 1 on | pass |
| `H2_short_break_dead_typ` | Double fault: hard short LED+ to OUT1 with comparators/break dead (gate held on), FET typ | F1 expected |
| `H2_short_break_dead_low` | Double fault: hard short LED+ to OUT1 with comparators/break dead (gate held on), FET low | F1 expected |
| `H2_short_break_dead_high` | Double fault: hard short LED+ to OUT1 with comparators/break dead (gate held on), FET high | F1 expected |
| `H3_ledplus_to_0V` | LED+ terminal shorted to bus 0 V (lamp disconnected) | F1 expected |
| `H4_out1_to_0V` | OUT1 shorted to bus 0 V (FET bypassed): lamp runs at full current | pass |
| `H5_out1_to_24V` | OUT1 shorted to the bus 24 V terminal (bypasses F2, eFuse and F1), channel on | pass |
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
