# 24 V heating valve controller lab access

[Lab measurement guide](../../lab-test-points.md) · [Back view](back.svg)

The six 0.50 mm openings on the back are for high-impedance sensing only. Coordinates in [points.csv](points.csv) are KiCad top-view millimetres. Mirror the view for underside probing. Each pair is 1.27 mm apart. Use terminals for external connections and measure supply and load currents independently.

Connect probes with power off. Check for unintended current paths through instruments, programmers and USB cables. Use short [differential or isolated inputs](https://www.tek.com/en/datasheet/floating-measurements-selection-guide) rated for the actual common-mode and differential transients. Record probe loading, bandwidth, sampling rate, initial rail voltages, temperature, load state and recovery. The simulation IDs identify measurements for a qualified lab. They do not specify a live fault procedure.

**Keep RTN separate from GND.** Connecting them through a ground clip or shared scope return defeats the [TPS26600 reverse protection](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=26). GNDPWR is a third node in the load current path. Keep it separate too.

| Pair | Differential reading | What to capture |
|---|---|---|
| A | TP1 − TP2, +24V − RTN | Maximum output stress with charge retained, minimum during a short |
| B | TP3 − TP4, VBUS − RTN | Input dip during reversal, turn-off and recovery |
| C | TP5 − TP6, RTN − GND | Brief positive excursion and movement below bus return |

Record A, B and C together where possible. Deskew channels first. A + C approximates OUT − GND, B + C approximates IN − GND, and B − A approximates IN − OUT. Local copper and via drops can matter on fast edges. Check marginal readings at the package itself. Capture the leading edge and the longer recovery separately if needed. Compare the appropriate differential trace with the [TI pin limits](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=6).

U7 pins 1/2 are IN, 15/16 are OUT, 8 and 17 are RTN, and 9 is GND. Two tented vias and short rear copper pickups bring the front input and output pours to the probes. The reference contacts use existing copper.

[TI SLVA833D, sections 3–4](https://www.ti.com/lit/pdf/slva833#page=3) gives a comparable 24 V TVS and eFuse circuit. Its clamp, output capacitance and load differ. Its plots do not establish RTN on this board. Keep the reverse-voltage prediction as an estimate until the differential readings resolve it.

## Supply, reverse polarity and startup

- **S1, M1, P1.** Compare A–C with U13.3 relative to U13.2, F4.1 relative to F4.2, D1.2 relative to D1.1 and C19.1 relative to C19.2. Compare both polarities, loaded and unloaded. Check D9.1 relative to D9.2 and the output across C16 during turn-off and recovery. C23 and C24 sample the same rail near the actuator connections.
- **Undervoltage and reset.** Check U16 input across C12, 5 V across C13 or C15 and reset across C18. J1.3 relative to J1.1 is a convenient DC check. R54 feeds U7.3 (UVLO) from VBUS through 1 MΩ. R55 (100 kΩ) and C33 (100 pF) return to RTN. Use a low-capacitance differential probe across C33 (pad 1 minus pad 2) for turn-on and dropout. Include its input impedance and capacitance in the comparison. OVP alone is tied directly to RTN. Check dVdT across C10, enable across R51 (pad 2 relative to pad 1), U7.7 relative to RTN and the fault signal at U7.14 or U8.10 relative to GND.

## Actuator and protection checks

- **N1, H1–H5, S3, E1, B1.** U11 serves channels 1–4 and U12 serves 5–8. Each odd pin is a switched return and its next even pin is +24V. In channel order the MOSFETs are Q1–Q5, Q7–Q9. Check pin 4 gate and pins 5–8 drain relative to pins 1–3 source. Across C25–C32, pad 1 relative to pad 2 gives the respective output relative to GND. Compare turn-off, channel interaction, clamp undershoot and recovery with A–C.
- **Current measurement.** Compare the voltage across R50 (pad 2 IMON relative to pad 1 RTN) with the filtered ADC reading across C17 relative to GND. Record the PWR_BREAK input across C22. Measure the drop from pad 1 to pad 2 of R41 or R42, nominally 50 mΩ in parallel. F5.2 is GNDPWR and F5.1 is the shunt side. A probe across F5 alone reads fuse drop. Cross-check with external load and supply current because faults can bypass the shunt or eFuse.

## DATA and miswiring

For S2, E1 and M2–M4 check U13.1 relative to U13.2, D6.2 relative to D6.1, U14.1 on DATA relative to U14.2 toward the sink diode, RX across C21 and Q6.1 gate or Q6.3 drain relative to Q6.2. Check communication, reset and actuator states after the event. Keep sensitive analog inputs and the oscillator free of permanent leads.
