# 4-channel controller short-pulse TVS sensitivity

The fitted 50 V input reservoir reaches **40.8 V** with the estimated 8/20 µs clamp behavior and **55.0 V** with the high-clamp long-pulse-based model. A nominal long-pulse-based model gives 45.9 V. All three are model estimates at 25 °C. These results call for a hardware clamp measurement before release.

| TVS model | Highest reservoir voltage | Comparison to 50 V rating | Worst input-fuse I²t |
| --- | ---: | --- | ---: |
| Nominal long-pulse-based | 45.86 V | Within rating | 0.461 A²s |
| Higher-clamp long-pulse-based | 55.01 V | Exceeds rating | 0.437 A²s |
| Short-pulse analog estimate | 40.79 V | Within rating | 0.473 A²s |

Every maximum occurs at +500 V and a 26 V supply. The two long-pulse reservoir peaks and all three fuse I²t peaks occur with the transmitter active. The short-pulse reservoir maximum occurs with the transmitter idle. The short-pulse maximum uses **20.3%** of the fitted Walter fuse’s 2.332 A²s nominal melting figure. Walter specifies that figure at a 10 ms opening time. It is a model reference for this faster pulse. Repeated surges and DC fault interruption need separate hardware checks. [Walter fuse series data](https://uploadcdn.oneyac.com/attachments/files/brand_pdf/walter/8D/DD/1206T3A63R.pdf#page=3)

## Test and model

- Use the current schematic-derived isolated channel and run both polarities at 24 V and 26 V, with the transmitter idle or asserted. The source is the archived approximate ±500 V, 2 Ω combination-wave generator with 18 µF coupling and 1.5 mH supply decoupling. Each model covers eight conditions, giving 24 runs per line. Active cases begin idle, then assert TX before the surge. The runner verifies pre-surge bias and generator precharge.
- Keep the fitted Walter 1206T3A63V fuse (LCSC C354897), ES2JW input power diode (LCSC C18199156), DATA TVS and LDO network in the analysis. The nominal 10 µF reservoir uses a 1.3 µF effective capacitance at 24 V. Capacitance variation at transient voltage, layout inductance and component self-heating need additional characterization.
- The fitted Hongjiacheng 5.0SMDJ28CA (LCSC C42371727) gives 34.4 V maximum breakdown and 45.4 V maximum clamp at 110.1 A on the published 10/1000 µs pulse. The comparison uses the older nominal and high-clamp fits and a separate 34.4 V, 36.2 mΩ linear clamp with a 4 nF junction estimate. The 36.2 mΩ comes from transferring the 36.6/100.9 short-to-long resistance ratio from the comparable ST SMC50J28CA to the fitted diode’s long-pulse secant slope. Measure the fitted part’s short-pulse behavior to choose a validated model. [Fitted TVS data](https://jlcpcb.com/partdetail/hongjiacheng-50SMDJ28CA/C42371727) · [ST SMC50J28CA, Table 2](https://www.st.com/resource/en/datasheet/smc50j28ca.pdf#page=3)

## Reproduction

All 4 fitted lines were run independently. The CSV preserves the small numerical differences between lines. [All-line results](all-lines.csv) retain each case. The extra transients are in [other-line-netlists](other-line-netlists/).

[Results](results.csv) record reservoir and LDO voltages, fuse stress and input TVS current for every run. Waveform CSVs cover the worst reservoir case for each model, and the [netlists](netlist/) contain all 24 cases with models inlined. [Measurement provenance](measurement.json) identifies the source schematic and modeled parts.

From the hardware repository with Python, NumPy, ngspice and KiCad CLI installed, run `python3 shared/simulation/bus-controller/auxiliary/short_pulse.py 4ch-bus-controller`. An extracted netlist can also run directly with `ngspice -b /path/to/netlist/case.cir` from a writable directory. It writes `run.raw` there.
