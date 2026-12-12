# Wall-panel base

[Lab measurement guide](../../lab-test-points.md) · [Back view](back.svg)

Probe the bare board from the rear with the box removed. Keep the four corner seats, touch headers and slotted sensor area clear. The 0.50 mm openings use a 1.50 mm signal-to-ground pitch. Use fine probes or a short temporary wire pair and remove them before assembly.

- **A, TP1–TP2** — Check VBUS after F2. Compare with U6 pin 1 against pin 2 for the incoming 24 V. For the voltage across D9 itself, measure directly between its front solder joints, pin 2 to pin 1. The rear pair is on a branch of that net.
- **B, TP3–TP4** — Check the U7 input after R38, R39 and D2. Compare the startup ramp and minimum voltage with the output at pair C.
- **C, TP5–TP6** — Capture 5 V startup and droop during buzzer, LED and CO₂ sensor activity. Check touch reset after startup at U8 pin 16 if needed. Measure buzzer drive differentially between its two terminals, which are both driven.
- **Existing access** — U6 pin 3 carries DATA referenced to pin 2. R11 pin 2 gives the divided RX signal against pin 1. J1 pins 1–5 provide GND, SWDIO, 5 V, SWCLK and NRST. Use R58 pin 2 for SCL and R59 pin 2 for SDA with the front removed.

Keep probes off the capacitive channels and CMOD during sensing. Refit the front and test all 16 electrodes with the sensor readings, then check temperature and humidity with the enclosure assembled.
