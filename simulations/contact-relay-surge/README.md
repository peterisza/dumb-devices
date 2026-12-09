# Contact relay output surge

The existing SMAJ33CA sits across the terminals. With the contact closed, the fuse and relay form a low-resistance path in parallel with it. At the peak of the +500 V test that path holds the terminals near 31 V, below significant TVS conduction. Adding resistance **inside the TVS-protected branch** lets the TVS take more of the pulse. Leave the TVS directly across the external terminals and C19/C20 across their respective photorelays.

## Choices for each output

The table uses the larger result across both ±500 V / 42 Ω polarities and 0.18 / 0.35 Ω relay resistance. The voltage drop uses typical cold resistance. The last column is for a separate stiff 24 V wiring fault with the relay already closed.

| Fuse and added series resistance | Drop at 80 mA | Peak relay current in surge | Full pulse as % of typical melting I²t | Initial relay current in 24 V fault |
|---|---:|---:|---:|---:|
| Existing 250 mA | 0.26 V | 9.56 A | 151% | 7.40 A |
| BHFUSE 500 mA alone | 0.09 V | 9.96 A | 61% | 19.91 A |
| Existing + 10 Ω | 1.06 V | 3.80 A | 65% | 1.83 A |
| Existing + 15 Ω | 1.46 V | 2.84 A | 45% | 1.33 A |
| Existing + 27 Ω | 2.42 V | 1.77 A | 25% | 0.80 A |
| BHFUSE 500 mA + 8.2 Ω | 0.75 V | 5.14 A | 36% | 2.57 A |
| Bourns 500 mA + 2.7 Ω | 0.25 V | 9.58 A | 8% | 7.62 A |

The 27 Ω version is the strongest candidate if the connected equipment accepts about 30 Ω closed resistance. With the simulation's 24 V / 2.2 kΩ input the closed voltage is about 0.33 V. At 80 mA each added resistor dissipates 173 mW continuously. Check both channels together inside the enclosure. The 15 Ω version reduces the drop and needs additional relay pulse evidence. The [GAQY212GSX](https://uploadcdn.oneyac.com/attachments/files/brand_pdf/supsic/E9/36/GAQY212GSX.pdf) specifies a single 2 A, 100 ms pulse. Higher current for microseconds needs separate evidence.

The [BHFUSE series](https://datasheet.lcsc.com/datasheet/pdf/81c6dd02ef0683aa890ca1828a81ef03.pdf?productCode=C41380232) includes the fitted BSMD0603C-0250T and the same-size BSMD0603C-0500T (JLC C41380225). The [Bourns SF-0603S050-2](https://jlcpcb.com/partdetail/SF-0603S050-2/C913226) has ample nominal surge margin but very low resistance. A direct substitution gives about 50 A through the closed relay in the stiff fault model. Do not select on fuse I²t alone.

## Remaining checks

* Use a pulse-rated resistor. At 27 Ω the nominal surge deposits up to 3.15 mJ and peaks near 85 W. Check the actual pulse shape, repetition and hot derating. For a sustained overload the resistor must survive until disconnection or have a documented safe failure mode. At 0.5 A it would dissipate 6.75 W. BHFUSE allows 1–60 seconds at twice rated current. The simple fuse integrator cannot predict this delay. Check current-limited sources, AC faults, closing onto a fault and fuse interruption ratings.
* Check the open state separately. Even with 27 Ω, the model gives about 55 V across the 50 V contact capacitor. A suitably rated 22 nF replacement would remove that particular voltage overrun. Verify effective capacitance, leakage and available footprint.
* Repeat both polarities with warm samples and measure resistance drift, leakage and contact operation after each sequence. Check the actual receiver's maximum closed voltage or resistance.

## Simulation details

Run `python3 compare.py` and `python3 sensitivity.py` with NumPy and ngspice. The scripts read the existing [relay netlists](../../devices/0V-contact-driver/simulation/netlist) and create temporary decks. Neither changes the design or the published results.

[Main sweep](results.csv) holds the fuse intact for the surge so its complete prospective I²t can be compared with typical melting data. With the present fuse the demand is 0.000696 A²s versus 0.000460 A²s typical. The original report integrates a shorter current pulse because the simulated fuse opens. Values below 100% cannot establish repeated-pulse survival. In H2 the original nominal melting integrator is active. Its artificial opening transition accounts for the roughly 120% integral recorded after melting. Treat fault times and energy as illustrative. The reported relay current covers the conducting channel only.

[Sensitivity checks](sensitivity.csv) repeat selected cases with a finer timestep, a 33 V DC wiring fault and an illustrative ±550 V surge with fuse resistance 25% lower and extra resistance 5% lower. With nominal 27 Ω the latter gives 1.95 A and 30.5% of typical melt. This does not cover all tolerances. A separate exploratory sweep varies the existing fuse resistance with accumulated I²t. Even a hypothetical fivefold rise by melting still crosses the nominal threshold. The manufacturer's actual hot resistance curve is unknown.

## Resettable PTC option

Run `python3 ptc.py` to reproduce the [cold resistance sweep](ptc.csv). For this short surge, assume no trip and leave the SMAJ33CA directly across the terminals. The simulation holds the PTC resistance fixed. It cannot establish pulse survival, trip time or safe interruption. The 24 V column is a separate initial current estimate after the capacitor transient, with 70 mΩ in the source and leads as in H2. With the fuse retained its typical cold resistance adds 3.028 Ω.

| PTC replacing the fuse | Closed drop at 80 mA | Peak in ±500 V surge | Initial stiff 24 V fault |
|---|---:|---:|---:|
| 1.5 Ω | 0.13 V | 9.86 A | 13.71 A |
| 9 Ω | 0.73 V | 5.22 A | 2.59 A |
| 27 Ω, hypothetical | 2.17 V | 1.96 A | 0.88 A |

Values use 0.18 Ω contact resistance. The [1206L010/60](https://www.littelfuse.com/assetdocs/resettable-ptcs-1206l-datasheet?assetguid=2b6a1515-d4ee-4c83-8bd4-152b4901b8f5) can start at 1.5 Ω, has a 10 A maximum fault current and holds only 65 mA at 60 °C. Even retaining the fuse with 1.5 Ω added gives about 144% of typical melt. The [TS250-130F-RB-2](https://www.littelfuse.com/assetdocs/littelfuse_ptc_ts_datasheet?assetguid=f449aaea-3782-42f7-b817-c2f8a9a4fd1b) starts at 9–12 Ω and holds 78 mA at 60 °C. The 60 °C point illustrates local heating sensitivity.

A higher-resistance PTC could combine current limiting and resettable overload protection if the application accepts the contact drop. Check minimum resistance when cold, maximum resistance after reflow and reset, 80 mA hold at the hottest local temperature, pulse rating, AC and DC fault ratings, relay survival through trip, residual current, enclosure heating and restart into a persistent fault. A separate fixed series resistor can set a minimum resistance, but must withstand the overload through the PTC trip delay.

## Lower contact current options

Run `python3 low_current.py` for the [10 and 30 mA comparison](low-current.csv). Each option replaces the one-shot fuse. The external SMAJ33CA stays across the terminals. The lower contact rating permits a smaller PTC hold current. The surge current depends on the branch impedance regardless of the printed rating.

| Proposed rating | Part per contact | Added resistor | Peak relay current at ±500 V | Initial 33 V DC fault |
|---|---|---:|---:|---:|
| 10 mA | Littelfuse 0603L002/60 | none | 4.08 A | 2.69 A |
| 10 mA | Same | 18 Ω | 1.82 A | 1.12 A |
| 30 mA | Littelfuse 1206L005/60 | none | 9.45 A | 8.57 A |
| 30 mA | Same | 27 Ω | 1.82 A | 1.12 A |
| 30 mA | One element of Vishay PTCTT95R500GTE | none | 1.35 A | 0.82 A |

These rows use the stated low resistance at room temperature, −5% on added resistors, and 0.18 Ω relay resistance. The script includes a higher relay resistance, ±550 V and illustrative post-trip resistance cases. The 2 A single-pulse data point for the relay is a conservative screening target for peak current. It supplies no microsecond rating or trip-time guarantee.

* The [0603 Littelfuse](https://www.littelfuse.com/assetdocs/littelfuse_ptc_0603l_datasheet.pdf?assetguid=879563f9-97a7-4e71-adba-37de085b333f) (JLC C3760893) and LUTE 0603L002/60AR (C7472502) both list 12 Ω minimum and 70 Ω R1max. At 60 °C they hold 14.2 and 12 mA respectively. A 10 mA specification excludes even the project's 24 V / 2.2 kΩ example, which draws about 10.5–10.9 mA.
* The [1206 Littelfuse](https://www.littelfuse.com/assetdocs/resettable-ptcs-1206l-datasheet?assetguid=2b6a1515-d4ee-4c83-8bd4-152b4901b8f5) holds 34 mA at 60 °C and 30 mA at 70 °C. With 27 Ω, check receiver tolerance for about 1.46 V drop at 30 mA in the R1max example. Local heating can increase this.
* The [Vishay dual ceramic PTC](https://www.vishay.com/docs/29088/ptctt.pdf) has 50 Ω ±20% per element at 25 °C and 50 mA non-trip current at 70 °C. Its elements are thermally coupled. Check channel isolation, cross-heating, low resistance over temperature, package fit and sourcing before considering it.

For all options, verify AC as well as DC ratings and behavior when a channel closes onto a fault. Characterize the tripped current and temperature, recovery, and any impact on the other channel. A resistor must tolerate the overload through trip. At the initial 33 V fault current the 27 Ω candidate sees roughly 32 W at the low resistance corner. Select against measured or bounded time versus power, including intermediate overloads. These simulations assume fixed resistance and cannot establish safe trip behavior.
