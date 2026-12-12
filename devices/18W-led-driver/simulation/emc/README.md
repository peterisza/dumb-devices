# 18 W LED driver conducted emissions

The smallest voltage quasi-peak margin was **24.2 dB** at 150 kHz. A positive margin is below the Class B comparison level. See the [complete table](summary.csv), [spectrum](spectra.png), [waveforms](waveforms.png) and the separate [DATA traffic study](data/README.md). Continuous alternating DATA traffic exceeds the average comparison level.

The PWM runs use a 24 V supply, two 50 µH / 50 Ω measuring networks, idle DATA, 3 m lamp cable and 1.25 kHz PWM. The cases cover 0.75 A on a single channel and two complementary 0.75 A channels. The receiver analyzes the final period of 20. These are circuit estimates without extracted board or enclosure coupling. They do not establish EMC conformity.

From the hardware repository root with ngspice, NumPy and Matplotlib installed, run `python3 devices/18W-led-driver/simulation/scripts/emc_led.py devices/18W-led-driver`. The bundled JSON files contain the simulation data.
