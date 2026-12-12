#!/usr/bin/env python3
"""Replay the three DATA emission cases from the unpacked simulation archive."""
import csv
import os
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
SIM = HERE.parents[1]
sys.path.insert(0, str(SIM / "scripts"))
os.environ.setdefault("NGSPICE", "ngspice")
import dd
import receiver

CASES = [(10, 20), (100, 20), (10, 100)]
DT = 10e-9
HEADER = ["bus_m", "stray_pF", "load_pct", "signal", "grid",
          "qp_margin_dB", "qp_kHz", "avg_margin_dB", "avg_kHz"]


def waveform(bus_m, stray_pf):
    circuit = (HERE / "bench.inc").read_text()
    circuit = circuit.replace("@BUS@", f"{bus_m * 100e-12:g}")
    circuit = circuit.replace("@STRAY@", f"{stray_pf * 1e-12:g}")
    # Use relative model and output paths, including when the archive path has spaces.
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as work:
        try:
            os.chdir(work)
            dd.LIBS = ["models.lib", "efuse_at8236.lib"]
            for name in dd.LIBS:
                shutil.copyfile(SIM / "models" / name, name)
            raw = dd.run("data", circuit.splitlines(), 3.1e-3, DT, ".",
                         maxstep=1e-7, saves=["i(vprp)", "i(vprg)", "i(vprd)",
                                              "v(aep_p)", "v(aeg_p)", "v(aed_p)", "v(pe)"])
        finally:
            os.chdir(previous)
    # Five complete 0x55 cycles, starting 10 us before a falling edge.
    t = 0.3e-3 + 9 * 0.2e-3 - 10e-6 + np.arange(100000) * DT
    if raw["time"][-1] < t[-1]:
        raise RuntimeError("The transient stopped early")
    current = sum(dd.cur(raw, f"i(vpr{wire})") for wire in "pgd")
    voltage = sum(raw[f"v(ae{wire}_p)"] for wire in "pgd") / 3 - raw["v(pe)"]
    return {name: np.interp(t, raw["time"], signal)
            for name, signal in [("Vcm", voltage), ("Icm", current)]}


def traffic(x, load):
    x = x - x.mean()
    if load == 100:
        return x, DT, np.geomspace(150e3, 30e6, 60)
    # Preserve the shared 20% study's sampling and grid. The 60% case
    # retains full time resolution and the continuous frequency grid.
    step, active_ms, period_ms = (5, 20, 100) if load == 20 else (1, 96, 160)
    pattern = x[::step]
    y = np.full(period_ms * len(pattern), pattern[0])
    y[:active_ms * len(pattern)].reshape(active_ms, -1)[:] = pattern
    y -= y.mean()
    grid = np.geomspace(150e3, 4e6, 30) if load == 20 else np.geomspace(150e3, 30e6, 60)
    return y, DT * step, grid


def margins(signal, load, x):
    y, dt, grid = traffic(x, load)
    freqs = np.append(grid, [168.5e3, 180e3])
    n_env = 1 << int(np.ceil(np.log2(max(2048, len(y) * dt * 80e3))))
    r = receiver.readings(y, dt, freqs, n_env=n_env)
    base = 84 if signal == "Vcm" else 40
    limits = base - 10 * np.minimum(1, np.log(freqs / 150e3) / np.log(500 / 150))
    qp = limits - receiver.db(r[:, 1])
    av = limits - 10 - receiver.db(r[:, 2])
    if not (np.isfinite(qp).all() and np.isfinite(av).all()):
        raise RuntimeError("Invalid receiver reading")
    for label, count in [("base", len(grid)), ("extended", len(freqs))]:
        i, j = np.argmin(qp[:count]), np.argmin(av[:count])
        yield [label, f"{qp[i]:.3f}", f"{freqs[i]/1e3:.3f}",
               f"{av[j]:.3f}", f"{freqs[j]/1e3:.3f}"]


def main():
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(HEADER)
    for bus, stray in CASES:
        signals = waveform(bus, stray)
        for load in (20, 60, 100):
            for name, x in signals.items():
                for row in margins(name, load, x):
                    out.writerow([bus, stray, load, name, *row])
        sys.stdout.flush()


if __name__ == "__main__":
    main()
