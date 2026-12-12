# LED driver input protection for the new layouts

**Prototype choice for both boards** · F2 is a [Littelfuse 0452002.MRL, C142852](https://www.lcsc.com/product-detail/C142852.html), 2 A time-delay, 2410. It covers the project's DC interruption target and gives substantial pulse margin. The [historical 1206 comparison](fuse-options.md) explains the previous design. The [2410 alternatives](input-events.md#same-footprint-sourcing) include the electrically equivalent 0454002.MR.

## What the fault test establishes

For LED controlgear, [IEC 61347-2-13:2024](https://webstore.iec.ch/en/publication/64713) uses [IEC 61347-1:2024](https://webstore.iec.ch/en/publication/64758). Clause 11.3, Figure 1 specifies a default test source calibrated at **160–176 A prospective**. Clause 11.4 assesses the assembled controlgear under fault. The project screens F2 against the upper endpoint at the maximum 26 V bus voltage. Actual current after inserting the board can be considerably lower.

The project requires one published DC interruption point covering both voltage and prospective current. This follows the [definition of breaking capacity](https://www.schurter.com/en/knowledge/fuse-link). The stepwise check is a project rule. Interpolation gives an engineering estimate only. [Hongda 1206T 3 A](https://atta.szlcsc.com/upload/public/pdf/source/20250320/3E31F42E62080041DF0621930ABD2E53.pdf#page=2) lists 300 A at 24 V and 150 A at 32 V. At 26 V the available rating falls 26 A short. On the 8 W board at 26 V, ±500 V/2 Ω, lamps on and off, the 25 °C sample-fit surge also uses up to 0.492 A²s of its typical 1.50 A²s, above Hongda's 0.375 A²s guideline.

The [452 series](https://www.littelfuse.com/assetdocs/littelfuse_fuse_452_454_datasheet?assetguid=8c87aa93-80a7-4ea8-8749-a19ba03901c2) and the [1206 series 470](https://www.littelfuse.com/assetdocs/littelfuse-fuse-470-datasheet?assetguid=a59253e9-8e02-42b7-aee0-a18872a38843) both list 300 A at 32 V DC for 2 A parts. At 26 V, +500 V/2 Ω, lamps on, with the 25 °C TVS fit, the 8 W board uses **61.4%** of the 470's nominal melting integral versus **5.9%** for the 452. Pulse margin motivates the larger package. The 2 A 452 allows 1.50 A continuous after the manufacturer's 25% derating at room temperature. Apply temperature derating separately and include all board current. At 4 A its specified opening window is **1–60 s**. A current-limited or cycling supply can sustain a fault for longer.

## New F2 simulation

The 32 ngspice 47 S1 runs use 24 and 26 V, ±500 V/2 Ω and both lamp states. D1 is the fitted Hongjiacheng 5.0SMDJ28CA using the [8/20 µs sample fits](headroom.md#hongjiacheng-short-pulse-clamp-measurements). Only the TVS curve changes for the hot sensitivity check. Each column gives its own maximum.

| D1 curve | 8 W F2 I²t | 18 W F2 I²t | 8 W / 18 W peak absolute VBUS | 18 W peak OUT − IN |
|---|---:|---:|---:|---:|
| 25 °C | 0.484 A²s | 0.467 A²s | 38.77 / 38.80 V | 63.29 V |
| 85 °C | 0.477 A²s | 0.458 A²s | 41.32 / 41.35 V | 65.84 V |

Both 18 W results meet the project's 70 V transient comparison. [TI](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=6) specifies that exception for 10 ms at 25 °C only. **The hot sensitivity result exceeds the 60 V reverse limit across temperature.** With instantaneous negative IN tracking, OUT−RTN also reaches 63.29 / 65.84 V, above the 62 V absolute limit in both cases. Resolve [RTN limits and input slew](uvlo-surge.md) before release. Peak D1 current reaches 206.5 A, slightly beyond the 200 A sample data. The 452's 8.20 A²s is nominal at 8 ms. [Repeated-pulse endurance](https://www.littelfuse.com/assetdocs/fuseology-selection-guide?assetguid=e0a12d55-c89a-4e06-94e0-9fe3281f889f#page=8) needs hardware evidence.

For D1 shorted, the cold-resistance models reach F2's nominal melting integral in 541–737 µs across both boards at 20/24/26 V, 160/176 A calibration and 0/1 µH. At 26 V, 176 A and 0 µH the simulated peaks to that point are 124.9 A on the 8 W board and 123.1 A on the 18 W board. The models omit arcing, total clearing energy and PCB parasitics. The 452's nominal integral is 5.5 times the old value, so verify that the whole copper path survives until current stops. The downstream [Littelfuse 466](https://www.littelfuse.com/assetdocs/littelfuse_fuse_466_datasheet?assetguid=dbe9bcd7-6072-4adf-bf5b-d33e52a6b90f) fuses have a separate 50 A at 63 V DC interruption rating.

- [8 W, C19 short](../../devices/8W-led-driver/simulation/input-fault/README.md) · F3 reaches up to 194.4 A with C10/C11 discharge. Even the cold series path at 26 V and 176 A prospective gives about 82 A. Obtain separate interruption evidence for F3.
- [18 W, LED+ short to ground](../../devices/18W-led-driver/simulation/input-fault/README.md) · C2 discharges through F1 downstream of the eFuse. The peak through F1 reaches 180.7 A while F2 reaches at most 41.1 A over the corresponding intervals. A capacitor pulse requires separate assessment from the sustained source rating.

Both cases end the peak measurement at the downstream fuse's nominal melting I²t. Verify the actual current decay, interruption and enclosure response during prototype qualification.

## 18 W undervoltage divider and solder-bridge hazard

The assembly review identified a possible fire hazard before firmware starts. On the earlier board a solder bridge from U2.2 (IN) to U2.3 (UVLO) ties VBUS to RTN, exposing the eFuse return circuit to the available fault current. The new connection uses [R50, 1 MΩ, C26083](https://jlcpcb.com/partdetail/C26083) from VBUS to UVLO and [R51, 100 kΩ, C25741](https://jlcpcb.com/partdetail/C25741) from UVLO to RTN. Both UNI-ROYAL 0402 resistors (0402WGF1004TCE and 0402WGF1003TCE) have 1% tolerance, ±100 ppm/°C TCR, 50 V maximum working voltage and 62.5 mW rated power. [C27, 100 pF across R51](uvlo-surge.md), filters short disturbances. All three are JLCPCB Basic parts. U2.5 remains tied to RTN for factory overvoltage protection.

With the bridge, or R50 shorted, IN drives UVLO directly. [TI §9.3.1](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=19) permits that connection to disable undervoltage lockout. R51 then draws at most 0.266 mA and dissipates under 6.90 mW at 26 V, including the temperature allowance below. Loss of lockout is still a fault. R51 open also pulls UVLO high through R50. R50 open or R51 shorted biases the pin towards RTN and selects the factory thresholds. During prototype qualification, check the 2–3 bridge for unintended output, excess heating and unstable restarts during a slow supply ramp and brownout.

For each trip point, use `VIN = Vtrip × (1 + R50/R51) + Ileak × R50` with positive leakage into the pin and RTN at ground during forward operation. [TI §7.5](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=7) gives ±100 nA leakage, 1.175–1.225 V rising and 1.080–1.125 V falling. Independent resistor and leakage corners give the following bounds at U2, before cable and fuse drop.

| Threshold | Factory min / typ / max | Divider min / typ / max at ±1% | Including ±2.01% resistance envelope |
|---|---:|---:|---:|
| Rising | 14.25 / 14.90 / 15.75 V | 12.593 / 13.090 / 13.823 V | 12.364–14.080 V |
| Falling | 13.25 / 13.80 / 14.75 V | 11.567 / 12.100 / 12.703 V | 11.356–12.939 V |

The wider envelope allows independent TCR drift up to 100 °C from 25 °C in addition to initial tolerance. Both trip ranges are below the factory ranges, so the eFuse can remain on deeper into a brownout. At 20, 24 and 26 V across the divider the respective UVLO ranges are 1.744–1.895 V, 2.094–2.272 V and 2.270–2.461 V. At 20 V the divider draws over 17.8 µA against [TI's 20× leakage guideline](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=29) of 2 µA. The startup margin is 5.92 V before series drops. At 26 V R50 sees at most 23.74 V and 0.571 mW, and R51 stays below 0.060 mW in normal operation. Even with the bridge a positive 41.35 V across IN–RTN would place 41.35 V and under 17.45 mW on R51. Check transients relative to RTN, including negative polarity, and thermal derating during prototype qualification. The revised S1 and DC fixtures include the divider, nominal UVLO hysteresis and power-on reset. They approximate RTN as min(IN, 0). That idealised tracking omits the physical return circuit and its transient behaviour.

The [integrated replays](input-events.md) include R50, R51 and C27, with and without a short across U2 pins 2–3. The [ramp study](uvlo-ramp.md) checks threshold corners separately.

## Copper and assembly

- Keep the path from 8 W U1.1 or 18 W U3.6 to F2.1 short and wide. Keep **1.20 mm** between `24V_CONN` and other copper, including pours and the terminal annulus on both sides. The sole exception is the 8 W gap to fused `VBUS`, where the rule is **0.50 mm** and the measured minimum is **0.52 mm**. Keep the fused VBUS connection to D1 and the return to the adjacent ground terminal wide and direct.
- With F2 already open, D1 is disconnected from the incoming terminal. At 26 V the unloaded S1 source reaches **+524 V and −472 V** relative to ground. This is a source estimate. These copper gaps are project margins. Neither the 452's DC rating nor the PCB gap establishes surge withstand across the opened fuse.
- The [452 drawing, p. 4](https://www.littelfuse.com/assetdocs/littelfuse_fuse_452_454_datasheet?assetguid=8c87aa93-80a7-4ea8-8749-a19ba03901c2#page=4) shows a 6.30 × 2.94 × 2.94 mm maximum body, two 1.96 × 3.15 mm lands and a 2.95 mm gap. The rounded dimensions add to 6.87 mm, 0.01 mm above the stated overall span.

**One-time prototype qualification** · Test complete enclosed assemblies at the worst supply, load and temperature. Verify safe interruption and inspect the copper and solder joints after a D1 short. Include current-limited and restarting supplies. Apply both surge polarities to intact units and separately to units with a physically cleared fuse. Require no flashover, restrike, tracking, ejected material, ignition or loss of required insulation. On intact units verify continued operation, component voltage limits and fuse resistance drift over the specified pulse sequence.

### Reproduction

From the repository root run `python3 -B simulations/led-driver-input-protection/layout_review.py` with ngspice 47 on PATH. Use `--out` for a separate CSV. The [runner](layout_review.py) writes [84 cases](layout-review.csv) using the saved circuit models before PCB parasitic extraction.

- The 32 candidate and two comparator runs use [measured_clamp.py](measured_clamp.py) on temporary decks with F2 set to 62.5 mΩ and 8.20 A²s for the 452, or 100.4 mΩ and 0.75625 A²s for the 470.
- The two unloaded cases isolate the supply, coupling network and generator. They omit other bus loads, leakage and the opened fuse's parasitics.
- The 48 fault cases follow the [8 W](../../devices/8W-led-driver/simulation/input-fault/check.py) and [18 W](../../devices/18W-led-driver/simulation/input-fault/check.py) fixtures with the 452 resistance, its own nominal threshold and a 1.5 ms stop time. The `observed_fuse` column identifies the device whose nominal melting threshold ends each peak measurement.

## Surge test interpretation

For an independent lighting controlgear assessment under [EN IEC 61547:2023](https://www.lialabcert.org.uk/standards/7JwnADe8S0MGcFjSK5gnQ8jcSIrWIDvE/BS-EN-IEC-615472023.pdf#page=22), clause 7 permits a single manufacturer-specified supply setting under normal laboratory conditions. Use the nominal 24 V DC. The 25 °C TVS fit represents the room-temperature design case. Clause 5.7 Table 10 concerns AC input ports. Our ±500 V, 2 Ω DC surge is an additional design check. Confirm the finished product’s classification and applied standards before claiming conformity. Where applicable include maximum lamp load, regulated output near 50% and standby. The on/off circuit sweeps alone do not reproduce the full lighting test.

The [18 W nominal and comparison runs](../../devices/18W-led-driver/simulation/short-pulse/README.md) distinguish the TI application example, supply tolerance, timing sensitivity and the effect of the divider. Retain the 26 V and hot-diode checks because normal use includes the upper supply limit. Verify surge recovery and pin stresses separately from the 160–176 A DC fault test.
