"""Rev 1 as drawn on the user's schematic (9 Nov) with D9 = SS56 (60 V 5 A Schottky) instead of DSK110.

Board: eFuse TPS26600 (R_ILIM 5.6k), C19 1 uF 0603 X5R (~0.35 uF at 26 V), C16 10 uF 0805 (~3.5 uF),
D9 rail -> 0 V, 50 mOhm common source shunt, 8 x AON7264E, 1k + 22 nF gate, no D2, no freewheel diodes.
SS56 model fitted to the typical curve (0.41 V @ 0.5 A, 0.44 V @ 0.88 A, ~0.59 V @ 5 A) and a
'max' variant hitting the 0.70 V @ 5 A datasheet maximum (higher series resistance).
"""
import json, sys, itertools
import numpy as np
from multiprocessing import Pool
import run_v1
from engine import Sim
from models import build, probes, TSwitch, add_diode
from run_short import dtfun_factory

DIODES = {
    "SS56_typ": dict(Is=2.1e-5, n=1.54, rs=0.020),
    "SS56_max": dict(Is=2.1e-5, n=1.54, rs=0.042),
    "DSK110": dict(Is=1e-6, n=1.3, rs=0.08),
}
BOARD = dict(src_shunt=0.05, cg_ext=22e-9, rg=1e3, dfw=False, cout_eff=3.5e-6, cout_esr=0.005, cin_eff=0.5e-6, term_caps=140e-9)  # 9 Nov PCB: C19 0805 X7R, C23/C24 added
WIRES = {"dead": (20e-9, 0.005), "30cm": (0.3e-6, 0.02), "1m": (1.0e-6, 0.05), "5m": (3.5e-6, 0.12)}


def with_board(cs):
    run_v1.BASE.clear()
    run_v1.BASE.update(BOARD, rail_diode=DIODES[cs["diode"]])


def short(cs):
    with_board(cs)
    m = run_v1.short_case(dict(cs, d2=False, d3=True, rg=1e3, cg_ext=22e-9, cout_eff=3.5e-6, cout_esr=0.005))
    m["kind"] = "short"
    return m


def surge(cs):
    with_board(cs)
    m = run_v1.surge_case(dict(cs, d2=False, d3=True, cout_eff=3.5e-6, cout_esr=0.005))
    m["kind"] = "surge"
    return m


def railshort(cs):
    t_f = 50e-6
    opt = dict(BOARD, rail_diode=DIODES[cs["diode"]], vbus=cs["vbus"], cable_m=cs["cable"], fet="a7_typ", fault=None,
               loads_on=0, ch1="on", tvs="typ", tvs_efuse=False, rail_clamp=True, efuse=dict(t_ft=cs["tft"]))
    c = build(opt)
    L, R = WIRES[cs["wire"]]
    lw = c.L("out", "rw1", L)
    c.R("rw1", "rw2", R)
    c.add(TSwitch(c.n("rw2"), c.n("0"), 0.003, t_f))
    s = Sim(c)
    pr = probes(c, s)
    pr["i_w"] = s.i(lw)
    r = s.run(0.3e-3, 1e-6, dtfun=dtfun_factory(t_f), probes=pr)
    t = r["t"]; w = t >= t_f; dt = np.diff(t, prepend=t[0]); out = r["out"]; idr = r["i_drc"]
    return dict(cs, kind="railshort", out_min=float(out[w].min()),
                t_out_below_m03_us=float(np.sum(dt[w & (out < -0.3)]) * 1e6),
                t_out_below_m1_us=float(np.sum(dt[w & (out < -1.0)]) * 1e6),
                d9_ipk=float(idr[w].max()), d9_t_above_5A_us=float(np.sum(dt[w & (idr > 5)]) * 1e6),
                d9_I2t=float(np.sum(idr[w] ** 2 * dt[w])), wire_ipk=float(np.abs(r["i_w"][w]).max()),
                efuse_ipk=float(np.abs(r["i_ef"][w]).max()), ef_in_out_max=float((r["vb"] - out)[w].max()),
                ef_in_out_min=float((r["vb"] - out)[w].min()),
                vb_min=float(r["vb"][w].min()), vb_max=float(r["vb"][w].max()), vdd_min=float(r["vdd"][w].min()),
                fuse_I2t=float(np.sum(r["i_fuse"][w] ** 2 * dt[w])),
                efuse_log=[(round(a * 1e6, 2), b, c2, d2) for a, b, c2, d2 in c._ef.log][:4])


def esd(cs):
    """IEC 61000-4-2 contact discharge into the +24V actuator supply pin ('out') or an OUTn drain pin ('drn').
    Drain gets an avalanche path (bv 66 V) because there is no freewheel diode."""
    kv = cs["kv"]
    opt = dict(BOARD, rail_diode=DIODES[cs["diode"]], vbus=24.0, cable_m=1.0, tvs="typ", tvs_efuse=False, rail_clamp=True,
               ch1="off", fault=None, fet="a7_typ", cout_esl=1e-9, rail_diode_l=1.5e-9)
    opt["term_caps"] = None
    if cs.get("unpowered"):
        opt.update(vbus=0.0, i_mcu=0.0, efuse=dict(start_state="OFF", enabled=False))
    c = build(opt)
    if cs.get("unpowered"):
        c.R("vdd", "0", 1000.0)
    c._av = add_diode(c, "src", "drn", "AV", Is=1e-14, n=1.0, rs=0.3, bv=66.0)
    c.C("g150", "0", 150e-12, v0=kv * 1e3)
    c.R("g150", "gx", 330.0)
    c.L("gx", "gy", 30e-9)
    c.C("g3", "0", 3e-12, v0=kv * 1e3)
    c.R("g3", "gz", 266.0)
    c.L("gz", "gy", 100e-9)
    # terminal pin -> board trace to the rail node (D9/C16 sit at the eFuse, a few cm away)
    tgt = cs["pin"]
    if tgt == "out":
        c.L("tpin", "out", 5e-9)
        tgt = "tpin"
    # C23/C24 next to the terminal blocks (both on the +24V pins, ~5 mm away)
    c.C("tpin" if cs["pin"] == "out" else "out", "tc_m", 140e-9)
    c.R("tc_m", "tc_l", 0.01)
    c.L("tc_l", "0", 0.6e-9)
    c.R("gy", tgt, 0.5)
    s = Sim(c)
    pr = probes(c, s)
    n = c.nodes
    pr["i_av"] = (lambda x, s, b=n["AV_m"], d=n["drn"], r=c._av[1]: -(x[b] - x[d]) * r.g)
    g = [n["g150"], n["g3"], n["gx"], n["gz"]]

    def ch(x):
        x = x.copy()
        for k in g:
            x[k] = kv * 1e3
        return x
    s.vstep = 1e4
    r = s.run(400e-9, 2e-11, probes=pr, post_dc=ch)
    t = r["t"]; dt = np.diff(t, prepend=t[0])
    vds = r["drn"] - r["src"]
    return dict(cs, kind="esd", out_min=float(r["out"].min()), out_max=float(r["out"].max()),
                drn_max=float(r["drn"].max()), drn_min=float(r["drn"].min()), vds_max=float(vds.max()),
                gate_max=float(r["gate"].max()), gate_min=float(r["gate"].min()), d9_ipk=float(np.abs(r["i_drc"]).max()),
                t_out_below_m03_ns=float(np.sum(dt[r["out"] < -0.3]) * 1e9),
                ef_in_out_min=float((r["vb"] - r["out"]).min()), ef_in_out_max=float((r["vb"] - r["out"]).max()),
                vdd_max=float(r["vdd"].max()), vgs_max=float((r["gate"] - r["src"]).max()), vgs_min=float((r["gate"] - r["src"]).min()),
                src_min=float(r["src"].min()), src_max=float(r["src"].max()), i_av_pk=float(r["i_av"].max()),
                E_av_uJ=float(np.sum(np.clip(r["i_av"], 0, None) * vds * dt) * 1e6))


def run(job):
    kind, cs = job
    try:
        return dict(short=short, surge=surge, railshort=railshort, esd=esd)[kind](cs)
    except Exception as e:
        return dict(cs, kind=kind, error=repr(e))


def jobs_for(mode):
    J = []
    D = ["SS56_typ", "SS56_max"]
    if mode in ("all", "short"):
        for where, cable, fet, tft, vb, d in itertools.product(["term", "far"], [1.0, 40.0], ["a7_typ", "a7_hot", "a7_stiff"],
                                                              [250e-9, 1e-6], [24.0, 26.0], D):
            J.append(("short", dict(where=where, cable=cable, fet=fet, tft=tft, vbus=vb, diode=d, tstop=0.2e-3)))
    if mode in ("all", "rail"):
        for wire, cable, tft, d in itertools.product(WIRES, [1.0, 40.0], [250e-9, 1e-6], D + ["DSK110"]):
            J.append(("railshort", dict(wire=wire, cable=cable, tft=tft, vbus=26.0, diode=d)))
    if mode in ("all", "bus"):
        for cable, fet, d in itertools.product([1.0, 40.0], ["a7_typ", "a7_stiff"], D):
            J.append(("short", dict(where="bus", cable=cable, fet=fet, tft=250e-9, vbus=26.0, t_isr=2e-6, diode=d, tstop=0.4e-3)))
    if mode in ("all", "surge"):
        for u, tvs, loads, vb, tft, d in itertools.product([500, -500], ["typ", "pess"], ["off", "on"], [24.0, 26.0], [250e-9, 1e-6], D):
            if vb == 26.0 and tvs == "typ":
                continue
            J.append(("surge", dict(u=u, tvs=tvs, loads=loads, vbus=vb, tft=tft, diode=d, tstop=0.6e-3)))
        for u, d in itertools.product([500, -500], D):
            J.append(("surge", dict(u=u, tvs="pess", loads="off", vbus=0.0, tft=250e-9, unpowered=True, diode=d, tstop=0.5e-3)))
    if mode in ("all", "esd"):
        for pin, kv, d, up in itertools.product(["out", "drn"], [4.0, -4.0, 8.0, -8.0], D, [False, True]):
            J.append(("esd", dict(pin=pin, kv=kv, diode=d, unpowered=up)))
    return J


if __name__ == "__main__":
    mode = sys.argv[1]
    J = jobs_for(mode)
    if len(sys.argv) > 2:
        J = J[:int(sys.argv[2])]
    with Pool(2) as p:
        res = p.map(run, J)
    import os; os.makedirs("../results", exist_ok=True)
    json.dump(res, open(f"../results/pcb9nov_{mode}.json", "w"), indent=1, default=str)
    errs = [r for r in res if "error" in r]
    print(len(res), "runs,", len(errs), "errors")
    for e in errs[:5]:
        print(e)
