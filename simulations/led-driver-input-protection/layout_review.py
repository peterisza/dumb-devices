#!/usr/bin/env python3
"""Replay F2 candidates and the unloaded S1 source with ngspice 47."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from importlib.util import module_from_spec, spec_from_file_location
from itertools import product
from pathlib import Path
import re
import shutil
import tempfile

import measured_clamp

HERE = Path(__file__).resolve().parent
DEVICES = HERE.parents[1] / "devices"
# Nominal cold resistance (ohms), nominal melting integral (A²s).
FUSES = {"452 2A": (0.0625, 8.20), "470 2A": (0.1004, 0.75625)}
CANDIDATE = "452 2A"
# Littelfuse 452/454 share a single electrical table and pad drawing.
ALTERNATES = {"452 1.5A": (0.0930, 3.65), "454 2A": FUSES[CANDIDATE],
              "452 2.5A": (0.0450, 15.0), "452 3A": (0.0340, 20.16),
              "451 2A": (0.0367, 0.530), "Bel 0680L 2A": (0.068, 5.0)}
FUSES.update(ALTERNATES)
BOARDS = (8, 18)
F2 = r"(?m)^XF2 n24V_CONN VBUS FUSEX params: r=\S+ i2t=\S+$"


def fault_module(watts):
    path = DEVICES / f"{watts}W-led-driver/simulation/input-fault/check.py"
    spec = spec_from_file_location(f"fault_{watts}", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def with_fuse(deck, part):
    r, melt = FUSES[part]
    new = f"XF2 n24V_CONN VBUS FUSEX params: r={r} i2t={melt}"
    result, count = re.subn(F2, new, deck)
    if count != 1:
        raise ValueError("Check F2 topology and model parameters")
    return result


def surges(pool, part, jobs):
    # Reuse the sample-fit runner unchanged, with a temporary copy of the input decks.
    with tempfile.TemporaryDirectory() as work:
        for watts in BOARDS:
            folder = Path(f"{watts}W-led-driver/simulation")
            scratch = Path(work) / folder
            (scratch / "netlist").mkdir(parents=True)
            shutil.copytree(DEVICES / folder / "models", scratch / "models")
            for src in (DEVICES / folder / "netlist").glob("S1_bus_surge_*_pes.cir"):
                (scratch / "netlist" / src.name).write_text(with_fuse(src.read_text(), part))
        original = measured_clamp.DEVICES
        try:
            measured_clamp.DEVICES = Path(work)
            rows = list(pool.map(measured_clamp.simulate, jobs))
        finally:
            measured_clamp.DEVICES = original
    for row in rows:
        yield dict(case="S1", F2=part, **row)


def source_only(module, sign):
    # Ideal open after interruption. Retain the complete source and coupling network.
    path = module.NET / f"S1_bus_surge_{sign}500V_loadoff_pes.cir"
    raw = path.read_text()
    deck = raw[raw.index("* bus supply "):raw.index("Ldpu dpu DATA")]
    if "VSUP SUP_s 0 26" not in deck or "RSGk " not in deck:
        raise ValueError("Check surge generator and supply")
    deck += ".options method=gear reltol=1e-4 vntol=1e-6\n.tran 5n 700u 0 10n\n"
    rows = module.run(deck, "v(n24V_CONN)", 700e-6)
    return dict(case="Unloaded source", F2="open", supply_V=26, surge_V=int(f"{sign}500"),
                conn_min_V=round(min(r[1] for r in rows), 3),
                conn_max_V=round(max(r[1] for r in rows), 3))


def fault(job, part=CANDIDATE):
    # Same fixture as input-fault/check.py, with a longer observation window for the 452.
    watts, module, volts, available, inductance, downstream = job
    source = (module.NET / "S1_bus_surge_+500V_loadon_pes.cir").read_text()
    raw = with_fuse(source, part)
    board = raw.split("* bus supply ")[0] + "\nLdpu " + raw.split("\nLdpu ")[1].split(".save")[0]
    board = re.sub(r"(?m)^XF([123]) (\S+) (\S+) FUSEX params: r=(\S+) .*",
                   r"VF\1 \2 sense\1 0\nRF\1 sense\1 \3 \4", board)
    if "XF2 " in board or "VSUP " in board or "Rlamp " not in board:
        raise ValueError("Check the fault fixture")
    name, node, fuse, melt = "D1 short", "VBUS", "F2", FUSES[part][1]
    if downstream:
        if watts == 8:
            name, node, fuse, melt = "C19 short", "_24V", "F3", 0.0276
        else:
            name, node, fuse, melt = "LED+ to GND", "N_F1_2", "F1", 0.064
    series = volts / available - 0.010
    wire = "Lwire feed n24V_CONN 1u" if inductance else "Vwire feed n24V_CONN 0"
    end_us = 2200 if melt > 8.20 else 1500
    deck = board + f"""
Vdc src 0 {volts}
Rset src sh {series}
Rsh sh feed 10m
{wire}
Rcal src cal {series}
Rmeter cal am 10m
Vlink am 0 0
Vctl ctl 0 PWL(0 0 100u 0 100.5u 1)
Bfault {node} 0 I=V({node})*(1p+1000*V(ctl)^4)
.options method=gear reltol=1e-3 itl4=80 chgtol=1e-15
.tran 50n {end_us}u 0 50n
"""
    rows = module.run(deck, f"i(vlink) i(v{fuse}) v({node})", end_us * 1e-6)
    before = next(r[3] for r in reversed(rows) if r[0] < module.START - 1e-9)
    if abs(rows[-1][1] - available) > 0.001 or not 0.85 * volts < before < 1.01 * volts:
        raise ValueError(f"{name} source calibration or initial condition failed")
    _, _, crossing = module.stress(rows, 2, melt)
    if crossing is None:
        raise ValueError(f"No nominal melting threshold reached for {name}")
    peak = max(abs(r[2]) for r in rows if module.START <= r[0] <= module.START + crossing * 1e-6)
    return dict(case=name, F2=part, board_W=watts, supply_V=volts, load="on",
                prospective_A=available, loop_uH=inductance, observed_fuse=fuse,
                peak_to_melt_A=round(peak, 3), nominal_melt_us=round(crossing, 3))


def compare_alternates(pool, modules):
    # Compare like-for-like on the limiting pulse and maximum prospective short.
    for part in ALTERNATES:
        jobs = product(BOARDS, (26,), ("+",), ("on",), measured_clamp.PEAK_SAMPLES)
        yield from surges(pool, part, jobs)
        faults = [pool.submit(fault, (w, modules[w], 26, 176, 0, False), part) for w in BOARDS]
        for result in faults:
            yield result.result()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--alternates", action="store_true", help="compare 2410 sourcing options")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    modules = {watts: fault_module(watts) for watts in BOARDS}
    if args.alternates:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            rows = list(compare_alternates(pool, modules))
        write(rows, args.out or HERE / "fuse-alternates.csv")
        return
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        jobs = product(BOARDS, (24, 26), ("-", "+"), ("off", "on"), ("samples_25C", "samples_85C"))
        rows = list(surges(pool, CANDIDATE, jobs))
        rows += list(surges(pool, "470 2A", [(w, 26, "+", "on", "samples_25C") for w in BOARDS]))
        rows += [source_only(modules[8], sign) for sign in ("-", "+")]
        cases = product(BOARDS, (20, 24, 26), (160, 176), (0, 1), (False, True))
        rows += list(pool.map(fault, ((w, modules[w], *params) for w, *params in cases)))
    write(rows, args.out or HERE / "layout-review.csv")


def write(rows, dest):
    fields = dict.fromkeys(field for row in rows for field in row)
    with dest.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(fields), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} results written to {dest}")


if __name__ == "__main__":
    main()
