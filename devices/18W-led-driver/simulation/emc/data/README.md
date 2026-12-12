# 18 W LED driver DATA emission

The smallest simulated average voltage margin at **60% bus load** was
**+1.821 dB** at 180 kHz. Continuous alternating traffic exceeded the
average comparison level. This supports keeping bus occupancy at or below
96 ms in any 160 ms window.

## Worst margins in dB

Positive margins are below the comparison level. Each column takes its
minimum independently across all three cases on the extended grid.
The table keeps three decimals for comparison with the numerical output.

| Bus load | Voltage quasi-peak | Voltage average | Current quasi-peak | Current average |
| --- | ---: | ---: | ---: | ---: |
| 20% | +7.041 | +11.363 | +55.778 | +61.868 |
| 60% | +5.935 | +1.821 | +54.142 | +52.075 |
| 100% | +5.225 | -2.616 | +53.427 | +47.639 |

The [full results](summary.csv) give the limiting frequencies for both grids.

## Bench and limits of the check

- A floating board transmits alternating bits at 10 kbaud on a 24 V bus
  with the lamp outputs idle. F2 is the 0452002.MRL model.
  The 18 W model includes the R50/R51 divider and C27.
- A 1 m three-wire cable connects the board to the supply, controller
  pull-up and equivalent load of 30 receivers. The remaining bus adds
  100 pF/m on DATA. The cases pair 10 m with 20 pF or 100 pF of board
  capacitance to the reference plane, and 100 m with 20 pF.
- At the supply end, Vcm is the mean wire voltage relative to the plane.
  Icm is the sum of the three wire currents. The simulated Band B receiver
  uses 9 kHz bandwidth and compares both signals with the EN 55032
  Table A.12 Class B curves as a design reference.
- The script repeats five settled cycles and inserts idle intervals. It
  tests 20 ms per 100 ms, 96 ms per 160 ms and continuous transmission.
  These are representative patterns. The model omits PCB parasitics and
  radiated emissions. Hardware measurements are still needed.

The base grid uses 60 logarithmically spaced frequencies from 150 kHz to
30 MHz at 10 ns sampling for 60% and continuous traffic. The 20% case
follows the earlier bus study with 30 frequencies up to 4 MHz at 50 ns.
The extended grid adds 168.5 and 180 kHz, where a finer voltage sweep
found smaller margins. Peaks between sampled frequencies remain possible.

## Reproduce

Extract the entire simulation archive. From the directory containing
`models` and `scripts`, run the following command using Python 3, NumPy
and ngspice on the executable search path.

```sh
python3 emc/data/replay.py > replay.csv
```

Compare `replay.csv` with [summary.csv](summary.csv). The reference run
used ngspice 47, Python 3.11 and NumPy 2.3.2. Small numerical differences
are possible. The [replay script](replay.py) uses the [frozen circuit](bench.inc),
the two model libraries and the receiver in this archive. It needs no
KiCad installation or external schematic.
