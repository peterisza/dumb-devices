# LED driver input protection

Both revised boards specify Littelfuse 0452002.MRL (C142852), 2 A, 2410. Use the [new layout and input fault review](layout-review.md) for the selection, surge and fault results and the [18 W UVLO study](uvlo-surge.md) for the new divider.

The [input event study](input-events.md) adds the divider and the IN–UVLO solder bridge to the circuit model. It covers surge recovery, live connection, contact discharge and alternative 2410 fuses. See also the [slow ramp and brownout results](uvlo-ramp.md).

The [8 W](../../devices/8W-led-driver/simulation/input-fault/README.md) and [18 W](../../devices/18W-led-driver/simulation/input-fault/README.md) studies compare the fitted F2 with ten other models. The 452's published 300 A at 32 V DC covers the 26 V, 176 A project target. The downstream Littelfuse 466 fuses need their own interruption assessment, especially F3 in an 8 W C19 short.

For ±500 V/2 Ω on 24 and 26 V, lamp on and off, use the [manufacturer's 8/20 µs sample fits](headroom.md#hongjiacheng-short-pulse-clamp-measurements) for Hongjiacheng 5.0SMDJ28CA. At 25 °C / 85 °C TVS temperature the largest input capacitor voltages across both boards are 38.80 / 41.35 V. The 18 W eFuse reaches 63.29 / 65.84 V OUT−IN. Both meet the project's 70 V transient comparison. [TI](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=6) specifies that exception at 25 °C for 10 ms. The hot result exceeds the 60 V reverse rating across temperature, and ideal reverse tracking implies OUT−RTN exceeds 62 V at both temperatures.

## Earlier comparison studies

The [1206 fuse comparison](fuse-options.md) and Walter/Hongda tables below describe earlier fixtures. See the [supply and DATA study](headroom.md) for controller voltage drop, the 28 V DATA alternative and the corrected transmitter setup. The corrected DATA results supersede the original transmitting cases below.

The ST **SM30T30CAY** and **SMC30J26CA** provide a documented short-pulse comparison. Both have 26 V standoff. Their cost and availability make them unattractive for this design. The input TVS remains unchanged.

## What the fuse changes

The table gives the largest magnitude across the applicable surge cases. The first two rows use the existing 28 V TVS model. The third uses ST's short-pulse data. The ST estimate has a stronger basis for this pulse duration. The actual difference between parts could be smaller if the fitted TVS also clamps better than its model predicts.

| F2 and D1 | 8 W input peak | 18 W input peak | 18 W peak OUT − IN | Worst F2 integral, 8 W / 18 W |
|---|---:|---:|---:|---:|
| Walter and fitted TVS | 56.11 V | 56.26 V | 79.04 V | 0.479 / 0.458 A²s |
| Hongda and fitted TVS | 55.89 V | 56.04 V | 78.85 V | 0.467 / 0.447 A²s |
| Hongda and either ST 26 V part, 26 V supply at 25 °C | 39.04 V | 39.07 V | 63.86 V | 0.492 / 0.474 A²s |

F2 changes from 25 to 47 mΩ in a circuit driven through roughly 2 Ω. The lower input peaks have little effect on the failure margins. With the fitted D1, every failed check remains. One marginal 18 W reverse differential check just crosses below 60 V. The DATA and lamp surge verdicts stay the same.

The stronger clamp draws slightly more surge current. With ST and Hongda the worst single pulse consumes about 33% of Hongda's typical 1.5 A²s melting integral. Hongda recommends at most 25%. Accepting a smaller factor would need evidence on repeated pulses, hot operation, fuse spread and post-test resistance drift. The three-ampere fuse also lacks a five-second opening guarantee at four amperes.

With Hongda and the ST curve, the 38 bus, DATA and lamp surge cases produced no failed component checks. Four negative bus surge cases on the 18 W driver remain marginal because the eFuse differential exceeds 60 V briefly. The full suite includes 24 V cases as well as 26 V cases and gives a slightly higher worst F2 integral (0.493 / 0.475 A²s) than the 26 V comparison alone.

## Short-pulse clamp

ST specifies 31.9 V maximum breakdown and 34.5 mΩ dynamic resistance on an 8/20 µs pulse at 25 °C. Its formula gives about 38.8 V at 200 A. The 53.5 V endpoint applies at 626 A. The 3 kW series rating is for the much longer 10/1000 µs pulse. The 26 V standoff is exactly the maximum continuous bus voltage. Check supply tolerance and ripple.

The estimated 18 W peak with the ST model is about 6.1 V below the [TPS26600](https://www.ti.com/lit/ds/symlink/tps2660.pdf) 70 V transient absolute maximum specified at 25 °C. Heating the TVS alone to 85 °C gives about 66.0 V across the eFuse and 41.3 V on the input capacitors. The eFuse rating at that temperature needs separate justification. The 28 V ST alternative gives about 67.4 V at 25 °C and 69.8 V with the TVS at 85 °C.

Both boards have SMC pads measuring 3.03 × 3.82 mm, with a 3.83 mm inner gap. ST recommends 1.54 × 3.14 mm, with a 5.11 mm gap. The terminals overlap the existing copper. Verify paste volume and assembly on the larger pads. Keep the bidirectional CA version for reversed bus polarity.

Measure both D1 voltage and the differential directly at the eFuse pins on the same surge. Include the existing D1 as a baseline. The simulated TVS current is a different waveform from the datasheet test and its half-height width is about 14 µs. Layout inductance, dynamic overshoot, self-heating and part variation can consume margin.

## JLCPCB availability

Selected bidirectional SMC parts with 26–28 V standoff, checked December 6–7, 2026. The [JLC parts index](https://yaqwsx.github.io/jlcparts/) supplied the initial shortlist. Counts below are JLC's displayed preorder quantities from individual product records. Prices are initial USD unit tiers. Allocation, minimum preorder, fees and assembly availability can change. The list includes the highest-volume families reviewed and the two ST choices.

| Manufacturer and part | JLCPCB | Preorder | USD | Datasheet evidence used |
|---|---|---:|---:|---|
| Hongjiacheng SMCJ26CA | [C19077605](https://jlcpcb.com/partdetail/hongjiacheng-SMCJ26CA/C19077605) | 149,902 | 0.145 | 42.1 V at 35.7 A |
| Hongjiacheng SMDJ26CA | [C42371716](https://jlcpcb.com/partdetail/hongjiacheng-SMDJ26CA/C42371716) | 41,653 | 0.223 | 42.1 V at 71.3 A |
| Brightking 5.0SMDJ28CA/TR13 | [C522686](https://jlcpcb.com/partdetail/Brightking-5_0SMDJ28CA_TR13/C522686) | 22,605 | 0.457 | 45.4 V at 110 A |
| Jingdao SMCJ26CA | [C438209](https://jlcpcb.com/partdetail/Jingdao-SMCJ26CA/C438209) | 20,694 | 0.108 | 42.1 V at 35.7 A |
| Brightking SMCJ26CA/TR13 | [C310043](https://jlcpcb.com/partdetail/Brightking-SMCJ26CA_TR13/C310043) | 12,332 | 0.155 | 42.1 V at 35.7 A |
| MDD SMCJ28CA | [C408368](https://jlcpcb.com/partdetail/MDD-SMCJ28CA/C408368) | 12,210 | 0.146 | 45.4 V at 33.1 A |
| Hongjiacheng 5.0SMDJ28CA, fitted | [C42371727](https://jlcpcb.com/partdetail/hongjiacheng-5_0SMDJ28CA/C42371727) | 8,850 | 0.416 | 45.4 V at 110.1 A |
| BORN 5.0SMDJ26CA | [C18199534](https://jlcpcb.com/partdetail/BORN-5_0SMDJ26CA/C18199534) | 3,984 | 0.521 | 42.1 V at 119 A |
| Brightking 5.0SMDJ26CA-AT/13 | [C773532](https://jlcpcb.com/partdetail/Brightking-5_0SMDJ26CA_AT_13/C773532) | 3,255 | 0.500 | 42.1 V at 119 A |
| DOWO 5.0SMDJ26CA | [C444401](https://jlcpcb.com/partdetail/DOWO-5_0SMDJ26CA/C444401) | 2,704 | 0.270 | 42.1 V at 118.8 A |
| ST SMC30J26CA | [C3715047](https://jlcpcb.com/partdetail/STMicroelectronics-SMC30J26CA/C3715047) | 120 | 3.479 | 8/20 µs resistance and clamp |
| ST SM30T30CAY | [C2970923](https://jlcpcb.com/partdetail/STMicroelectronics-SM30T30CAY/C2970923) | 69 | 1.296 | Same 8/20 µs values |

The voltage points in the first ten rows are for 10/1000 µs. I found no equivalent short-pulse clamp limit near the driver current in those sheets. Pulse power curves help assess TVS survival. The eFuse assessment also needs the voltage at the actual current. The DOWO part is an inexpensive comparison candidate.

## Fault supply

[IEC 61347-2-13:2024](https://webstore.iec.ch/en/publication/64713) clause 11 applies [IEC 61347-1:2024](https://webstore.iec.ch/en/publication/64758) clause 11. Under 11.4.1 the test supply can be anywhere in the rated range. With a single rating the allowance is ±5%. A 24 V test is permissible on these 20–26 V boards. Also assess the 26 V endpoint for interruption. The separate requirement for onerous control settings still applies where relevant.

The default clause 11.3 supply has 160–176 A prospective current at the terminals. The product safety assessment concerns the consequences of the fault. Requiring a fuse rating that covers the entire envelope is a conservative project check. The prospective rating comparison excludes the fuse's own resistance.

The [Hongda datasheet](https://atta.szlcsc.com/upload/public/pdf/source/20250320/3E31F42E62080041DF0621930ABD2E53.pdf) rates the 1206T3A at 300 A at 24 V and 150 A at 32 V with a battery source and a time constant under 50 µs. At 26 V the applicable 150 A falls 26 A short of the target. Interpolating between ratings provides no additional manufacturer guarantee. Both boards now use the [452](layout-review.md).

## Reproduction

Run `python3 compare.py` here with ngspice 47 and the Python dependencies for the board simulations (NumPy and Matplotlib). These commands replay historical fuse and TVS substitutions on the current schematic and overwrite the listed CSVs. The archived tables predate the new divider, powered initial conditions and cable model. For exact historical figures use the matching older checkout. The current HJC sample-fit runs are separate from these comparisons.

- [fuses.csv](fuses.csv) compares both fuses with the fitted TVS across the existing bus, DATA and lamp surge suites. Use `--fuses-only`.
- [st-suite.csv](st-suite.csv) repeats those suites with Hongda and the ST 26 V clamp at 25 °C. Use `--st-only`. The original case names identify the stimulus and other component corners. Both D1 corners use the same ST upper estimate. The project fuse model checks nominal melting. Its verdict omits the manufacturer's additional repetition margin.
- [tvs.csv](tvs.csv) compares the three ST clamp curves on the 26 V bus surge cases with both fuses. Use `--tvs-only`. Each model uses the published maximum breakdown plus dynamic resistance times avalanche current, scaled by the temperature coefficient. Capacitance stays at 4 nF to isolate the clamp change. F2 is held at cold resistance. The 85 °C rows vary only the TVS clamp equation.

The CSV files cover simulations only. The production schematic, BOM and website retain the fitted parts. No test here models arcing or proves product compliance.

### ST datasheets

- [SMC30J26CA](https://www.st.com/resource/en/datasheet/smc30j26ca.pdf), including the 28 V version
- [SM30T30CAY](https://www.st.com/resource/en/datasheet/sm30t30cay.pdf)
- [SMC50J26CA](https://www.st.com/resource/en/datasheet/smc50j26ca.pdf)
