# Auxiliary bus controller simulations

Run these commands from the hardware repository with Python 3, NumPy, ngspice and KiCad CLI on the path. The emission runner also needs a C compiler for the calibrated receiver’s repetitive detector loop. Use `--line` to select an isolated bus line, and `--out` to direct the results to a separate directory.

```bash
python3 shared/simulation/bus-controller/auxiliary/emissions.py 2ch-bus-controller
python3 shared/simulation/bus-controller/auxiliary/emissions.py 4ch-bus-controller
python3 shared/simulation/bus-controller/auxiliary/short_pulse.py 2ch-bus-controller
python3 shared/simulation/bus-controller/auxiliary/short_pulse.py 4ch-bus-controller
```

The runners export the current KiCad schematic to XML, compare its pin connectivity against the production IPC netlist and use the shared [isolated channel model](../circuit.py). They include the fitted controller DATA driver and pull-up in the bus emission bench. The short-pulse runner changes only the supply TVS model between sensitivity cases. The scope and component assumptions accompany each board’s results.

Each `.cir` file in the evidence ZIP includes its component models. To reproduce a transient without Python, extract the ZIP, open a writable directory and run `ngspice -b /path/to/netlist/case.cir`. It writes a binary `run.raw` waveform to the current directory. The repository runners sample those waveforms and calculate the CSV results.
