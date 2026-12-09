# 4-channel bus controller transient and fault simulation

Generated 2026-12-09 from `4ch-bus-controller.kicad_sch` with ngspice 47. Native KiCad XML and production PCB IPC-D-356 agree on 516 pins across 201 components and 138 nets.

**52 pass, 44 fail, 64 review, 0 invalid** across 160 cases.

| Condition | Measured in the model |
| --- | --- |
| S1 power surge | The +500 V high-clamp cases at 26 V reached **55.01 V** across the 50 V input capacitors (C10/C14/C38/C48). The ES2JW reverse voltage peaked at **92.55 V** against its 600 V rating. |
| S2 DATA surge | With the 6 Ω and 30 Ω PTC models, the LM393 sense input reached **−0.668 to −0.654 V** against its −0.3 V limit. On +1 kV while transmitting, the 30 Ω PTC reached **49.28 V** against 48 V. The 2 kV C9196 capacitors (C25/C24/C32/C42) reached **57.73 V** on positive pulses and **72.57 V** on negative pulses. These results use a modeled DATA TVS clamp and generic comparator input clamps. |
| M1 reverse power | At −26 V, the [typical diode leakage estimates](bench/reverse-polarity-leakage.csv) give regulator VIN **−8 to −11 mV at 25 °C** and **−70 to −102 mV at 75 °C**. The regulator datasheet does not specify a negative VIN limit. |
| H1/H2 DATA shorts | The modeled limits held. The pull-up transistor dissipated **0.243 W** at the end of the DATA-to-0 V short. |
| H3 cross-line DATA shorts | All 12 modeled cases passed. The shared-return cases settled at **18.89 mA**. With isolated returns, DATA settled near **21 nA** through the fixture’s 1 GΩ reference after a brief charging pulse. |
| E1 contact discharge | Scored limits held in all 32 runs. The ES2JW short-pulse current remains unqualified. |
| M2–M4 wiring faults | M2 and M3 held their scored limits in all 28 runs. Swapping 0 V and DATA in M4 drove the LM393 sense input to **−0.626 V** against −0.3 V. |
| P1 connection to 26 V | The [voltage-dependent capacitor run](capacitor-bias/power-diode-hotplug.csv) with 5 ns steps reached **37.56 V** on the input capacitor and **52.57 A** through the ES2JW, with **2.10 µs** width at half peak. The datasheet gives 50 A for an 8.3 ms half-sine. |

[Method](METHOD.md) · [Run metadata](runs.json) · [All cases](results.csv) · [Limit checks](bench/checks.csv) · [Worst cases](worst_case.csv) · [DATA timestep sweep](bench/data-surge-timesteps.csv)
