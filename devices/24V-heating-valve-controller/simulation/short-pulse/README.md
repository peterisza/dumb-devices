# Bus supply surge at 25 °C

**Estimated.** With an estimated TVS resistance of 36 mΩ, the 50 V input capacitor reaches 41.9 V, compared with 56.1 V in the higher-clamp model. The eFuse reaches 62.3 V versus 69.6 V in the higher-clamp model. Its 70 V transient limit applies at 25 °C. The fitted TVS’s clamping voltage still needs measurement.

## TVS assumption

The [fitted Hongjiacheng 5.0SMDJ28CA](https://datasheet.lcsc.com/lcsc/2410291540_hongjiacheng-5-0SMDJ28CA_C42371727.pdf) specifies a maximum clamp of 45.4 V at 110.1 A on a 10/1000 µs pulse. Its maximum breakdown is 34.4 V. These values give a slope of about 100 mΩ. The sheet lacks a clamp specification for the much shorter bus surge.

A comparable 28 V, 5 kW device, the [ST SMC50J28CA](https://www.st.com/resource/en/datasheet/smc50j28ca.pdf#page=3), has the same long-pulse clamp at 110 A. ST gives 100.9 mΩ for 10/1000 µs and 36.6 mΩ for 8/20 µs. Applying that ratio to the fitted part gives 36.2 mΩ. Similar long-pulse ratings do not establish identical short-pulse behavior.

The alternative model uses a symmetric linear clamp starting at 34.4 V, with a slope of 36.2 mΩ and the original 4 nF capacitance. Both TVS corners use this single estimate. The main and comparison runs use the same Hongda 1206T 3 A 63 V input fuse and ±500 V, 2 Ω test pulses. Each set covers both load states and polarities at 24 V and 26 V. The [component checks](checks.csv) retain any marginal flags. Where a TPS26600 is fitted, excursions beyond 60 V use the 70 V transient absolute maximum specified at 25 °C.

## Input fuse

The largest modeled integral through F4 is 0.467 A²s (31.1% of the typical 1.5 A²s melting integral). The original TVS model gives 0.450 A²s (30.0%). [Hongda](<https://atta.szlcsc.com/upload/public/pdf/source/20250320/3E31F42E62080041DF0621930ABD2E53.pdf#page=2>) recommends a pulse integral at most 25% of the typical melting integral, or 0.375 A²s for this fuse.

Both models keep the fuse below nominal melting during individual pulses. Verify repeated pulses, temperature, layout overshoot and part variation on hardware. DC fault interruption requires its own test.

## Reproduction

Run in the matching hardware checkout with the same dependencies as the device simulation.

```
python3 tools/check-bus-clamp.py devices/24V-heating-valve-controller/simulation
```

The download includes the comparison script. The schematic and production netlist are in the hardware repository.
