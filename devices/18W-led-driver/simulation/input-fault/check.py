"""Reproduce the DC fault screen and compare intact F2 surge stress. Python 3.9+, ngspice 47."""
import csv
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
NET = HERE.parent / "netlist"
F2 = "XF2 n24V_CONN VBUS FUSEX params: r=0.047 i2t=1.5"
# Cold ohms, nominal melting A²s and published DC points (V, A).
FITTED = "Hongda 1206T 3A63V C46628515 (fitted)"
PARTS = {
    "Walter 1206T3A63V": (0.025, 2.332, ((63, 50),)),
    # Use the rating listed for C46628515, the 63 V voltage variant.
    FITTED: (0.047, 1.5, ((63, 50),)),
    "Schurter MGA 3410.0037 3A": (0.0241, 0.18, ((125, 300),)),
    "Littelfuse 470 2A": (0.1004, 0.75625, ((32, 300),)),
    "Littelfuse 451 1.5A": (0.063, 0.853, ((32, 300),)),
    "Littelfuse 451 1.6A": (0.058, 1.060, ((32, 300),)),
    "Littelfuse 454 2A": (0.0625, 8.20, ((32, 300),)),
    "Littelfuse 451 2A": (0.0367, 0.530, ((32, 300),)),
    "Littelfuse 451 2.5A": (0.0286, 1.029, ((32, 300),)),
    "Littelfuse 451 3A": (0.0227, 1.650, ((32, 300),)),
    "Littelfuse 476 3A": (0.0277, 1.660, ((125, 300),)),
}
START = 100e-6


def run(deck, vectors, end):
    # Keep relative model includes usable in an unpacked report.
    with tempfile.TemporaryDirectory() as folder:
        data = Path(folder) / "trace"
        control = f"""
.control
set numdgt=14
set wr_singlescale
save {vectors}
run
wrdata trace {vectors}
quit
.endc
.end
"""
        deck = re.sub(r"(?m)^\.save .*\n", "", deck)
        path = Path(folder) / "test.cir"
        deck = deck.replace("../models/", str(NET.parent / "models") + "/")
        deck = re.sub(r"(?m)^\.include (.+)$", r'.include "\1"', deck)
        path.write_text(deck + control)
        proc = subprocess.run([os.environ.get("NGSPICE", "ngspice"), "-b", str(path)],
                              cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if proc.returncode or not data.exists():
            raise RuntimeError(proc.stdout[-1500:])
        rows = [tuple(map(float, line.split())) for line in data.read_text().splitlines()]
        if not math.isclose(rows[-1][0], end) or not all(math.isfinite(x) for row in rows for x in row):
            raise RuntimeError("Incomplete transient: " + proc.stdout[-1000:])
        return rows


def stress(rows, column, melt):
    integral = peak = 0.
    crossing = None
    for a, b in zip(rows, rows[1:]):
        if b[0] <= START:
            continue
        t = max(a[0], START)
        i = a[column] + (b[column] - a[column]) * (t - a[0]) / (b[0] - a[0])
        j = b[column]
        area = (i*i + j*j) * (b[0] - t) / 2
        if integral < melt <= integral + area:
            crossing = (t - START + (b[0] - t) * (melt - integral) / area) * 1e6
        integral += area
        peak = max(peak, abs(i), abs(j))
    return peak, integral, crossing


def fault_rows():
    # Retain the board, operating state, data bias, lamp and cable. Remove
    # BOTH the surge generator and the normal current-limited bench supply.
    original = (NET / "S1_bus_surge_+500V_loadon_pes.cir").read_text()
    if F2 not in original or "XD1 VBUS 0 " not in original:
        raise ValueError("Review the input protection and fault nodes")
    small = "XF3 VBUS _24V FUSEX params: r=0.106 i2t=0.0276" in original
    if not small and "XF1 _24V N_F1_2 FUSEX params: r=0.057 i2t=0.064" not in original:
        raise ValueError("Review the output protection")
    downstream, node, limit = ("F3", "_24V", 0.0276) if small else ("F1", "N_F1_2", 0.064)
    board = original.split("* bus supply ")[0] + "\nLdpu " + original.split("\nLdpu ")[1].split(".save")[0]
    board = re.sub(r"(?m)^XF([123]) (\S+) (\S+) FUSEX params: r=(\S+) .*",
                   r"VF\1 \2 sense\1 0\nRF\1 sense\1 \3 \4", board)
    if "XF2 " in board or "VSUP " in board or "Rlamp " not in board:
        raise ValueError("Review bench extraction")
    for volts in (20, 24, 26):
        for available in (160, 176):
            series = volts / available - 0.010
            for inductance in (0, 1):
                wire = "Lwire feed n24V_CONN 1u" if inductance else "Vwire feed n24V_CONN 0"
                for fault, pin, fuse, threshold in (
                    ("D1 short", "VBUS", "F2", PARTS[FITTED][1]),
                    ("C19 short" if small else "LED+ to GND", node, downstream, limit),
                ):
                    deck = board + f"""
Vdc src 0 {volts}
Rset src sh {series}
Rsh sh feed 10m
{wire}
* Independent calibration branch, A-B linked with zero resistance.
Rcal src cal {series}
Rmeter cal am 10m
Vlink am 0 0
Vctl ctl 0 PWL(0 0 100u 0 100.5u 1)
Bfault {pin} 0 I=V({pin})*(1p+1000*V(ctl)^4)
.options method=gear reltol=1e-3 itl4=80 chgtol=1e-15
.tran 50n 400u 0 50n
"""
                    rows = run(deck, f"i(vlink) i(v{fuse}) v({pin})", 400e-6)
                    cal = rows[-1][1]
                    before = next(r[3] for r in reversed(rows) if r[0] < START - 1e-9)
                    if not math.isclose(cal, available) or not 0.85*volts < before < 1.01*volts:
                        raise ValueError((fault, volts, cal, before))
                    _, _, crossing = stress(rows, 2, threshold)
                    if crossing is None:
                        raise ValueError(f"Review {fault}, no nominal melt within observation window")
                    # Report current only up to the first nominal melt estimate.
                    peak = max(abs(r[2]) for r in rows if START <= r[0] <= START + crossing*1e-6)
                    yield (fault, volts, round(cal, 3), round(series*1000, 5), inductance, fuse,
                           round(before, 3), round(peak, 3), threshold, round(crossing, 3))


def rating_rows():
    # Conservative project screen against the entire prospective current range.
    # The IEC product verdict requires observing the assembled unit under fault.
    for part, (_, _, points) in PARTS.items():
        # Both conditions must be met by the same published test point.
        covered = any(v >= 26 and a >= 176 for v, a in points)
        evidence = " / ".join(f"{a} A at {v} V" for v, a in points)
        yield part, evidence, 26, 176, "covered" if covered else "insufficient evidence"


def surge_rows():
    cases = sorted(NET.glob("S1_bus_surge_*.cir"))
    if len(cases) != 8:
        raise ValueError("Review S1 coverage")
    for part, (ohms, melt, _) in PARTS.items():
        for case in cases:
            deck = case.read_text().split(".control")[0]
            if F2 not in deck or "RSG1 SG_x 0" not in deck:
                raise ValueError("Review S1 netlist")
            # Keep FUSEX conducting even if demand exceeds the nominal melting integral.
            deck = deck.replace(F2, f"XF2 n24V_CONN VBUS FUSEX params: r={ohms} i2t=10000")
            for step in ("500n", "100n", "50n", "20n"):
                try:
                    rows = run(deck.replace("0.0007 0 5e-07", "0.0007 0 " + step),
                               "i(v.xf2.vs) v(n24V_CONN) v(VBUS)", 700e-6)
                    break
                except RuntimeError:
                    if step == "20n":
                        raise
            supply = int(re.search(r"(?m)^VSUP SUP_s 0 (\d+)", deck)[1])
            peak, demand, _ = stress(rows, 1, melt)
            drop = max(abs(r[2]-r[3]) for r in rows if r[0] >= START)
            yield (part, case.stem, supply, step, ohms, melt, round(peak, 3), round(drop, 3),
                   round(demand, 6), round(100*demand/melt, 2))


def write(name, header, rows):
    results = list(rows)
    with (HERE / name).open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header.split())
        writer.writerows(results)
    print(name, len(results), flush=True)


if __name__ == "__main__":
    write("ratings.csv", "F2 documented_DC_points supply_max_V prospective_max_A rating_screen", rating_rows())
    write("fault.csv", "fault supply_V calibrated_A setting_mohm loop_uH fuse pre_fault_V peak_to_melt_A nominal_A2s nominal_melt_us", fault_rows())
    write("surge.csv", "F2 case supply_V max_step_s cold_ohm nominal_A2s peak_A peak_drop_V demand_A2s percent_nominal", surge_rows())
