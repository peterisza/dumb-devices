"""Replay the relay S3/H2 decks. No production files are changed."""
import csv
import os
from pathlib import Path
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np

HERE = Path(__file__).resolve().parent
DECKS = HERE.parents[1] / "devices/0V-contact-driver/simulation/netlist"
# Typical cold resistance (ohm), typical melting integral (A²s).
FUSES = {"BH250": (3.028, .00046), "BH375": (1.730, .00103),
         "BH500": (.968, .0012), "Bourns500": (.232, .009),
         "Schurter500": (.225, .025)}
OPTIONS = {"BH250": [0, 4.7, 6.8, 8.2, 10, 12, 15, 18, 22, 27], "BH375": [0, 4.7, 8.2], "BH500": [0, 4.7, 8.2],
           "Bourns500": [0, 2.7, 4.7, 10], "Schurter500": [0, 2.7]}


def run(job, step="50n", level=500, rf_scale=1., rs_scale=1., fault_v=24, hot_ratio=1.):
    case, fuse, series, ron = job
    rf, melt = FUSES[fuse]
    rf *= rf_scale
    series *= rs_scale
    fault = case.startswith("H2")
    deck = (DECKS / (case + ".cir")).read_text().split(".control")[0]
    deck = re.sub(r"(?m)^\.save .*\n", "", deck).replace("savecurrents ", "")
    deck, n = re.subn(r"(?m)^(XU1 .* GAQY212GSX params: Ron=)\S+",
                      lambda m: m[1] + str(ron), deck)
    assert n == 1
    # Measure prospective surge stress over the complete pulse. For H2 retain
    # the original circuit's nominal melting model to estimate fault let-through.
    element = (f"XF1 mid N_D6_2 FUSEX params: r={rf} i2t={melt}" if fault
               else f"RF1 mid N_D6_2 {rf}")
    if hot_ratio != 1:
        # Hypothetical heating sensitivity only. With a linear temperature
        # coefficient, constant heat capacity and no cooling, R grows
        # exponentially with integral(I^2 dt). Cap R at the assumed melt value.
        assert not fault and hot_ratio > 1
        element = f"""Bf mid N_D6_2 I=V(mid,N_D6_2)/({rf}*exp({np.log(hot_ratio)}*min(1,max(0,V(heat)))))
Cint heat 0 1n
Bheat 0 heat I=1n*i(Vsense)*i(Vsense)/{melt}
Rleak heat 0 1G
.ic v(heat)=0"""
    original = "XF1 N_U1_3 N_D6_2 FUSEX params: r=3.028 i2t=0.00046"
    assert original in deck
    deck = deck.replace(original, f"Vsense series N_U1_3 0\nRseries mid series {max(series,1e-6)}\n" + element)
    if fault:
        assert "Vstiff s24 x1r 24" in deck
        deck = deck.replace("Vstiff s24 x1r 24", f"Vstiff s24 x1r {fault_v}")
    elif level != 500:
        deck, n = re.subn(r"(?i)(v\(OS_c\)=)([-.0-9]+)",
                          lambda m: m[1] + str(float(m[2])*level/500), deck)
        assert n == 1
    # Resolve melting even with the lowest resistance. Run through the surge tail.
    stop = .0021 if fault else .0007
    deck = re.sub(r"(?m)^\.tran .*", f".tran 10n {stop} 99u {step}", deck)
    if not fault:
        assert "ROS1 OS_x 0" in deck
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "case.cir"
        trace = Path(tmp) / "trace"
        path.write_text(deck + f"""
.control
set wr_singlescale
set numdgt=12
save i(Vsense) v(N_U1_3) v(N_U1_4) v(N_D6_2)
run
wrdata {trace} i(Vsense) v(N_U1_3,N_U1_4) v(N_D6_2,N_U1_4)
quit
.endc
.end
""")
        p = subprocess.run([os.environ.get("NGSPICE","ngspice"), "-b", str(path)], cwd=DECKS,
                           text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if p.returncode or not trace.exists() or "aborted" in p.stdout:
            raise RuntimeError(str(job)+p.stdout[-900:])
        data = np.loadtxt(trace)
    assert np.isfinite(data).all() and data[-1,0] >= stop*.99999, job
    t, i, v, port = data[data[:,0] >= .0001].T
    opened = "closed" not in case and not fault
    if not opened:
        assert abs(v[0]) < 1, job
    integrate = getattr(np, "trapezoid", None) or np.trapz
    cumulative = np.cumsum((i[1:]**2 + i[:-1]**2)*np.diff(t)*.5)
    total = cumulative[-1]
    hit = np.searchsorted(cumulative, melt)
    relay = np.zeros_like(i) if opened else v/ron
    return dict(level_V=fault_v if fault else level, step=step, hot_ratio=hot_ratio, rf_ohm=rf, case=case, fuse=fuse, extra_ohm=series, relay_ohm=ron,
                on_ohm=round(rf+ron+series,3), fuse_peak_A=round(max(abs(i)),3),
                fuse_A2s=round(total,8), pct_typ_melt=round(total*100/melt,2),
                reaches_melt_us=round((t[hit+1]-.0001)*1e6,2) if hit<len(cumulative) else "",
                relay_peak_A=round(max(abs(relay)),3), relay_mJ=round(1000*integrate(relay**2*ron,t),4),
                resistor_mJ=round(1000*total*series,4), contact_cap_V=round(max(abs(v)),3),
                terminal_V=round(max(abs(port)),3))


def jobs():
    for fuse, values in OPTIONS.items():
        for series in values:
            for ron in (.18, .35):
                for case in sorted(DECKS.glob("S3_contact_surge_*.cir")):
                    if ron == .18 or "closed" in case.stem:
                        yield case.stem, fuse, series, ron
                yield "H2_contact_on_24V_supply_ron0.18", fuse, series, ron


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(run, jobs()))
    with (HERE / "results.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
