# Four-channel AC valve driver

[Lab measurement guide](../../lab-test-points.md) · [Back view](back.svg)

Probe the bare board from the rear before fitting the enclosure. Each pair has 0.50 mm openings on 1.50 mm centres. Use short leads. The three returns connect to board ground. Remove temporary connections before assembly.

## New pairs

- **A, TP1–TP2** — Monitor the supply after Q1, before D2 and D5. Compare against VBUS at F4 during startup, hot plug and input disturbance tests. Use Q1 pins 1 and 2 for gate-to-source voltage and a current probe on the input lead for inrush. Input lead current includes clamp current.
- **B, TP3–TP4** — Monitor the bridge supply VPP near U1. Compare with the reservoir at C2 pins 1 and 2, and the local bridge supply across C19, C18, C17 and C16 for channels 1 to 4. Check D5 reverse voltage directly from its cathode at pin 1 to anode at pin 2.
- **C, TP5–TP6** — Capture both positive and negative excursions on shared ISEN during switching and output fault tests. For local pin stress, check pin 7 against pin 1 on each AT8236. For shunt current, measure directly across R12 and divide by 0.10 Ω. C10 pin 2 against pin 1 gives the filtered MCU input. Check VREF across C23, C22, C21 or C20.

## Existing access

- **Bus and protection** — U9 pins 1, 2 and 3 carry 0 V, DATA and +24 V respectively. F2/F4 are the two ends of the supply fuse. F5/F6 are the two ends of the DATA fuse. F4 exposes VBUS and F6 exposes transmitter-side DATA. For local clamp voltage, use D3 and D1 respectively, each pin 2 against pin 1. C13 spans VBUS and ground. Check divided VBUS at R3 pin 2 against pin 1.
- **Logic and communications** — Use C4 or C8 for the U7 input and C9 for the 5 V output, each pin 1 against pin 2. Compare with C15 at the MCU. J1 pins 1–5 expose GND, OUTPUT_SENSE, 5 V, RX and NRST. Check transmitter drive at R11 pin 1 against pin 2 and transmitter current from the differential voltage across R10 divided by 22 Ω.
- **Valve outputs** — The four U4 pairs are pins 1–2, 3–4, 5–6 and 7–8, driven by U1, U2, U3 and U5 respectively. Both wires of each pair are driven. Measure differentially across each pair and monitor one lead for load current. Check polarity reversal, frequency, RMS voltage, turn-off and inactive channels. Compare with OUTPUT_SENSE and the shared current signal.

The fault simulations flagged overstress on this revision and used conducting links in place of fuse models. Record the actual fuses fitted before testing. These access points do not establish fault or surge withstand.
