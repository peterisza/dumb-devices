# 0 V contact driver lab access

[Lab measurement guide](../../lab-test-points.md) · [Back view](back.svg)

The six 0.50 mm openings on the back are for high-impedance sensing only. Coordinates in [points.csv](points.csv) are KiCad top-view millimetres. Mirror the view for underside probing. Each pair is 1.50 mm apart. Small local copper extensions widen the VBUS and DATA traces at their probe tips. These additions stay entirely on the bus side.

**Keep K1, K2 and bus GND separate.** A grounded probe or shared instrument return can bridge isolated contacts. Connect probes with power off and check isolation through the complete fixture, including USB and programmer connections. Use [differential or isolated inputs](https://www.tek.com/en/datasheet/floating-measurements-selection-guide) rated for the actual common-mode and differential transients. The simulation IDs identify measurements for a qualified lab. They do not specify a live fault procedure.

## Bus and logic

| Pair | Differential reading | What to capture |
|---|---|---|
| A | TP1 − TP2, VBUS − GND | Fused input near D9 during surge, reversal and startup |
| B | TP3 − TP4, 5V − GND | Logic supply near U8 during startup, DATA traffic and contact switching |
| C | TP5 − TP6, DATA − GND | DATA near the U10 transmit branch during reception and transmission |

- **S1, M1, P1.** Compare A with U4.1 relative to U4.2, F2.1 to F2.2, D9.2 relative to D9.1 and external supply current. Check the drops across R38, R39 and D2. Measure regulator input across C8 and output across C9, each pad 1 relative to pad 2. Compare B with the local supply across C17 and monitor reset across C16. Measure startup and brownout with neither, one and both relays commanded closed.
- **S2, M2–M4, E1.** Compare C with U4.3 relative to U4.2 and D5.2 relative to D5.1. Check the drop across U10 from DATA on pad 1 toward D8 on pad 2. Monitor Q7 gate or drain (pin 1 or 3) relative to source (pin 2), RX across C21 and the transmit controls at R33.1 and R34.1 relative to GND. Record release, resets and communication recovery.

## Relay control and isolated contacts

| Contact | Drive current | Terminal pair | Relay side of fuse | Terminal clamp |
|---|---|---|---|---|
| K1 | (R36.1 − R36.2) / 270 Ω | U4.5 to U4.6 | U1.3 to U1.4 or C20.1 to C20.2 | D6.2 to D6.1 |
| K2 | (R25.2 − R25.1) / 270 Ω | U4.7 to U4.8 | U2.3 to U2.4 or C19.1 to C19.2 | D7.2 to D7.1 |

- The drive LEDs share their midpoint at R26.1. Compare R26.2 (OUTM) to R26.1 across 510 Ω. Use measured resistance for accurate current readings. Check all four combinations, pulses, sequence timing, refresh timeouts, resets and return to the open state. Confirm actual contact behavior independently of firmware reports. Leave U4.4 unconnected.
- **H1–H3, S3, E1.** Measure contact current independently in each floating external circuit. Compare the terminal voltage with the voltage directly across its relay and record the drop across F1 for K1 or F3 for K2. Pad 2 faces the terminal and pad 1 faces the relay. Record open-state leakage including AC displacement current, closed-state drop, both surge polarities and recovery. Confirm fuse continuity and isolation after stress. Check whether closed-contact surge interrupts the fuse and whether open-contact voltage exceeds the capacitor rating.
