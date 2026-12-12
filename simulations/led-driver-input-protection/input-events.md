# LED driver input events and F2 alternatives

The 18 W board uses R50 = 1 MΩ from IN to UVLO, with R51 = 100 kΩ and C27 = 100 pF from UVLO to RTN. **A solder bridge across U2 pins 2–3 bypasses R50 and leaves R51 in the DC path.** At 26 V the branch dissipates at most 6.90 mW including resistance tolerance and drift. The flasher cannot identify the bridge at normal supply voltage. It bypasses external undervoltage protection. A simultaneous short of C27 would restore the direct IN–RTN fault. See the [fault analysis](layout-review.md) and [corner study](uvlo-ramp.md).

## Surge and recovery with the divider in circuit

The [ngspice 47 runner](input_events.py) uses the external network, nominal hysteretic UVLO and power-on reset in the 18 W fixture. The bridge cases short the actual UVLO node to IN. It retains the existing enable filter, current limit, overvoltage and reverse comparator models. For negative input the divider reference follows min(IN, 0) instantly. The rest of the eFuse model retains its ideal reference. With this assumption the simulated OUT−RTN peaks equal the reverse OUT−IN peaks, exceeding 62 V at both TVS temperatures. Reverse pin stresses, actual turn-on timing and switching noise require independent verification.

The 32 S1 cases use 24 and 26 V, ±500 V with 2 Ω source impedance, both lamp states, the 2 A 452 and the [manufacturer's 8/20 µs sample fits for D1, Hongjiacheng C42371727](headroom.md#hongjiacheng-short-pulse-clamp-measurements). Only the TVS curve changes in the 85 °C sensitivity run. Each entry gives the maximum across the relevant runs.

| D1 curve | Peak OUT − IN | Peak UVLO − RTN intact | Peak UVLO − RTN bridged | Peak F2 I²t as % of nominal melting integral |
|---|---:|---:|---:|---:|
| 25 °C | 63.29 V | 3.200 V | 38.80 V | 5.70% |
| 85 °C | 65.84 V | 3.393 V | 41.35 V | 5.58% |

With the bridge, the highest positive pulse uses 41.35 V of C27's 50 V rating. R51 stays below 17.45 mW including drift. The 5 V rail stays above 4.998 V in the model. The [TI transient exception](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=6) specifies 10 ms at 25 °C. Both OUT − IN peaks stay below the project's 70 V comparison, but the hot result exceeds 60 V. [RTN limits and input slew](uvlo-surge.md) remain open.

Four cases each for intact and bridged boards at 26 V with the 85 °C TVS curve were followed to 20 ms. With the lamp on, the pass switch was enabled and OUT was 25.81–25.86 V after either polarity. With the lamp off after +500 V, OUT still exceeded IN by about 25 mV, keeping the reverse comparator off in both versions. UVLO had recovered. The model does not establish when the pass switch restarts under real leakage or a subsequent load step.

## Live connection and contact discharge

- **P1** used a live 26 V supply, 6 A limit, 1000 µF and 1 m of cable. Six runs included the 8 W board and both 18 W configurations. At 25 / 85 °C D1 curves, peak VBUS reached 32.67 / 34.94 V on 8 W and 31.91 / 34.48 V on 18 W. F2 reached at most 0.204% and 0.014% of nominal melting I²t respectively. Both rails reached approximately 26 V by 20 ms.
- **E1** used ±4 and ±8 kV contact discharges on the 24 V input with the lamp on, starting from the powered operating point. The 12 runs use the saved PES model because the 8/20 µs measurements do not characterise the ESD edge. The 8 W VBUS range was 21.11–26.76 V and the 18 W range was 22.00–25.86 V. The 5 V rail stayed above 4.998 V through 3 µs after discharge. These fixtures omit radiated coupling, extracted layout parasitics and firmware. A nearby spark can couple directly to reset, clock or signal pins.

## Same-footprint sourcing

**Both boards specify** [0452002.MRL, C142852](https://jlcpcb.com/partdetail/C142852). It shares the [452/454 electrical table and land drawing](https://www.littelfuse.com/assetdocs/littelfuse_fuse_452_454_datasheet?assetguid=8c87aa93-80a7-4ea8-8749-a19ba03901c2) with the first alternate [0454002.MR, C179005](https://jlcpcb.com/partdetail/C179005). The 452 has gold-plated terminals and the 454 silver-plated terminals. Both list 300 A at 32 V DC, 62.5 mΩ nominal cold resistance and 8.20 A²s nominal melting integral at 8 ms. Both have a 1–60 s opening window at 4 A. The 25 °C continuous design allowance is 1.50 A before temperature derating. Stock counts observed on JLCPCB on 12 December 2026 were 5,299 and 1,232 respectively. Recheck availability and assembly acceptance before ordering.

The [36 comparison runs](fuse-alternates.csv) use 26 V, +500 V/2 Ω, lamps on and both D1 curves. The table shows the larger fraction of nominal melting I²t. The separate D1 short uses 26 V, 176 A prospective and 0 µH. Times are to the nominal melting integral only. The 18 W fixture uses the fitted divider. The 2 A Littelfuse 452 and 454 have identical model inputs.

| Alternate | 8 W / 18 W surge | 8 W / 18 W time to nominal melt |
|---|---:|---:|
| [452 1.5 A](https://jlcpcb.com/partdetail/C151122) | 12.82 / 12.38% | 316 / 316 µs |
| [454 2 A](https://jlcpcb.com/partdetail/C179005) | 5.90 / 5.70% | 542 / 541 µs |
| [452 2.5 A](https://jlcpcb.com/partdetail/C178986) | 3.29 / 3.18% | 833 / 833 µs |
| [452 3 A](https://jlcpcb.com/partdetail/C99550) | 2.48 / 2.39% | 996 / 996 µs |
| [Bel 0680L 2 A](https://www.belfuse.com/media/datasheets/products/circuit-protection/ds-CP-0680L-series.pdf) | 9.62 / 9.29% | 348 / 348 µs |
| [451 2 A fast](https://jlcpcb.com/partdetail/C99547) | 94.01 / 90.70% | 27 / 27 µs |

The [Bel 0680L2000 drawing and electrical data](https://www.belfuse.com/media/datasheets/products/circuit-protection/ds-CP-0680L-series.pdf) give 500 A at 75 V DC, 68 mΩ and 5 A²s for pulses shorter than 10 ms. Its model is an electrical comparison only. Confirm its pad dimensions and assembly fit before substitution. The 1.5 A part reduces continuous headroom. The larger ratings increase fault energy before melting. The [451 fast fuse](https://www.littelfuse.com/assetdocs/fuse-451-and-453-datasheet?assetguid=533cd5cc-956c-4243-867f-6ab5a62f6ba1) has very little surge margin. Keep the 2 A time-delay rating. Total clearing energy and safe interruption of a real fault still need enclosed prototype testing.

## Reproduction

From the repository root with ngspice 47 on PATH, reproduce the [50 event runs](input-events.csv), [eight recovery endpoints](input-recovery.csv) and [alternate fuse comparison](fuse-alternates.csv) with these commands.

```sh
python3 -B simulations/led-driver-input-protection/input_events.py
python3 -B simulations/led-driver-input-protection/input_events.py --recovery
python3 -B simulations/led-driver-input-protection/layout_review.py --alternates
```
