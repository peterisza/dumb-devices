# Isolated 0–10 V output simulation study

The study covers the uncalibrated 3.3 V concept for low-cost, low-volume production. It uses a common 12-bit PWM scale across units and a 19.2–28.8 V DC field supply. The temperature sweep spans −40 to +85 °C. These are study conditions for the isolated field circuit. The board layout, installation and product EMC test levels still need to be established. [Source documents and model downloads](datasheets/sources.md)

For the ±100 mV target, the recommended direction is the **3.3 V reference and the separate 5 V analog switch**, with the split field-input filter described below. The switch leaves more margin for reference transient and isolator variation. The remaining production decisions are the supply protection parts, physical routing, allowable receiver capacitance and permissible output during fault recovery.

## Circuit evaluated

| Section | Model configuration |
|---|---|
| Field input | 30 V bidirectional PAKER 5.0SMDJ30CA, series protection impedance, DSK110, 100 Ω and at least 5 µF effective bulk plus local bypass. Differential transient runs vary trace and capacitor inductance. |
| Reference and isolation | LR8352A-T50 generates 5 V for the LHR4033DFGR. The LHR4033DFGR powers CA-IS3721CLS side B in the direct-drive version. Side B powers its reverse-channel status input and drives the PWM filter. The comparison powers the isolator and UMW SN74LVC1G3157 from 5 V. The switch selects the reference or field return. |
| Conversion | 24 MHz / 4096 = 5.859 kHz, two unbuffered 10 kΩ / 220 nF sections, LM358BAIDR and 21 kΩ / 10 kΩ gain pair. Gain is ×3.1, so continuous high gives 10.23 V nominal and a 10 V command uses about 97.75% duty. |
| Feedback and output | Feedback from the terminal after 1N4148WS and two 1.5 kΩ / 1 W series resistors. Low-leakage silicon negative clamp at the divider tap. A 22 kΩ input resistor limits negative injection. A 10 nF local feedback capacitor and a candidate 3.3 kΩ series resistor connect the raw driver to the inverting input. The output has a 30 V bidirectional PAKER SMBJ30CA and 100 nF rated 100 V. |
| Load | Passive 10 kΩ or higher. Dynamics include lumped receiver capacitance and a 30 m cable represented as four RLC sections. |

The screening files describe the individual model choices. The direct and switched versions share the gain, filter and output stage. The switched comparison estimates its separate reference loading using the same output-stage accuracy budget.

## Accuracy, temperature and ripple

| Case | Largest modeled settled error including filter ripple |
|---|---:|
| Direct drive, 10/25 ppm/°C gain resistors, typical family reference response and 0.1 µA clamp leakage | **90.1 mV** |
| Direct drive, both gain resistors at 10 ppm/°C, same reference and leakage assumptions | **84.0 mV** |
| Direct drive, 10/25 ppm/°C gain resistors, higher 20 Ω / 200 µs recovery sensitivity and 3 mA load step | **119.9 mV** |
| 5 V switch, 10/25 ppm/°C gain resistors, 20 Ω / 200 µs recovery and 0.33 mA step | **87.3 mV** |
| 5 V switch, both gain resistors at 10 ppm/°C, same recovery assumption | **81.1 mV** |

- These results include a common firmware scale, timer quantization, source/sink mismatch, component and temperature corners, amplifier offset and bias, and a conservative extrapolation of the TI common-mode rejection limit. Values for load response, leakage and the applicable isolator output resistance remain model inputs. The largest estimated PWM ripple in these rows was about **5.4 mV peak to peak** at minimum effective filter capacitance.
- The reference datasheet shows typical load steps on a **2.5 V** part with 1 µF. The smooth parts of the traces suggest roughly 5–7 Ω of effective transient output impedance, recovering on a roughly 200 µs scale. The simulation includes opposite-edge overlap at the 171 µs PWM period and brackets larger responses. It treats the sub-edge voltage excursions separately from the sustained average of the high pulse.
- Leakage at the divider tap costs **21 mV per µA** at the terminal. The PANJIT BAS116/BAV199 family specifies **80 nA per diode at 75 V and 150 °C**. One junction of BAV199 C313131 is a stocked candidate. Include board leakage in the budget. The direct-drive 1 µA leakage sensitivity also exceeded the target. PANJIT datasheet · [JLCPCB listing](https://jlcpcb.com/parts/2nd/Diodes/Switching_Diodes_2952?Manufacturer=PANJIT+International)
- The two-section periodic solver was cross-checked against an independent ngspice ladder with 1.654 V mean and 0.617 mV peak-to-peak ripple at the filter output. This cross-check verifies the filter calculation for the imposed waveform.

[Accuracy summary](normal-summary.csv) · [All normal corners](normal-corners.csv) · [Reference recovery sensitivity](normal-reference-response.csv) · [Edge waveform sensitivity](normal-waveforms.csv) · [Source plots and ratings](datasheets/sources.md)

## Loop and continuous faults

- The small-signal model varied driver output and diode incremental resistances, load capacitance, op-amp input capacitance, bandwidth and second pole. There was one modeled unity crossing in each of 1,944 cases. Minimum modeled margin was **41° with 10 nF alone** and **32° with 3.3 kΩ in series**. These margins are sensitivity estimates. The capacitor creates a path around the 22 kΩ input limiter during fast transients, so the resistor's effect on both stability and surge current matters.
- With up to 1 µF of additional receiver capacitance, the modeled 10 V step reached 9.9 V within roughly **29 ms** and reached 0.1 V on the falling edge within **41 ms**. At 4.7 µF additional capacitance the model overshot by about **0.30 V** and took about **169 ms** to fall below 0.1 V. The load capacitance should be part of the output specification.
- At minimum field voltage with a 10 kΩ load, the modeled amplifier had **about 3 V** of positive-rail headroom at the raw output pin before its internal swing allowance. A sustained −28.8 V output miswire drove about **17.4 mA** through the two series resistors, or **0.46 W each**. The grounded-output short drew up to **8.3 mA**. Allow for resistor derating at enclosure temperature and the amplifier's package power during these faults.
- In the fault-release model at 28.8 V, the 10 V command recovered from a ground short through a **15.2 V peak**. Release from the −28.8 V miswire at a zero command produced a positive peak of **11.0 V**. The modeled output was near its command at 20 ms. The precise excursions depend on saturation and overload recovery. They warrant a receiver transient check if immediate recovery within 0–10 V is a requirement.
- The hot-plug model with 1 m and 30 m supply cables produced up to **37.8 V at the input connector** and **27.9 V on the protected rail** with the candidate 100 nF port capacitor. The command path uses a supply-dependent gate. Isolator and reference start-up timing are separate model inputs.
- A short after the 100 Ω feed dissipates roughly **3.7–8.3 W** in that resistor before protection opens. The connector protection and the filtered branch need separate current coordination. A fuse sized around the connector TVS surge current may carry the 100 Ω branch fault indefinitely.

[Loop margin cases](loop-stability.csv) · [Command step cases](loop-step-screen.csv) · [DC fault cases](loop-dc-screen.csv) · [Fault-release cases](loop-release-screen.csv) · [Hot plug](loop-power-screen.csv)

The original TI PSpice library ran in LTspice 17.2.4. At 25 °C the four DC operating points at 5 V and 10 V, 19.2 V and 28.8 V field supply, were within **0.6 mV of the command** with an ideal PWM average. This isolates the nominal amplifier/feedback contribution. At 19.2 V and 10 V, TI's model put the raw output at **14.57 V** and its supply at **18.20 V**. [TI model DC results](loop-dc-ti.csv)

With the same TI model, dual-injection return-ratio analysis converged at **1, 5 and 10 V** in 48 load and cable combinations at 24 V, 25 °C. Each converged case had one downward unity crossing with **45.7–49.8° phase margin** using the 3.3 kΩ compensation resistor. The 16 attempts at 0.1 V timed out in the DC operating-point solve. Those near-zero cases and recovery after the blocking diode opens remain less certain. [TI model AC results](vendor-ac.csv)

The TI model also checked 5 V → 10 V → 5 V steps at 19.2 V field supply. With 200 nF or 1 µF receiver capacitance, both edges entered the ±100 mV band in about **24 ms** and the rising edge stayed below 10 V. With 4.7 µF and 30 m of cable, the output peaked at **10.29 V** and its mean was **4.06 V** in the last 3 ms of the 40 ms falling-edge window. Both op-amp models therefore identify large receiver capacitance as a limitation. [TI model step results](loop-step-ti.csv)

## Surge, contact ESD and fast transients

The 448 surge cases in the CSVs were rerun on 6 December 2026 with the corrected generator. The original field study fired after 10 µs, so the earlier source lost about 6% of its voltage. These cases cover the study circuits described below. The later component and output-stage variants have different schematics.

These are differential injections between the pin under test and `0V_ISO`. The table uses the 19.2–28.8 V range and unpowered cases. The CSVs also include a 30 V margin point, 0 V and 10 V commands, and multiple estimated parasitic corners. The tests use the shared approximate IEC generators. [IEC surge method](https://webstore.iec.ch/en/publication/61166) · [IEC ESD method](https://webstore.iec.ch/en/publication/68954)

| Injection | Result |
|---|---|
| `24V_ISO`, ±500 V at 2 Ω | With the revised supply filter below, the analog rail peaked at **35.63 V**, below the op-amp's 36 V operating maximum. The connector TVS saw **192 A, 12.0 kW peak and 0.25 J** in the highest-stress corners. Compare the selected TVS's short-pulse curve at enclosure temperature and its required pad area. The input protection path saw **0.402 A²s**. Coordinate it with the minimum melting integral, pulse derating and branch fault clearing. |
| `OUTPUT`, ±500 V and ±1 kV at 42 Ω | The ±1 kV cases reached about **±60 V at the terminal**. Peak modeled current into the amplifier's lower input clamp was **2.02 mA with 10 nF alone** and **0.993 mA with 3.3 kΩ in series**. TI calls for at most 1 mA when the input falls more than 0.3 V below its negative supply and leaves output phase undefined there. The 100 V output-capacitor rating provides margin over the simulated surge voltage. |
| `24V_ISO`, ±4 / ±8 kV contact ESD | In the original circuit the supply reached **−10.2 to +38.8 V** across the rated scenarios. The DSK110 entered modeled avalanche. The revised filter kept the rail at about **−0.19 to +28.70 V** across the same simulated corners. Board inductance and actual component pulse behavior still determine this result. |
| `OUTPUT`, ±4 / ±8 kV contact ESD | The compensation resistor limited modeled input injection. The worst capacitor-body voltage magnitude was **45 V**. High-inductance cases predicted connector peaks of hundreds of volts for nanoseconds. The connector pad, the TVS return and the capacitor's actual current loop determine these peaks. |
| Fast transient sensitivity, supply ±1 kV and output ±0.5 kV | A single approximate 5/50 ns pulse through 50 Ω was injected directly at the pins. The revised supply filter kept the modeled rail between about **−0.01 and +27.93 V**. The output pulse reached about **−21 / +31 V** at the terminal. The test screens single-pulse electrical stress. EFT burst timing, repeated-pulse upset and coupling-clamp installation remain outside this model. |

### Supply filter that improved ESD

After the connector fuse and primary TVS, use a short-return **100 nF effective port bypass**, then **33 Ω → DSK110 → 67 Ω → VANA**. Put **100 nF on the diode anode**, **10 nF on its cathode**, and **at least 5 µF effective plus 100 nF at VANA**. Add a DSK110 with anode at `0V_ISO` and cathode at VANA to limit negative excursions. The successful cases assume **0.6 nH for the port bypass return** and **0.3 nH for the reverse clamp return**. The 33 Ω resistor saw a simulated peak near **70 V**. The actual footprints, resistor pulse voltage and return routing are part of the protection design.

The split filter improves the voltage seen by the amplifier and reverse diode. The primary TVS still needs verification against the actual temperature, pulse shape and pad area. The connector fuse and the 100 Ω branch still need coordinated part selection.

[Immunity results by configuration and corner](immunity-summary.csv)

### Updated field-input parts

The A4 schematic uses Liown 5.0SMDJ30CA at D100 and Liown SMBJ30CA at D105. It uses two 33 Ω parts in series after D101 and reuses the 100 nF, 100 V Samsung C28233 at C118. The linked CSVs above describe the original study configuration.

**Historical result.** This separate screen predates the generator correction. Its exact circuit and temperature sweep are absent from the rerun scripts, so the surge figures below are unverified.

The follow-up screen used 25 mΩ for F100, 5 Ω and 2 nH for F101, 33 Ω + 66 Ω in the filter, and 30–100 nF effective at C118. At the rated field voltages and with the supply off, the ±500 V, 2 Ω cases peaked at about **35.40 V** on VANA with the 25 °C TVS model. D100 saw about **11.6 kW** peak. A sensitivity case that raised the TVS breakdown knee by 2.2 V at 85 °C reached **37.25 V** with 5 µF effective on VANA and **34.60 V** with 10 µF. The 10 µF target needs a real capacitor that retains the capacitance and low impedance assumed by the model. The Liown D100 pulse ratings use 8 × 8 mm copper pads per terminal. [Liown D100 datasheet](https://datasheet.lcsc.com/datasheet/pdf/bb80c1639cb712ddd4de4be2dd3726b2.pdf?productCode=C2990403)

## 5 mA output stage with foldback current limiting

At 10 V into 2 kΩ the existing 31 kΩ feedback divider raises the driver current to 5.32 mA. The 3 kΩ series pair would drop 16 V. Reducing the pair to 820 Ω gives enough headroom to consider direct drive, but an unpowered −28.8 V miswire would dissipate about 0.95 W in the resistor from current through the lower output clamp and blocking diode. Treat continuous −28.8 V as a design stress. A ground short, +28.8 V backdrive and pulsed negative transients are separate cases.

Use the LM358BA to drive a 240 V SOT-23 NMOS source follower through 47 kΩ. Connect the drain to `VANA_ISO` and put 270 Ω between the source and the protected drive node. An MMBT5551 senses the resistor and pulls the MOSFET gate down. Its emitter is at the protected drive node, collector at the gate and base between 3.3 kΩ from the MOSFET source and 27 kΩ to `0V_ISO`. A 10 V zener from source to gate limits gate-source excursions, with cathode at the gate. The divider allows more current at higher output voltages and eventually turns off the MOSFET when the terminal is forced negative. [BSS131 example datasheet](https://www.infineon.com/assets/row/public/documents/24/49/infineon-bss131-ds-en.pdf)

From the protected drive node, connect a BAS21A junction and a 100 Ω pulse-rated 1206 resistor in series to `OUTPUT`. The junction faces the terminal in the forward direction. Use the other junction of the common-anode BAS21A to clamp reverse base-emitter voltage on the MMBT5551. Fit 10 nF from the diode–resistor junction to `0V_ISO`. Keep the 30 V bidirectional TVS and 100 nF at the connector and sense after the series components. [JSCJ BAS21A](https://www.lcsc.com/product-detail/C68964.html) · [Uni-Royal AS-series pulse resistor](https://www.uni-royal.cn/en/images/userfile/file/17682847668959b504cb166913.pdf)

The behavioral DC screen reached 10 V into 2 kΩ at a 17.42 V analog rail and required up to 15.63 V at the amplifier output. At a 28.8 V analog rail and 10 V command, a grounded output drew 3.1–4.2 mA. The largest modeled pass-device dissipation was 135 mW with the output held at +7 V. Under −28.8 V backdrive the pass transistor switched off, with residual current through the drive and sense networks and up to 65 mW in the 47 kΩ resistor. The series diode blocked backdrive into the driver at +28.8 V in both supply states. The foldback parts replace the large resistors with smaller packages and increase component count.

Recovery from removing a negative fault with a 10 V command depends on compensation. In an illustrative MOSFET model, reducing the local feedback capacitor from 10 nF to 47 pF reduced the maximum peak from about 22 V to about 13 V. The test swept −40, 25 and 85 °C, 2 kΩ and 100 kΩ loads, zero or 1 µF additional capacitance, and 17.35 V and 28.1 V analog rails. Verify loop margin before selecting compensation or setting a maximum recovery voltage.

The following surge estimate predates the generator correction and remains unverified. The differential screen with the dual diode and both output capacitors put about 80 V across the pass device at ±1 kV through 42 Ω. The ±8 kV contact ESD model put up to about 370 V across the 100 Ω resistor for a short pulse. This is a layout-sensitive stress on the resistor. Select the exact pulse-rated part and establish margin with the designed layout. Check cold MOSFET gate-drive headroom, thermal and linear safe operating area, the new compensation and the complete ±100 mV budget before adopting the circuit in KiCad.

## 5 mA output stage with passive protection

For the three field terminals and one 19.2–28.8 V supply, design for all six wire permutations, a short to field common, and positive 28.8 V backdrive with field power on or off. A wire permutation can put supply positive on `0V_ISO` and supply negative on `OUTPUT`. `24V_ISO` then receives the passive actuator wire and cannot power the amplifier. A separately powered source that holds `OUTPUT` negative while `24V_ISO` is correctly powered is a separate fault. In the direct-drive model, forcing −28.8 V under those conditions dissipated about 0.75 W in the LM358BA. Use the foldback stage if survival of that fault is required.

Use the LM358BA to drive `OUTPUT` through a series blocking diode and one 820 Ω, 2 W pulse resistor. Sense after the resistor. Keep the two raw-output rail clamps and the feedback input clamp and resistor. Keep the SMBJ30CA and 100 nF at the connector. The direct driver removes the external pass transistor, limiter transistor and their associated parts. Candidate series parts are the Hongjiacheng 600 V ES1JW in SOD-123FL and the FOJAN FPS2512J821 TS. The FOJAN 2512 part is rated at 2 W through 70 °C and about 1.65 W at 85 °C on the manufacturer's test mounting. Two correctly rated 1206 parts are an alternative when board geometry is more important than part count. [Schematic sketch](output-stage-passive-protection.svg) · [ES1JW datasheet](https://atta.szlcsc.com/upload/public/pdf/source/20250205/4F1BDD0D33C30A1EB243A6394273A0CB.pdf#page=2) · [FOJAN pulse and derating curves](https://atta.szlcsc.com/upload/public/pdf/source/20250828/E544AF83E8FA0560135980D392876C2D.pdf#page=4)

- The behavioral DC screen reached 10 V into 2 kΩ at 19.2 V field input, with about 1.9 V of amplifier swing headroom at the tightest simulated corner using the 600 V diode model. The series resistance dissipated about 0.60 W with the output grounded and about 1.0 W in the single-supply −28.8 V permutation. For a conservative thermal bound, placing all 28.8 V across the 820 Ω resistor at its −5% limit gives 1.07 W. Check the exact diode's cold forward drop, amplifier swing and local PCB temperature.
- The 47 kΩ / 220 pF compensation candidate had one unity crossing in each of 648 small-signal model cases with at least 34° phase margin. The nonlinear screen put the worst peak on opening a ground short at about 13.8 V. These results warrant a vendor-model check and a receiver recovery limit.
- The surge contribution to these earlier combined peaks remains unverified after the generator correction. The ±1 kV differential surge, ±8 kV contact ESD and single ±500 V equivalent EFT pulse screens with the 600 V diode model put up to about 455 V across the series resistance. The modeled amplifier input injection stayed below 0.19 mA with the original feedback protection and reached 1.24 mA with the direct high-value divider. Keep the feedback protection in this candidate. Confirm actual pulse voltage and current at the chosen parts, plus cable, layout and system immunity before adopting the circuit in KiCad.

### 1206 resistor pair and sacrificial fuse option

Two series Yageo SR1206FR-7T390RL resistors (C20166744) give 780 Ω using one assembly part number. Each is pulse-rated and rated at 0.75 W at 70 °C or about 0.62 W at 85 °C. With 28.8 V across the pair, each dissipates at most about 0.54 W including ±1% tolerance and TCR. The modeled ground short dissipated 0.60 W across the pair. The ESD screen put about 453 V across the pair, or about 227 V each with equal sharing. Check pulse sharing, copper area and mutual heating in the layout. [Yageo SR family data](https://robu-prod-media.s3.ap-south-1.amazonaws.com/uploads/2025/01/C723618.pdf#page=6) · [JLCPCB part](https://jlcpcb.com/partdetail/YAGEO-SR1206FR7T390RL/C20166744)

A unidirectional 30 V TVS after a series output fuse can steer negative DC through the fuse in its forward direction. A fuse placed in series with the entire 780 Ω resistor string sees only about 35 mA in this fault, below a 62 mA fuse's rating. Putting the fuse directly ahead of the only TVS gives it sufficient negative wiring-fault current and also places it in the transient current path. A −1 kV, 42 Ω screen with a nominal 5 Ω intact fuse gave 0.0023 A²s through the fuse, versus 0.00035 A²s nominal melting for the example JFC2410-0062FS. A connector-side bidirectional TVS and a separate impedance ahead of the fused inner clamp can improve surge coordination. The inner clamp and impedance must also withstand a current-limited wiring fault below the fuse's guaranteed clearing current. The passive resistor pair recovers from the single-supply wire swap when the wiring is corrected. [JDT fuse datasheet](https://datasheet.lcsc.com/datasheet/pdf/70a30a5dd9f8a711f48367c5cedc67bc.pdf?productCode=C56259834#page=3)

## Reproduce the study

These commands reproduce the 3.3 V study with the 10 kΩ minimum load. The scripts use Python 3.10 or later and ngspice 47. Run from this directory. The optional TI model runs use LTspice.

```sh
python3 normal.py --check-ngspice
python3 loop.py
python3 loop.py --ltspice /Applications/LTspice.app/Contents/MacOS/LTspice --checks dc step
python3 vendor-ac.py
python3 immunity.py
python3 immunity.py --comp-ohm 3300
python3 immunity.py --port p24 --port-cap-uf 0.1 --port-cap-nh 0.6 \
  --comp-ohm 3300 --filter-first --post-filter-ohm 67 \
  --reverse-clamp-nh 0.3 --mid-cap-nf 10
python3 immunity.py --summarize
```

The downloaded TI PSpice model passed the unity-follower sanity check in LTspice and failed it in ngspice 47. The ngspice screening model in `loop.py` uses the TI datasheet's representative gain, bandwidth, slew and swing with explicit assumptions for output resistance and fault paths. The original source ZIP and library are preserved in [datasheets](datasheets/sources.md).

The differential generators in `immunity.py` reuse the device's existing [surge and ESD fits](../METHOD.md). The nanosecond ESD results depend on component and layout parasitics. Supply interruption, common-mode return paths, air discharge, system upset, isolator CMTI and long-term damage are outside the differential model's results.
