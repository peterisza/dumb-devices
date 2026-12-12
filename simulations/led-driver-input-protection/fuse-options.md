# Bus input fuse comparison

This comparison covers the earlier 1206 layout. See the [2410 selection and reruns](layout-review.md) for both revised boards.

**Selected for evaluation · Hongda 1206T 3A63V, C46628515.** It retains the 3 A current rating but its datasheet guarantees only 150 A above 24 V, below the 176 A needed at 26 V. Its 32 V sibling has the same published resistance and melting integral. The 2 A version exceeds nominal melting in the estimated surge. The existing 1206 pads have a 1.71 mm gap versus Hongda’s recommended 1.52 mm. Check assembly on the existing pads.

Prices are USD per part at the first listed JLCPCB tier on 7 December 2026. Preorder quantity can differ from stock available for immediate assembly. A dash means no listing was verified. The [CSV](fuse-options.csv) includes cold resistance and nominal melting integral.

| Part | Package | A | JLCPCB | USD | Preorder | Min. | Published DC interruption | 176 A at 26 V | Pulse / melt |
|---|---|---:|---|---:|---:|---:|---|---|---:|
| Walter 1206T | 1206 | 3 | [C354897](https://jlcpcb.com/partdetail/Fuse/C354897) | 0.0525 | 68091 | 218 | 50 A at 63 V | Unverified | 21.3% |
| Walter 1206T | 1206 | 2 | [C354895](https://jlcpcb.com/partdetail/Fuse/C354895) | 0.0562 | 18229 | 204 | 50 A at 63 V | Unverified | 45.9% |
| Hongda 1206T-32V | 1206 | 2 | [C46628511](https://jlcpcb.com/partdetail/Fuse/C46628511) | 0.0526 | 2657 | 217 | 300 A at 24 V / 150 A at 32 V | Estimate only | 107.3% |
| Hongda 1206T-32V | 1206 | 3 | [C46628514](https://jlcpcb.com/partdetail/Fuse/C46628514) | 0.0551 | 3015 | 205 | 300 A at 24 V / 150 A at 32 V | Estimate only | 32.3% |
| Hongda 1206T-63V | 1206 | 3 | [C46628515](https://jlcpcb.com/partdetail/Fuse/C46628515) | 0.0516 | 1969 | 222 | 300 A at 24 V / 150 A at 32 V | Estimate only | 32.3% |
| Jinkaisheng 12-100.3 | 1206 | 3 | [C355685](https://jlcpcb.com/partdetail/Fuse/C355685) | 0.0413 | 3170 | 277 | 300 A at 24 V / 150 A at 32 V | Estimate only | 34.8% |
| Prosemi 1206FA | 1206 | 3 | [C2838898](https://jlcpcb.com/partdetail/Fuse/C2838898) | 0.0625 | 1315 | 182 | 300 A at 24 V / 150 A at 32 V | Estimate only | 42.0% |
| Prosemi 1206TD | 1206 | 2 | [C2838912](https://jlcpcb.com/partdetail/Fuse/C2838912) | 0.0774 | 216 | 147 | conflicting 32 V data | Unverified | 107.3% |
| Prosemi 1206TD | 1206 | 2.5 | [C2838908](https://jlcpcb.com/partdetail/Fuse/C2838908) | 0.081 | 4 | 139 | conflicting 32 V data | Unverified | 69.0% |
| Prosemi 1206TD | 1206 | 3 | [C2838915](https://jlcpcb.com/partdetail/Fuse/C2838915) | 0.0765 | 1047 | 149 | conflicting 32 V data | Unverified | 32.3% |
| Schurter MGA-3410.0037 | 1206 | 3 | [C3163684](https://jlcpcb.com/partdetail/Fuse/C3163684) | 3.8868 | 298 | 3 | 300 A at 125 V | Covered | 275.9% |
| Littelfuse 470 | 1206 | 2 | [C2760739](https://jlcpcb.com/partdetail/Fuse/C2760739) | 2.2702 | 5 | 4 | 300 A at 32 V | Covered | 60.3% |
| Littelfuse 451 | 2410 | 1.5 | [C185113](https://jlcpcb.com/partdetail/Fuse/C185113) | 0.2248 | 4206 | 41 | 300 A at 32 V | Covered | 55.7% |
| Littelfuse 451 | 2410 | 1.6 | — | — | — | — | 300 A at 32 V | Covered | 45.1% |
| Littelfuse 451 | 2410 | 2 | [C99547](https://jlcpcb.com/partdetail/Fuse/C99547) | 0.2249 | 15199 | 41 | 300 A at 32 V | Covered | 92.4% |
| Littelfuse 451 | 2410 | 2.5 | [C178979](https://jlcpcb.com/partdetail/Fuse/C178979) | 0.2583 | 5094 | 35 | 300 A at 32 V | Covered | 48.0% |
| Littelfuse 451 | 2410 | 3 | [C13982](https://jlcpcb.com/partdetail/Fuse/C13982) | 0.2434 | 21816 | 38 | 300 A at 32 V | Covered | 30.1% |
| Littelfuse 453 | 2410 | 1.5 | [C178994](https://jlcpcb.com/partdetail/Fuse/C178994) | 0.2323 | 9 | 39 | 300 A at 32 V | Covered | 55.7% |
| Littelfuse 453 | 2410 | 2 | [C142889](https://jlcpcb.com/partdetail/Fuse/C142889) | 0.2805 | 392 | 33 | 300 A at 32 V | Covered | 92.4% |
| Littelfuse 453 | 2410 | 2.5 | [C178998](https://jlcpcb.com/partdetail/Fuse/C178998) | 0.2354 | 825 | 39 | 300 A at 32 V | Covered | 48.0% |
| Littelfuse 453 | 2410 | 3 | [C178991](https://jlcpcb.com/partdetail/Fuse/C178991) | 0.2554 | 1147 | 36 | 300 A at 32 V | Covered | 30.1% |
| Littelfuse 452 | 2410 | 1.5 | [C151122](https://jlcpcb.com/partdetail/Fuse/C151122) | 0.3417 | 2797 | 27 | 300 A at 32 V | Covered | 12.6% |
| Littelfuse 452 | 2410 | 2 | [C142852](https://jlcpcb.com/partdetail/Fuse/C142852) | 0.3349 | 12850 | 27 | 300 A at 32 V | Covered | 5.8% |
| Littelfuse 452 | 2410 | 2.5 | [C178986](https://jlcpcb.com/partdetail/Fuse/C178986) | 0.2811 | 7796 | 33 | 300 A at 32 V | Covered | 3.2% |
| Littelfuse 452 | 2410 | 3 | [C99550](https://jlcpcb.com/partdetail/Fuse/C99550) | 0.2775 | 22274 | 33 | 300 A at 32 V | Covered | 2.4% |
| Littelfuse 454 | 2410 | 1.5 | [C179009](https://jlcpcb.com/partdetail/Fuse/C179009) | 0.2644 | 320 | 35 | 300 A at 32 V | Covered | 12.6% |
| Littelfuse 454 | 2410 | 2 | [C179005](https://jlcpcb.com/partdetail/Fuse/C179005) | 0.3234 | 1873 | 28 | 300 A at 32 V | Covered | 5.8% |
| Littelfuse 454 | 2410 | 2.5 | [C3164636](https://jlcpcb.com/partdetail/Fuse/C3164636) | 0.4718 | 1169 | 25 | 300 A at 32 V | Covered | 3.2% |
| Littelfuse 454 | 2410 | 3 | [C142863](https://jlcpcb.com/partdetail/Fuse/C142863) | 0.3502 | 3114 | 26 | 300 A at 32 V | Covered | 2.4% |
| Littelfuse 476 | 2410 | 2 | [C3158081](https://jlcpcb.com/partdetail/Fuse/C3158081) | 2.7419 | 10 | 4 | 10 kA at 86 V / 300 A at 125 V | Covered | 91.5% |
| Littelfuse 476 | 2410 | 3 | [C3165298](https://jlcpcb.com/partdetail/Fuse/C3165298) | 1.6707 | 4 | 6 | 10 kA at 86 V / 300 A at 125 V | Covered | 29.8% |
| Bel 0679L | 2410 | 3 | [C3157157](https://jlcpcb.com/partdetail/Fuse/C3157157) | 1.0893 | 203 | 9 | 10 kA at 86 V / 300 A at 125 V | Covered | 31.1% |

## Interpreting the comparison

A published DC point must cover both 26 V and 176 A. Estimate basis: the arc stays alight until its voltage exceeds the supply voltage V. With a resistive source and the arc voltage rising at the same rate in each case, the energy the fuse must absorb is proportional to V² × I. Peak arc power, V × I / 4, is not used: at low arc voltages a lower-voltage, higher-current source can deliver more power than a tested point, so it is not a valid bound. 150 A at 32 V gives 153 600 and 176 A at 26 V gives 118 976, so the case looks plausible for parts with a published 150 A at 32 V point. A breaking-capacity rating applies only up to its stated voltage, however, so those parts are guaranteed only 150 A at 26 V and are listed as estimates. The [Hongda datasheet](https://atta.szlcsc.com/upload/public/pdf/source/20250320/3E31F42E62080041DF0621930ABD2E53.pdf) lists these voltages and breaking capacities for every part from 0.63 A to 3 A, so they apply to the 3 A part sold as 3A63V. 50 A at 63 V alone does not cover the case, so the Walter parts remain unverified.

The last column uses the largest simulated single-pulse integral from both LED drivers at 26 V, both polarities and both lamp states, with the [estimated short-pulse TVS curve](../../devices/18W-led-driver/simulation/short-pulse/README.md). Each fuse stays conductive for the calculation. The percentage compares demand with nominal melting I²t under the manufacturer's stated conditions. It cannot predict repeated-pulse survival. Hongda recommends at least four times the pulse integral, equivalent to at most 25% in this column.

See the [DC fault study and datasheets](../../devices/18W-led-driver/simulation/input-fault/README.md) for the separate original-clamp results. Run `python3 fuse_options.py` with NumPy and ngspice to refresh pulse estimates. Prices and ratings are manual inputs.
