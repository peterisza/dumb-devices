# 18 W LED driver · What if the output fuse keeps conducting?

At 24 V, with a 4 A supply and no output reservoir at the source, F1 reaches its nominal melting threshold at 2.85 µs with 144 A still flowing. Local C2 feeds the short downstream of the electronic fuse. If the path stays conductive, the current falls to 71.2 A after another 10 µs and 2.24 A after 100 µs as C2 discharges. Adding a 1000 µF supply reservoir makes little difference to these currents.

| 24 V, 4 A, no source reservoir | Extra F1 I²t (A²s) | Highest rail voltage (V) | F1 current at +100 µs (A) |
| --- | ---: | ---: | ---: |
| Fade immediately | 0.00560 | 25.81 | <0.001 |
| Wait 10 µs | 0.11316 | 13.86 | <0.001 |
| Wait 50 µs | 0.14841 | 8.38 | <0.001 |
| Continue conducting | 0.14894 | 8.38 | 2.24 |

With the higher-current test source, continued conduction would leave **2.21–2.25 A** at +100 µs. The electronic fuse limits the replenishment current in this model. It cannot remove the energy already stored in C2. The 100 µs window does not cover the later circuit-breaker timeout or retry.

## Interpretation

The [466 series data sheet](https://www.littelfuse.com/assetdocs/littelfuse_fuse_466_datasheet?assetguid=dbe9bcd7-6072-4adf-bf5b-d33e52a6b90f) gives nominal melting I²t and a breaking capacity of 50 A at 63 V DC for this part. After the element melts, an arc can carry current. [Littelfuse Fuseology, p. 5](https://www.littelfuse.com/assetdocs/littelfuse-fuseology?assetguid=c81c1a21-b903-44b6-b46d-180c48f7c3c5#page=5) distinguishes melting from total clearing. The available data do not establish arc duration, voltage or restrike for this capacitor discharge.

The opening time is an **input** to these scenarios. The results show sensitivity to that input. They cannot establish actual clearing, safe interruption, fire safety or survival of other parts. The scenario extremes are not guaranteed bounds.

## Reproduction and conditions

Run `python3 post_melt.py` with ngspice 47 on PATH in this folder. [Source](post_melt.py) and [64 results](post_melt.csv) accompany the [original comparison](README.md). Each case applies a 1 mΩ short from LED+ to bus 0 V after 100 µs, with a 0.5 µs transition, lamp on. It retains the component models and wiring from the board deck. The generator is removed. D1 uses the 25 °C Hongjiacheng 8/20 µs fit. A 10 pF capacitance and 10 MΩ leakage at the ideal DATA current source and choke junction aid convergence.

- Twelve cases use 20, 24 or 26 V, a test supply with 160 or 176 A available at shorted terminals and 0 or 1 µH in the loop. The largest change in nominal melting time from the original cold-resistance comparison was under 0.014 µs.
- Two additional 24 V cases use a 4 A positive source limit, 10 mΩ source resistance and a 24 mΩ, 0.65 µH cable. One adds a charged 1000 µF capacitor with 30 mΩ ESR after the limiter. This illustrative supply can sink return current. It does not model a particular power supply or its shutdown logic.
- Each case first keeps the cold resistance and finds when F1 reaches 0.0640 A²s. Delays and current samples are relative to that instant. Three replays start reducing conductance immediately, 10 µs later or 50 µs later. Conductance decreases linearly over 0.5 µs to 1 nS and stays there. The fourth scenario keeps the cold resistance. Each replay checks the integral at the branch point within 0.2%. No arc model or feedback from heating is assumed.
- Extra I²t and voltage extrema cover the next 100 µs. The rail is `_24V` relative to bus 0 V, immediately upstream of F1. The F2 integral covers the entire short through the end of that window. F2 stays at its cold resistance. Its integral remains below 8.20 A²s in every case.
- A 10 ns maximum time step gives 56 rows. Repeating the 26 V, 176 A, 1 µH and 24 V reservoir cases at 5 ns adds eight rows. Each repeat changed the melting estimate by less than 0.002 µs and the maximum bus voltage by less than 0.04 V. Numerical agreement cannot validate an assumed opening time.
