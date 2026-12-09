"""Hard short on channel 1 with the gate held on (firmware not reacting).

Cases: short at the board terminals / at the actuator end of 5 m cable;
bus cable 1 m / 40 m; FET corners. Runs 0 .. 6 ms so the circuit-breaker
timer (4 ms) is included.
"""
import json
import sys
import numpy as np
from engine import Sim
from models import build, probes


def dtfun_factory(t_f):
    def dtf(t):
        if t < t_f - 1e-6:
            return 2e-7
        if t < t_f + 20e-6:
            return 2e-9
        if t < t_f + 200e-6:
            return 2e-8
        return 1e-6
    return dtf


def summarize(r, ef, t_f):
    t = r["t"]
    dt = np.diff(t, prepend=t[0])
    w = t >= t_f
    out = {}
    out["fet_ipk"] = float(np.max(r["i_fet"][w]))
    if "src" in r:
        out["src_max"] = float(np.max(r["src"][w]))
        out["vds_at_ipk"] = float((r["drn"] - r["src"])[w][np.argmax(r["i_fet"][w])])
    vds = r["drn"] - r["src"] if "src" in r else r["drn"]
    p_fet = r["i_fet"] * vds
    out["fet_E_total_mJ"] = float(np.sum(p_fet[w] * dt[w]) * 1e3)
    w2 = (t >= t_f) & (t <= t_f + 20e-6)
    out["fet_E_first20us_mJ"] = float(np.sum(p_fet[w2] * dt[w2]) * 1e3)
    out["efuse_ipk"] = float(np.max(r["i_ef"][w]))
    pef = r["i_ef"] * (r["vb"] - r["out"])
    out["efuse_E_mJ"] = float(np.sum(pef[w] * dt[w]) * 1e3)
    out["fuse_ipk"] = float(np.max(np.abs(r["i_fuse"][w])))
    out["fuse_I2t_A2s"] = float(np.sum(r["i_fuse"][w] ** 2 * dt[w]))
    out["vb_min"] = float(np.min(r["vb"][w]))
    out["vdd_min"] = float(np.min(r["vdd"][w]))
    out["drn_max"] = float(np.max(r["drn"][w]))
    out["dfw_ipk"] = float(np.max(r["i_dfw"][w])) if "i_dfw" in r else None
    out["drc_ipk"] = float(np.max(r["i_drc"][w])) if "i_drc" in r else None
    out["out_min"] = float(np.min(r["out"][w]))
    out["gate_max"] = float(np.max(r["gate"][w]))
    hi = r["i_fet"][w] > 30
    out["fet_t_above_30A_us"] = float(np.sum(dt[w][hi]) * 1e6)
    out["efuse_log"] = [(round(a * 1e6, 3), b, c_, d) for (a, b, c_, d) in ef.log]
    out["i_fet_end"] = float(r["i_fet"][-1])
    return out


def run(case):
    t_f = 50e-6
    opt = dict(vbus=24.0, cable_m=case["cable"], fet=case["fet"], fault=(case["where"], t_f),
               loads_on=0, ch1="on", tvs="typ", tvs_efuse=True,
               gate_clamp=case.get("gate_clamp", False), cout_eff=case.get("cout", 0.5e-6),
               efuse=dict(t_ft=case.get("tft", 250e-9)), cout_esr=case.get("cout_esr", 0.01), dfw=case.get("dfw", True),
               src_shunt=case.get("shunt", 0.0), cg_ext=case.get("cg", 0.0))
    c = build(opt)
    s = Sim(c)
    r = s.run(case.get("tstop", 6e-3), 1e-6, dtfun=dtfun_factory(t_f), probes=probes(c, s))
    return r, summarize(r, c._ef, t_f)


if __name__ == "__main__":
    cases = []
    for where in ["term", "far"]:
        for cable in [1.0, 40.0]:
            for fet in ["typ", "hot_max", "cold_hivth"]:
                for tft in [250e-9, 1e-6]:
                    cases.append(dict(where=where, cable=cable, fet=fet, tft=tft, tstop=8e-3))
    if len(sys.argv) > 1 and sys.argv[1].startswith("aonr"):
        cab = 1.0 if sys.argv[1] == "aonr1" else 40.0
        cases = [dict(where="term", cable=cab, fet=f, tft=t, tstop=0.2e-3)
                 for f in ["aonr_typ", "aonr_hot", "aonr_cold", "aonr_stiff"] for t in [250e-9, 1e-6]]
        if cab == 1.0:
            cases += [dict(where="far", cable=1.0, fet="aonr_stiff", tft=t, tstop=0.2e-3) for t in [250e-9, 1e-6]]
    if len(sys.argv) > 1 and sys.argv[1].startswith("damp"):
        esr = float(sys.argv[2])
        cases = [dict(where="term", cable=1.0, fet=f, tft=t, tstop=0.2e-3, cout_esr=esr, dfw=False)
                 for f in (["aonr_typ", "aonr_stiff"] if sys.argv[1] == "damp" else ["typ"]) for t in [250e-9]]
    if len(sys.argv) > 1 and sys.argv[1].startswith("a7"):
        esrs = [0.01] if sys.argv[1] == "a7a" else [1.0]
        cases = [dict(where="term", cable=1.0, fet=f, tft=t, tstop=0.2e-3, cout_esr=e, dfw=False)
                 for e in esrs for f in ["a7_typ", "a7_hot", "a7_stiff"] for t in [250e-9, 1e-6]]
    if len(sys.argv) > 1 and sys.argv[1].startswith("sh"):
        cgs = [0.0] if sys.argv[1] == "sh0" else [22e-9]
        cases = [dict(where="term", cable=1.0, fet=f, tft=t, tstop=0.15e-3, dfw=False, shunt=0.05, cg=cg)
                 for cg in cgs for f in ["a7_typ", "a7_hot", "a7_stiff"] for t in [250e-9, 1e-6]]
    if len(sys.argv) > 1 and sys.argv[1] == "quick":
        cases = cases[:1]
    if len(sys.argv) > 1 and sys.argv[1] == "clampcmp":
        cases = [dict(where="term", cable=1.0, fet="typ", gate_clamp=g, tstop=0.3e-3) for g in (False, True)]
        cases += [dict(where="far", cable=1.0, fet="typ", tstop=0.3e-3)]
    res = []
    for cs in cases:
        r, sm = run(cs)
        sm.update(cs)
        res.append(sm)
        print(json.dumps(sm), flush=True)
        tag = "_gc" if cs.get("gate_clamp") else ""
        tag += f"_t{int(cs.get('tft', 250e-9) * 1e9)}"
        if "shunt" in cs:
            tag += f"_sh{cs['shunt']}_cg{int(cs['cg']*1e9)}"
        if "cout_esr" in cs:
            tag += f"_esr{cs['cout_esr']}"
        np.savez_compressed(f"out/{'short3' if cs['fet'].startswith(('aonr','a7')) else 'short2'}_{cs['where']}_{int(cs['cable'])}m_{cs['fet']}{tag}.npz", **r)
    name = sys.argv[1] if len(sys.argv) > 1 else "all"
    json.dump(res, open(f"out/short2_summary_{name}.json", "w"), indent=1)
