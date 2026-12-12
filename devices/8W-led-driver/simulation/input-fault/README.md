# 8 W LED driver · DC faults and input fuse

**F2 is a 2 A time-delay [Littelfuse 0452002.MRL](https://www.littelfuse.com/assetdocs/littelfuse_fuse_452_454_datasheet?assetguid=8c87aa93-80a7-4ea8-8749-a19ba03901c2#page=2) in a 2410 package ([C142852](https://www.lcsc.com/product-detail/C142852.html)).** Its 300 A rating at 32 V DC covers the 176 A prospective supply at 26 V. The largest simulated single surge used 5.9% of its nominal melting I²t. The remaining safety questions include how the assembled unit interrupts faults and what happens if a surge arrives after F2 has opened.

The [0454002.MR (C179005)](https://jlcpcb.com/partdetail/C179005) is a same-rating alternative. The two parts share the 452/454 electrical table and land pattern. The 452 has gold-plated end caps and the 454 silver-plated end caps. The fitted row uses their shared nominal cold resistance of 62.5 mΩ and melting integral of 8.20 A²s.

## DC faults

The [post-melt sensitivity study](post_melt.md) follows the LED+ fault for 100 µs beyond the nominal melting threshold under four assumptions about continued conduction.

[IEC 61347-2-13:2024](https://webstore.iec.ch/en/publication/64713) clause 11 applies [IEC 61347-1:2024](https://webstore.iec.ch/en/publication/64758) clause 11 to LED controlgear. The [24 runs](fault.csv) use the Figure 1 source in clause 11.3. A link across the source terminals verifies that the prospective current is 160 or 176 A. Current through the driver then depends on the circuit. The one-second guidance concerns source capability. Clause 11.4 assesses the assembled controlgear under fault.

| Fault | Fuse | Peak through that fuse | Time to nominal melting I²t | Peak through F2 in the same interval |
|---|---|---:|---:|---:|
| D1 short | F2 | 106.1–124.9 A | 541.5–736.6 µs | 106.1–124.9 A |
| C19 short | F3 | 147.3–194.4 A | 1.758–9.125 µs | 63.0–78.3 A |

A short across D1 connects the fused input to ground. The nominal melting integral of F2 at 8 ms is about 5.5 times the earlier Hongda part's value. This increases the stress on the copper during a hard short. At 4 A the 452 permits 1–60 s to open. A cycling or current-limited source may sustain a fault for longer.

With C19 shorted, F3 ([0466.750NRHF](https://www.littelfuse.com/assetdocs/littelfuse_fuse_466_datasheet?assetguid=dbe9bcd7-6072-4adf-bf5b-d33e52a6b90f), 0.0276 A²s) reaches its nominal melting integral first. At 26 V and 176 A available, the cold source path through F2, F3 and a 1 mΩ fault would carry about 82 A. C10 and C11 can discharge directly through F3 and raise the peak further. The cold source estimate alone exceeds F3's published 50 A at 63 V DC. Its ability to interrupt this fault needs separate evidence.

The Figure 1 test source replaces the ordinary supply at U1 pins 1 and 2. Shorting C19 joins LED+ to bus 0 V within the driver. This differs from shorting the two lamp wires together. The [4 A supply sensitivity](limited.md) compares a current-limited source with and without a reservoir at the cable input. It uses a different source from the IEC comparison.

## Bus surge with F2 intact

The S1 simulations cover ±500 V line-to-line through 2 Ω, 24 and 26 V supply, lamp on and off. D1 is the Hongjiacheng 5.0SMDJ28CA (C42371727). The two curves use its manufacturer's 175 and 200 A, 8/20 µs sample readings, with fitted knees of 31.318 and 33.918 V, 36.24 mΩ slope and 4 nF. The 85 °C sensitivity check changes only the TVS curve. Each column gives its own maximum across eight runs.

| D1 curve | F2 I²t | Fraction of nominal | Absolute VBUS | D1 peak |
|---|---:|---:|---:|---:|
| 25 °C | 0.484 A²s | 5.90% | 38.77 V | 205.6 A |
| 85 °C | 0.477 A²s | 5.81% | 41.32 V | 204.2 A |

D1 current slightly exceeds the 200 A sample range. These fits omit manufacturing spread. The [surge comparison](surge.csv) integrates current squared from 100 to 700 µs for 11 fuse options. Each uses its own nominal cold resistance. Comparison fuses remain intact even where demand exceeds 100%. The CSV records each run's maximum time step. A convergence failure at 50 ns triggers retries at 20, 15 and 10 ns as needed. The results describe single-pulse stress. [Repetition](https://www.littelfuse.com/assetdocs/fuseology-selection-guide?assetguid=e0a12d55-c89a-4e06-94e0-9fe3281f889f#page=8), temperature, pulse shape and lot spread affect survival.

## F2 comparison

The [DC screen](ratings.csv) requires one published interruption point to cover both 26 V and 176 A. This is a conservative project criterion. The earlier [Hongda 1206T 3 A](https://atta.szlcsc.com/upload/public/pdf/source/20250320/3E31F42E62080041DF0621930ABD2E53.pdf#page=2) gives 300 A at 24 V and 150 A at 32 V. At 26 V the applicable point falls 26 A short. Interpolation gives no additional manufacturer rating. Its recommended fourfold margin also limits a pulse to 0.375 A²s.

| Fuse | DC evidence | Maximum pulse | Nominal melting | Fraction |
|---|---|---:|---:|---:|
| Littelfuse 0452002.MRL 2A C142852 (fitted) | covered | 0.484 A²s | 8.2 A²s | 5.9% |
| Walter 1206T3A63V | insufficient evidence | 0.505 A²s | 2.332 A²s | 21.7% |
| Hongda 1206T 3A63V C46628515 | insufficient evidence | 0.492 A²s | 1.5 A²s | 32.8% |
| Schurter MGA 3410.0037 3A | covered | 0.506 A²s | 0.18 A²s | 280.9% |
| Littelfuse 470 2A | covered | 0.464 A²s | 0.75625 A²s | 61.4% |
| Littelfuse 451 1.5A | covered | 0.484 A²s | 0.853 A²s | 56.7% |
| Littelfuse 451 1.6A | covered | 0.486 A²s | 1.06 A²s | 45.9% |
| Littelfuse 451 2A | covered | 0.498 A²s | 0.53 A²s | 94.0% |
| Littelfuse 451 2.5A | covered | 0.503 A²s | 1.029 A²s | 48.9% |
| Littelfuse 451 3A | covered | 0.506 A²s | 1.65 A²s | 30.7% |
| Littelfuse 476 3A | covered | 0.503 A²s | 1.66 A²s | 30.3% |

These are electrical comparisons. Check land patterns, overload curves and temperature derating separately for any substitution. Sources include [Walter](https://datasheet.lcsc.com/datasheet/pdf/f3fb840d24f332209c7fc5b527b0a10a.pdf?productCode=C354897), [Schurter MGA](https://www.schurter.com/en/datasheet/typ_MGA.pdf) and Littelfuse [470](https://www.littelfuse.com/assetdocs/littelfuse-fuse-470-datasheet?assetguid=a59253e9-8e02-42b7-aee0-a18872a38843), [451](https://www.littelfuse.com/assetdocs/fuse-451-and-453-datasheet?assetguid=533cd5cc-956c-4243-867f-6ab5a62f6ba1) and [476](https://www.littelfuse.com/assetdocs/littelfuse-fuse-476-datasheet?assetguid=9862ea73-9130-481f-996c-12625fcc7ed2).

## Reproduction and prototype qualification

Run `python3 input-fault/check.py` from the simulation folder with Python 3.9+ and ngspice 47 on PATH. The [script](check.py) reads the supplied netlists and checks the fitted components, source calibration, pre-event voltages and completion of each transient. The repository's shared `simulations/led-driver-input-protection/layout-review.md` also covers a surge after F2 opens.

For DC faults the script removes the surge generator and ordinary bench supply. It uses 20, 24 and 26 V, 0 or 1 µH series inductance and a total resistance of voltage divided by prospective current, including a 10 mΩ shunt. With the lamp commanded on, one fault starts at 100 µs and develops over 0.5 µs to 1 mΩ. Cold fuse resistances remain fixed. Current peaks stop at the first nominal melting estimate. Peaks depend strongly on fault rise time, capacitor ESR and wiring. The model omits PCB parasitics, arcing, clearing time and total let-through energy.

For one-time prototype qualification, verify safe interruption on enclosed units at the most onerous load, supply and temperature. Check current-limited and restarting sources too. Examine copper and solder joints after each fault. Apply both surge polarities separately with an intact and a previously cleared F2. Require no flashover, restrike, ignition, hazardous ejection or loss of required insulation. Assess accessible parts, hazardous gases and consequential failures under clause 11.4. Simulations alone cannot establish conformity.
