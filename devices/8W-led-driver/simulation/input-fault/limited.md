# 8 W F3 with a 4 A supply

**F3 still sees a brief capacitor discharge with a 4 A supply.** With C19 shorted, C10 and C11 on the board supply about 176 A at 24 V or 191 A at 26 V at the first peak, 0.29 µs after fault onset. At that instant F2 carries less than 1 A. A reservoir on the supply side of the cable changes the current after this peak.

| Supply | Supply reservoir | F2 peak | F3 peak | F3 at nominal I²t | Time to nominal I²t |
|---|---:|---:|---:|---:|---:|
| 24 V | None | 4.0 A | 177 A | 4.0 A | 635 µs |
| 26 V | None | 4.0 A | 192 A | 4.0 A | 448 µs |
| 24 V | 1000 µF | 84.7 A | 177 A | 75.8 A | 5.00 µs |
| 26 V | 1000 µF | 82.2 A | 192 A | 70.4 A | 4.18 µs |

The lamp starts on. Both cases use an instantaneous 4 A limit with 10 mΩ below the limit and a 1 m cable (24 mΩ, 650 nH loop). The optional reservoir has 30 mΩ ESR and sits after the limiter, before the cable. Each local capacitor has 3.5 µF effective capacitance, 5 mΩ and 1 nH. The fault reaches 1 mΩ over 0.5 µs.

The [results](limited.csv) stop at F3’s [nominal melting integral of 0.0276 A²s](https://www.littelfuse.com/assetdocs/littelfuse_fuse_466_datasheet?assetguid=dbe9bcd7-6072-4adf-bf5b-d33e52a6b90f#page=1) using cold fuse resistances. Actual opening, arcing and interruption are unmodeled. A brief peak is distinct from prospective short-circuit current. This sensitivity leaves the [existing fault and rating assessment](README.md) unchanged.

The 10 ns runs use relative tolerance 0.0001. At 5 ns the 24 V model failed to converge at this tolerance. Repeating all four at 5 ns with the original fixture tolerance of 0.001 changed F3 peaks by less than 0.07 A and threshold times by less than 0.24 µs.

Run `python3 -B limited.py` here with ngspice 47 and the adjacent netlist and model folders.
