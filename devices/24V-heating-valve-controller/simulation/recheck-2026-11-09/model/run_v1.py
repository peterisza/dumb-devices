"""rev 1 candidate: eFuse + 50 mOhm common source shunt (2 x 100 mOhm 1206) + 8 x AON7264E,
22 nF gate-to-GND per channel, 1 k gate resistor, 100 k pull-down, no freewheel diodes,
D2 SMAJ26CA across the eFuse, D3 SS210 rail -> GND (unless switched off)."""
import json, sys, itertools
import numpy as np
from multiprocessing import Pool
from engine import Sim
from models import build, probes
from run_short import dtfun_factory, summarize
from run_surge import dtf as surge_dtf

BASE = dict(src_shunt=0.05, cg_ext=22e-9, rg=1e3, dfw=False, cout_eff=0.5e-6)


def short_case(cs):
    t_f = 50e-6
    opt = dict(BASE, vbus=cs.get("vbus", 24.0), cable_m=cs["cable"], fet=cs["fet"], fault=(cs["where"], t_f),
               loads_on=0, ch1="on", tvs="typ", tvs_efuse=cs.get("d2", True), rail_clamp=cs.get("d3", True),
               efuse=dict(t_ft=cs["tft"]))
    for k in ("rg", "cg_ext", "src_shunt", "cout_eff", "cout_esr", "gate_clamp"):
        if k in cs:
            opt[k] = cs[k]
    if cs.get("t_isr") is not None:
        t_off = t_f + cs["t_isr"]
        opt["gate_fun"] = lambda t, t_off=t_off: 5.0 if t < t_off else 0.0
    c = build(opt)
    s = Sim(c)
    r = s.run(cs["tstop"], 1e-6, dtfun=dtfun_factory(t_f), probes=probes(c, s))
    m = summarize(r, c._ef, t_f)
    t = r["t"]; dt = np.diff(t, prepend=t[0]); w = t >= t_f
    vds = r["drn"] - r["src"]
    p = r["i_fet"] * vds
    m["fet_ppk_W"] = float(np.max(p[w]))
    m["fet_E_total_mJ"] = float(np.sum(p[w] * dt[w]) * 1e3)
    hi = p > 50.0
    m["fet_t_above_50W_us"] = float(np.sum(dt[w & hi]) * 1e6)
    ish = (r["src"] / 0.05)
    m["shunt_ipk"] = float(np.max(np.abs(ish[w])))
    m["shunt_E_mJ"] = float(np.sum((r["src"][w] ** 2 / 0.05) * dt[w]) * 1e3)
    m["drc_E_mJ"] = None
    m.update(cs)
    if cs.get("save"):
        np.savez_compressed(f"out/v1_{cs['save']}.npz", **r)
    return m


def surge_case(cs):
    opt = dict(BASE, cout_eff=cs.get("cout_eff", BASE["cout_eff"]), cout_esr=cs.get("cout_esr", 0.01), vbus=cs["vbus"], surge=dict(u=cs["u"]), tvs=cs["tvs"], tvs_efuse=cs.get("d2", True),
               tvs26="pess" if cs["tvs"] == "pess" else "typ", rail_clamp=cs.get("d3", True),
               loads_on=7 if cs["loads"] == "on" else 0, ch1="on" if cs["loads"] == "on" else "off",
               fault=None, fet="a7_typ", efuse=dict(t_ft=cs["tft"]))
    if cs.get("unpowered"):
        opt.update(vbus=0.0, i_mcu=0.0, efuse=dict(start_state="OFF", enabled=False, t_ft=cs["tft"]))
    c = build(opt)
    if cs.get("unpowered"):
        c.R("vdd", "0", 1000.0)
    s = Sim(c)
    gc = c.nodes["gc"]
    def charge(x):
        x = x.copy(); x[gc] = cs["u"]; return x
    r = s.run(cs.get("tstop", 0.9e-3), 1e-7, dtfun=surge_dtf, probes=probes(c, s), post_dc=charge)
    t = r["t"]; dt = np.diff(t, prepend=t[0]); d = r["vb"] - r["out"]
    vds = r["drn"] - r["src"]
    m = dict(cs, vb_max=float(r["vb"].max()), vb_min=float(r["vb"].min()), ef_max=float(d.max()), ef_min=float(d.min()),
             t_ef_below_m60_us=float(np.sum(dt[d < -60]) * 1e6),
             out_max=float(r["out"].max()), out_min=float(r["out"].min()), vds_max=float(vds.max()),
             d1_ipk=float(np.abs(r["i_d1"]).max()), d1_E_mJ=float(np.sum(np.abs(r["i_d1"] * r["vb"]) * dt) * 1e3),
             fuse_I2t=float(np.sum(r["i_fuse"] ** 2 * dt)), vldo_max=float(r["vldo"].max()), vdd_min=float(r["vdd"].min()),
             gate_max=float(r["gate"].max()))
    if "i_d2" in r:
        m["d2_ipk"] = float(np.abs(r["i_d2"]).max())
        m["d2_E_mJ"] = float(np.sum(np.abs(r["i_d2"] * d) * dt) * 1e3)
    if "i_drc" in r:
        m["d3_ipk"] = float(np.abs(r["i_drc"]).max())
    m["efuse_log"] = [(round(a * 1e6, 2), b, c_, w) for (a, b, c_, w) in c._ef.log][:4]
    if cs.get("save"):
        np.savez_compressed(f"out/v1_{cs['save']}.npz", t=t, vb=r["vb"], out=r["out"], drn=r["drn"], conn=r["conn"])
    return m


def run(job):
    kind, cs = job
    try:
        return (short_case if kind == "short" else surge_case)(cs)
    except Exception as e:
        return dict(cs, error=repr(e))


if __name__ == "__main__":
    mode = sys.argv[1]
    jobs = []
    if mode == "short":
        for where, cable, fet, tft in itertools.product(["term", "far"], [1.0, 40.0], ["a7_typ", "a7_hot", "a7_stiff"], [250e-9, 1e-6]):
            jobs.append(("short", dict(where=where, cable=cable, fet=fet, tft=tft, tstop=0.3e-3)))
        for fet, tft in itertools.product(["a7_typ", "a7_hot", "a7_stiff"], [250e-9, 1e-6]):
            jobs.append(("short", dict(where="term", cable=1.0, fet=fet, tft=tft, tstop=0.3e-3, d3=False)))
        jobs.append(("short", dict(where="term", cable=1.0, fet="a7_typ", tft=1e-6, tstop=8e-3, save="short_long")))
    elif mode == "bus":
        for cable, fet, tisr in itertools.product([1.0, 40.0], ["a7_typ", "a7_stiff"], [2e-6, 10e-6, None]):
            jobs.append(("short", dict(where="bus", cable=cable, fet=fet, tft=250e-9, t_isr=tisr,
                                       tstop=0.3e-3 if tisr is not None else 0.12e-3)))
    elif mode == "rg":
        for rg in (330.0, 220.0):
            for cable, fet in itertools.product([1.0, 40.0], ["a7_typ", "a7_stiff"]):
                jobs.append(("short", dict(where="bus", cable=cable, fet=fet, tft=250e-9, t_isr=2e-6, tstop=0.15e-3, rg=rg)))
            for fet in ["a7_typ", "a7_stiff"]:
                jobs.append(("short", dict(where="term", cable=1.0, fet=fet, tft=250e-9, tstop=0.15e-3, rg=rg)))
    elif mode == "nod2d3":
        for u, vbus, tvs in itertools.product([500, -500], [24.0, 26.0], ["typ", "pess"]):
            if vbus == 26.0 and tvs == "typ":
                continue
            jobs.append(("surge", dict(u=u, tvs=tvs, loads="off", vbus=vbus, tft=250e-9, d2=False, d3=False)))
        for u in (500, -500):
            jobs.append(("surge", dict(u=u, tvs="pess", loads="off", vbus=0.0, tft=250e-9, unpowered=True, d2=False, d3=False, tstop=0.5e-3)))
            jobs.append(("surge", dict(u=u, tvs="pess", loads="off", vbus=0.0, tft=250e-9, unpowered=True, d2=False, d3=True, tstop=0.5e-3)))
        for u in (-500,):
            jobs.append(("surge", dict(u=u, tvs="pess", loads="off", vbus=24.0, tft=250e-9, d2=True, d3=False)))
        for fet in ["a7_typ", "a7_stiff"]:
            jobs.append(("short", dict(where="term", cable=1.0, fet=fet, tft=250e-9, tstop=0.15e-3, rg=330.0, d2=False, d3=False)))
    elif mode == "bigcap":
        for fet, isr in itertools.product(["a7_typ", "a7_stiff"], [None, 2e-6]):
            jobs.append(("short", dict(where="term", cable=1.0, fet=fet, tft=250e-9, tstop=0.4e-3, rg=330.0, d2=False, d3=False,
                                       cout_eff=100e-6, cout_esr=0.1, t_isr=isr)))
    elif mode == "c20":
        # 2 x 10 uF 50 V X5R 0805 (C440198): ~3.5 uF each left at 24 V -> 7 uF effective, ESR ~3 mOhm
        for fet, d3 in itertools.product(["a7_typ", "a7_stiff"], [True, False]):
            jobs.append(("short", dict(where="term", cable=1.0, fet=fet, tft=250e-9, tstop=0.2e-3, rg=330.0, d2=False, d3=d3,
                                       cout_eff=7e-6, cout_esr=0.003)))
        for u, vbus, tft in itertools.product([500, -500], [24.0, 26.0], [250e-9, 1e-6]):
            jobs.append(("surge", dict(u=u, tvs="pess", loads="off", vbus=vbus, tft=tft, d2=False, d3=True, cout_eff=7e-6, cout_esr=0.003)))
    elif mode == "c10":
        # 1 x 10 uF 50 V X5R 0805 (C440198): ~3.5 uF left at 24 V
        for fet, d3 in itertools.product(["a7_typ", "a7_hot", "a7_stiff"], [True, False]):
            for tft in [250e-9, 1e-6]:
                jobs.append(("short", dict(where="term", cable=1.0, fet=fet, tft=tft, tstop=0.2e-3, rg=330.0, d2=False, d3=d3,
                                           cout_eff=3.5e-6, cout_esr=0.005)))
        for u, vbus, tft, tvs in itertools.product([500, -500], [24.0, 26.0], [250e-9, 1e-6], ["typ", "pess"]):
            if vbus == 26.0 and tvs == "typ":
                continue
            jobs.append(("surge", dict(u=u, tvs=tvs, loads="off", vbus=vbus, tft=tft, d2=False, d3=True, cout_eff=3.5e-6, cout_esr=0.005)))
    elif mode == "rg2":
        for rg in (330.0, 1000.0, 2200.0):
            for fet in ["a7_typ", "a7_stiff"]:
                jobs.append(("short", dict(where="bus", cable=40.0, fet=fet, tft=250e-9, t_isr=2e-6, tstop=0.4e-3, rg=rg,
                                           d2=False, d3=False, cout_eff=3.5e-6, cout_esr=0.005)))
            jobs.append(("short", dict(where="term", cable=1.0, fet="a7_stiff", tft=250e-9, tstop=0.15e-3, rg=rg,
                                       d2=False, d3=False, cout_eff=3.5e-6, cout_esr=0.005)))
    elif mode == "clamp":
        for rg in (330.0, 1000.0):
            for fet in ["a7_typ", "a7_hot", "a7_stiff"]:
                jobs.append(("short", dict(where="term", cable=1.0, fet=fet, tft=250e-9, tstop=0.15e-3, rg=rg, cg_ext=0.0, gate_clamp=True,
                                           d2=False, d3=False, cout_eff=3.5e-6, cout_esr=0.005)))
            for fet in ["a7_typ", "a7_stiff"]:
                jobs.append(("short", dict(where="bus", cable=40.0, fet=fet, tft=250e-9, t_isr=2e-6, tstop=0.4e-3, rg=rg, cg_ext=0.0,
                                           gate_clamp=True, d2=False, d3=False, cout_eff=3.5e-6, cout_esr=0.005)))
    elif mode == "final":
        for where, cable, fet, tft in itertools.product(["term", "far"], [1.0, 40.0], ["a7_typ", "a7_hot", "a7_stiff"], [250e-9, 1e-6]):
            jobs.append(("short", dict(where=where, cable=cable, fet=fet, tft=tft, tstop=0.2e-3, rg=1000.0, cg_ext=22e-9,
                                       d2=False, d3=False, cout_eff=3.5e-6, cout_esr=0.005)))
        jobs.append(("short", dict(where="term", cable=1.0, fet="a7_typ", tft=1e-6, tstop=8e-3, rg=1000.0, cg_ext=22e-9,
                                   d2=False, d3=False, cout_eff=3.5e-6, cout_esr=0.005, save="final_short_long")))
        for u in (500, -500):
            jobs.append(("surge", dict(u=u, tvs="pess", loads="off", vbus=0.0, tft=250e-9, unpowered=True, d2=False, d3=False,
                                       cout_eff=3.5e-6, cout_esr=0.005, tstop=0.5e-3)))
    elif mode == "finald3":
        for where, cable, fet, tft in itertools.product(["far", "term"], [1.0, 40.0], ["a7_typ", "a7_hot", "a7_stiff"], [250e-9, 1e-6]):
            jobs.append(("short", dict(where=where, cable=cable, fet=fet, tft=tft, tstop=0.2e-3, rg=1000.0, cg_ext=22e-9,
                                       d2=False, d3=True, cout_eff=3.5e-6, cout_esr=0.005, save=None)))
        for c in (0.5e-6, 1.0e-6):
            jobs.append(("short", dict(where="far", cable=1.0, fet="a7_typ", tft=250e-9, tstop=0.2e-3, rg=1000.0, cg_ext=22e-9,
                                       d2=False, d3=False, cout_eff=c, cout_esr=0.01)))
    elif mode == "surge":
        for u, tvs, loads, vbus, tft in itertools.product([500, -500], ["typ", "pess"], ["off", "on"], [24.0, 26.0], [250e-9, 1e-6]):
            if vbus == 26.0 and tvs == "typ":
                continue
            sv = f"surge_{u}_{tvs}_{loads}_{int(vbus)}_{int(tft*1e9)}" if (tvs == "pess" and loads == "off" and vbus == 24.0) else None
            jobs.append(("surge", dict(u=u, tvs=tvs, loads=loads, vbus=vbus, tft=tft, save=sv)))
        for u, vbus in itertools.product([500, -500], [24.0, 26.0]):
            jobs.append(("surge", dict(u=u, tvs="pess", loads="off", vbus=vbus, tft=250e-9, d2=False)))
        for u, d3 in itertools.product([500, -500], [True, False]):
            jobs.append(("surge", dict(u=u, tvs="pess", loads="off", vbus=0.0, tft=250e-9, unpowered=True, d3=d3, tstop=0.5e-3)))
    with Pool(2) as pool:
        res = []
        for m in pool.imap(run, jobs):
            res.append(m)
            print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in m.items()}), flush=True)
    json.dump(res, open(f"out/v1_{mode}.json", "w"), indent=1)
