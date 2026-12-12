# 18 W PWM LED driver (two channels): fault, surge and ESD simulations

Generated 2026-12-12 from `18W-led-driver.kicad_sch`. The schematic netlist matched the PCB netlist (`production/netlist.ipc`) with no differences.

Simulator: ngspice 47. Method, models, generators and how limits are judged: [METHOD.md](METHOD.md). Results are simulations with estimated models. They do not establish conformity.

**Prototype** · See the [bus surge study](short-pulse/README.md), [PWM estimate](emc/README.md) and [DATA traffic estimate](emc/data/README.md). The S1 runs use the fitted TVS sample curves. S1ref shows sensitivity to the older estimates. The [DC fault study](input-fault/README.md) reports through the first nominal melting threshold. The main suite continues with reduced fuse conductance. Current can persist in this model, and safe interruption remains unverified. With the 25 °C TVS curve the original model gives 61.32 V OUT−RTN at 24 V and 63.29 V at 26 V. The [TI-calibrated comparison](short-pulse/tina/README.md) gives 60.96 and 62.92 V respectively against 62 V. IN−RTN also falls below −0.30 V in the TI model at 24 V. The pin excursions remain open for hardware verification.

**Input fuse breaking capacity** · The fitted 2 A 0452002.MRL is rated to interrupt 300 A at 32 V DC. This covers the 160–176 A prospective supply at up to 26 V without interpolation. See the [DC fault study](input-fault/README.md) for the IEC 61347-1:2024 clause 11.3 setup, individual fault results and fuse comparisons.

## Summary

70 simulation runs, 5071 part checks in total. **4 part checks are exceeded or marginal**, listed under Findings.

| Group | Test | Runs | Result | Worst stress (percent of its limit) |
| --- | --- | --- | --- | --- |
| S1nom | Bus surge, 24 V, 25 °C D1 fit | 4 | U2 above 60 V, within 25 °C transient limit | U2 IN-OUT reverse: 102 % |
| S1max | Supply check, 26 V, 25 °C D1 fit | 4 | U2 fail, U2 marginal | U2 IN-OUT reverse: 105 % |
| S1hot | Sensitivity, 24/26 V, 85 °C D1 fit | 8 | U2 fail, U2 marginal | U2 IN-OUT reverse: 110 % |
| S1ref | Bus surge sensitivity (older TVS curves) | 8 | C19 fail, R50 fail, U2 fail, U2 marginal | U2 IN-OUT reverse: 131 % |
| S2 | DATA surge | 4 | pass | U8 VDD max: 83 % |
| S3 | Output-port surge | 10 | pass | U8 VDD max: 83 % |
| E1 | ESD | 16 | pass | U8 VDD max: 83 % |
| H1 | Output hard shorts | 4 | pass | U8 VDD max: 84 % |
| H2 | Double faults (fast protection dead) | 3 | F1 nominal melting I²t exceeded. Interruption unverified | U8 VDD max: 84 % |
| H3 | Output wires to 0 V / 24 V | 3 | F1 nominal melting I²t exceeded. Interruption unverified | U8 VDD max: 84 % |
| M1 | Reverse polarity | 1 | pass | C19 abs(V) max: 52 % |
| M2 | DATA shorted to +24 V while transmitting | 2 | pass | U8 VDD max: 83 % |
| M3 | 24 V and DATA swapped | 1 | pass | U8 VDD max: 83 % |
| M4 | DATA and 0 V swapped | 1 | pass | D3 Reverse V max: 26 % |
| P1 | Hot plug | 1 | pass | C19 abs(V) max: 73 % |

## Findings

- **U2 TPS26600PWPR, IN-OUT reverse: 78.5 V against 60.0 V (FAIL)** in 2 runs, worst `S1_bus_surge_-500V_loadoff_pes`. min -78.5 V.
- **U2 TPS26600PWPR, OUT-RTN max: 78.5 V against 62.0 V (FAIL)** in 12 runs, worst `S1_bus_surge_-500V_loadoff_pes`. estimated RTN = min(IN, GND), internal clamp dynamics unknown.
- **C19 1uF 50V, |V| max: 55.9 V against 50.0 V (FAIL)** in 4 runs, worst `S1_bus_surge_+500V_loadon_pes`. 1 uF 0603 at 24 V counted as 0.35 uF (DC bias).
- **R50 1M, |V| max: 52.2 V against 50.0 V (FAIL)** in 2 runs, worst `S1_bus_surge_+500V_loadon_pes`. UNI-ROYAL 0402 maximum working voltage used as a pulse screen.
- **U2 TPS26600PWPR, IN-OUT reverse: 68.6 V against 60.0 V (MARGINAL)** in 14 runs, worst `S1_bus_surge_-500V_loadoff_typ`. min -68.6 V; beyond the -60 V rating for 16.8 us; inside -70 V (10 ms, 25 degC only).
- **F1 04661.25NRHF, I2t in window: 0.08 A2s against 0.06 A2s (EXPECTED)** in 4 runs, worst `H3_ledplus_to_0V`. limit = nominal melting I2t; model crossed the nominal melting threshold (m > 1); C2 discharges through F1. Interruption remains unverified.
- Pin injection current max (normal) on PY32F002BF15P6TR reached 0.25 mA against the project limit of 0.30 mA in `S2_data_surge_+1kV_tx` (from VSS pin 3 (RX)).
- Pin injection current max (transient) on PY32F002BF15P6TR reached 1.22 mA against the project limit of 3.00 mA in `P1_hot_plug_26V` (to VDD pin 2 (TX_OFF)).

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
| C2 | LKMD0901H101MF | abs(V) max | 34.5 V | 50.0 V | 69 | PASS | `S1_hjc_-500V_loadoff_26V_25C` |
| C8 | 10uF 50V | abs(V) max | 25.8 V | 50.0 V | 52 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| C15 | 100nF 50V | abs(V) max | 5.06 V | 50.0 V | 10 | PASS | `H1_short_lamp_terminals_high` |
| C16 | 100nF 50V | abs(V) max | 0.005 V | 50.0 V | 0 | PASS | `H1_short_lamp_terminals_high` |
| C18 | 100nF 50V | abs(V) max | 5.06 V | 50.0 V | 10 | PASS | `H1_short_lamp_terminals_high` |
| C19 | 1uF 50V | abs(V) max | 55.9 V | 50.0 V | 112 | FAIL | `S1_bus_surge_+500V_loadon_pes` |
| C24 | 1uF 50V | abs(V) max | 34.5 V | 50.0 V | 69 | PASS | `S1_hjc_-500V_loadoff_26V_25C` |
| C27 | 100pF 50V | abs(V) max | 4.26 V | 50.0 V | 9 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| D1 | 5.0SMDJ28CA | Peak power (sqrt-t rating) | 1.1e+04 W | 4.66e+04 W | 24 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| D2 | 1N4148WS | Reverse V max | 78.4 V | 100 V | 78 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| D3 | DSK110 | Forward I peak (pulse-scaled) | 5.36 A | 250 A | 2 | PASS | `E1_esd_DATA_+8kV` |
| D3 | DSK110 | Reverse V max | 83.3 V | 100 V | 83 | PASS | `E1_esd_DATA_-8kV` |
| D4 | SMAJ26CA | Peak power (sqrt-t rating) | 1e+03 W | 3.76e+03 W | 27 | PASS | `S2_data_surge_-1kV_tx` |
| D5 | 1N4148WS | Forward I peak (pulse-scaled) | 1.32 A | 9.25 A | 14 | PASS | `H2_short_break_dead_high` |
| D5 | 1N4148WS | Reverse V max | 11.4 V | 100 V | 11 | PASS | `H4_out1_to_0V` |
| D6 | DSK110 | Forward I peak (pulse-scaled) | 19.0 A | 250 A | 8 | PASS | `H2_short_break_dead_typ` |
| D6 | DSK110 | Reverse V max | 34.4 V | 100 V | 34 | PASS | `S1_hjc_-500V_loadon_26V_25C` |
| D7 | 1N4148WS | Reverse V max | 4.30 V | 100 V | 4 | PASS | `H4_out1_to_0V` |
| D8 | 1N4148WS | Reverse V max | 8.97 V | 100 V | 9 | PASS | `S3_lamp_surge_OUT1-OUT2_+500V_on` |
| D9 | 1N4148WS | Reverse V max | 3.90 V | 100 V | 4 | PASS | `S3_lamp_surge_OUT1-OUT2_+500V_on` |
| D10 | DSK110 | Forward I peak (pulse-scaled) | 10.1 A | 250 A | 4 | PASS | `S3_lamp_surge_OUT1-OUT2_-500V_on` |
| D10 | DSK110 | Reverse V max | 24.4 V | 100 V | 24 | PASS | `S3_lamp_surge_OUT1-OUT2_+500V_on` |
| F1 | 04661.25NRHF | I2t in window | 0.08 A2s | 0.06 A2s | 121 | EXPECTED | `H3_ledplus_to_0V` |
| F2 | 0452002.MRL | I2t in window | 0.47 A2s | 8.20 A2s | 6 | PASS | `S1_hjc_+500V_loadon_26V_25C` |
| Q1 | AONR62818 | Id peak | 47.8 A | 175 A | 27 | PASS | `H2_short_break_dead_low` |
| Q1 | AONR62818 | Tj rise (Zth est.) | 52.9 K | 90.0 K | 59 | PASS | `H2_short_break_dead_typ` |
| Q1 | AONR62818 | Vds max | 34.7 V | 80.0 V | 43 | PASS | `S1_hjc_-500V_loadoff_26V_25C` |
| Q1 | AONR62818 | Vgs max / min | 6.12 V | 20.0 V | 31 | PASS | `H4_out1_to_0V` |
| Q2 | AONR62818 | Id peak | 1.33e-09 A | 353 A | 0 | PASS | `S3_lamp_surge_OUT1-OUT2_+500V_on` |
| Q2 | AONR62818 | Tj rise (Zth est.) | 3.6e-10 K | 90.0 K | 0 | PASS | `S3_lamp_surge_OUT1-OUT2_+500V_on` |
| Q2 | AONR62818 | Vds max | 26.2 V | 80.0 V | 33 | PASS | `S3_lamp_surge_OUT1-OUT2_-500V_on` |
| Q2 | AONR62818 | Vgs max / min | 4.03 V | 20.0 V | 20 | PASS | `S3_lamp_surge_OUT1-OUT2_+500V_on` |
| Q6 | HL2310A | Id peak | 2.83 A | 22.6 A | 13 | PASS | `S2_data_surge_+1kV_tx` |
| Q6 | HL2310A | Tj rise (Zth est.) | 16.3 K | 90.0 K | 18 | PASS | `S2_data_surge_+1kV_tx` |
| Q6 | HL2310A | Vds max | 48.1 V | 60.0 V | 80 | PASS | `S2_data_surge_+1kV_idle` |
| Q6 | HL2310A | Vgs max / min | 6.65 V | 20.0 V | 33 | PASS | `E1_esd_DATA_+8kV` |
| R50 | 1M | Peak power | 0.00273 W | 0.06 W | 4 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| R50 | 1M | abs(V) max | 52.2 V | 50.0 V | 104 | FAIL | `S1_bus_surge_+500V_loadon_pes` |
| R51 | 100k | Peak power | 0.000182 W | 0.06 W | 0 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| R51 | 100k | abs(V) max | 4.26 V | 50.0 V | 9 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| U2 | TPS26600PWPR | IN-GND below 0 V | 53.0 V | 60.0 V | 88 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| U2 | TPS26600PWPR | IN-GND max | 55.9 V | 62.0 V | 90 | PASS | `S1_bus_surge_+500V_loadon_pes` |
| U2 | TPS26600PWPR | IN-OUT max | 36.6 V | 62.0 V | 59 | PASS | `P1_hot_plug_26V` |
| U2 | TPS26600PWPR | IN-OUT reverse | 78.5 V | 60.0 V | 131 | FAIL | `S1_bus_surge_-500V_loadoff_pes` |
| U2 | TPS26600PWPR | OUT-RTN below 0 V | 1.16e-06 V | 0.30 V | 0 | PASS | `H2_short_break_dead_high` |
| U2 | TPS26600PWPR | OUT-RTN max | 78.5 V | 62.0 V | 127 | FAIL | `S1_bus_surge_-500V_loadoff_pes` |
| U7 | LR8352A-T50 | VIN below 0 V | 0.00253 V | 0.30 V | 1 | PASS | `M1_reverse_polarity` |
| U7 | LR8352A-T50 | VIN max | 25.8 V | 50.0 V | 52 | PASS | `S1_bus_surge_-500V_loadoff_pes` |
| U8 | PY32F002BF15P6TR | Pin injection current max (normal) | 0.000254 A | 0.0003 A | 85 | EXC | `S2_data_surge_+1kV_tx` |
| U8 | PY32F002BF15P6TR | Pin injection current max (transient) | 0.00122 A | 0.003 A | 41 | EXC | `P1_hot_plug_26V` |
| U8 | PY32F002BF15P6TR | VDD max | 5.06 V | 6.00 V | 84 | PASS | `H1_short_lamp_terminals_high` |
| U9 | 0603L005/48AR | abs(V) max | 31.7 V | 48.0 V | 66 | PASS | `E1_esd_DATA_+8kV` |

## Runs

| Run | Description | Result |
| --- | --- | --- |
| `S1_bus_surge_+500V_loadon_typ` | Bus surge +500 V / 2 ohm line to line, outputs on, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_+500V_loadon_pes` | Bus surge +500 V / 2 ohm line to line, outputs on, TVS PES, bus 26 V | C19 fail, R50 fail, U2 fail, U2 marginal |
| `S1_bus_surge_+500V_loadoff_typ` | Bus surge +500 V / 2 ohm line to line, outputs off, TVS TYP, bus 24 V | pass |
| `S1_bus_surge_+500V_loadoff_pes` | Bus surge +500 V / 2 ohm line to line, outputs off, TVS PES, bus 26 V | C19 fail, R50 fail, U2 fail, U2 marginal |
| `S1_bus_surge_-500V_loadon_typ` | Bus surge -500 V / 2 ohm line to line, outputs on, TVS TYP, bus 24 V | U2 fail, U2 marginal |
| `S1_bus_surge_-500V_loadon_pes` | Bus surge -500 V / 2 ohm line to line, outputs on, TVS PES, bus 26 V | C19 fail, U2 fail |
| `S1_bus_surge_-500V_loadoff_typ` | Bus surge -500 V / 2 ohm line to line, outputs off, TVS TYP, bus 24 V | U2 fail, U2 marginal |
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
| `H2_short_break_dead_typ` | Double fault: hard short LED+ to OUT1 with comparators/break dead (gate held on), FET typ | F1 nominal melting I²t exceeded. Interruption unverified |
| `H2_short_break_dead_low` | Double fault: hard short LED+ to OUT1 with comparators/break dead (gate held on), FET low | F1 nominal melting I²t exceeded. Interruption unverified |
| `H2_short_break_dead_high` | Double fault: hard short LED+ to OUT1 with comparators/break dead (gate held on), FET high | F1 nominal melting I²t exceeded. Interruption unverified |
| `H3_ledplus_to_0V` | LED+ terminal shorted to bus 0 V (lamp disconnected) | F1 nominal melting I²t exceeded. Interruption unverified |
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
