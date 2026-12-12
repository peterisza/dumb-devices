"""Replay S1 with the measured 8/20 µs TVS envelopes. Emit CSV to stdout."""

import csv
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


SIMULATION = Path(__file__).resolve().parents[1]
SURGE_TIME = 100e-6
STOP_TIME = 700e-6
VECTORS = "v(vbus) v(_24v) i(vtvs) i(vf4) v(uvlo) v(rtn) i(vd9)"
# Shared HJC fit. Retain the estimated slope and cover the sample maxima
# at both measured currents. See the 2026-12-11 workbook in the README.
SLOPE = (45.4 - 34.4) / 110.1 * (36.6 / 100.9)
SAMPLES = {
    "samples_25C": ((175, 37.66), (200, 37.73)),
    "samples_85C": ((175, 40.26), (200, 40.14)),
}
# Room-temperature knees span the datasheet breakdown range. Warm knees are
# inferred. Each envelope sits above the worksheet points at 175 and 200 A.
ENVELOPES = {
    "25_knee_low": (31.1, 37.9),
    "25_knee_mid": (32.8, 37.9),
    "25_knee_high": (34.4, 37.9),
    "85_knee_low": (33.0, 40.4),
    "85_knee_mid": (34.8, 40.4),
    "85_knee_high": (36.9, 40.4),
    "85_plus_0.6V": (37.5, 41.0),
}


def make_deck(case, supply, model):
    deck = case.read_text().split(".control")[0]
    for required in ("RR54 VBUS UVLO 1e+06", "RR55 UVLO RTN 100000",
                     "CC33 UVLO RTN 1e-10", "UVLO RTN TPS26600 params:",
                     "DD9 0 _24V SS56", "XD1 VBUS 0 SMDJ28_PES", "VSUP SUP_s 0 26"):
        if required not in deck:
            raise ValueError(f"{case} missing {required}")
    deck = deck.replace("DD9 0 _24V SS56", "VD9 0 d9meas 0\nDD9 d9meas _24V SS56")
    deck = re.sub(r"(?m)^\.include ../models/(\S+)$",
                  lambda m: f'.include "{SIMULATION / "models" / m[1]}"', deck)
    deck = re.sub(r"(?m)^\.save .*\n", "", deck)
    deck = deck.replace("VSUP SUP_s 0 26", f"VSUP SUP_s 0 {supply}")
    deck = deck.replace("0.001 IC=26", f"0.001 IC={supply}")
    for node in ("VBUS", "_24V", "n24V_CONN"):
        deck = deck.replace(f"v({node})=26", f"v({node})={supply}")
    deck = deck.replace("XF4 n24V_CONN VBUS",
                        "VF4 n24V_CONN f4meas 0\nXF4 f4meas VBUS")
    if model in SAMPLES:
        knee = max(v - SLOPE * i for i, v in SAMPLES[model])
        current = f"max(abs(V(tv))-{knee},0)/{SLOPE}"
    else:
        knee, voltage_at_175a = ENVELOPES[model]
        low_current_slope = (voltage_at_175a - knee) / 175
        current = (f"min(175,max(abs(V(tv))-{knee},0)/{low_current_slope})"
                   f"+max(abs(V(tv))-{voltage_at_175a},0)/0.020")
    clamp = f"""VTVS VBUS tv 0
BTVS tv 0 I=sgn(V(tv))*({current})
CTVSc VBUS 0 4n"""
    return deck.replace("XD1 VBUS 0 SMDJ28_PES", clamp)


def waveform(deck, case_name):
    control = f"""
.control
set wr_singlescale
set numdgt=12
save {VECTORS}
run
wrdata trace {VECTORS}
quit
.endc
.end
"""
    with TemporaryDirectory(prefix="heating-s1-") as temp:
        case = Path(temp) / "case.cir"
        trace = Path(temp) / "trace"
        for step in ("50n", "20n", "10n"):
            case.write_text(deck.replace("0.0007 0 5e-07", "0.0007 0 " + step) + control)
            trace.unlink(missing_ok=True)
            run = subprocess.run([os.environ.get("NGSPICE", "ngspice"), "-b", str(case)],
                                 cwd=temp, capture_output=True, text=True, timeout=60)
            if run.returncode or not trace.exists():
                continue
            data = [tuple(map(float, line.split())) for line in trace.read_text().splitlines()]
            if data and abs(data[-1][0] - STOP_TIME) < 1e-8:
                return step, [point for point in data if point[0] >= SURGE_TIME]
        raise RuntimeError(f"{case_name}: {run.stderr[-750:] or run.stdout[-750:]}")


def duration_below(time, values, threshold):
    total = 0.0
    for ta, tb, a, b in zip(time, time[1:], values, values[1:]):
        if a < threshold and b < threshold:
            total += tb - ta
        elif (a < threshold) != (b < threshold):
            crossing = ta + (tb - ta) * (threshold - a) / (b - a)
            total += crossing - ta if a < threshold else tb - crossing
    return total


def integrate(time, values):
    return sum((tb - ta) * (a + b) / 2
               for ta, tb, a, b in zip(time, time[1:], values, values[1:]))


def measure(job):
    case, supply, model = job
    deck = make_deck(case, supply, model)
    step, data = waveform(deck, case.stem)
    time, vin, vout, tvs, fuse, uvlo, rtn, d9 = zip(*data)
    out_rtn = [a - b for a, b in zip(vout, rtn)]
    uvlo_rtn = [a - b for a, b in zip(uvlo, rtn)]
    reverse = [a - b for a, b in zip(vin, vout)]
    peak = reverse.index(min(reverse))
    return {
        "case": case.stem.removesuffix("_pes"), "supply_V": supply, "model": model,
        "capacitor_peak_abs_V": round(max(map(abs, vin)), 5),
        "in_out_min_V": round(reverse[peak], 5),
        "input_V_at_min": round(vin[peak], 5), "output_V_at_min": round(vout[peak], 5),
        "TVS_A_at_min": round(tvs[peak], 5),
        "time_since_pulse_at_min_us": round((time[peak] - SURGE_TIME) * 1e6, 4),
        "time_below_minus_60V_us": round(duration_below(time, reverse, -60) * 1e6, 4),
        "TVS_peak_abs_A": round(max(map(abs, tvs)), 5),
        "TVS_peak_kW": round(max(a * b for a, b in zip(vin, tvs)) / 1000, 4),
        "fuse_I2t_A2s": round(integrate(time, [i * i for i in fuse]), 6),
        "out_rtn_max_V": round(max(out_rtn), 5),
        "out_rtn_min_V": round(min(out_rtn), 5),
        "time_above_62V_out_rtn_us": round(duration_below(time, [-v for v in out_rtn], -62) * 1e6, 4),
        "uvlo_rtn_max_V": round(max(uvlo_rtn), 5),
        "uvlo_rtn_min_V": round(min(uvlo_rtn), 5),
        "R54_abs_V": round(max(abs(a - b) for a, b in zip(vin, uvlo)), 5),
        "D9_peak_forward_A": round(max(0, max(d9)), 5),
        "max_timestep": step,
    }


if __name__ == "__main__":
    cases = sorted((SIMULATION / "netlist").glob("S1_bus_surge_*_pes.cir"))
    if len(cases) != 4:
        raise RuntimeError("The four original S1 netlists are required.")
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(measure, product(cases, (24, 26), (*SAMPLES, *ENVELOPES))))
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
