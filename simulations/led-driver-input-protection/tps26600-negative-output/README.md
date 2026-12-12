# TPS26600 negative output check

This alternate ngspice 47 model covers **negative OUT with positive IN**. It compares with TI macro-model exports from the 24 V heating-valve fixtures. Hardware behaviour, reverse input and safe operating limits remain separate questions.

From the repository root, run `python3 -B simulations/led-driver-input-protection/tps26600-negative-output/negative_out.py --out /tmp/negative-out --led` with Python 3.10+ and ngspice 47 on PATH. The script writes the two libraries, fitted branch, scratch decks, logs, traces and CSV summaries under the specified output folder. The source netlists stay unchanged.

## Fit and holdouts

See the [DC and dynamic results](summary.csv) and [LED isolation checks](led-check.csv). The script reads the TI TINA-TI exports in `devices/24V-heating-valve-controller/simulation/tina-tps26600`. Only H3 1 m supplies fit data. With positive IN above 5.2 V, |I(IN)| below 2 mA, OUT−RTN below −0.65 V and I(OUT) above 80 mA, 121 samples span 0.089–1.452 A. A line through the measured pairs gives the knee and slope of the conduction path. A separate through-origin fit gives the return resistance.

- While powered, current flows from RTN to OUT as `max(0, (RTN − OUT − 0.608476 V) / 0.500426 Ω)`.
- The RTN pin connects through 56.243 mΩ to an internal reference. Its voltage is min(IN, 0) relative to board ground. This preserves the existing ideal reverse approximation and allows the real RTN node to move. The 4.2–5.2 V interpolation of the branch enable is a numerical choice outside the training range.
- The eight-pin LED subcircuit keeps its 1 MΩ / 100 kΩ / 100 pF external UVLO network. The alternate model owns the RTN drive. Remove the external BU2RTN source or valve RU7RTN tie in the scratch copy. The separate [18 W negative-input study](../../../devices/18W-led-driver/simulation/short-pulse/tina/README.md) uses the fitted return resistance. It omits the negative-output branch because OUT remains positive in its surge runs.

A separate ngspice DC sweep holds IN at 24 V, disables the pass element and forces OUT from −6 to −0.5 V relative to board ground. Interpolating the predicted current at each held-out TI OUT voltage gives the following sample-weighted RMS errors. The direct H3 case extrapolates well beyond the training current.

| Trace | Samples | Without clamp | With clamp | Fitted RTN error |
|---|---:|---:|---:|---:|
| H3 1 m, training | 121 | 873 mA | 0.827 mA | 0.420 mV |
| H3 direct | 2694 | 3831 mA | 4.13 mA | 2.329 mV |
| H1 far end | 21 | 141 mA | 0.211 mA | 0.073 mV |

## Dynamic check

The full valve netlists retain their SS56, wiring, capacitors and actuator loads. Both ngspice versions substitute the LED eFuse and divider. Only the return and negative conduction branch change between versions. The first 40 µs after the short use a 2 ns maximum step. Each minimum is OUT−RTN. NG currents refer to the instant of the local minimum.

| Case | TI | Before | Fitted | Fitted clamp | Fitted pass | TI total OUT |
|---|---:|---:|---:|---:|---:|---:|
| H3 1 m | −1.335 V | −1.416 V | −1.313 V | 1.408 A | 0 A | 1.452 A |
| H3 direct | −4.618 V | −5.135 V | −4.592 V | 7.960 A | 0 A | 8.017 A |
| H1 far end | −0.688 V | −0.674 V | −0.665 V | 0.113 A | 2.163 A | 0.159 A |

The fitted direct H3 minimum is within 27 mV of TI. H1 worsens from 14 to 23 mV error. Its local minimum occurs at 10.24 µs versus 9.86 µs for TI. The local pass element still supplies 2.16 A at this minimum while the TI model draws just 0.53 mA at IN. Forward switching and fast-trip dynamics need separate evidence. All three minima still violate the [TI −0.30 V absolute limit](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=6).

The optional LED check with the original reverse timing covers the first 40 µs of the LED+ short and a −500 V/2 Ω bus pulse at 26 V, lamps off, with Hongjiacheng 5.0SMDJ28CA 8/20 µs sample fits. The LED short stays positive at OUT. The 25 °C and 85 °C TVS curves give unchanged peaks of 63.29 and 65.84 V OUT−RTN with the assumed reverse tracking. The new branch is inactive at these peaks. A successful negative-output fit supplies no basis to relax the 62 V OUT−RTN limit.

At a 1.5 ns maximum step the fitted minima are −1.313, −4.589 and −0.665 V respectively, within 2.8 mV of the 2 ns runs. A 1 ns attempt failed to converge in H1. Use the validated 2 ns setting for reproduction.
