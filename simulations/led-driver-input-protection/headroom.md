# Supply voltage and DATA protection

Keep the published 20–26 V range while evaluating the existing 28 V input suppressor. There is little material cost in trying a 28 V DATA suppressor on the LED drivers. A higher continuous bus rating would also require checking the other devices, loads, tolerances and faults.

## Hongjiacheng short-pulse clamp measurements

Both boards use the [2 A Littelfuse 0452002.MRL](layout-review.md#new-f2-simulation) in this section. The 18 W simulation includes the 1 MΩ / 100 kΩ divider and 100 pF capacitor.

Hongjiacheng supplied clamp readings for the fitted 5.0SMDJ28CA (C42371727) at 175 A and 200 A. The workbook lists two readings per current and temperature. Its tester photos also give the reverse-direction readings. The data describe the tested samples and leave production spread, repeated-pulse endurance and the time-domain waveform uncharacterized. Manufacturer workbook, received 2026-12-11

| TVS temperature | Pulse peak | Normal-direction clamp | Reverse-direction clamp |
| --- | ---: | ---: | ---: |
| 25 °C | 175 A | 37.10 / 37.66 V | 36.51 / 37.04 V |
| 25 °C | 200 A | 37.73 / 37.73 V | 37.12 / 37.25 V |
| 85 °C | 175 A | 39.73 / 40.26 V | 39.50 / 39.41 V |
| 85 °C | 200 A | 40.14 / 39.79 V | 39.91 / 39.30 V |

Use the symmetric sample-based model for the fitted part. It keeps the prior estimated slope of 36.24 mΩ and the 4 nF capacitance. For each temperature it sets the knee to the largest value of `measured voltage − slope × pulse current` across the measured points. This gives 31.318 V at 25 °C and 33.918 V at 85 °C. These knees are fit parameters. The reported voltage spread at a given current prevents a reliable estimate of differential resistance from the two currents.

The focused ngspice reruns cover ±500 V, 2 Ω, 24 V and 26 V, with the lamp on and off on both boards. The positive surge draws up to 206.5 A through the clamp, slightly above the highest sampled current. Only the TVS curve changes between the 25 °C and 85 °C sample models. The following maxima are at 26 V, with the fitted 452 fuse. [All 80 runs with historical comparators](measured-clamp.csv)

| D1 model | 8 W peak \|VBUS\| | 18 W peak \|VBUS\| | 18 W peak OUT − IN | F2 I²t, 8 W / 18 W |
| --- | ---: | ---: | ---: | ---: |
| Historical higher-clamp | 55.73 V | 55.88 V | 78.51 V | 0.443 / 0.422 A²s |
| Prior short-pulse estimate | 41.79 V | 41.82 V | 66.31 V | 0.475 / 0.456 A²s |
| Manufacturer samples, 25 °C | 38.77 V | 38.80 V | 63.29 V | 0.484 / 0.467 A²s |
| Manufacturer samples, 85 °C | 41.32 V | 41.35 V | 65.84 V | 0.477 / 0.458 A²s |

The 50 V input capacitors remain below rating with the two sample fits. The highest single-pulse F2 demand reaches 5.90% of the 452's nominal 8.20 A²s. Repetitive endurance needs qualification. Both reverse differentials meet the project's 70 V comparison. [TI](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=6) specifies the ±70 V transient allowance for 10 ms at 25 °C. The 85 °C TVS result exceeds the 60 V reverse rating across temperature. With ideal tracking of negative IN the simulated [OUT−RTN](uvlo-surge.md) also reaches 63.29 / 65.84 V, above 62 V in both cases. The separate [LED+ short](../../devices/18W-led-driver/simulation/input-fault/README.md) discharges C2 through F1 and requires its own interruption assessment.

Run `python3 simulations/led-driver-input-protection/measured_clamp.py` from the repository with ngspice 47. The script reuses the saved S1 netlists, runs in temporary directories, and checks that VBUS has reached its setpoint before the pulse. The current powered fixtures let the source establish the bus and lamp rails in both load states. Use `--out` to write the resulting CSV elsewhere. [Runner](measured_clamp.py)

For public simulation summaries, the room-temperature result is stated at 25 °C and the 85 °C TVS sweep is kept as a design sensitivity check. IEC 61000-4-5 §§8.2–8.3 specify permitted laboratory conditions and representative equipment operation. IEC 63044-5-1 §§6.1 and 6.2.4 apply the relevant product operating conditions or the main functional mode. The simulated 24 V and 26 V supplies cover nominal and maximum bus voltage. [IEC 61000-4-5](https://www.itu.int/en/ITU-D/Technology/Documents/Events2016/CI_Training_ARB_Tunis_April16/Session8/IEC_61000-4-5_2014.pdf#page=36) · [IEC 63044-5-1](https://webstore.iec.ch/en/publication/31261)

## Controller voltage drop

The [test controller circuit](reference/netlist/H1_DATA1_to_0V.cir) feeds both pull-ups through F1 and the D7 Schottky. On DATA1, R16 (33 Ω), Q3 and five 100 Ω resistors are in series. Q5 limits current at roughly 19 mA. In the idle state Q3 saturates and the actual line load determines most of the voltage drop. D10 belongs to the transmit pull-down. The controller already uses SMBJ28CA on both DATA connectors, with miswiring given as the reason.

| DC supply | One receiver | Ten receivers | Thirty receivers |
|---|---:|---:|---:|
| 24 V | 23.55 V | 22.86 V | 21.50 V |
| 26 V | 25.53 V | 24.76 V | 23.26 V |
| 27 V | 26.52 V | 25.72 V | 24.13 V |
| 28 V | 27.51 V | 26.67 V | 25.01 V |

[Idle results](idle.csv) use the controller netlist at room temperature with DATA2 unloaded externally. Each added receiver has the LED driver's 120 kΩ / 51 kΩ divider and a modelled clamp to 5 V. Wiring drops, external transmitter leakage and external TVS leakage are omitted. These are estimates of the lightly loaded high level. At 28 V with one receiver, D7 drops 0.24 V, R16 drops 0.05 V, Q3 drops about 4 mV and the resistor bank drops 0.19 V.

A direct supply-to-DATA short bypasses the pull-up. On the LED drivers, D4 connects straight to the terminal ahead of the transmit PTC. GOODWORK specifies leakage at 26 V on SMAJ26CA and a minimum 28.9 V breakdown at 1 mA at room temperature. A 27–28 V bias can therefore sit above the specified standoff even when avalanche current is small. Temperature, ripple and the number of parallel clamps matter. The transmitter also has a separate fault-current exposure if it drives low.

## Low-cost DATA alternative

JLCPCB listed GOODWORK [SMAJ26CA](https://jlcpcb.com/partdetail/GOODWORK-SMAJ26CA/C908826) at $0.0320 and [SMAJ28CA](https://jlcpcb.com/partdetail/GOODWORK-SMAJ28CA/C908827) at $0.0335 in the initial price tier. Both use SMA and appeared as Extended. The latter showed 167,633 for preorder. Check actual allocation and feeder charges at assembly. These figures are a December 2026 snapshot.

The LED driver input MLCCs are on the power rail behind F2. D1 protects that rail. DATA reaches C21 through 120 kΩ. Changing D4 leaves D1 and its supply-surge voltage unchanged. The 8 W board uses the same SMA part again at D5, where a resistive load can pull the off-state output to the supply. Changing both together keeps a single assembly line item. The AC valve board needs a separate review because its D3 is an SMBJ26CA on the DC supply itself.

## What the surge simulations can establish

[Port results](headroom.csv) compare the existing circuit with different assumed breakdown voltages. The project26 model uses the original high corner. Shift28 adds 2.6 V. Upper26 and upper28 set the approximate 1 mA breakdown to the GOODWORK maxima of 33.2 and 35.8 V. All four retain the project's two 0.535 Ω junction series resistances and 0.5 nF. The short-pulse resistance is uncertain. The word “upper” refers only to the breakdown setting. These runs isolate its effect and cannot bound the actual surge peaks.

At 26 V supply and 6 Ω PTC, the ±1 kV / 42 Ω DATA tests give 49.7 V and 52.0 V peak across the 60 V Q6 for upper26 and upper28 respectively on both boards. The 8 W ±500 V / 42 Ω lamp test gives 42.0 V and 44.3 V across Q7. Each test changes just the suppressor on the port under test. The script also checks 24 V and 28 V supplies. The transient decks use the standard simplified bus pull-up. The detailed controller model is used only for the idle table.

The transmitter state matters. With Q6 on, more surge current flows in the PTC. The table shows separate peaks across both LED drivers at 26 V supply with the two upper breakdown settings.

| Stress in the ±1 kV DATA test | SMAJ26CA model | SMAJ28CA model |
|---|---:|---:|
| Q6 drain voltage, highest across PTC cases | 49.77 V | 52.03 V |
| Voltage across a 6 Ω PTC | 44.89 V | 47.00 V |
| Voltage across a 30 Ω PTC | 51.92 V | 54.36 V |
| Q6 peak current with a 3.8 Ω PTC | 10.76 A | 11.27 A |

The [LUTE PTC](https://datasheet.lcsc.com/datasheet/pdf/50aed8dbcd20cb8ea2a3ef38feb439bc.pdf) specifies 48 V DC, 3.8 Ω minimum and 30 Ω R1max. The brief excursions at 30 Ω need pulse evidence. Check [Q6](https://datasheet.lcsc.com/datasheet/pdf/eca34b7540b34f6806549376e81030dc.pdf?productCode=C7420347) against its pulse duration and safe operating area at the low resistance end. The PTC is modelled as a fixed resistor over each event. Neither variant has a demonstrated worst-case pass from this comparison.

## Transmitter correction and the supply-to-DATA fault

The existing S2 transmit and M2 netlists on both drivers hold TX_OFF low through 40 Ω while TX_INV goes high. The 1 kΩ gate discharge path overrides the 10 kΩ drive. In the original 24 V M2 report Q6 stays off and the reported drain current is essentially zero. The [8 W firmware](../../devices/8W-led-driver/firmware/src/main.cpp) and [18 W firmware](../../devices/18W-led-driver/firmware/src/bus.cpp) actually release the open-drain TX_OFF pin while pulling DATA low.

This study models that release and checks Q6 gate voltage and the initial DATA level. With the fitted parts, correcting the pin drive gives no failed or marginal rows in the original 24 V S2 and M2 checks. The expanded PTC sweep above goes beyond those cases. The study leaves the device generators and published results unchanged.

In M2, with 3.8 Ω and the original 50 µs release assumption, Q6 carries 5.86 A at 24 V, 6.35 A at 26 V, 6.60 A at 27 V and 6.85 A at 28 V. Both TVS choices give essentially the same current. The [bus firmware](../../shared/firmware/ddbus/src/phy.cpp) releases the drive on a tick that reads high while driving low. The default tick interval is 50 µs. Verify actual release latency including receiver filtering, tick phase and retries. The simulated fault assumes timely release and does not test indefinite drive, repeated heating or TVS leakage above standoff.

## Historical 18 W power input comparison

[Negative bus results](negative-bus.csv) use the corrected −500 V / 2 Ω generator, Walter F2, load off and the existing eFuse model. While the output reservoir stays charged, the negative input adds to the voltage across the [TPS26600](https://www.ti.com/lit/ds/symlink/tps2660.pdf). TI lists ±70 V for a 10 ms transient at 25 °C as an absolute maximum. Leave margin for temperature, component spread and measurement error.

| Supply | Largest negative IN magnitude at that limit | Modelled peak OUT − IN, nominal / high D1 model |
|---|---:|---:|
| 24 V | 46.19 V | 69.01 / 77.15 V |
| 26 V | 44.18 V | 70.94 / 79.04 V |
| 27 V | 43.18 V | 71.91 / 79.98 V |
| 28 V | 42.19 V | 72.87 / 80.93 V |

The fitted 5.0SMDJ28CA datasheet specifies 45.4 V at 110.1 A on 10/1000 µs. The negative test current peaks around 175 A on a much shorter pulse. With a hypothetical 40 mΩ total series resistance and the high breakdown setting, the old model gives 68.23 V across the eFuse at 26 V and 70.18 V at 28 V. The sample-based model above covers the specified supply range. [5.0SMDJ28CA datasheet](https://datasheet.lcsc.com/datasheet/pdf/ed3360aace4eaeedc72c81f1296b57e1.pdf?productCode=C42371727)

Measure the differential at the eFuse pins, the input capacitor voltage and D1 current during both polarities. Start with the fitted part at 26 V. Include hot parts, several samples and repeat pulses before deciding on margin. The 50 V capacitor limit and fuse interruption capability remain independent checks.

## Reproduction

The archived DATA and Walter comparisons predate the revised input stage and cable model. Replaying a historical comparison with the current fixtures can change the results. Run `python3 headroom.py` with NumPy and ngspice after generating the device simulation netlists. It uses the controller H1 deck, LED driver S2, S3 and M2 decks, and the [18 W S1 comparison](../../devices/18W-led-driver/simulation/scripts/compare_clamp.py). Run `python3 check_tx.py` with the normal device simulation dependencies to repeat the original 24 V stress checks with corrected TX_OFF. The [8 W](tx-8w.csv) and [18 W](tx-18w.csv) extracts include all Q6 rows and any failed or marginal checks. Both scripts run modified decks in temporary directories and write their results here.

## What the Hongjiacheng curves tell us

Run `python3 pulse_curve.py` to reproduce the [single-pulse comparison](pulse-curve.csv) for D1 on the 18 W board at 26 V. Figures 1–3 of the [5.0SMDJ revision 2.2 sheet](https://datasheet.lcsc.com/lcsc/2410291540_hongjiacheng-5-0SMDJ28CA_C42371727.pdf) give an approximate power envelope. From the start of the simulated pulse to half current on the tail is about 16 µs. The positive pulse gives the highest power and the negative pulse gives the largest eFuse differential.

| Illustrative ambient | Highest simulated D1 power | Approximate curve at that duration |
|---|---:|---:|
| 25 °C | 11.3 kW | 20 kW |
| 60 °C | 11.5 kW | 15 kW |
| 85 °C | 11.7 kW | 11 kW |

These are sensitivity estimates. The calculation interpolates Figure 1 on log axes, applies Figure 2 and shifts breakdown using the stated typical maximum coefficient of 0.1%/°C. It keeps the high model's assumed 104 mΩ total series resistance and all other circuit temperatures fixed. The sheet specifies a single pulse and 8 × 8 mm copper at each terminal. Pulse shape, mounting, heating and repeated shots need separate checks. The near crossing at 85 °C illustrates sensitivity to temperature. It is too close to infer an exact failure temperature.

Figure 4 suggests roughly 2 nF at zero bias for the bidirectional device. Changing the model from 4 to 2 nF moves the calculated peak eFuse differential by less than 0.01 V. Figure 6 covers forward conduction in unidirectional parts only.

The former short-pulse design target was −44.18 V at IN with OUT at 25.82 V and the 25 °C transient limit of 70 V. Starting at 34.4 V breakdown, the available rise was 9.78 V, equivalent to about 56 mΩ averaged over 175 A before allowing for layout or tolerances. The manufacturer has since supplied the short-pulse sample data above. [TI ratings](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=6)

## Historical short-pulse estimate from a comparable part

[ST SMC50J28CA, Table 2](https://www.st.com/resource/en/datasheet/smc50j28ca.pdf) is a close comparison. Both are bidirectional 28 V, 5 kW SMC suppressors with a 45.4 V maximum clamp at about 110 A on 10/1000 µs. ST gives 100.9 mΩ for that pulse and 36.6 mΩ for 8/20 µs. ST's [AN316](https://www.st.com/resource/en/application_note/an316-tvs-clamping-protection-mode-stmicroelectronics.pdf) uses a linear clamp estimate from breakdown and pulse-specific resistance.

For Hongjiacheng, the long-pulse chord is (45.4 − 34.4) / 110.1 = 99.9 mΩ. Applying ST's ratio gives **36.2 mΩ**. This is a hypothesis. Manufacturers can publish the same standard voltage table for different dies. ST's short-pulse rating corresponds to about 40 kW at 675 A, whereas Hongjiacheng's graph suggests about 19 kW at 20 µs. That difference cannot be converted into a resistance ratio.

Run `python3 short_pulse.py` for the [comparison](short-pulse.csv). These are the largest peaks in the 18 W simulations with the fitted fuse, 26 V bus, both load states and both polarities. Positive input and reverse eFuse peaks occur on different shots. The comparison uses linear clamps, 4 nF, the model's existing wiring and no extra local package or trace inductance. It represents the actual pulse with an 8/20 clamp characteristic. In the warm runs only the clamp law changes, scaling both intercept and slope with temperature as in ST's table. Applying 0.1%/°C to the full Hongjiacheng clamp is an assumption.

| Clamp at 25 °C | Positive input, 25 °C | Peak OUT − IN, 25 °C | Peak OUT − IN, 60 °C |
|---|---:|---:|---:|
| ST 5 kW, 36.6 mΩ | 41.93 V | 66.65 V | 68.02 V |
| ST 3 kW [SMC30J28CA](https://www.st.com/resource/en/datasheet/smc30j28ca.pdf), 41.4 mΩ | 42.91 V | 67.49 V | 68.89 V |
| Hongjiacheng estimated, 36.2 mΩ | 41.96 V | 66.69 V | 68.09 V |
| Hongjiacheng hypothetical, 45 mΩ | 43.74 V | 68.22 V | 69.66 V |
| Hongjiacheng hypothetical, 55 mΩ | 45.77 V | 69.95 V | 71.44 V |
| Hongjiacheng hypothetical, 60 mΩ | 46.77 V | 70.80 V | 72.33 V |

The estimated case gives 41.93 V positive input on the 8 W driver. The TPS26600 70 V transient absolute maximum is specified at 25 °C. The warmer values show sensitivity only. These comparisons leave the published test verdicts unchanged.

### Measurements before a full surge test

1. On loose samples at room temperature, use an isolated current-limited supply and 10 kΩ in series. Start at zero, adjust to 1.00 mA (10.0 V across the resistor), and measure directly across D1. A 48 V supply with adjustable output gives enough compliance. Reverse the loose device and repeat. Record the spread and temperature. Never apply that supply to the driver.
2. If a suitable pulsed source is available, compare the fitted part with an ST reference in the same fixture. Try widely spaced 10–20 µs single pulses at several measured currents such as 5, 10 and 20 A. Stay within the source and fixture pulse ratings. Measure voltage at the diode pads with separate sense connections and current simultaneously. Compare the voltage at the same elapsed time on the flat portion of each pulse. Record overshoot separately. Use a rated differential probe for floating measurements and leave protective earth connected.
3. Compare each part's rise above its own measured breakdown and the slope between current points. From 5 to 20 A, 36 and 55 mΩ would give rises of 0.54 and 0.83 V in a linear model. The difference is small. Fixture resistance, ringing, timing and measurement resolution matter. Low-current nonlinearity and pulse heating make a direct extrapolation uncertain.
4. A calibrated pulse fixture capable of the relevant current can characterize a loose diode without applying 500 V to it. For the assembled board, measure OUT − IN directly at the pins on the negative surge and check the input rail on the positive surge. Include both load states, repeated shots, temperature and sample variation. At room temperature, a negative clamp close to 44 V already leaves almost no eFuse margin.
