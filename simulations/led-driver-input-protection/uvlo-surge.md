# 18 W UVLO surge check

**C27 adds 100 pF across R51** to attenuate fast disturbances while keeping the UVLO delay small. The [1 MΩ / 100 kΩ divider](layout-review.md#18-w-undervoltage-divider-and-solder-bridge-hazard) limits steady current through a U2 pin 2–3 solder bridge. The capacitor has little effect on the eFuse’s surge exposure.

[Fenghua 0402CG101J500NT](https://fhcomp.com/en/product_info/?prod_code=0402CG101J500NT) is a 50 V C0G 0402 sold as [JLCPCB Basic C1546](https://jlcpcb.com/partdetail/0402CG101J500NT/C1546). With ±5% capacitance, ±30 ppm/°C over a 100 °C change and the divider's ±2.01% resistance envelope, the RC time constant is 8.44–9.77 µs.

The [Hongjiacheng 5.0SMDJ28CA 8/20 µs sample fits](headroom.md#hongjiacheng-short-pulse-clamp-measurements) drive the S1 fixture with F2 0452002.MRL, 24/26 V, ±500 V/2 Ω and both lamp states. Only D1 changes for the 85 °C sensitivity check. With RTN assumed to track negative IN instantly, each column shows its own maximum.

| Across R51 | RC time | UVLO−RTN, 25 °C | UVLO−RTN, 85 °C | R50, 85 °C | R50 power, 85 °C |
|---|---:|---:|---:|---:|---:|
| None | 0 | 3.527 V | 3.759 V | 37.59 V | 1.41 mW |
| 100 pF | 9.09 µs | 3.200 V | 3.393 V | 38.30 V | 1.47 mW |
| 1 nF | 90.91 µs | 2.850 V | 3.083 V | 39.01 V | 1.52 mW |

**Bridge and fire risk.** A bridge bypasses R50. R51 stays below 6.90 mW at 26 V and 17.45 mW at the simulated 41.35 V peak including resistor tolerance and drift. C27 sees the full 41.35 V, leaving 8.65 V to its DC rating, and stores 0.085 µJ at nominal capacitance. A 1 nF part would store 0.855 µJ. A shorted capacitor alone selects factory UVLO. Combined with the bridge, it restores the original low-resistance IN–RTN fault. Check fault heating once on enclosed prototypes using the intended source.

**Timing.** At an ideal 20 V step the 100 pF / 1 nF options take 1.29 / 12.87 µs to exceed the 240 mV maximum factory-select threshold and 9.66 / 96.61 µs to reach 1.19 V. During the −500 V pulse at 26 V, 100 pF lets UVLO drop to about 0.22 V. The 1 nF option holds UVLO above 1.85 V, masking the dip at that comparator. [Internal reset and reverse protection](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=19) still act independently. Check startup and brownout on prototypes.

**Reverse limits.** [TI §§7.1–7.3](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=6) give −0.3 to 62 V for IN, OUT and UVLO relative to RTN. Applying both IN and OUT limits gives OUT−IN ≤62.3 V. The 63.29 / 65.84 V peaks meet the project's 70 V comparison. With ideal RTN tracking they also appear across OUT−RTN, above its 62 V limit. TI's ±70 V exception for IN and IN−OUT specifies 10 ms at 25 °C, with no explicit RTN exception. Peak falling IN slew reaches 191 / 193 V/µs against 20 V/µs recommended. During prototype qualification measure all four nodes simultaneously and resolve these limits with TI before release.

Run `python3 -B simulations/led-driver-input-protection/uvlo_surge.py` with ngspice 47. The [runner](uvlo_surge.py) uses the fitted 100 pF divider in the circuit and solves the three RC responses against the resulting piecewise-linear VBUS−RTN traces. The alternative values have no feedback into the eFuse. The [CSV](uvlo-surge.csv) also shows a deliberately fixed, grounded reference for comparison. All three options go below −0.3 V with that reference. [Integrated simulations](input-events.md) cover the fitted divider and a bridge across U2 pins 2–3. [Keep RTN isolated from GND](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=26). Actual RTN tracking remains unverified.
