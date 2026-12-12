# 18 W LED driver lab access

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

U2 pins 1/2 are IN, 15/16 are OUT, 8 and 17 are RTN, and 9 is GND. The back uses existing copper except for a short insulated VBUS pickup with one tented via by the input pins.

[TI SLVA833D, sections 3–4](https://www.ti.com/lit/pdf/slva833#page=3) gives a comparable 24 V TVS and eFuse circuit. Its clamp, output capacitance and load differ. Its plots do not establish RTN on this board. Keep the reverse-voltage prediction as an estimate until the differential readings resolve it.

## Supply, reverse polarity and startup

- **S1, M1, P1.** Compare A–C with U3.6 relative to U3.5, F2.1 to F2.2, and the post-fuse clamp D1.2 relative to D1.1. Capture both polarities with lamps off and on. Check the input at C19 and the output at C24 and C2, pad 1 relative to pad 2. C2 gives a convenient through-hole check on the charged output. Resolve the short RTN peak and the longer negative IN − RTN interval independently.
- **Undervoltage and recovery.** Check U7 input across C8 and 5 V across C9 or C15. J1.3 relative to J1.1 is a convenient DC check. Monitor reset across C16. Observe UVLO directly across C27 with a low-capacitance probe only if needed. The 100 pF filter is sensitive to probe loading. C10 measures dVdT relative to RTN. R22.2 relative to R22.1 shows the enable command relative to GND. For the actual shutdown pin voltage compare U2.7 to RTN. U2.14 and U8.11 carry the fault signal.

## Load, current protection and output surge

- **H1–H5, S3, E1.** U3.1 is the lamp supply after F1. U3.3 and U3.2 are OUT1 and OUT2. Compare F1.1 to F1.2 together with load current and pair A. Monitor Q1 or Q2 gate pin 4 and drain pins 5–8 relative to source pins 1–3. D6 and D10 pad 2 each connect to the respective output and pad 1 to +24V.
- Measure a shunt drop directly from pad 2 to pad 1 of R47 or R48. The parallel resistance is nominally 50 mΩ. Compare with independent current and record trip timing against PWM at R13.2 or R14.2, the 1 A reference at R16.2, SENSE at R43.2 and the adaptive limit across C23. Use GND for these logic readings. The shunt sees the combined low-side current. It cannot establish current through a supply short that bypasses the MOSFETs.

## DATA, miswiring and recovery

For S2, E1 and M2–M4 monitor DATA at D4.2 relative to D4.1, the receive signal across C21 and the transmit switch at Q6.1 (gate) or Q6.3 (drain) relative to Q6.2. U9.1 is the DATA side of the series protector. Record the drop to U9.2, communication recovery and any resets. Verify input and output behavior again after stress. Keep the high-impedance sense nodes and oscillator free of permanent test leads.
