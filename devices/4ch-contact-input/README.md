# 4-channel contact input

Reads four potential-free contacts (wall switches, push buttons, window and door reed contacts) and reports them on the Dumb Devices bus. An optional temperature and humidity sensor (GXHT30C) turns it into a "poor man's touch panel" behind an ordinary switch.

The bus circuit and eight-position terminal block come from the 0 V contact relay. The 30.05 × 30.05 mm PCB has an inboard debug header and 2.00 mm, 45° corner cuts at the wire-entry end. Its enclosure adapts the junction-box shell.

## Terminal (U4, 8 × 3.5 mm)

| Pin | Net | Use |
|---|---|---|
| 1 | 24V_CONN | Bus +24 V |
| 2 | GND | Bus 0 V |
| 3 | DATA | Bus data |
| 4 | GND | COM: common return of the contacts |
| 5–8 | IN1–IN4 | Contact inputs |

A contact between INx and COM reads closed. COM is bus 0 V: route pin 4 to pin 2 with short, wide copper. A COM-to-24 V miswire is then a supply short handled by the supply's limit, not by any part on this board.

## Input circuit (per channel; channel 1 designators)

- R1 10 kΩ 0603 from the switched pull-up rail PU to IN1: about 2.4 mA wetting current at 24 V.
- C1 100 nF, 100 V at the terminal filters ESD and RF. All four input capacitors use Samsung CL21B104KCFNNNE (C28233), an 0805 X7R part rated −55 to +125 °C. They use Samsung's recommended reflow land pattern and mount on the top side. [Datasheet](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/893/CL21B104KCFNNNE_Spec.pdf)
- D1 SMAJ26CA at the terminal clamps surges. Its 26 V standoff covers the bus supply range. The DATA line uses the same part.
- R5 (200 kΩ) and R14 (100 kΩ) divide the input voltage. The model gives about 40 µA of MCU clamp current at 24 V. The earlier 50 V capacitor exceeded its rating in the ±1 kV input surge simulation. With the 100 V capacitor, the worst simulated pulse reached 54.5 V and 0.26 mA of MCU pin injection. [Surge and ESD results](simulation/README.md)
- Thresholds (PY32 VIH 0.7 VDD, VIL 0.3 VDD): IN above about 10.5 V reads open, below about 4.5 V reads closed. A closed contact reads correctly up to about 2 kΩ of contact plus cable resistance. An open input reads correctly down to an 18 V bus.

## Switched pull-up rail

Q1 MMBT5401 (PNP, 150 V) switches VBUS onto PU; Q2 HL2310A drives its base through R19 22 kΩ (about 1 mA base current, forced beta about 10 at the full 9.6 mA load); R18 10 kΩ holds Q1 off; R21 100 kΩ holds Q2 off while the MCU is in reset or blank. PU_EN high = pull-ups on.

C10 4.7 nF from Q1's collector to its base makes Q1 a Miller integrator: PU rises in about 0.1 ms and falls in about 1 ms (R18 sets the turn-off current). Without it, switching four closed contacts put a 9.6 mA step on the bus 24 V wire within a microsecond, which simulated at about 2 dB over a mains-style conducted emission limit at 170 kHz. With it the margin is about 19 dB (see Simulation).

Why it is switched: a closed window contact draws its wetting current all the time. At 2.4 mA and 24 V that is 58 mW per contact. On a bus with dozens of these devices it adds up to watts, and it heats the optional sensor (about 0.35 K per 24 mW in the wall-panel thermal model). Scanning cuts both by the duty cycle.

Suggested firmware: PU on for 2.5 ms every 20 ms, read INx_MCU at the end of the on-time (time constant 10 kΩ × 100 nF = 1 ms plus cable), then PU off. That is 10–15 % duty and at most 50 ms button latency after debouncing. Keeping PU on permanently also works (no sensor fitted, or very long cables), at 58 mW per closed contact. The worst case with the firmware stuck on and all four inputs closed is 0.23 W, which is safe.

Faults: IN shorted to 0 V, to 24 V or to DATA damages nothing. With reverse bus polarity the MCU pins see at most about 55 µA through the 200 kΩ resistors.

Hum on long cables is read only while PU is on, when each input is held by 10 kΩ: 3 nF of coupling to a parallel 230 V cable gives about 1.6 V, far from the 4.5 V / 10.5 V thresholds.

## Optional temperature / humidity sensor

U1 GXHT30C (SHT30-compatible, I²C 0x44, the same part and wiring as the wall panel): ADDR and R to GND, ALERT, nRESET and EP not connected, C5 100 nF, R22/R23 4.7 kΩ pull-ups to 5 V. Leave U1 unfitted (DNP) for the variant without the sensor; R22/R23/C5 can stay.

Layout: put U1 at the board edge facing the enclosure's air opening, as far as possible from U7 (LDO), R38/R39 (2 kΩ supply feed) and D2, with no copper pour under or around it. Firmware should keep the pull-ups scanned (above), measure in single-shot mode, and subtract a self-heating offset as the wall panel does.

## MCU pin map (PY32F002B, TSSOP-20)

| Pin | Port | Net |
|---|---|---|
| 1 | PA5 | IN3_MCU |
| 2 | PA6 | IN4_MCU (ADC ch 3) |
| 3 | PA7 | RX |
| 11 | PB4 | SDA (I2C1, AF6) |
| 12 | PB3 | SCL (I2C1, AF6) |
| 13 | PB2 | TX_INV |
| 14 | PB1 | TX_OFF |
| 15 | PB0 | LED |
| 17 | PA1 | PU_EN |
| 19 | PA3 | IN1_MCU (ADC ch 1) |
| 20 | PA4 | IN2_MCU (ADC ch 2) |
| 5, 6 | PC1, PB7 | 32.768 kHz crystal |
| 8, 18, 4 | PB6, PA2, PC0 | SWDIO, SWCLK, NRST |
| 10, 16 | PB5, PA0 | Unused |

The bus pins match the other PY32 boards. IN1, IN2 and IN4 are also ADC-capable (contact resistance or end-of-line resistor supervision later); IN3 is digital only.

## Parts added to the contact relay's BOM

| Part | LCSC | Status |
|---|---|---|
| 10 kΩ 0603 | C25804 | basic |
| 10 kΩ 0402 | C25744 | basic (as R33) |
| 4.7 nF 50 V 0402 | C1538 | basic |
| 200 kΩ 0603 | C25811 | basic (as R12) |
| 22 kΩ 0402 | C25768 | basic (as R13) |
| 1 kΩ 0402 | C11702 | basic (as R34) |
| 100 kΩ 0402 | C25741 | basic |
| 4.7 kΩ 0402 | C25900 | basic (as R37) |
| 100 nF 50 V 0402 | C307331 | basic (as C16) |
| 100 nF 100 V 0805 | C28233 | basic (C1–C4) |
| MMBT5401 | C8326 | basic |
| SMAJ26CA | C908826 | already on the board (D5) |
| HL2310A | C7420347 | already on the board (Q7) |
| GXHT30C (optional) | C2913569 | extended, as on the wall panel |

The photorelays, their PTCs and TVS diodes, and R25/R26/R36 of the contact relay are gone.

## Status

- The main KiCad project uses the routed inboard-header layout. The [production files](production/) and [enclosure](enclosure/) are for this PCB.
- [Simulation](simulation/README.md) includes the bus tests, input surge and ESD, miswiring, and emissions from scanning 30 m input cables. The project screens peak MCU pin injection at 0.30 mA normally and 3.00 mA during surge, ESD and hot-plug events. The TVS-omitted comparison shows input surge failures at 0.5 kV.
- Firmware, flasher identification and physical prototype testing are pending. The [device page](https://www.dumbdevices.hu/devices/digital-input/) includes the simulation results and manufacturing download.
