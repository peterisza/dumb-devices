"""Sensor placement / isolation variants (steady state, base parameters).
Usage: python3 variants.py <main.kicad_pcb> <front.kicad_pcb> <outdir>"""
import os, sys, json, time
import numpy as np
from scipy import ndimage
import scipy.sparse as sp
import scipy.sparse.linalg as spla
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wallthermal as W
import run_thermal_lib as R

main_fn, front_fn, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
main_frac0, main_vias, parts = W.raster_board(main_fn)
front_frac, _, _ = W.raster_board(front_fn, layers=('F.Cu',))
BASE = dict(h_front=7.5, h_wall=10.0, h_box=6.0, k_header_z=8.0, radiation=True)
POWER = R.power()
G0 = dict(SL_C=W.SL_C, WALL_OUT=W.WALL_OUT, WALL_IN=W.WALL_IN, THROAT=W.THROAT, VENT_GROOVE=W.VENT_GROOVE,
          ELEC_GROOVE=W.ELEC_GROOVE, PCB=W.PCB)
U1_0 = R.part_cells(parts, 'U1')
print('copper fraction now under the chamber footprint: top %.2f bottom %.2f' % (
    main_frac0['F.Cu'][W.WALL_OUT & W.PCB].mean(), main_frac0['B.Cu'][W.WALL_OUT & W.PCB].mean()))

def cells(mm): return int(round(mm / 0.5))
def dil(m, mm): return ndimage.binary_dilation(m, iterations=cells(mm)) if mm > 0 else m.copy()

def setup(where, island=None, bridge_side=None, keepout=False):
    """where: 'now' | 'mirror' (bottom right, vents mirrored). Returns main_frac and U1 mask, sets module geometry."""
    for k, v in G0.items(): setattr(W, k, v)
    frac = {k: v.copy() for k, v in main_frac0.items()}
    u1 = U1_0.copy()
    if where == 'mirror':
        W.SL_C = (-G0['SL_C'][0], G0['SL_C'][1])
        for k in ('WALL_OUT', 'WALL_IN', 'THROAT', 'VENT_GROOVE', 'ELEC_GROOVE'):
            setattr(W, k, G0[k][::-1].copy())
        u1 = U1_0[::-1].copy()
        # parts now sitting under the moved chamber would be moved away by the layout; nothing to do for heat (they
        # are unpowered sensors / passives), copper is taken as it is at that spot.
    isl = dil(W.WALL_OUT, 0.5) & W.PCB
    if keepout:            # no pours on either layer around the sensors: only pads and thin traces remain
        zone = dil(isl, 1.0) & W.PCB
        frac['F.Cu'][zone] = np.minimum(frac['F.Cu'][zone], 0.15)
        frac['B.Cu'][zone] = 0.0
    if island:
        slot = dil(isl, island) & ~isl
        if bridge_side:
            x0 = W.X2[isl].min(); x1 = W.X2[isl].max(); yc = W.SL_C[1]
            side = (W.X2 < x0) if bridge_side == '-x' else (W.X2 > x1)
            br = side & (np.abs(W.Y2 - yc) <= 1.25)
            slot &= ~br
            bz = br & dil(isl, island)
            frac['F.Cu'][bz] = 0.24; frac['B.Cu'][bz] = 0.0      # four 0.15 mm traces across a 2.5 mm bridge
        W.PCB = G0['PCB'] & ~slot
    return frac, u1

VARIANTS = [
    ('A_now', 'as designed', dict(where='now')),
    ('B_mirror', 'chamber, sensors and vents mirrored to the bottom right', dict(where='mirror')),
    ('C_now_keepout', 'as designed, no copper pour on either layer around the chamber', dict(where='now', keepout=True)),
    ('D_now_island', 'as designed, 1 mm slot around the chamber footprint, 2.5 mm bridge', dict(where='now', island=1.0, bridge_side='-x', keepout=True)),
    ('E_mirror_island', 'bottom right, 1 mm slot, 2.5 mm bridge', dict(where='mirror', island=1.0, bridge_side='+x', keepout=True)),
    ('F_mirror_island_wide', 'bottom right, 2 mm slot, 2.5 mm bridge', dict(where='mirror', island=2.0, bridge_side='+x', keepout=True)),
    ('G_mirror_detached', 'bottom right, island not connected at all (air path only, limit case)', dict(where='mirror', island=1.0, keepout=True)),
]
res = {}
for name, desc, kw in VARIANTS:
    t0 = time.time()
    frac, u1 = setup(**kw)
    kxy, kz, rc, kind = W.build(BASE, frac, main_vias, front_frac)
    A, idx, Gr, Gw, Gb = W.assemble(kxy, kz, kind, BASE)
    q = R.heat_vector(parts, idx, POWER)
    T = W.solve(A, q)
    full = np.full(idx.shape, np.nan); full[idx >= 0] = T[idx[idx >= 0]]
    kt = R.K_TOP
    r = dict(desc=desc, U1_board=float(np.nanmean(full[..., kt][u1])), U1_air=float(np.nanmean(full[..., kt - 1][u1])),
             chamber_air=float(np.nanmean(full[..., kt - 1][W.WALL_IN])), slot_cells=int((G0['PCB'] & ~W.PCB).sum()))
    # temperature step, room + wall + box +1 K, and room-only steady fraction
    r['room_only_fraction'] = float(np.nanmean((lambda x: np.where(idx[..., kt][u1] >= 0, x[idx[..., kt][u1]], np.nan))(W.solve(A, Gr.copy()))))
    if name in ('B_mirror', 'E_mirror_island'):
        Av, idxv, Grv, _, _ = W.assemble(kxy, kz, kind, BASE, which='vapour')
        act = idxv >= 0
        capv = np.zeros(Av.shape[0]); capv[idxv[act]] = ((W.DXY * W.DXY) * W.DZ[None, None, :] * np.ones(idxv.shape))[act]
        c = np.zeros(Av.shape[0]); t = 0.0; dt = 0.2; ts = [0.0]; ys = [0.0]
        m3 = u1
        while t < 1200:
            c = spla.spsolve((Av + sp.diags(capv / dt)).tocsc(), capv / dt * c + Grv); t += dt
            f = np.full(idxv.shape, np.nan); f[act] = c[idxv[act]]
            ts.append(t); ys.append(float(np.nanmean(f[..., kt - 1][m3]))); dt = min(dt * 1.2, 20.0)
        ts, ys = np.array(ts), np.array(ys)
        r['humidity_t63_s'] = float(np.interp(0.632, ys, ts)); r['humidity_t90_s'] = float(np.interp(0.9, ys, ts))
    res[name] = r
    np.save(os.path.join(out, 'var_%s.npy' % name), full[..., R.K_TOP].astype(np.float32))
    print('%-22s U1 %.3f K  chamber air %.3f K  room-only %.2f  %s  (%.0fs)' % (
        name, r['U1_board'], r['chamber_air'], r['room_only_fraction'],
        ('RH t63 %.0f s t90 %.0f s' % (r['humidity_t63_s'], r['humidity_t90_s'])) if 'humidity_t63_s' in r else '', time.time() - t0))
json.dump(res, open(os.path.join(out, 'variants.json'), 'w'), indent=1)
