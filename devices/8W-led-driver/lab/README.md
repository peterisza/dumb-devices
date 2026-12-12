# 8 W LED driver lab access

[Lab measurement guide](../../lab-test-points.md) · [Back view](back.svg)

The six 0.50 mm openings on the back are for high-impedance sensing only. Coordinates in [points.csv](points.csv) are KiCad top-view millimetres. Mirror the view for underside probing. Each pair is 1.50 mm apart. Use terminals for external connections and measure supply and load currents independently.

Connect probes with power off. Check for unintended current paths through instruments, programmers and USB cables. Use short [differential or isolated inputs](https://www.tek.com/en/datasheet/floating-measurements-selection-guide) rated for the actual common-mode and differential transients. Record probe loading, bandwidth, sampling rate, initial rail voltages, temperature, load state and recovery. The simulation IDs identify measurements for a qualified lab. They do not specify a live fault procedure.

**Keep GNDPWR and GND separate.** Bridging them bypasses the current shunt. The supply after F3 uses a small copper extension from an existing via. The remaining windows use existing copper. No drill or paste change is required.

| Pair | Differential reading | What to capture |
|---|---|---|
| A | TP1 − TP2, +24V − GND | Lamp supply after F3, at the C19 branch |
| B | TP3 − TP4, VBUS − GND | Supply after F2, immediately upstream of F3 |
| C | TP5 − TP6, GNDPWR − GND | Switched return near R49, including track drop |

## Source and fault interpretation

For the [DC fault model](../simulation/input-fault/README.md), the calibrated lab supply replaces the normal source at U1.1 and U1.2. The 160–176 A prospective current describes the shorted source terminals before the driver is connected. During the C19 fault, current from the input passes through F2 and F3. C10 and C11 discharge through F3 downstream of F2. U1.4 to U1.2 connects the same two nets as the fault. The lead inductance and fault location can change the pulse. U1.4 to U1.5 is a different fault.

Compare [4 A current limiting](../simulation/input-fault/limited.md) separately. Capture A and B together, the source current and direct F3 voltage at its terminals. The voltage difference alone does not give the instantaneous fuse current during melting. Assess actual interruption and safe failure separately from the computed melting integral.

## Supply, reverse polarity and startup

- **S1, M1, P1.** Compare U1.1 relative to U1.2 with A and B. Check F2.1 to F2.2, the clamp D1.2 relative to D1.1 and the local rails at C10, C11 and C19 across pads 1 and 2. Record both polarities, lamp off and on, input current and recovery.
- **Undervoltage and reset.** Check regulator input across C8, 5 V across C9 or C15, and reset across C16. J1.3 relative to J1.1 is a convenient DC supply check. Q1.1 and Q1.3 relative to Q1.2 show the shunt-driven reset path.

## Load, current protection and output surge

- **H1–H5, S3, E1.** U1.4 supplies LED+ and U1.5 is OUT. Compare A and B during faults. For the actual F3 drop use the front contacts F3.1 minus F3.2 directly, 2.66 mm apart. Pad 1 is VBUS and pad 2 is +24V. Record independent branch current and post-event continuity. A C19 fault or LED+ short to GND bypasses the low-side shunt. A fault from OUT to incoming 24V can bypass both fuses. An observed melting event alone does not demonstrate adequate interruption capability.
- For trip timing compare C with the drop directly from pad 2 to pad 1 of R48 or R49. Their nominal parallel resistance is 0.5 Ω. Check SENSE across C18, the 400 mA reference at R16.2 relative to R16.1 and the adaptive limit across C23. Compare PWM at R14.2 relative to R14.1 with the gate after R45 at Q7.1 relative to Q7.2. Record Q7.3 relative to Q7.2 for drain stress and D5.2 relative to D5.1 for the output clamp.

## DATA, miswiring and recovery

For S2, E1 and M2–M4 monitor DATA at D4.2 relative to D4.1, the receive signal across C21 and the transmit switch at Q6.1 (gate) or Q6.3 (drain) relative to Q6.2. D3.2 is the DATA side of the series diode. Record the drop across U9 from its diode end (pad 1) to the sink (pad 2), communication recovery and any resets. Verify input and output behavior again after stress. Keep the high-impedance sense nodes and oscillator free of permanent test leads.
