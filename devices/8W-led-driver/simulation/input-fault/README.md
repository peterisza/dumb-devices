# DC fault supply and input fuse

**Breaking capacity: estimated, not covered by the datasheet.** The Hongda datasheet rates the 1206T3A, fitted at F2 as C46628515 ("3A63V"), to interrupt 300 A at 24 V DC, 150 A at 32 V DC and 50 A at 63 V DC. The voltage and breaking-capacity cells span every part from 0.63 A to 3 A, so these ratings apply to the 3 A part itself. Its 32 V order code has the same resistance and melting integral. A breaking-capacity rating applies only up to its stated voltage, so at 26 V the datasheet guarantees only the 32 V rating, 150 A, below the 176 A needed. Estimate basis: the arc stays alight until its voltage exceeds the supply voltage V. With a resistive source and the arc voltage rising at the same rate in each case, the energy the fuse must absorb is proportional to V² × I. Peak arc power, V × I / 4, is not used: at low arc voltages a lower-voltage, higher-current source can deliver more power than a tested point, so it is not a valid bound. V² × I is 172 800 at 24 V / 300 A, 153 600 at 32 V / 150 A and 118 976 for the 26 V / 176 A case, about 23% below the weaker tested point. Interpolating V² × I linearly between the rated points gives 168 000 at 26 V, about 250 A, against the 176 A needed. The 32 V point alone gives about 227 A. The model assumes the same arc-voltage rise rate and a source time constant within the datasheet's 50 µs test condition; the project model gives about 7 µs with 1 µH. The interpolation is not a manufacturer rating; the fuse should be replaced by one rated for at least 176 A at 26 V, or confirmed by Hongda and a 26 V, 176 A fault test. The fitted part should carry alpha mark P. [Hongda datasheet](https://atta.szlcsc.com/upload/public/pdf/source/20250320/3E31F42E62080041DF0621930ABD2E53.pdf#page=2) · [Fitted part](https://www.lcsc.com/product-detail/C46628515.html)

With D1 shorted, the current flows from the supply through F2 directly to ground. At 24 V and 160 A available, the model gives a peak of about 123 A through F2 before it reaches its typical pre-arcing I²t at 102 µs with no added loop inductance. Across the sweep the estimate is 85–121 µs. Safe interruption also depends on when current stops and whether the package contains the arc.

## Test basis

[IEC 61347-2-13:2024](https://webstore.iec.ch/en/publication/64713) clause 11 applies [IEC 61347-1:2024](https://webstore.iec.ch/en/publication/64758) clause 11 to LED controlgear. This study covers selected faults using the default supply in clause 11.3, Figure 1. The alternative selectivity arrangement in Figure 2 is outside this study.

The available current is calibrated with a link across the supply terminals. The driver replaces the link for the fault test. The permitted calibration range is 160–176 A. The connected circuit determines actual current. The one-second guidance concerns source capability. There is no one-second fuse clearing target here.

For the project rating check, the documented DC breaking capacity of F2 must cover the full prospective range at the maximum rated bus voltage. This conservative component criterion is separate from the assembled product assessment in clause 11.4. The installation power limit alone gives no bound on short-circuit current during the first few microseconds.

## Other fault path

With C19 shorted, F3 is in series with F2 and has a much smaller nominal melting integral. At 26 V and 176 A available, the cold resistive supply path would carry about 86 A through both fuses. Local capacitor discharge can increase the peak through F3. F3 (0466.750NRHF) has a documented rating of 50 A at 63 V DC and needs its own interruption assessment.

## Input fuse comparison

Worst single pulse across the eight bus surge cases with the original TVS model. The DC column checks published breaking capacity against 176 A at 26 V. Each percentage uses that part’s own simulated current waveform and nominal melting integral. The [estimated short-pulse TVS results](../short-pulse/README.md) give the additional surge demand if the fitted TVS clamps more strongly.

| F2 | Rating screen at 176 A and 26 V | Worst surge (A²s) | Nominal melting (A²s) | Fraction used |
|---|---|---:|---:|---:|
| Hongda 1206T 3A63V (C46628515, selected) | No: 150 A guaranteed at 26 V; about 250 A estimated | 0.467 | 1.5 | 31.2% |
| Walter 1206T3A63V (previous) | Unverified | 0.479 | 2.332 | 20.5% |
| Schurter MGA 3410.0037 3A | Yes | 0.480 | 0.18 | 266.4% |
| Littelfuse 470 2A | Yes | 0.441 | 0.75625 | 58.4% |
| Littelfuse 451 1.5A | Yes | 0.458 | 0.853 | 53.7% |
| Littelfuse 451 1.6A | Yes | 0.462 | 1.06 | 43.6% |
| Littelfuse 454 2A | Yes | 0.460 | 8.2 | 5.6% |
| Littelfuse 451 2A | Yes | 0.473 | 0.53 | 89.2% |
| Littelfuse 451 2.5A | Yes | 0.477 | 1.029 | 46.4% |
| Littelfuse 451 3A | Yes | 0.480 | 1.65 | 29.1% |
| Littelfuse 476 3A | Yes | 0.478 | 1.66 | 28.8% |

Hongda recommends a melting integral at least four times the surge integral. Its 3 A part therefore has a recommended pulse budget of 0.375 A²s, below the calculated demand.

The Littelfuse 470 is a 1206 candidate. Its recommended pad gap is 1.28 mm and the board uses 1.71 mm. Assembly fit needs verification. The larger 451, 454 and 476 require a layout change. A 3 A rating alone gives no assurance of opening within 5 s at 4 A.

## Reproduction and limits

Run `python3 input-fault/check.py` from the simulation folder with ngspice 47 on PATH. The calculations use the board and lamp networks in the supplied netlists. The DC cases replace the ordinary current-limited supply and remove the surge generator.

- [Fault runs](fault.csv) cover 20, 24 and 26 V, both calibration endpoints and 0 or 1 µH added supply inductance. Each run checks the calibration current and the powered pre-fault voltage. Total source resistance is voltage divided by prospective current, including the 10 mΩ shunt. At 24 V and 160 A that gives 140 mΩ plus the shunt.
- Each run starts with the lamp commanded on. At 100 µs a single fault develops over 0.5 µs to 1 mΩ. These transition, resistance and inductance choices are modeling assumptions. Both fuses retain their cold resistances. The reported peak ends when the indicated fuse first reaches its nominal melting I²t, integrated from fault onset. The model gives no clearing time or post-melt voltage. Local capacitor discharge can briefly exceed the calibrated supply current. These peaks depend strongly on fault rise time, capacitor ESR, wiring and PCB parasitics.
- [F2 rating comparison](ratings.csv) uses published DC interruption points for the specific parts. Alternatives require separate layout, overload, temperature and pulse checks.
- [F2 surge comparison](surge.csv) replays all eight existing ±500 V bus cases with each candidate's nominal cold resistance and F2 held intact. It integrates current squared from 100 to 700 µs. The percentage compares one pulse with nominal melting I²t. Pulse duration, repeated pulses, initial temperature and production spread affect survival. The [Littelfuse selection guide](https://www.littelfuse.com/assetdocs/fuseology-selection-guide?assetguid=e0a12d55-c89a-4e06-94e0-9fe3281f889f) discusses repetition. Breaking capacity and overload opening time require independent checks.

For physical assessment, apply the relevant single faults individually at the most onerous operating conditions, including load and temperature. Evaluate consequential failures, ignition, ejected material, hazardous gases, accessible parts and insulation as applicable under clause 11.4. These simulations cannot establish compliance.

## Component data

- [Walter 1206T3A63V](https://datasheet.lcsc.com/datasheet/pdf/f3fb840d24f332209c7fc5b527b0a10a.pdf?productCode=C354897) and [Littelfuse 466](https://www.littelfuse.com/assetdocs/littelfuse_fuse_466_datasheet?assetguid=dbe9bcd7-6072-4adf-bf5b-d33e52a6b90f)
- Littelfuse [470](https://www.littelfuse.com/assetdocs/littelfuse-fuse-470-datasheet?assetguid=a59253e9-8e02-42b7-aee0-a18872a38843), [451](https://www.littelfuse.com/assetdocs/fuse-451-and-453-datasheet?assetguid=533cd5cc-956c-4243-867f-6ab5a62f6ba1), [454](https://www.littelfuse.com/assetdocs/littelfuse_fuse_452_454_datasheet?assetguid=8c87aa93-80a7-4ea8-8749-a19ba03901c2) and [476](https://www.littelfuse.com/assetdocs/littelfuse-fuse-476-datasheet?assetguid=9862ea73-9130-481f-996c-12625fcc7ed2). The 451 comparison uses the manufacturer's 1.650 A²s value for 3 A.
- LCSC lists C46628515 at 50 A at 63 V DC. The Hongda datasheet lists the 1206T3A at 300 A at 24 V DC, 150 A at 32 V DC and 50 A at 63–125 V DC with a battery source and a time constant below 50 µs. The 26 V, 176 A case is covered by the 32 V, 150 A point, not covered by a datasheet rating; see the top of this page. [C46628515 listing](https://www.lcsc.com/product-detail/C46628515.html?is_substitute=1&original_product_code=C1972473&original_unit_price=0.2112), [Hongda datasheet](https://atta.szlcsc.com/upload/public/pdf/source/20250320/3E31F42E62080041DF0621930ABD2E53.pdf#page=2)
- [Schurter MGA](https://www.schurter.com/en/datasheet/typ_MGA.pdf) covers the interruption target. The 3 A part has a typical melting integral of 0.18 A²s at four times rated current. The simulated surge demand exceeds that value. The intact model estimates the stress that survival would require. It cannot predict the subsequent arc.
