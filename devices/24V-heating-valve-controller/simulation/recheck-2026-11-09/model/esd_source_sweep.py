"""ESD into an OUTn terminal: gate-source voltage vs. source-path inductance (FET source -> GNDPWR plane -> shunt),
with and without a 10 nF drain -> GND capacitor (7 nF effective). Run from this folder: python3 esd_source_sweep.py"""
import numpy as np, itertools, run_ss56
from models import build, probes, add_diode
from engine import Sim
def esd(pin, kv, up, extra, shunt_l=2e-9):
    opt = dict(run_ss56.BOARD, rail_diode=run_ss56.DIODES["SS56_typ"], vbus=24.0, cable_m=1.0, tvs="typ", tvs_efuse=False, rail_clamp=True,
               ch1="off", fault=None, fet="a7_typ", cout_esl=1e-9, rail_diode_l=1.5e-9, shunt_l=shunt_l)
    if up: opt.update(vbus=0.0, i_mcu=0.0, efuse=dict(start_state="OFF", enabled=False))
    c = build(opt)
    if up: c.R("vdd", "0", 1000.0)
    c._av = add_diode(c, "src", "drn", "AV", Is=1e-14, n=1.0, rs=0.3, bv=66.0)
    c.C("g150","0",150e-12,v0=kv*1e3); c.R("g150","gx",330.0); c.L("gx","gy",30e-9)
    c.C("g3","0",3e-12,v0=kv*1e3); c.R("g3","gz",266.0); c.L("gz","gy",100e-9)
    tgt = pin
    if pin == "out":
        c.L("tpin","out",5e-9); tgt="tpin"
    c.R("gy", tgt, 0.5)
    for (node, C, esl) in extra:
        c.C(tgt if node == "pin" else node, node+"_xc", C); c.R(node+"_xc", node+"_xl", 0.01); c.L(node+"_xl", "0", esl)
    s = Sim(c); pr = probes(c, s); n = c.nodes
    def ch(x):
        x = x.copy()
        for k in ["g150","g3","gx","gz"]: x[n[k]] = kv*1e3
        return x
    s.vstep = 1e4
    r = s.run(400e-9, 2e-11, probes=pr, post_dc=ch)
    vgs = r["gate"] - r["src"]; vds = r["drn"] - r["src"]
    return f"OUT {r['out'].min():7.1f}..{r['out'].max():6.1f}  vds {vds.min():6.1f}..{vds.max():5.1f}  vgs {vgs.min():6.1f}..{vgs.max():5.1f}  src {r['src'].min():6.1f}..{r['src'].max():5.1f}"
if __name__ == "__main__":
    for sl in (1e-9, 2e-9, 5e-9, 10e-9):
        for kv in (4.0, -4.0, 8.0, -8.0):
            for name, extra in [("as drawn", []), ("+10nF drain->GND", [("drn", 7e-9, 0.6e-9)])]:
                print(f"src path {sl*1e9:4.0f} nH {kv:+.0f} kV {name:18}: {esd('drn', kv, False, extra, sl)}")
