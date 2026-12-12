# Bus supply surge with measured TVS data

**2026-12-12.** U7 now uses R54, R55 and C33. On 11 December 2026 Hongjiacheng supplied 8/20 µs measurements for the fitted **5.0SMDJ28CA** (LCSC C42371727). The updated ±500 V, 2 Ω simulations put the 50 V input capacitor below its rating at both temperatures. The TPS26600 reverse IN–OUT voltage remains an open issue at 26 V with the hot TVS model. [Manufacturer worksheet](../../../../simulations/led-driver-input-protection/evidence/2026-12-11-hongjiacheng-5.0smdj28ca-8-20us.xlsx) · [TVS datasheet](https://www.lcsc.com/datasheet/C42371727.pdf)

## TVS measurements and model

| TVS temperature | Clamp at 175 A | Clamp at 200 A |
| --- | ---: | ---: |
| 25 °C | 37.10 / 37.66 V | 37.73 / 37.73 V |
| 85 °C | 39.73 / 40.26 V | 40.14 / 39.79 V |

The paired readings come from two specimens. The [shared sample fit](../../../../simulations/led-driver-input-protection/headroom.md#hongjiacheng-short-pulse-clamp-measurements) uses a symmetric 36.24 mΩ slope, 4 nF and a knee of 31.318 V at 25 °C or 33.918 V at 85 °C. At each temperature the knee covers the highest measured voltage minus the assumed slope times test current. Only the TVS curve changes. These samples do not establish production limits. The largest simulated clamp current is 208.5 A, above the 200 A measurement.

## Sample-fit results

The table gives independent worst cases over both polarities of a 500 V, 2 Ω pulse with four actuators energized or all outputs off. Voltage pairs are for the 25 °C and 85 °C TVS models.

| Bus | C19 peak magnitude | U7 minimum IN–OUT | U7 maximum OUT–RTN | C33 maximum UVLO–RTN | F4 I²t (A²s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 24 V | 38.83 / 41.38 V | −57.34 / −59.83 V | 57.34 / 59.83 V | 3.170 / 3.364 V | 0.471 / 0.462 |
| 26 V | 38.87 / 41.42 V | −59.37 / −61.86 V | 59.37 / 61.86 V | 3.204 / 3.397 V | 0.477 / 0.468 |

The worst reverse differential occurs after a **positive** pulse with the outputs off. At 26 V with the warm TVS, IN swings to −35.34 V while OUT holds +26.52 V, 29.48 µs after pulse onset. The TVS carries about 39 A then, well below the measured range. IN–OUT spends 20.56 µs below −60 V. [TI §7.1](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=6) specifies the ±70 V, 10 ms allowance for IN and IN–OUT only at 25 °C. OUT–RTN has its own +62 V maximum. The warm case has just 0.14 V of modeled margin assuming ideal tracking of negative IN by RTN. Verify both differentials on representative prototypes.

R54 stays below 38.38 V. UVLO–RTN stays between 0 and 3.40 V. The largest forward D9 terminal current is 14.75 mA including capacitance. The separate H1 and H3 output shorts still drive OUT–RTN below −0.30 V. F4 reaches 31.8% of its nominal melting integral at 25 °C, exceeding the [Hongda 25% pulse recommendation](https://atta.szlcsc.com/upload/public/pdf/source/20250320/3E31F42E62080041DF0621930ABD2E53.pdf#page=2). Single-pulse simulation cannot establish repetitive endurance.

## Additional knee sensitivity

The following three-knee envelopes are retained as a sensitivity check. They cover the measured points at 175 and 200 A while varying the less certain low-current clamp.

| TVS temperature | Assumed low-current knees | Clamp at 175 A | Clamp at 200 A |
| --- | --- | ---: | ---: |
| 25 °C | 31.1 / 32.8 / 34.4 V | 37.9 V | 38.4 V |
| 85 °C | 33.0 / 34.8 / 36.9 V | 40.4 V | 40.9 V |

The 25 °C knees span the datasheet breakdown range. The 85 °C knees are estimates based on the observed warm rise. Each branch is linear from its knee to 175 A, then uses a 20 mΩ slope. The temperature sweep changes the TVS curve and leaves the other board models unchanged.

At 26 V the largest OUT–RTN peaks across the three knees reach 61.73 V at 25 °C and 64.18 V with the warm clamp. Raising the highest warm knee and its 175 A voltage by a further 0.6 V gives 64.75 V and puts 41.63 V across C19. The sensitivity to the unmeasured part of the curve makes the warm margin uncertain.

## Historical variant

These historical figures predate the external UVLO divider. The separate 0.39 Ω / 47 µF output-reservoir trial was replayed at 26 V with a second worksheet-based clamp fit. For the unloaded −500 V pulse, the TPS26600 IN–OUT minimum changed from −78.22 V with the old high-clamp assumption to −63.38 V with the room-temperature fit and −65.70 V with the 85 °C fit. The earlier −78.2 V estimate overstates this variant's reverse stress under the measured fit. The warm result still exceeds the documented limit.

## Reproduction and previous runs

From this directory, with ngspice available, run `python3 replay-measured-s1.py > measured-s1.csv`. The script checks the divider and U7 pin connections in the four PES decks, substitutes the TVS and supply and inserts ideal current probes. The [72 results](measured-s1.csv) comprise 16 sample-fit runs and 56 sensitivity runs.

The older [component checks](checks.csv) use the 36.2 mΩ estimate inferred from ST's short-to-long pulse ratio. The older `PES` netlist used an estimate based on Hongjiacheng's 10/1000 µs limits. Its 56.1 V input-capacitor result represents the prior modelling assumption. The worksheet-based replay supersedes both estimates for the S1 decision. The archived results can still be reproduced with `tools/check-bus-clamp.py` from a matching hardware checkout.
