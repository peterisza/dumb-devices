# 4-channel controller lab access

[Lab measurement guide](../../lab-test-points.md) · [Back view](back.svg)

The back has five solder-mask windows per line on existing copper. Coordinates in [points.csv](points.csv) are KiCad top-view millimetres. Mirror the view for underside probing. Each group uses 2.54 mm pitch. All probe windows are Ø0.50 mm with at least 0.075 mm of surrounding copper. Use the connector for external stimuli and the windows for sensing only.

**Keep the returns separate.** Each line has its own GND. GNDD belongs to USB and J1. Use [appropriately rated differential or isolated inputs](https://www.tek.com/en/datasheet/floating-measurements-selection-guide) for the actual common-mode and differential transients. Avoid bridging domains through instruments or the host. Connect probes with power off. Check isolation between domains before energising the fixture. The simulation test IDs below identify scenarios, not a live surge procedure.

| Line | Terminal pins + / − / D | Fused 24 V / GND | Pull-up collector / GND / DATA |
|---|---|---|---|
| 1 | CN1 1 / 2 / 3 | TP1 / TP2 | TP3 / TP4 / TP5 |
| 2 | CN1 4 / 5 / 6 | TP6 / TP7 | TP8 / TP9 / TP10 |
| 3 | CN2 1 / 2 / 3 | TP11 / TP12 | TP13 / TP14 / TP15 |
| 4 | CN2 4 / 5 / 6 | TP16 / TP17 | TP18 / TP19 / TP20 |

## Supply and current limiting

| Line | Fuse / supply TVS / rectifier | Reservoir / regulator input / 5 V | Emitter sense / pull-up | DATA TVS / PTC / diode / sink FET |
|---|---|---|---|---|
| 1 | F1 / D2 / D7 | C10 / C8 / C9 | R16 / Q3 | D3 / U11 / D10 / Q7 |
| 2 | F2 / D5 / D8 | C14 / C12 / C13 | R12 / Q2 | D4 / U10 / D6 / Q6 |
| 3 | F3 / D15 / D16 | C38 / C39 / C40 | R59 / Q8 | D13 / U12 / D14 / Q10 |
| 4 | F4 / D20 / D21 | C48 / C49 / C50 | R92 / Q13 | D17 / U16 / D18 / Q12 |

- **S1, P1, M1** — Compare the terminal, the fused pair and each supply capacitor directly across its pads (1 positive, 2 return). Capture the input clamp, rectifier drop, charging overshoot, regulator VIN and 5 V recovery. For reverse bias, record leakage and minimum VIN. Monitor input current externally.
- **H1–H3, M2** — During idle and transmit, compare collector and DATA to the middle return. Their voltage difference divided by the measured five-resistor string resistance (nominal 500 Ω) estimates pull-up branch current in steady state. Cross-check emitter current from the 33 Ω sense drop (pad 2 minus pad 1). During fast edges account for parasitics. For a cross-line test record both returns independently.
- **S2, M2–M4, E1** — Monitor the DATA TVS node and PTC voltage (pad 1 line, pad 2 sink diode). The FET gate, source and drain are pins 1, 2 and 3. Capture release, receiver response and rail recovery. Check operation after stress. Keep the fixture and probe loading consistent between runs.

## Receiver, isolation and USB

| Line | Sense filter / comparator | Pull-up feedback capacitor | Isolator |
|---|---|---|---|
| 1 | C27 / U1 | C25 | U6 |
| 2 | C26 / U3 | C24 | U5 |
| 3 | C33 / U14 | C32 | U13 |
| 4 | C43 / U18 | C42 | U17 |

Probe the sense filter across pads 1 and 2 with low capacitance. Compare comparator pin 3 to reference pin 2 and observe output pin 1 relative to pin 4. Check negative excursions during S2 and M4. Measure the feedback capacitor directly across its pads. For the isolator, compare host TX/RX on pins 2/3 against pin 4 with line TX_INV/RX on pins 7/6 against pin 5. Check supplies across 1–4 and 8–5.

### USB power and communication

The USB domain uses VBUS and the protected 5 V rail directly. There is no separate 3.3 V rail or USB regulator. Use GNDD for both pairs, keeping all bus-line returns isolated.

| Back pair | Signal | Return | Measurement |
|---|---|---|---|
| I | TP21 | TP22 | VBUS from USB1 pin 1, before the U9 resettable fuse |
| J | TP23 | TP24 | +5VD after U9, feeding U2 and the host side of the isolators |

Compare the two voltages during connection, enumeration and data transfer. To isolate the drop across U9 from wiring and trace losses, measure directly across its pads 1 and 2. C11 pads 1 and 2 or J1 pins 3 and 1 also expose +5VD and GNDD. USB1 pin 4 is GNDD. For data checks use a low-loading differential probe at USB1 pins 3 and 2 (D+ and D−). J1 pins 2 and 4 carry SWDIO and SWCLK.

Each USB supply signal window sits on a 0.16 mm section of back track widened to 0.65 mm. The VBUS and +5VD traces are normally 0.30 and 0.50 mm wide at those positions. Each GNDD partner is on the existing plane, 2.54 mm from its signal. The changes to the back GNDD fill are at least 0.90 mm from D+ and D− copper. The USB data routes and sampled ground coverage on the opposite layer are unchanged.
