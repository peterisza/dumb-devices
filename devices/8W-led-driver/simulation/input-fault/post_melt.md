# 8 W LED driver · What if the output fuse keeps conducting?

At 24 V, a 4 A supply without a reservoir leaves 4 A through F3 when the nominal melt threshold is reached at 635 µs. With 1000 µF at the supply output, the same threshold is reached after 5.00 µs at 75.8 A. Another 10 µs of conduction would leave 103.6 A flowing through F3. The extra current comes from stored energy.

| 24 V, 4 A, 1000 µF | Extra F3 I²t (A²s) | Highest VBUS (V) | F3 current at +100 µs (A) |
| --- | ---: | ---: | ---: |
| Fade immediately | 0.00109 | 33.21 | <0.001 |
| Wait 10 µs | 0.09924 | 33.56 | <0.001 |
| Wait 50 µs | 0.46517 | 32.66 | <0.001 |
| Continue conducting | 0.77549 | 11.11 | 70.66 |

With the higher-current test source, continued conduction would leave **67.9–82.0 A** at +100 µs. The source can sustain the fault even after the initial capacitor pulse. Interrupting this path can raise the bus voltage as the cable current decays.

## Interpretation

The [466 series data sheet](https://www.littelfuse.com/assetdocs/littelfuse_fuse_466_datasheet?assetguid=dbe9bcd7-6072-4adf-bf5b-d33e52a6b90f) gives nominal melting I²t and a breaking capacity of 50 A at 63 V DC for this part. After the element melts, an arc can carry current. [Littelfuse Fuseology, p. 5](https://www.littelfuse.com/assetdocs/littelfuse-fuseology?assetguid=c81c1a21-b903-44b6-b46d-180c48f7c3c5#page=5) distinguishes melting from total clearing. The available data do not establish arc duration, voltage or restrike for this capacitor discharge.

The opening time is an **input** to these scenarios. The results show sensitivity to that input. They cannot establish actual clearing, safe interruption, fire safety or survival of other parts. The scenario extremes are not guaranteed bounds.

## Reproduction and conditions

Run `python3 post_melt.py` with ngspice 47 on PATH in this folder. [Source](post_melt.py) and [64 results](post_melt.csv) accompany the [original comparison](README.md). Each case applies a 1 mΩ short from LED+ to bus 0 V after 100 µs, with a 0.5 µs transition, lamp on. It retains the component models and wiring from the board deck. The generator is removed. D1 uses the 25 °C Hongjiacheng 8/20 µs fit. A 10 pF capacitance and 10 MΩ leakage at the ideal DATA current source and choke junction aid convergence.

- Twelve cases use 20, 24 or 26 V, a test supply with 160 or 176 A available at shorted terminals and 0 or 1 µH in the loop. The largest change in nominal melting time from the original cold-resistance comparison was under 0.014 µs.
- Two additional 24 V cases use a 4 A positive source limit, 10 mΩ source resistance and a 24 mΩ, 0.65 µH cable. One adds a charged 1000 µF capacitor with 30 mΩ ESR after the limiter. This illustrative supply can sink return current. It does not model a particular power supply or its shutdown logic.
- Each case first keeps the cold resistance and finds when F3 reaches 0.0276 A²s. Delays and current samples are relative to that instant. Three replays start reducing conductance immediately, 10 µs later or 50 µs later. Conductance decreases linearly over 0.5 µs to 1 nS and stays there. The fourth scenario keeps the cold resistance. Each replay checks the integral at the branch point within 0.2%. No arc model or feedback from heating is assumed.
- Extra I²t and voltage extrema cover the next 100 µs. The rail is `VBUS` relative to bus 0 V, immediately upstream of F3. The F2 integral covers the entire short through the end of that window. F2 stays at its cold resistance. Its integral remains below 8.20 A²s in every case.
- A 10 ns maximum time step gives 56 rows. Repeating the 26 V, 176 A, 1 µH and 24 V reservoir cases at 5 ns adds eight rows. Each repeat changed the melting estimate by less than 0.002 µs and the maximum bus voltage by less than 0.04 V. Numerical agreement cannot validate an assumed opening time.
