# 18 W undervoltage ramps and recovery

**The intact divider detects a sustained 10 V brownout at all tested corners.** A bridge from U2.2 (IN) to U2.3 (UVLO) disables this protection. The [divider](layout-review.md#18-w-undervoltage-divider-and-solder-bridge-hazard) still limits R51 heating to 6.90 mW at 26 V, but a bridged unit can stay enabled at 10 V.

The source is VBUS relative to RTN at U2. Start each dip at a settled 20, 24 or 26 V. Each crossing in the table includes both a falling threshold and a subsequent rising threshold, except the slow ramp which starts at zero.

| Input waveform | Intact divider | IN–UVLO bridge |
|---|---|---|
| 100 ms linear rise, 5 ms hold, 100 ms fall | All corners cross at 12.366–14.082 V rising, 11.354–12.937 V falling | Internal reset only, 3.90–4.10 V rising, 3.60–3.85 V falling |
| 10 V for 2 ms, 100 µs edges | Nominal and 64/64 corners cross at each supply. Rising crossing 22.9–50.2 µs after recovery starts | No reset |
| 12 V for 2 ms, 100 µs edges | Nominal and 36/64 corners cross at each supply | No reset |
| 10 V for 10 µs, 1 µs edges | Nominal never crosses. 2/64 corners cross at 20 V, none at 24 or 26 V | No reset |

These are **pin threshold crossings**. The brief 20 V dip gives only 1.59–2.37 µs between crossings. [TI §7.6](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=9) specifies a typical 10 µs UVLO turnoff delay at 100 mV overdrive. This model cannot establish switching, lamp restart, firmware behavior or fault heating of the complete assembly. Check these during prototype qualification, including SHDN and input current under a bridge.

Run `python3 -B simulations/led-driver-input-protection/uvlo_ramp.py` from the repository root with Python 3.9+. The [runner](uvlo_ramp.py) solves the first-order RC response exactly on each linear segment and locates hysteresis crossings by bisection. The [CSV](uvlo-ramp.csv) reports slow-ramp times from the start and dip times from the start of each respective edge. Blank fields indicate no crossing. Each count refers to the tested combinations. No probability distribution is assumed.

- Intact runs include nominal and independent extremes of R50 and R51 (1 MΩ and 100 kΩ, ±2.01%), C27 (100 pF, ±5% and ±0.3% drift), pin leakage (±100 nA) and both [TI §7.5 thresholds](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=7).
- Bridge runs force UVLO to IN and vary R51, C27, reset threshold and reset hysteresis. With ideal imposed input, C27 changes charging current only. The model omits the internal power-on sequence, comparator delays, parasitics, cable drop, source limiting and output feedback.
