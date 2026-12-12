# Radar presence sensor

[Lab measurement guide](../../lab-test-points.md) · [Back view](back.svg)

Probe from the rear before clipping the board into the carrier. Each pair has 0.50 mm openings on 1.50 mm centres. Keep leads clear of the north tab, lower retaining toes, light sensor and radar antenna.

- **A, TP1–TP2** — Check VBUS after F2. Compare with the raw bus at U6 pin 1 against pin 2. The pair is on a branch of VBUS. For the voltage across D9 itself, use its front solder joints, pin 2 to pin 1.
- **B, TP3–TP4** — Capture 3.3 V at startup and through radar bursts. Compare with the module supply at U1 pins 1 and 2. Monitor U7 input at C8 pin 1 against pin 2 on the component side. Record both rails together with module current on an instrumented sample to distinguish lost input headroom from regulator droop.
- **Existing access** — U6 pin 3 carries DATA referenced to pin 2. Check RX on R11 pin 2 against pin 1. J1 pins 1–5 provide GND, SWDIO, 3.3 V, SWCLK and NRST. Use R1 pin 2 for SCL and R2 pin 2 for SDA. U1 pins 3, 4 and 5 expose RADAR_TX, RADAR_RX and RADAR_IO, referenced to pin 2.

Remove temporary connections before assembly. Recheck presence detection and light readings with the final cover in place.
