"""Layout of 23 Nov 22:40 (rev2 geometry): as built, and with a slot island around the chamber.
Usage: python3 variants4.py <main.kicad_pcb> <front.kicad_pcb> <outdir>"""
import os, sys, json
import numpy as np
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wallthermal as W
import run_thermal_lib as R
main_fn, front_fn, out = sys.argv[1:4]
W.use_geometry('rev2')
frac0, vias, parts = W.raster_board(main_fn)
ffrac, _, _ = W.raster_board(front_fn, layers=('F.Cu',))
BASE = dict(h_front=7.5, h_wall=10.0, h_box=6.0, k_header_z=8.0, radiation=True)
PCB0 = W.PCB.copy(); U1 = R.part_cells(parts, 'U1')
def dil(m, mm): return ndimage.binary_dilation(m, iterations=int(round(mm / 0.5)))
print('copper under the chamber footprint: top %.2f bottom %.2f' % (frac0['F.Cu'][W.WALL_OUT].mean(), frac0['B.Cu'][W.WALL_OUT].mean()))
res = {}
for name, slot_mm in (('as_built', 0), ('slot_1mm', 1.0), ('slot_2mm', 2.0)):
    W.PCB = PCB0.copy(); frac = {k: v.copy() for k, v in frac0.items()}
    if slot_mm:
        isl = dil(W.WALL_OUT, 0.5) & PCB0
        slot = dil(isl, slot_mm) & ~isl & PCB0
        br = (W.X2 < W.X2[isl].min()) & (np.abs(W.Y2 - W.SL_C[1]) <= 1.25)
        slot &= ~br
        zone = dil(isl, slot_mm) & PCB0
        frac['F.Cu'][br & zone] = 0.24; frac['B.Cu'][br & zone] = 0.0
        W.PCB = PCB0 & ~slot
    kxy, kz, rc, kind = W.build(BASE, frac, vias, ffrac)
    A, idx, Gr, Gw, Gb = W.assemble(kxy, kz, kind, BASE)
    T = W.solve(A, R.heat_vector(parts, idx, R.power()))
    full = np.full(idx.shape, np.nan); full[idx >= 0] = T[idx[idx >= 0]]
    res[name] = dict(U1=float(np.nanmean(full[..., R.K_TOP][U1])), air=float(np.nanmean(full[..., R.K_TOP - 1][U1])),
                     U3=float(np.nanmean(full[..., R.K_TOP][R.part_cells(parts, 'U3')])))
    print(name, {k: round(v, 3) for k, v in res[name].items()})
json.dump(res, open(os.path.join(out, 'variants4.json'), 'w'), indent=1)
