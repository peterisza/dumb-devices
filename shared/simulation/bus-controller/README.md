# Isolated controller transient simulations

The runner exports native KiCad schematic XML, compares pin membership with the device's IPC-D-356 netlist, then builds each isolated bus line from the actual fitted components and pin connections. It uses the combination-wave, ESD, power supply, cable, and semiconductor models maintained with the archived controller simulation. An additional comparator model regularizes ideal thresholds for transient solving.

From the repository root, with KiCad CLI, ngspice and Python 3.11 with NumPy 2 installed:

```sh
python3 shared/simulation/bus-controller/transients.py 2ch-bus-controller
python3 shared/simulation/bus-controller/transients.py 4ch-bus-controller
```

Use `--xml` to provide an existing native KiCad XML export, `--out` to write a scratch evidence bundle, or `--prefix` with `--out` to replay selected cases. `KICAD_CLI`, `NGSPICE`, and `DD_TIMEOUT` can select an executable or set the per-case solver timeout. The simulator checks that the XML and IPC pin partitions and pin membership match before running a case.

Each generated evidence bundle includes all case summaries, full numeric limit checks in `bench/checks.csv`, ngspice decks and logs, sampled waveforms, and the model libraries used by those decks. See the device `simulation/METHOD.md` for limits and assumptions.

The power rectifier is selected by its connections between the fuse and the
protected 24 V rail. The DATA sink uses the fitted DSK110. The [ES2JW model](es2jw.lib)
is an analytical estimate. Its reverse voltage is compared to the published
600 V blocking rating. Forward peak current and I²t are reported without
scaling the published 50 A, 8.3 ms half-sine rating. A case receives
`REVIEW` when its ES2JW forward peak exceeds 2 A and all other scored checks
pass. Reverse-polarity cases with this nominal model also receive `REVIEW`
when their scored checks pass because reverse leakage over temperature needs
separate evidence.

The comparator and regulator use explicit local references because ngspice
aliases a terminal named `gnd` to global node 0. The LM393 input voltage is
checked against −0.3 V relative to its local return. The generic negative
clamp current is diagnostic. S2 DATA surge cases cover both the assumed 6 Ω
PTC and the 30 Ω fitted part limit after reflow or tripping. Select, for
example, `--prefix L1_S2_+1000V_tx_ptc30ohm` to reproduce that corner.

For cross-line shorts, the
runner compares the two currents crossing the peer channel boundary at every
sample after contact. The reported residual is the maximum absolute difference.
