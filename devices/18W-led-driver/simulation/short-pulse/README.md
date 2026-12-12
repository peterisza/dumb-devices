# 18 W bus surge study

The nominal check uses **24 V and the 25 °C curve for D1**. The supply sweep to 26 V and the 85 °C TVS curve are additional design checks. Only the diode curve changes with temperature. There is no 85 °C chamber or full-board thermal simulation.

The [TI waveform comparison](tina/README.md) revises the reverse switch and return voltage for this study. At 24 V the revised board estimate is 60.96 V OUT−RTN, at 26 V it is 62.92 V. The TI model also shows IN−RTN below −0.30 V at 24 V. The table below preserves the original 1.5 µs timing and ideal return for comparison.

The circuit includes Littelfuse 0452002.MRL (C142852) at F2. Both polarities of the ±500 V combination wave use a 2 Ω source. The table takes the largest stress across both polarities and both lamp states. Numbers in a row can come from different runs.

| Supply | D1 curve | Peak input magnitude | F2 I²t | Share of 8.20 A²s | Peak OUT−RTN |
|---:|---:|---:|---:|---:|---:|
| 24 V | 25 °C | 38.76 V | 0.4610 A²s | 5.62% | 61.32 V |
| 26 V | 25 °C | 38.80 V | 0.4670 A²s | 5.70% | 63.29 V |
| 24 V | 85 °C | 41.30 V | 0.4516 A²s | 5.51% | 63.87 V |
| 26 V | 85 °C | 41.35 V | 0.4575 A²s | 5.58% | 65.84 V |

## Diode evidence

Hongjiacheng supplied 8/20 µs measurements for 5.0SMDJ28CA (C42371727) at 175 and 200 A. The larger reading at each current was 37.66 and 37.73 V at 25 °C, and 40.26 and 40.14 V at 85 °C. The symmetric fit uses 36.2406 mΩ and 4 nF. The knee is the largest measured voltage minus the slope times the corresponding current, 31.318 or 33.918 V. Peak currents slightly exceed the 200 A sampling range. Production spread and repetitive pulse endurance remain unknown.

The [S1 checks](checks.csv) use these fits. The [five-curve comparison](measured-clamp.csv) includes earlier estimates. The older PES model, based on a much longer pulse, reaches 55.88 V against the input capacitors’ 50 V rating. The [fuse study](../input-fault/README.md) covers fault current and the separate limits of the output fuse. The [event runs](input-events.csv) include hot plug and contact discharge. The 8/20 µs data do not characterize a nanosecond ESD edge.

Reproduce the sample-based runs with `python3 scripts/run.py S1_hjc_` in the simulation directory of a hardware checkout, or run the supplied S1_hjc decks inside `netlist/` with ngspice. The [comparison scripts](https://github.com/peterisza/dumb-devices/tree/main/simulations/led-driver-input-protection) generate the supplementary tables.

## eFuse and undervoltage divider

[TI SLVA833D, §3–4](https://www.ti.com/lit/pdf/slva833#page=3) reports automatic recovery (criterion B) at 24 V into 16 Ω with a 4.7 µF output capacitor and SMCJ28CA. TI describes a peak clamp magnitude of 44 V and evaluates the sum of input clamp magnitude and held output voltage. The plots do not establish the voltage at RTN. Our 100 µF reservoir can keep OUT positive for longer.

The [TPS26600 ratings](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=6) allow a 70 V magnitude for IN−OUT during a 10 ms transient at 25 °C. OUT−RTN has its own 62 V limit. The behavioral approximation RTN = min(IN, 0) makes these magnitudes equal at the worst negative peaks. At 26 V the modeled OUT−RTN exceeds 62 V even with the 25 °C diode. Under the 85 °C diode sensitivity, 65.84 V also exceeds the ordinary reverse limit of 60 V. The PES comparison reaches 78.50 V. Actual internal tracking and clamping are unverified.

R50 is 1 MΩ from IN to UVLO. R51 is 100 kΩ in parallel with C27, 100 pF / 50 V, from UVLO to RTN. In the 16 sample-based runs R50 stays below 38.31 V and 1.47 mW. R51 and C27 reach 3.393 V, with R51 below 0.116 mW. The PES sensitivity reaches 52.21 V on R50, above its 50 V working-voltage screen.

A bridge across U2 pins 2–3 bypasses R50. R51 dissipates at most 6.90 mW at 26 V including tolerance and drift. The worst modeled pulse places 41.35 V across C27 and less than 17.45 mW in R51 including drift. The bridge defeats the external 13.09 V turn-on and 12.10 V turn-off thresholds. The flasher cannot detect it at normal voltage. See the [ramp corners](uvlo-ramp.csv), [return and capacitance sensitivity](uvlo-surge.csv), and [26 V, 85 °C diode recovery check](input-recovery.csv). At 20 ms after the positive pulse with no lamp current, the reservoir can still hold OUT about 25 mV above IN and keep the reverse comparator off.

## Comparison with TI and the earlier UVLO connection

The [six 20 ms replays](nominal.csv) use 24 V, the 25 °C diode fit and the actual 100 µF reservoir. With TI’s 16 Ω load across the protected supply, the negative pulse gave 60.62 V peak OUT−RTN. After either polarity the model enabled the pass switch and reached 23.58–23.59 V at 20 ms. With the normal lamp on it reached 23.74–23.79 V. After a positive pulse with the lamp off, OUT remained 25 mV above IN and the switch was still off at 20 ms. This comparison checks the supply path. It cannot establish criterion B for the finished product. Run `python3 short-pulse/nominal.py` from the extracted simulation directory.

The [16 matched negative-surge cases](compare-uvlo.csv) use the same generator, 25 °C D1 fit and return tracking. The factory configuration connects UVLO to RTN and uses TI’s nominal 14.9/13.8 V internal thresholds. The divider changes the calculated peak by less than 8 mV in every pair. At 26 V, lamps off, 0452002.MRL gives 63.280 V with factory UVLO and 63.287 V with the divider. The earlier Hongda fuse with factory UVLO gives 63.335 V. These small differences are below credible model accuracy. The 62 V concern predates the divider. Run `python3 short-pulse/compare_uvlo.py` for the table.

## What the eFuse model can establish

The [supply and timing sweep](sensitivity.csv) uses the 25 °C sample fit throughout. Run `python3 short-pulse/sensitivity.py` with NumPy 2 and ngspice. At −500 V through 2 Ω, lamps off, 100 µF C2, 0.35 µF effective C19 and nominal reverse comparator timing, OUT−RTN rises from 61.32 V at 24 V to 61.56 V at 24.24 V and 62.01 V at 24.70 V. The last point is a sensitivity result. It cannot define a safe supply tolerance.

The chip model is a project approximation. It does not simulate TI’s internal RTN protection or the actual turn-off current waveform. If IN−RTN stays at or above −0.3 V, OUT−RTN must be at least OUT−IN minus 0.3 V. Consequently a real 63.29 V OUT−IN would still require clarification against TI’s separate pin limits. The actual peak depends on the clamp voltage and the charge left on C2. The calculated input fall rate near 190 V/µs also warrants review against TI’s 20 V/µs recommended operating condition. It depends on the estimated biased capacitance and unresolved parasitics.

At 26 V a hypothetical 10 µF C2 gives a worst 59.34 V with the nominal 1.5 µs reverse delay, but 63.60 V at 0.3 µs. A 22 µF C2 gives 61.72 and 63.66 V respectively. Only the nominal timing is a datasheet value. The other delays test sensitivity, with the same assumed ESR and ESL. The apparent benefit depends on a large modeled reverse current. Increasing input capacitance alone did not remove the peak. Keep the existing parts pending better evidence.
