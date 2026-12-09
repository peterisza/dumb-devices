# 2-channel controller DATA common-mode emission

The ngspice 47 model puts continuous 10 kbaud `0x55` traffic **2.7 dB above** the assumed common-mode voltage average limit. The worst quasi-peak reading is 5.9 dB below its modeled limit. At 20% framed traffic the modeled average is 11.3 dB below its limit.

| Test traffic | Worst voltage QP margin | Worst voltage average margin | Lowest current margin |
| --- | ---: | ---: | ---: |
| Continuous, 100% | +5.86 dB | -2.71 dB | +48.26 dB |
| Hypothetical 60% | +6.08 dB | +1.73 dB | +53.80 dB |
| 20% framed | +7.59 dB | +11.27 dB | +57.10 dB |
| 2% framed | +20.86 dB | +31.27 dB | +69.04 dB |

Positive margin is below the assumed limit. The 60%, 20% and 2% cases are fixture traffic levels. The model drives the fitted isolator and transmitter directly and treats firmware traffic scheduling as outside the fixture.

## Method

- Use the schematic-derived isolated channel with its fitted HL2310A transmit FET, 330 pF slope capacitor, BCP53-16 pull-up and 1 nF rise limiter. The KiCad XML and production IPC pin connectivity agree. The current model uses 1.3 µF effective capacitance for the fitted nominal 10 µF reservoir at 24 V.
- Connect the channel to a 24 V supply and 30 equivalent receivers through the legacy 1 m three-wire fixture. Compare 10 m and 100 m equivalent downstream bus cable and 20 pF or 100 pF EUT-to-plane stray capacitance. The downstream return is connected to the reference plane through 150 Ω. Measure the mean wire voltage and summed wire current at the remote end of the fixture.
- Analyze the legacy EN 55032 Class B asymmetric-limit comparison curves with the [existing CISPR band-B receiver model](../../../../shared/simulation/data-line-emission/scripts/receiver.py). The receiver gives 66.55 dBµV quasi-peak for the model’s 100 Hz impulse reference of 66 ±1.5 dBµV. Continuous traffic is sampled from 150 kHz to 30 MHz. The framed comparison sweeps 150 kHz to 4 MHz, as in the older fixture. The sample frequency points are recorded with the results.

The fixture models one isolated bus port at a time. USB/common-host coupling, simultaneous transmissions on other ports, layout parasitics, radiated emission, enclosure coupling and product conformity require separate assessment. The three-wire port classification and fixture need validation before applying compliance limits.

## Reproduction

All 2 fitted lines were run independently with the same three fixtures. Summary margins use the lowest result across the lines. [All-line results](all-lines.csv) retain each line’s full summary. The extra transients are in [other-line-netlists](other-line-netlists/).

[Results](results.csv) contain worst margins and frequencies for each case. The [netlists](netlist/) contain the current board’s Line 1 transients with models inlined. The `spectra/` files store individual sweep points and the `*-wave.csv` files contain sampled waveforms. The fixture provenance and receiver calibration are in [measurement.json](measurement.json).

From the hardware repository with Python, NumPy, ngspice, a C compiler and KiCad CLI installed, run `python3 shared/simulation/bus-controller/auxiliary/emissions.py 2ch-bus-controller`. An extracted netlist can also run directly with `ngspice -b /path/to/netlist/case.cir` from a writable directory. It writes `run.raw` there.
