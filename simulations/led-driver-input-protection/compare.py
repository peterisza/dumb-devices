"""Replay the LED driver surge comparisons without changing production parts."""
import csv
import importlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = Path(__file__).resolve().parent
DEVICES = HERE.parents[1] / "devices"
BOARDS = {"8": "8W-led-driver", "18": "18W-led-driver"}
FUSES = {"Walter": (0.025, 2.33), "Hongda": (0.047, 1.5)}
# ST electrical characteristics tables, bidirectional versions.
# Maximum breakdown voltage, 8/20 dynamic resistance in ohms, temperature coefficient per K.
TVS = {"SMC30J26CA": (31.9, .0345, .00097),
       "SMC30J28CA": (34.3, .0414, .00098),
       "SMC50J26CA": (31.9, .0302, .00097)}


def write(path, rows):
    rows = list(rows)
    with path.open("w", newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def use_st_clamp(dd, ratings, work):
    # Substitute only the bus TVS. Both original TVS corners use the same
    # ST upper clamp estimate. Other corner-dependent components stay intact.
    vbr, slope, _ = TVS["SMC30J26CA"]
    lib = Path(dd.LIBS[0]).read_text()
    for corner in ("TYP", "PES"):
        name = "SMDJ28_" + corner
        body = f""".subckt {name} a k
B1 a k I=(max(V(a,k)-{vbr},0)+min(V(a,k)+{vbr},0))/{slope}
C1 a k 4n
.ends"""
        lib, count = re.subn(r"(?ms)^\.subckt " + name + r" a k\n.*?^\.ends", body, lib)
        assert count == 1
    model = work / "st.lib"
    model.write_text(lib)
    dd.LIBS[0] = str(model)
    ratings.PARTS["5.0SMDJ28CA"].update(vrwm=26, ppk_1000us=3000)
    run = dd.run

    def with_current(*args, **kwargs):
        data = run(*args, **kwargs)
        # The stock checker reads avalanche current from this diode vector.
        v = dd.V(data, "VBUS")
        data["i(@d.xd1.d1[id])"] = (np.maximum(v-vbr, 0) + np.minimum(v+vbr, 0)) / slope
        return data

    dd.run = with_current


def original_suite(watts, fuse, work):
    # Each board has its own modules with identical names. Run in a fresh process.
    name = BOARDS[watts]
    sim = DEVICES / name / "simulation"
    sys.path.insert(0, str(sim / "scripts"))
    os.environ["DD_SCH"] = str(DEVICES)
    os.environ.setdefault("NGSPICE", "ngspice")
    import dd, ratings, runner
    dd.LIBS = [str(sim / "models" / p) for p in ("models.lib", "efuse_at8236.lib")]
    if fuse == "Hongda-ST":
        use_st_clamp(dd, ratings, work)
        fuse = "Hongda"
    r, melt = FUSES[fuse]
    # The current schematic uses a 2410. Override only F2 in this process.
    value = {"Walter": "1206T3A63V", "Hongda": "1206T 3A63V"}[fuse]
    ratings.PARTS[value].update(r=r, i2t_melt=melt)
    board = importlib.import_module("dev_" + name.split("-")[0].lower())
    board.BASE.setdefault("value_override", {})["F2"] = value
    # Keep the original suite distinct from the additional HJC sample fits.
    results, _ = runner.run_tests(board, str(work), only=["S1_bus_surge_", "S2", "S3"])
    for case in results:
        deck = (work / name / "netlist" / (case + ".cir")).read_text()
        if replace_f2(deck, fuse) != deck:
            raise ValueError(f"{case}: F2 override did not reach the simulated circuit")
    assert results and all("rows" in run for run in results.values())
    (work / "results.json").write_text(json.dumps(results, default=float))


def fuse_rows(st=False):
    for watts in BOARDS:
        for fuse in (["Hongda-ST"] if st else FUSES):
            with tempfile.TemporaryDirectory() as tmp:
                subprocess.run([sys.executable, __file__, watts, fuse, tmp], check=True)
                results = json.loads((Path(tmp) / "results.json").read_text())
            for case, run in results.items():
                rows = run["rows"]
                def peak(ref, prefix):
                    return round(max((x["value"] for x in rows if x["ref"] == ref
                                      and x["quantity"].startswith(prefix)), default=0), 6)
                def flags(verdict):
                    return " | ".join(x["ref"] + " " + x["quantity"] for x in rows
                                      if x["verdict"] == verdict)
                yield dict(board_W=watts, F2=fuse.split("-")[0], case=case, D1_V=peak("D1", "Clamp"),
                           D1_A=peak("D1", "I peak"), D1_W=peak("D1", "Peak power"),
                           F2_A2s=peak("F2", "I2t"), F2_A=peak("F2", "|I|"),
                           reverse_eFuse_V=peak("U2", "IN-OUT reverse") if watts == "18" else "",
                           failed=flags("FAIL"), marginal=flags("MARGINAL"))


def replace_f2(deck, fuse, *, resistive=False):
    """Apply a historical candidate irrespective of the fitted fuse's value."""
    ohm, melt = FUSES[fuse]
    part = (f"VF2 n24V_CONN fs 0\nRF2 fs VBUS {ohm}" if resistive else
            f"XF2 n24V_CONN VBUS FUSEX params: r={ohm} i2t={melt}")
    edited, count = re.subn(r"(?m)^XF2 n24V_CONN VBUS FUSEX params: r=\S+ i2t=\S+$",
                            part, deck)
    if count != 1:
        raise ValueError("Check input-fuse model and net names")
    return edited


def replay(job):
    watts, case, fuse, part, temp = job
    deck = case.read_text().split(".control")[0]
    vbr, slope, alpha = TVS[part]
    factor = 1 + alpha * (temp - 25)
    vbr *= factor
    slope *= factor
    # Symmetric piecewise linear upper clamp estimate. Retain the board
    # model's 4 nF to isolate the effect of the avalanche curve.
    assert "XD1 VBUS 0 SMDJ28_PES" in deck and "VSUP SUP_s 0 26" in deck
    deck = deck.replace("XD1 VBUS 0 SMDJ28_PES", f"""Vtvs VBUS tv 0
Btvs tv 0 I=(max(V(tv)-{vbr},0)+min(V(tv)+{vbr},0))/{slope}
Ctvs VBUS 0 4n""")
    _, melt = FUSES[fuse]
    deck = replace_f2(deck, fuse, resistive=True)
    deck = re.sub(r"(?m)^\.include ../models/(\S+)$",
                  lambda m: '.include "' + str(case.parents[1] / 'models' / m[1]) + '"', deck)
    deck = re.sub(r"(?m)^\.save .*\n", "", deck)
    vectors = "v(VBUS) i(vtvs) i(vf2) v(_24V)"
    for step in ("50n", "20n", "10n"):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "case.cir"
            adjusted, count = re.subn(r"(?m)^\.tran \S+ 0\.0007 0 \S+$", f".tran 5n 700u 0 {step}", deck)
            if count != 1:
                raise ValueError(f"{case.name}: check the transient window")
            path.write_text(adjusted + f"""
.control
set wr_singlescale
set numdgt=12
save {vectors}
run
wrdata trace {vectors}
quit
.endc
.end
""")
            proc = subprocess.run([os.environ.get("NGSPICE", "ngspice"), "-b", str(path)],
                                  cwd=tmp, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            trace = Path(tmp) / "trace"
            if not proc.returncode and trace.exists():
                data = np.loadtxt(trace)
                if np.isfinite(data).all() and np.isclose(data[-1, 0], .0007):
                    break
    else:
        raise RuntimeError(str(job) + proc.stdout[-800:])
    if abs(data[data[:, 0] < 99.9e-6][-1, 1] - 26) > .6:
        raise ValueError(f"{case.name}: unsettled supply")
    t, v, i, current, out = data[data[:, 0] >= .0001].T
    integrate = getattr(np, "trapezoid", None) or np.trapz
    demand = integrate(current**2, t)
    assert demand < melt
    half = t[abs(i) >= max(abs(i))/2]
    return dict(board_W=watts, case=case.stem, F2=fuse, D1=part, TVS_C=temp,
                VBUS_min_V=round(min(v), 3), VBUS_max_V=round(max(v), 3),
                reverse_eFuse_V=round(max(out-v), 3) if watts == "18" else "",
                D1_A=round(max(abs(i)), 2), D1_peak_kW=round(max(i*v)/1000, 3),
                D1_energy_J=round(integrate(i*v, t), 4), D1_FWHM_us=round(np.ptp(half)*1e6, 2),
                F2_A2s=round(demand, 5), F2_percent=round(100*demand/melt, 2), max_step=step)


def tvs_jobs():
    for watts, name in BOARDS.items():
        cases = sorted((DEVICES / name / "simulation/netlist").glob("S1_bus_surge_*_pes.cir"))
        assert len(cases) == 4
        for case in cases:
            for fuse in FUSES:
                for part in TVS:
                    for temp in (25, 85):
                        yield watts, case, fuse, part, temp


if __name__ == "__main__":
    if len(sys.argv) == 4:
        original_suite(sys.argv[1], sys.argv[2], Path(sys.argv[3]))
    elif "--st-only" in sys.argv:
        write(HERE / "st-suite.csv", fuse_rows(st=True))
    else:
        if "--fuses-only" not in sys.argv:
            with ThreadPoolExecutor(4) as pool:
                write(HERE / "tvs.csv", pool.map(replay, tvs_jobs()))
        if "--tvs-only" not in sys.argv:
            write(HERE / "fuses.csv", fuse_rows())
        if len(sys.argv) == 1:
            write(HERE / "st-suite.csv", fuse_rows(st=True))
