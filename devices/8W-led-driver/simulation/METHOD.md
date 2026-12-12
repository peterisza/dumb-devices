# Simulation method (shared by all Dumb Devices boards)

See the device README for the model revision and results.

## What is simulated

Every circuit is generated directly from the device's KiCad schematic (`*.kicad_sch`) by `scripts/kisch.py`, which resolves wires, labels and power symbols into a netlist. Before simulating, that netlist is compared pin by pin with the PCB's IPC-D-356 netlist (`production/netlist.ipc`); the README states the result. Every resistor, capacitor, diode, TVS, fuse, PTC, transistor and IC on the bus side is in the simulation with its schematic value. The crystal, programming header and mounting holes are left out.

See the report for the simulator versions. The scripts use Python 3, NumPy and Matplotlib.

## Test list (harmonised: the same IDs on every board)

| ID | Test | Conditions |
| --- | --- | --- |
| S1 | Bus power surge | ±500 V, 2 Ω, 18 µF coupling capacitor, 1.5 mH decoupling. Each polarity and load state at 24 and 26 V, with the fitted D1 sample curves at 25 and 85 °C. Only D1 changes temperature. |
| S1ref | Earlier clamp estimates | The same pulse with TYP at 24 V or PES at 26 V, retained as sensitivity checks. |
| S2 | DATA surge | +/-1 kV, 42 ohm (40 ohm + 0.5 uF), DATA to 0 V; transmitter idle and on; TVS at maximum breakdown |
| S3 | Output-port surge | +/-500 V (irrigation: +/-1 kV), 42 ohm, on one output wire to 0 V; output on and off |
| E1 | ESD | IEC 61000-4-2 contact discharge, +/-4 kV and +/-8 kV, into every terminal type, return to bus 0 V (worst case for the board) |
| H | Output faults | hard shorts at the terminals and at the far end of the load cable, with the FET at typical, low-threshold and high-threshold corners; double faults with the fast protection disabled; output wires shorted to 0 V and to the bus 24 V terminal |
| M1 | Reverse polarity | bus 0 V on the 24 V terminal and +26 V on the 0 V terminal, steady state |
| M2 | DATA shorted to +24 V while transmitting | firmware releases the transmitter after 50 us (the design rule); PTC at its minimum (3.8 ohm) and maximum (30 ohm) resistance |
| M3 | 24 V and DATA wires swapped | steady state, 26 V supply |
| M4 | DATA and 0 V wires swapped | steady state, 26 V supply |
| P1 | Hot plug | onto a live 26 V bus through 1 m of cable, all parts starting unpowered, TVS at maximum breakdown |

Every run starts from a DC operating point with the board powered (except P1 and the unpowered parts of M tests), and the fault or surge is applied at 100 us. In S1 with the outputs on, the source and load establish the initial inductor current. Powered runs check the pre-event bus and logic rails within 0.6 V and 0.25 V of their targets.

Bus wiring in all tests: 26 V or 24 V supply with a 6 A current limit and 1000 uF output capacitance, 1 m of 3 x 1.5 mm2 cable (12 mOhm/m per wire, 0.65 uH/m loop, 100 pF/m DATA), and the bus controller's 20 mA pull-up on DATA (current source with a 515 ohm knee, from the project notes). In the cable fixtures, the 0 V conductor has its own series resistance and inductance. P1 switches all three conductors. The S1 generator and decoupling network share the board return.

## Generators

Run `python3 scripts/bench.py` to check both polarities at 1, 100 and 250 µs firing delays. The switch isolates the storage capacitor until firing. Earlier tests lost about 45% of the voltage during a 100 µs delay. The revised network also fits the pulse durations and damps current reversal through an ideal diode and 1.5 Ω resistor.

At 500 V the bare source gives 499.92 V open circuit and 250.11 A into a short. The front times, durations and 10.8% current undershoot satisfy the numerical waveform checks in [IEC 61000-4-5:2014](https://webstore.iec.ch/en/publication/61166), Table 2 and Figures 2–3. Coupling and load change the pulse at the device. These are simulations of differential surges. They do not establish conformity.

The TVS model extrapolates fixed slopes and omits transient self-heating. The higher clamp case is a sensitivity estimate. Capacitor checks flag excursions above rated voltage even for short pulses. Dielectric proof tests use separate conditions.

The ESD switch uses a 10 ps control ramp. The SMAJ26 model measures conduction through a series zero-volt probe and keeps junction capacitance in a parallel branch. This avoids a spurious reconstructed diode-current spike in the −8 kV DATA ESD run.

| Generator | Model | Check |
| --- | --- | --- |
| Surge, 2 ohm | 8 µF storage, 35 Ω shunt, 0.696 Ω series, 8.1 µH, 23 Ω and 31 nF at the output, reversal damping as above | bare voltage 1.22 / 50.14 µs, short current 7.95 / 20.18 µs, peak ratio 2.00 Ω |
| Surge, 42 ohm | same generator + 40 ohm + 0.5 uF | |
| ESD | 172 pF, 90 nH, 248 ohm | 3.9 A/kV peak, 0.7 ns rise, 2.0 A/kV at 30 ns, 1.0 A/kV at 60 ns into 2 ohm (standard: 3.75 / 2 / 1 A/kV) |

The reverse voltage check for the fitted [JSCJ 1N4148WS](https://file.thegioiic.com/upload/documents/1734592310_1N4148WS.pdf) uses its 100 V peak rating at 25 °C. This limit was also reapplied to the saved non-surge peaks.

## Part models (`models/`)

| Part | Model | Source of the numbers |
| --- | --- | --- |
| AONR62818 | ngspice VDMOS. Kp sets the saturation current at Vgs = 5 V (estimate: about 120 A), mtriode restores Rds(on) at 4.5 V. Corners: typical, low threshold (more current), high threshold | Rds(on), capacitances, thresholds from the datasheet / project notes |
| AON7264E | ngspice VDMOS fitted to the datasheet output and transfer curves (within about 8 %); corners shift the threshold by -0.4 / +0.6 V (VGS(th) 1.4 / 1.8 / 2.4 V) | AOS datasheet Rev 2.1 |
| HL2310A | ngspice VDMOS fitted to the datasheet transfer and output curves (within about 15 % for Vgs 2...3.5 V); corners shift the threshold by +/-0.55 V | Hongjiacheng datasheet Rev 2.1 |
| HL2309 (P-FET) | VDMOS | JLCPCB part data |
| TVS 5.0SMDJ28CA, SMAJ26CA, SMBJ26CA, SMBJ28CA | S1 uses the [8/20 µs D1 fits](short-pulse/README.md). TYP and PES use estimated breakdown voltages and fixed series resistances | datasheet VBR and VC |
| Diodes DSK110, 1N4148WS, SS14, SM4007, BZT52C9V1 | SPICE diode models | typical datasheet curves |
| TPS26600 eFuse | 18 W only. The external 1 MΩ / 100 kΩ divider and 100 pF filter drive a nominal 1.19 V rising / 1.10 V falling comparator with separate power-on reset. RTN follows negative IN instantaneously in this estimate, OVP 32.6 V, soft start 2.5 V/ms, current limit 12 / R_ILIM(k), fast trip at about 1.87 x I_LIM after 250 ns, 4 ms circuit breaker, reverse comparator 1.5 us, IMON 78.28 uA/A | TI SLVSDG2G, nominal timing values (the datasheet gives no maximums) |
| AT8236 | behavioural H-bridge: 0.1 ohm per switch saturating at about 12 A (estimate; the datasheet gives a 6 A peak rating and 7 A OCP), body diodes, current regulation at VREF / (10 x R_ISEN) with 25 us off time, OCP at 7 A after about 1 us, 3 ms retry, UVLO 4.7 V | AT8236 datasheet |
| TLP175A | LED + resistive output, 25 ohm (typ) / 50 ohm (max), 10 pF off | Toshiba datasheet |
| LR8352A-T50 LDO | behavioural regulator, 5.0 V, 4 uA quiescent, 100 mA current limit (until 20 Nov 2026: HT7150S-TD, 2.5 uA, 200 mA) | LR8352 datasheet Dec-2024 REV.A (50 V input) |
| LM393 | behavioural open-collector comparator with input substrate diodes | LM393 family |
| CA-IS3721 | input clamps and a driven output | project notes |
| PY32F002B | clamp diodes on every pin, driven pins through 40 ohm to at most VDD, pins released while the MCU is unpowered or in reset | estimate |
| Fuses | FUSEX uses cold resistance until its normalised I²t state exceeds 1. Its main conductance then decreases linearly with that state to zero at 1.2. The state decays with a 1 s time constant. Current can persist after the threshold crossing. | Littelfuse 452/454 and 466 tables. F2 is 0452002.MRL, 62.5 mΩ and 8.20 A²s |
| PTC 0603L005/48AR | fixed resistor (3.8 to 30 ohm); tripping is slower than every window simulated | project notes |
| MLCCs | DC-bias derating: 1 uF 0603 at 24 V = 0.35 uF, 1 uF 0805 = 0.5 uF, 10 uF 50 V 0805 at 24 V = 3.5 uF, 10 uF on 5 V = 6 uF; 5 mOhm ESR, 1 nH ESL | typical curves |

## How limits are judged (`scripts/checks.py`, ratings in `scripts/ratings.py`)

| Part | Checks |
| --- | --- |
| MOSFETs | Vds against the rating (above it: the VDS spike rating where the datasheet gives one, otherwise avalanche energy against EAS), Vgs within +/-20 V, peak drain current averaged over 100 ns (so nanosecond capacitive spikes are not counted) against IDM (a 10 us rating; shorter pulses are allowed more by equal I2t, at most 3 x IDM), junction rise from the power pulse with Zth = K x sqrt(t) fitted to each part's 10 us SOA line (AONR62818 K = 25 K/W/sqrt(s), estimate fitted to the SOA; AON7264E K = 92, matching its datasheet single-pulse power and ZthJC curves between 10 and 100 us (extrapolated below 10 us); HL2310A K = 134 from its datasheet 100 us SOA line, which is about 2 x more conservative than its Fig. 9 transient thermal impedance), case at 60 degC, limit 150 degC |
| Diodes | reverse voltage; forward peak against IFSM scaled to the pulse width by equal I2t (at most 10 x IFSM) |
| TVS | peak power against the 10/1000 us rating scaled by sqrt(1000 us / pulse width) |
| Capacitors | voltage against the rating written in the schematic value |
| Fuses | I2t in the window against the nominal melting I2t |
| TPS26600 | 18 W only. OUT relative to RTN must remain within −0.3 to 62 V. Check this separately from IN and IN−OUT. IN-OUT beyond -60 V but within -70 V is reported as MARGINAL (the -70 V figure is a 10 ms, 25 degC rating only) |
| AT8236 | VM <= 40 V, ISEN within -0.3...0.5 V, output peak <= 6 A |
| LM393 | input current below -0.3 V (<= 50 mA) and inputs <= 36 V |
| PY32F002B | VDD ≤ 6 V. The project limits peak injection per pin to 0.3 mA in sustained conditions and 3 mA during brief events. |

Checks named "below 0 V" or "reverse" report the magnitude of the negative voltage. Verdicts: PASS, FAIL, MARGINAL, AVALANCHE (above the voltage rating but within the avalanche energy rating), EXPECTED (the fuse exceeded its nominal melting I²t in a fault where that was anticipated), EXC (accepted exception), INFO (no rating to compare with).

## Bus TVS

The [R+O 5.0SMDJ28CA datasheet, revision 2.2](https://datasheet.lcsc.com/datasheet/pdf/ed3360aace4eaeedc72c81f1296b57e1.pdf?productCode=C42371727) specifies 45.4 V maximum at 110.1 A for 10/1000 µs. Figure 1 gives pulse power versus duration. It supplies no maximum 8/20 µs clamp voltage at the simulated current. The square-root power scaling in the results is a screening estimate. Use the manufacturer's curve and temperature derating when assessing pulse survival. Check clamp voltage separately.

## MCU pin injection

The limits are engineering assumptions. The manufacturer has not guaranteed these injection levels for the modeled pins. A passing current check alone cannot establish pin voltage compliance, correct operation during injection, or immunity to latch-up.

For surge, ESD, hot plug and burst tests where present, the 3 mA limit applies from stimulus onset through the end of the event window. The rest of the trace uses 0.3 mA. For a switched short (H or M2), the model allows 3 mA for the first 10 µs and checks the remaining fault at 0.3 mA. That interval is a modeling choice. Ordinary operation and static miswiring use 0.3 mA throughout the analysis window.

For each upper and lower pin clamp, the scripts subtract ngspice junction charging current (`capcur`) from terminal current (`id`) at every time sample, then take the largest forward conduction current. This preserves the modeled junction capacitance. The notes in `results.csv` also give the peak including charging, which may occur on another pin. A current above 1 µA within the project limit is marked EXC. Exceeding the applicable limit is a failure. Supply and other component checks remain independent.

## Not covered

- Radiated emissions and RF immunity. The separate [PWM](emc/README.md) and [DATA](emc/data/README.md) estimates cover conducted emissions.
- Extracted trace and via parasitics. Only lumped component and wiring models are included.
- Temperature dependence of parts, except through the FET threshold corners and the two D1 sample curves.
- Long-term effects: PTC trip cycles, fuse ageing, repeated surges.
- The USB side of the bus controller (isolated, not exposed to bus tests).
- Fuse arcing, clearing time and safe interruption. A nominal melting threshold crossing alone cannot establish isolation.
- Firmware behaviour beyond what each test states (the fast hardware paths are modelled; slow firmware reactions are not relied on).

## Earlier C17 latch study

The original filter sweep below is historical design evidence. The current H1/H2 cases use the selected 100 nF.

**C17 (NRST latch filter) must stay slow enough that the TIM1 break always wins.** In soft shorts (2...8 ohm) the break takes 5...10 us because of the R43 4.7 k / C18 1 nF sense filter. A C17 sweep with the HL2310A fitted to its datasheet (typical and low-threshold FET, hard and 2...8 ohm shorts, 25 and 85 degC):

| C17 | Q1 base, worst single fault | NRST, worst single fault | Q7 Tj rise in the double fault |
| --- | --- | --- | --- |
| 100 nF (selected) | 0.30 V | 5.0 V | 87 K |
| 47 nF | 0.44 V | 5.0 V | 62 K |
| 33 nF | 0.53 V | 4.99 V | 54 K |
| 22 nF | 0.68 V | 4.57 V | 46 K |
| 10 nF | 0.82 V | 0.44 V: the MCU resets | 43 K |

At 100 nF the break wins with a wide margin and the double fault stays inside the limit (87 K against 90 K, using the datasheet 100 µs SOA line).
