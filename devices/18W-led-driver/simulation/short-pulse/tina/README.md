# TPS26600 reverse surge calibration

The revised ngspice model follows TI's reverse switch and return voltage more closely. **It still predicts pin voltages beyond the datasheet limits.** The 18 W hardware, fuse and divider are unchanged. The standard 70 runs retain the original timing and ideal return for comparison.

![Output, OUT relative to RTN and IN relative to RTN at 24 V](comparison.png)

## Test conditions

All TI comparisons use the −500 V, 2 Ω surge, the Hongjiacheng 5.0SMDJ28CA 25 °C [8/20 µs sample fit](../README.md) and 0452002.MRL input fuse resistance. The protection path has 350 nF effective input capacitance. OUT sees 100 µF, 80 mΩ and 15 nH in series, in parallel with 350 nF. The UVLO divider is 1 MΩ over 100 kΩ with 100 pF across the lower resistor. A fixed enable divider stands in for the GPIO in the matched fixtures.

The [TI TPS26600 transient model](https://www.ti.com/product/TPS2660#design-development) is SLVMBX6, run in TINA-TI 9.3.50.40 SF-TI. The vendor library is separate. The supplied .cir files contain only the external circuit and reference that library. The CSV files contain pin voltages in volts and time in seconds. The pulse begins at 20 ms. Complete TI exports stop 100 µs later. The source definitions, initial charge and load matter.

- **ti24** imposes the input from the original lamps-off board simulation as a piecewise linear voltage source. Simplification error at the original samples was under 10 mV. Both solvers see that same input, so switching cannot change it. This is the only reverse calibration trace.
- **ti26** repeats that setup at 26 V. Slow numerical oscillation around turn-off led us to stop the TI run. [The partial trace](ti26partial.csv) ends 1.239 µs after onset. We compare only the first 1.2 µs. The TI .TRAN settings were 5 ns at 24 V and 500 ns at 26 V with adaptive steps. The replay checks the actual sample times against the imposed waveform and checks that IN and OUT start within 10 mV of the test supply.
- **closed24/26** and **bleed24/26** connect a reduced supply, diode and surge generator to the eFuse. The input is free to change. These complete runs use the same generator in both solvers. They omit the MCU and lamp circuitry. The 1 GΩ unloaded case starts with OUT about 0.71 V above IN in TI, so reverse blocking is already active. The 2.4 kΩ test load changes the initial state. Neither resistor is a proposed board change.
- The additional [16 Ω startup](load24.cir) did not converge in TI’s transient model. No vendor trace was available for that case. It is excluded from the comparisons. The earlier ngspice-only 16 Ω replay remains in the parent study.

## Results

Peak OUT−RTN, in volts. [Matched comparisons](matched.csv) include the initial voltage, individual pin extrema and waveform errors. These are simulation results for one set of model parameters.

| Circuit | Supply | Original ngspice | Revised ngspice | TI |
|---|---:|---:|---:|---:|
| Prescribed IN, calibration | 24 V | 61.322 | 60.930 | 60.928 |
| Source connected, unloaded | 24 V | 62.580 | 61.974 | 61.867 |
| Source connected, unloaded | 26 V | 64.539 | 63.933 | 63.824 |
| Source connected, 2.4 kΩ | 24 V | 61.599 | 60.992 | 61.045 |
| Source connected, 2.4 kΩ | 26 V | 63.565 | 62.959 | 62.997 |

For the prescribed 24 V input, the RMS error in OUT−RTN over 0–25 µs fell from 1.268 V to 0.035 V. With the independent 26 V input the [early OUT waveform](edge.csv) improved from 3.651 V to 0.129 V RMS error over 0–1.2 µs. The largest instantaneous error there is still 0.793 V. Each comparison uses a uniform 1 ns grid to avoid overweighting the solver's dense turn-off samples. The 26 V, 2.4 kΩ peak error decreased from 0.568 V to 0.038 V. The output capacitor starts about 39 mV lower in ngspice. The full waveform error is larger than the peak error because the two solvers differ during recovery.

The [16 paired board runs](board.csv) restore the actual circuit model, with the original 100 µs pre-event hold, both lamp states and both polarities. The largest OUT−RTN values occur with the lamp off under the negative pulse. The 25 °C diode gives **60.96 V at 24 V** and **62.92 V at 26 V** using the revised fit. Changing only D1 to its 85 °C curve gives 63.51 V and 65.47 V. The latter two runs are sensitivity estimates. The eFuse was fitted at room temperature only.

## Limits of this evidence

[TI sections 7.1 and 7.3](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=6) list −0.30 to +62 V for IN and OUT relative to RTN, and a +0.30 V maximum for RTN relative to GND. The 25 °C transient allowance for IN and IN−OUT does not change those entries. On the 24 V calibration trace, TI gives −0.613 V IN−RTN, below −0.30 V for about 19.93 µs, and +0.607 V RTN, above +0.30 V for about 8 ns. The original ideal return concealed both effects. The lower OUT−RTN estimate comes partly from this positive shift of RTN relative to IN. It cannot be counted as extra safety margin.

[TI section 11.1](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=38) recommends a maximum input fall rate of 20 V/µs. The imposed input reaches 190 V/µs and the fitted board about 151 V/µs. Effective capacitance, wiring and board parasitics need verification. The models do not predict damage or establish fire safety. The prototype programme still needs pin measurements under both polarities and load states, recovery checks and verification of safe fault clearing. These are design checks on representative samples, separate from production flashing and self-test.

The 10 ns maximum step is adequate for the broad OUT−RTN peaks. With a 2 ns maximum step, fitted board peaks were 60.9573 and 62.9174 V at 24 and 26 V. **Do not use the coarse RTN maxima to clear the brief positive spike.** At 24 V on the board, the spike changed from +0.316 V at 10 ns to +0.474 V at 0.5 and 0.2 ns. The waveform imposed on the TI model is steeper than that board waveform. The return approximation is empirical and has no independent accuracy guarantee at nanosecond scales.

## How to reproduce

Use Python 3, NumPy and ngspice 47 from this folder. Matplotlib is optional for the graph.

- Run `python3 fit.py` to infer current from both output capacitor branches and fit the 24 V trace. The last 90 ns before opening have triple weight. The rounded curve retains the low-current 150 mΩ slope. The 10 mV crossing occurs at 14.4 ns and the pass switch opens at about 1.011 µs, giving an effective 996 ns delay from that crossing. [TI's 1.5 µs specification](https://www.ti.com/lit/ds/symlink/tps2660.pdf#page=9) uses a different overdrive condition. Keep that nominal timing in the baseline.
- Run `python3 replay.py --out /tmp/led-tps26600` to regenerate the tables, or select `--only board` or `--only reference`. Use `--step 2` for a finer time step in ns. Run `python3 plot.py` for the plot. A separate TINA installation and TI library are necessary only to obtain new vendor traces.
- The fitted variant sets `revfit=1 trev=996n` on U2 in [the project model](../../models/efuse_at8236.lib) and replaces the external BU2RTN source with [TPS26600_RTN](../../models/tps26600_rtn_fit.lib). The return plateau, recovery lag and initial slew come from the 24 V trace. The short positive excursion is an approximation based on the input slope near zero. The 56 mΩ return resistance comes from the [separate negative-output study](https://github.com/peterisza/dumb-devices/tree/main/simulations/led-driver-input-protection/tps26600-negative-output). The fitted option is intended for these surge comparisons. It does not update the current-limit loop, UVLO thresholds, thermal model or absolute ratings.
