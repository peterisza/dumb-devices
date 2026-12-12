#!/usr/bin/env python3
"""Replay 18 W sample-fit S1 traces into the 1M/100k UVLO divider, ngspice 47."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from itertools import product
from math import expm1, log
from pathlib import Path
import re

from layout_review import CANDIDATE, HERE, fault_module, with_fuse
from measured_clamp import PEAK_SAMPLES, tvs_block

BOARD = fault_module(18)
TOP, BOTTOM = 1e6, 100e3
K = BOTTOM / (TOP + BOTTOM)
RTH = K * TOP


def trace(supply, sign, load, model):
    # Same fixture, initial conditions, 452 fuse and fit as layout_review.surges.
    path = BOARD.NET / f"S1_bus_surge_{sign}500V_load{load}_pes.cir"
    deck = with_fuse(path.read_text().split(".control")[0], CANDIDATE)
    original = "XD1 VBUS 0 SMDJ28_PES"
    if deck.count(original) != 1 or BOARD.check_board(deck) != 18:
        raise ValueError(f"{path}: review D1 and RTN before replay")
    deck = deck.replace(original, tvs_block(model)).replace("savecurrents ", "")
    deck = re.sub(r"(?m)^(VSUP SUP_s 0 |CSUP .* IC=)(24|26)$", rf"\g<1>{supply}", deck)
    deck = re.sub(r"(?m)^(\.tran \S+ \S+ 0 )\S+$", r"\g<1>50n", deck)
    points = BOARD.run(deck, "v(vbus) v(rtn) v(_24v)", 700e-6)
    i = next(i for i, p in enumerate(points) if p[0] >= BOARD.START)
    if abs(points[i-1][1] - supply) >= 0.6:
        raise RuntimeError(f"{path}: unsettled supply")
    return points[i-1:]


def response(times, drive, tau):
    # Exact first-order response at trace samples for a piecewise-linear input.
    u = K * drive[0]
    yield u
    for i in range(1, len(times)):
        t = (times[i] - times[i-1]) / tau
        gain = -expm1(-t)
        u += (K * drive[i-1] - u) * gain + K * (drive[i] - drive[i-1]) * (1 - gain / t)
        yield u


def simulate(job):
    supply, sign, load, model = job
    times, bus, rtn, out = zip(*trace(*job))
    reverse = max(o - v for v, o in zip(bus, out))
    fall = max((a - b) * 1e-6 / (t1 - t0)
               for a, b, t0, t1 in zip(bus, bus[1:], times, times[1:]))
    rows = []
    for mode in ("tracking", "fixed_fixture"):
        # Tracking assumes a floating RTN follows negative IN instantaneously.
        # Fixed is a deliberately invalid reverse case, never tie RTN to ground.
        reference = rtn if mode == "tracking" else [0.0] * len(bus)
        drive = [v - r for v, r in zip(bus, reference)]
        peak = max(map(abs, drive))
        for pf in (0, 100, 1000):
            cap = pf * 1e-12
            tau = RTH * cap
            uv = list(response(times, drive, tau)) if cap else [K * v for v in drive]
            rt = max(abs(v - u) for v, u in zip(drive, uv))
            rows.append(dict(
                supply_V=supply, surge_V=int(f"{sign}500"), load=load, model=model,
                RTN=mode, C_pF=pf, tau_us=round(tau*1e6, 3),
                UVLO_RTN_min_V=round(min(uv), 4), UVLO_RTN_max_V=round(max(uv), 4),
                R50_abs_V=round(rt, 4), R50_peak_mW=round(1e3*rt**2/TOP, 4),
                R51_peak_mW=round(1e3*max(map(abs, uv))**2/BOTTOM, 4),
                IN_RTN_min_V=round(min(drive), 4), IN_RTN_max_V=round(max(drive), 4),
                OUT_IN_max_V=round(reverse, 4), IN_fall_V_per_us=round(fall, 3),
                bridge_C_peak_nJ=round(0.5*cap*peak**2*1e9, 3),
                bridge_R51_peak_mW=round(1e3*peak**2/BOTTOM, 4)))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "uvlo-surge.csv")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    jobs = product((24, 26), ("-", "+"), ("off", "on"), PEAK_SAMPLES)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows = [r for result in pool.map(simulate, jobs) for r in result]
    with args.out.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} results written to {args.out}")
    print("Ideal 0→20 V step to 0.24 V and 1.19 V, then 20→0 V to 1.10 V (µs)")
    for pf in (0, 100, 1000):
        us = RTH * pf * 1e-6
        print(pf, "pF:", *(round(-us * log(r), 3) for r in
                           (1 - 0.24/(20*K), 1 - 1.19/(20*K), 1.10/(20*K))))


if __name__ == "__main__":
    main()
