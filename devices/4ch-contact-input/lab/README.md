# Four-channel contact input lab access

[Lab measurement guide](../../lab-test-points.md) · [Back view](back.svg) · [Front view](front.svg)

All ports share GND. U4 pins 1, 2 and 3 are +24 V, 0 V and DATA. Pin 4 is contact COM, tied to the same GND. Pins 5–8 are IN1–IN4. Use the existing terminal solder joints for raw line voltages. All nine probe windows are Ø0.50 mm and retain at least 0.075 mm of surrounding copper. Use them for sensing only. Coordinates in [points.csv](points.csv) are top-view KiCad millimetres. Mirror the view for the back.

Attach probes with power off. Use [differential or isolated inputs](https://www.tek.com/en/datasheet/floating-measurements-selection-guide) rated for the actual transients, with short leads. Use low-capacitance, high-impedance probes at MCU inputs. The following references identify measurement locations for the simulation scenarios. They do not specify a live surge procedure.

| Group | Access | What to check |
|---|---|---|
| A, front | TP1 VBUS and TP2 GND | S1, P1 and M1. Compare U4.1 to TP1 after F2. TP2 references the terminal return. For the voltage across D9 itself, measure pad 2 against pad 1 directly. Capture input current externally. Check D2, C8 (regulator VIN) and C9 (5 V), each capacitor positive on pad 1. |
| B, back | TP3 RX and TP4 GND | S2, E1, M2–M4 and H2. Compare U4.3 and D5 with the divided receiver signal at U8.3. Monitor PTC U10 from pad 1 to 2, D8 and Q7 gate, source and drain on pins 1, 2 and 3. R33.1 and R34.1 expose TX_INV and TX_OFF. Verify release and communication recovery. |
| C, back | TP5 IN1_MCU, TP6 GND, TP7 PU | S3, E1 and H1/H2. Capture IN1 at U4.5, the switched pull-up rail and the divided input. Compare open and closed contacts with pull-ups on and off. Measure R1 stress across its own pads. Check all channels after stress. |
| D, back | TP8 PU_EN and TP9 GND | Trigger on the scan command at U8.17. Compare Q2 switching, Q1 output at TP7 and the divider settling time against the firmware sample instant. C10 spans the Q1 base and pull-up rail. |

| Input | U4 | TVS / filter | Pull-up | Upper / lower divider | MCU sense |
|---|---|---|---|---|---|
| IN1 | 5 | D1 / C1 | R1 | R5 / R14 | U8.19 or TP5 |
| IN2 | 6 | D3 / C2 | R2 | R6 / R15 | U8.20 |
| IN3 | 7 | D4 / C3 | R3 | R7 / R16 | U8.1 |
| IN4 | 8 | D6 / C4 | R4 | R8 / R17 | U8.2 |

For each input, probe the filter across pads 1 and 2. Lower divider pad 1 gives the MCU voltage and pad 2 the reference. Pad voltage alone cannot establish MCU clamp conduction. Allow for probe and junction charging when interpreting fast waveforms.

J1 pins 1–5 expose GND, SWDIO, 5 V, SWCLK and NRST. Check boot, reset, LED4 and contact reporting. For the U1 temperature and humidity sensor, monitor SCL at R22.2 and SDA at R23.2, verify communication and check the local 5 V supply at C5. Leave the crystal nodes unloaded.
