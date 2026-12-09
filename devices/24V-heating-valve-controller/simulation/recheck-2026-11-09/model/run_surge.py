"""+/-0.5 kV, 2 Ohm / 18 uF line-to-line surge into the 24 V bus input.

Generator: combination wave fit from the project notes (Cc 5.93 uF || 20.2 Ohm,
0.814 Ohm + 10.9 uH series, 26.2 Ohm shunt), 18 uF coupling capacitor, 1.5 mH
decoupling choke to a 24 V supply.
"""
import json
import sys
import itertools
import numpy as np
from engine import Sim
from models import build, probes


def dtf(t):
    if t < 60e-6:
        return 4e-9
    if t < 400e-6:
        return 4e-8
    return 4e-7


def run(cs):
    opt = dict(vbus=cs["vbus"], surge=dict(u=cs["u"]), tvs=cs["tvs"], tvs_efuse=cs["tvs_efuse"],
               tvs26=cs.get("tvs26", "typ"),
               loads_on=7 if cs["loads"] == "on" else 0, ch1="on" if cs["loads"] == "on" else "off",
               cout_eff=cs.get("cout", 0.5e-6), fault=None, efuse=dict(t_ft=cs.get("tft", 250e-9)))
    c = build(opt)
    s = Sim(c)
    pr = probes(c, s)
    gc = c.nodes["gc"]

    def charge(x):
        x = x.copy()
        x[gc] = cs["u"]   # generator energy-storage capacitor charged to +-U
        return x
    r = s.run(cs.get("tstop", 1.2e-3), 1e-7, dtfun=dtf, probes=pr, post_dc=charge)
    t = r["t"]
    dt = np.diff(t, prepend=t[0])
    d = r["vb"] - r["out"]
    m = dict(
        vb_max=r["vb"].max(), vb_min=r["vb"].min(),
        ef_fwd_max=d.max(), ef_rev_min=d.min(),
        out_max=r["out"].max(), out_min=r["out"].min(),
        drn_max=r["drn"].max(),
        d1_ipk=np.abs(r["i_d1"]).max(), d1_E_mJ=np.sum(np.abs(r["i_d1"] * r["vb"]) * dt) * 1e3,
        fuse_ipk=np.abs(r["i_fuse"]).max(), fuse_I2t=np.sum(r["i_fuse"] ** 2 * dt),
        vdd_min=r["vdd"].min(), vdd_max=r["vdd"].max(), vldo_max=r["vldo"].max(),
        ef_ipk=np.abs(r["i_ef"]).max(),
        t_rev_gt60_us=np.sum(dt[d < -60]) * 1e6, t_rev_gt70_us=np.sum(dt[d < -70]) * 1e6,
    )
    if "i_d2" in r:
        m["d2_ipk"] = np.abs(r["i_d2"]).max()
        m["d2_E_mJ"] = np.sum(np.abs(r["i_d2"] * (r["vb"] - r["out"])) * dt) * 1e3
    m = {k: float(v) for k, v in m.items()}
    m["efuse_log"] = [(round(a * 1e6, 2), b, c_, w) for (a, b, c_, w) in c._ef.log][:12]
    m.update(cs)
    return r, m


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "main"
    cases = []
    if mode == "main":
        for u, tvs, te, loads in itertools.product([500, -500], ["typ", "pess"], [True, False], ["off", "on"]):
            cases.append(dict(u=u, tvs=tvs, tvs_efuse=te, loads=loads, vbus=24.0))
    elif mode == "bus26":
        for u, te in itertools.product([500, -500], [True, False]):
            cases.append(dict(u=u, tvs="pess", tvs_efuse=te, tvs26="pess", loads="off", vbus=26.0))
    elif mode == "cout":
        for u, co in itertools.product([500, -500], [0.22e-6, 0.47e-6, 2.0e-6]):
            cases.append(dict(u=u, tvs="pess", tvs_efuse=True, loads="off", vbus=24.0, cout=co))
    elif mode == "final":
        for u, tvs, loads, vbus, tft in itertools.product([500, -500], ["typ", "pess"], ["off", "on"], [24.0, 26.0], [250e-9, 1e-6]):
            if vbus == 26.0 and tvs == "typ":
                continue
            cases.append(dict(u=u, tvs=tvs, tvs_efuse=True, tvs26="pess" if tvs == "pess" else "typ",
                              loads=loads, vbus=vbus, tft=tft, tstop=0.9e-3))
    elif mode == "one":
        cases = [dict(u=500, tvs="typ", tvs_efuse=True, loads="off", vbus=24.0)]
    res = []
    for cs in cases:
        r, m = run(cs)
        res.append(m)
        print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in m.items()}), flush=True)
        tag = f"surge_{mode}_{cs['u']}_{cs['tvs']}_{'te' if cs['tvs_efuse'] else 'note'}_{cs['loads']}_{cs['vbus']:.0f}"
        if "tft" in cs:
            tag += f"_t{int(cs['tft']*1e9)}"
        if "cout" in cs:
            tag += f"_c{cs['cout']*1e9:.0f}n"
        np.savez_compressed(f"out/{tag}.npz", **{k: r[k] for k in ['t', 'conn', 'vb', 'out', 'drn', 'vdd', 'vldo', 'i_d1', 'i_ef', 'i_fuse']})
    json.dump(res, open(f"out/surge_summary_{mode}.json", "w"), indent=1)
