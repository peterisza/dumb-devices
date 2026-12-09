"""Simulation sweeps for the ddbus report.

    python3 -I sim/report.py build/report       (or: make report)

Runs build/ddbus-sim (and build/ddbus-sim-1tpb) many times in parallel and
writes results.json: one entry per run with its group, arguments and results.
"""
import concurrent.futures
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "..", "build")


def runs():
    """(group, label, binary, args) for every run."""
    out = []
    for n in (1, 4, 8, 16, 24, 32):
        for s in range(1, 11):
            out.append(("bringup", f"{n}", "ddbus-sim", [f"devices={n}", f"seed={s}"]))
    for ber in ("0", "1e-4", "3e-4", "1e-3"):
        for s in range(1, 4):
            out.append(("stress", ber, "ddbus-sim",
                        ["devices=32", "presses=100", "messages=100", f"ber={ber}", f"seed={s}", "limit_s=1500"]))
    for msgs in (0, 40):
        for s in range(1, 6):
            out.append(("latency", f"{msgs}", "ddbus-sim",
                        ["devices=16", "presses=5", "spacing_ms=3000", f"messages={msgs}", f"seed={s}"]))
    for dev in (1, 2, 3, 4, 5):
        for ctrl in (0.5, 1, 2, 3):
            for s in range(1, 11):
                out.append(("clocks", f"{dev}/{ctrl}", "ddbus-sim",
                            ["devices=8", "presses=5", "messages=5", f"clocks={dev}", f"ctrl_clock={ctrl}",
                             f"seed={s}", "limit_s=60"]))
    for s in range(1, 6):
        out.append(("short", "short 3-5 s", "ddbus-sim",
                    ["devices=8", "presses=20", "messages=20", "short_s=3,5", f"seed={s}"]))
        out.append(("stuck", "stuck 3-4 s", "ddbus-sim",
                    ["devices=8", "presses=20", "messages=20", "stuck_s=3,4", f"seed={s}"]))
    base = ["devices=16", "presses=50", "messages=50", "ber=1e-4"]
    for s in range(1, 11):
        out.append(("variant", "2 ticks/bit (default)", "ddbus-sim", base + [f"seed={s}"]))
        out.append(("variant", "1 tick/bit", "ddbus-sim-1tpb", base + [f"seed={s}"]))
        out.append(("variant", "no byte check", "ddbus-sim", base + [f"seed={s}", "byte_check=0"]))
        out.append(("variant", "keep random wait", "ddbus-sim", base + [f"seed={s}", "keep_random=1"]))
    return out


def one(item):
    group, label, binary, args = item
    p = subprocess.run([os.path.join(BUILD, binary)] + args + ["json=1"], capture_output=True, text=True)
    line = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else "{}"
    res = json.loads(line)
    return {"group": group, "label": label, "binary": binary, "args": args, **res}


def main():
    outdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BUILD, "report")
    os.makedirs(outdir, exist_ok=True)
    items = runs()
    t0 = time.time()
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as ex:
        for k, r in enumerate(ex.map(one, items)):
            results.append(r)
            if (k + 1) % 50 == 0:
                print(f"{k + 1}/{len(items)} runs, {time.time() - t0:.0f} s", flush=True)
    path = os.path.join(outdir, "results.json")
    with open(path, "w") as f:
        json.dump({"runs": results, "seconds": time.time() - t0}, f, indent=1)
    print(f"{len(results)} runs in {time.time() - t0:.0f} s -> {path}")


if __name__ == "__main__":
    main()
