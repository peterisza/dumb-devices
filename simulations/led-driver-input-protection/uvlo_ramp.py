#!/usr/bin/env python3
"""18 W UVLO ramp and supply-dip screen. SI units except time (µs)."""

import argparse
import csv
from itertools import product
from math import expm1, log
from pathlib import Path

# R50 and R51 ±1%, ±100 ppm/K. C27 ±5%, C0G ±30 ppm/K. Allow ΔT = 100 K.
R50, R51, C27 = 1e6, 100e3, 100e-12
R_TOL = 0.0201
C_FACTORS = (0.95 * 0.997, 1.05 * 1.003)
# Voltage thresholds and leakage from TI SLVSDG2G §7.5.
NOMINAL = (R50, R51, C27, 0, 1.19, 1.10)


def corners(bridge):
    bottom = (R51 * (1 - R_TOL), R51 * (1 + R_TOL))
    cap = tuple(C27 * f for f in C_FACTORS)
    if bridge:
        # UVLO tied to IN disables external lockout. Screen POR only.
        yield R50, R51, C27, 0, 4, 4 - 0.275
        for b, c, por, hyst in product(bottom, cap, (3.9, 4.1), (0.25, 0.30)):
            yield R50, b, c, 0, por, por - hyst
    else:
        yield NOMINAL
        top = (R50 * (1 - R_TOL), R50 * (1 + R_TOL))
        yield from product(top, bottom, cap, (-100e-9, 100e-9), (1.175, 1.225), (1.08, 1.125))


def simulate(path, params, bridge):
    """Solve each linear segment exactly, splitting at any interior extremum."""
    a, b, c, leak, rising, falling = params
    gain = 1 if bridge else b / (a + b)
    r = 0 if bridge else gain * a
    tau = r * c * 1e6
    pin = max(0, gain * path[0][1] - leak * r)
    low = high = pin
    on = pin >= rising
    result = {}
    for (t0, v0), (t1, v1) in zip(path, path[1:]):
        dt = t1 - t0
        slope = (v1 - v0) / dt
        start = gain * v0 - leak * r
        m = slope * gain
        delta = start - pin - m * tau

        def value(t):
            if bridge:
                return v0 + slope * t
            return pin + m * t - delta * expm1(-t / tau)

        cuts = [0, dt]
        if tau and m and -delta / (m * tau) > 1:
            turn = tau * log(-delta / (m * tau))
            if turn < dt:
                cuts.insert(1, turn)
        for left, right in zip(cuts, cuts[1:]):
            end = value(right)
            low, high = min(low, end), max(high, end)
            if (on and end > falling) or (not on and end < rising):
                continue
            edge = "fall" if on else "rise"
            assert edge + "_V" not in result, "unexpected repeated threshold crossing"
            target = falling if on else rising
            for _ in range(50):
                mid = (left + right) / 2
                if (value(mid) < target) != on:
                    left = mid
                else:
                    right = mid
            result[edge + "_V"] = v0 + slope * right
            # For dips each time is relative to the start of the corresponding edge.
            ref = 0 if path[0][1] == 0 or on else path[2][0]
            result[edge + "_us"] = t0 + right - ref
            on = not on
        pin = value(dt)
    assert ("fall_V" in result) == ("rise_V" in result)
    assert on == bool(path[0][1])
    result["pin_min_V"] = max(0, low)
    result["pin_max_V"] = high
    result["R51_peak_mW"] = 1e3 * high**2 / b
    return result


def scenarios(v):
    yield "slow", [(0, 0), (100000, v), (105000, v), (205000, 0)]
    for name, floor, dwell, edge in (("dip", 10, 10, 1),
                                     ("brownout", 10, 2000, 100),
                                     ("marginal", 12, 2000, 100)):
        yield name, [(0, v), (edge, floor), (edge+dwell, floor),
                     (2*edge+dwell, v), (2*edge+dwell+500, v)]


def summary():
    for v, bridge in product((20, 24, 26), (False, True)):
        for name, path in scenarios(v):
            nominal, *trials = [simulate(path, p, bridge) for p in corners(bridge)]
            hits = sum("fall_V" in s for s in trials)
            if name == "slow" or (name == "brownout" and not bridge):
                assert hits == len(trials) and "fall_V" in nominal
            elif bridge or (name == "dip" and v > 20):
                assert hits == 0 and "fall_V" not in nominal
            else:
                assert 0 < hits < len(trials)
            row = dict(supply_V=v, case=name, mode="bridge_POR" if bridge else "divider_UVLO",
                       nominal_crosses=int("fall_V" in nominal), corners_crossing=hits,
                       corners_total=len(trials))
            for key in ("rise_V", "fall_V", "rise_us", "fall_us", "pin_min_V", "pin_max_V", "R51_peak_mW"):
                values = [s[key] for s in trials if key in s]
                row[key + "_nom"] = round(nominal[key], 5) if key in nominal else ""
                row[key + "_min"] = round(min(values), 5) if values else ""
                row[key + "_max"] = round(max(values), 5) if values else ""
            yield row


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("uvlo-ramp.csv"))
    args = parser.parse_args()
    rows = list(summary())
    with args.out.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} groups written to {args.out}")
