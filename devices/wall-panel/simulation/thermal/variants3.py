"""No sensor chamber: sensors open to the rear-box air. Derived from variants2.py.
Layout proposal: U1 + chamber bottom right on a slot island, power parts (U7, R38, R39, D2) top left,
plus add-ons (double chamber wall, larger throat, lower MCU / touch current). Steady state + humidity step.
Usage: python3 variants2.py <main.kicad_pcb> <front.kicad_pcb> <outdir>"""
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
G0 = dict(SL_C=W.SL_C, WALL_OUT=W.WALL_OUT, WALL_IN=W.WALL_IN, THROAT=W.THROAT, VENT_GROOVE=W.VENT_GROOVE,
          ELEC_GROOVE=W.ELEC_GROOVE, PCB=W.PCB)
U1_0 = R.part_cells(parts, 'U1')
def cells(mm): return int(round(mm / 0.5))
def dil(m, mm): return ndimage.binary_dilation(m, iterations=cells(mm)) if mm > 0 else m.copy()
def patch(x, y, w, h): return W.rect(x - w / 2, x + w / 2, y - h / 2, y + h / 2)

# power parts moved to the top-left corner (upper tab and the area beside the left header), compact cluster
TOP_LEFT = {'U7': patch(-11.0, 17.5, 3.0, 3.0), 'R38': patch(-6.5, 18.5, 3.2, 1.6), 'R39': patch(-6.5, 16.0, 3.2, 1.6),
            'D2': patch(-9.5, 20.0, 1.8, 1.0)}

def heat(idx, pw, moved):
    q = np.zeros(int(idx.max()) + 1)
    for ref, p in pw.items():
        m = TOP_LEFT[ref] if (moved and ref in TOP_LEFT) else R.part_cells(parts, ref)
        ii = idx[..., R.K_TOP][m]; ii = ii[ii >= 0]; q[ii] += p / len(ii)
    return q

def run(name, desc, mirror=True, island=1.0, moved=True, double_wall=False, throat_h=2.1, i5=1.72e-3, u8=1.1e-3, u2=0.6e-3,
        humidity=False, no_chamber=False, t_end=1200):
    t0 = time.time()
    for k, v in G0.items(): setattr(W, k, v)
    W.THROAT = W.rect(G0['SL_C'][0] - 4.0, G0['SL_C'][0] + 4.0, -17.33 - throat_h / 2, -17.33 + throat_h / 2)
    frac = {k: v.copy() for k, v in main_frac0.items()}
    u1 = U1_0.copy()
    if mirror:
        W.SL_C = (-G0['SL_C'][0], G0['SL_C'][1])
        for k in ('WALL_OUT', 'WALL_IN', 'THROAT', 'VENT_GROOVE', 'ELEC_GROOVE'):
            setattr(W, k, getattr(W, k)[::-1].copy())
        u1 = u1[::-1].copy()
    if no_chamber:
        W.WALL_OUT = np.zeros_like(W.WALL_OUT); W.WALL_IN = np.zeros_like(W.WALL_IN)
    outer = W.WALL_OUT
    if double_wall:   # inner wall 1 mm, air gap 1 mm, outer wall 1 mm (footprint grows 1.5 mm per side)
        inner_fp = dil(W.WALL_IN, 1.0); gap = dil(W.WALL_IN, 2.0) & ~inner_fp; outer = dil(W.WALL_IN, 3.0) & W.BOX_IN
        W.WALL_OUT = outer
    else:
        inner_fp = W.WALL_OUT if not no_chamber else (u1 | W.rect(W.SL_C[0] - 4.25, W.SL_C[0] + 4.25, W.SL_C[1] - 4.55, W.SL_C[1] + 4.55)); gap = None
    if island:
        isl = (dil(inner_fp, 0.5) if gap is None else inner_fp) & W.PCB
        zone = dil(isl, 1.0) & W.PCB
        frac['F.Cu'][zone] = np.minimum(frac['F.Cu'][zone], 0.15); frac['B.Cu'][zone] = 0.0
        slot = (dil(isl, island) & ~isl) if gap is None else (gap & W.PCB)
        x1 = W.X2[isl].max() if mirror else W.X2[isl].min()
        side = (W.X2 > x1) if mirror else (W.X2 < x1)
        br = side & (np.abs(W.Y2 - W.SL_C[1]) <= 1.25)
        slot &= ~br
        frac['F.Cu'][br & zone] = 0.24; frac['B.Cu'][br & zone] = 0.0
        W.PCB = G0['PCB'] & ~slot
    pw = R.power(i5=i5); pw['U8'] = 5.0 * u8; pw['U2'] = 5.0 * u2
    kxy, kz, rc, kind = W.build(BASE, frac, main_vias, front_frac)
    if double_wall:   # open the gap between the walls in the chamber layers (closed by the roof above, board below)
        for k in range(W.NZ):
            if W.zreg[k] == 'chamber':
                g = gap & W.BOX_IN
                kxy[..., k][g] = W.K_AIR + W.H_RAD * 1e-3; kz[..., k][g] = kxy[..., k][g]; rc[..., k][g] = 1.2 * 1005; kind[..., k][g] = 2
    if no_chamber:   # box air joins the vapour path (heat model is unaffected by kind 2 vs 3)
        for k in range(W.NZ):
            if W.zc[k] > 1.2: kind[..., k][(kind[..., k] == 2) & W.BOX_IN] = 3
    A, idx, Gr, Gw, Gb = W.assemble(kxy, kz, kind, BASE)
    T = W.solve(A, heat(idx, pw, moved))
    full = np.full(idx.shape, np.nan); full[idx >= 0] = T[idx[idx >= 0]]
    kt = R.K_TOP
    r = dict(desc=desc, total_mW=1e3 * sum(pw.values()), U1=float(np.nanmean(full[..., kt][u1])),
             chamber_air=float(np.nanmean(full[..., kt - 1][u1])),
             room_only=float(np.nanmean(np.where(idx[..., kt][u1] >= 0, W.solve(A, Gr.copy())[idx[..., kt][u1]], np.nan))))
    if humidity:
        Av, idxv, Grv, _, _ = W.assemble(kxy, kz, kind, BASE, which='vapour')
        act = idxv >= 0
        capv = np.zeros(Av.shape[0]); capv[idxv[act]] = ((W.DXY * W.DXY) * W.DZ[None, None, :] * np.ones(idxv.shape))[act]
        c = np.zeros(Av.shape[0]); t = 0.0; dt = 0.2; ts = [0.0]; ys = [0.0]
        while t < t_end:
            c = W.solve((Av + sp.diags(capv / dt)).tocsr(), capv / dt * c + Grv, x0=c, tol=1e-8); t += dt
            f = np.full(idxv.shape, np.nan); f[act] = c[idxv[act]]
            ts.append(t); ys.append(float(np.nanmean(f[..., kt - 1][u1]))); dt = min(dt * 1.2, 60.0)
        ys = np.array(ys); ts = np.array(ts)
        r['rh_t63_s'] = float(np.interp(0.632, ys, ts)) if ys[-1] > 0.632 else float('nan')
        r['rh_t90_s'] = float(np.interp(0.9, ys, ts)) if ys[-1] > 0.9 else float('nan')
        r['rh_at_end'] = float(ys[-1]); np.save(os.path.join(out, 'v3_rh_%s.npy' % name), np.c_[ts, ys])
    np.save(os.path.join(out, 'v3_%s.npy' % name), full[..., kt].astype(np.float32))
    print('%-16s %5.1f mW  U1 %.3f K  air at U1 %.3f K  room-only %.2f %s (%.0fs)  %s' % (name, r['total_mW'], r['U1'], r['chamber_air'], r['room_only'],
          (' RH t63 %.0f s t90 %.0f s' % (r['rh_t63_s'], r['rh_t90_s'])) if humidity else '', time.time() - t0, desc))
    return r

res = {}
res['P0'] = run('P0', 'as designed today', mirror=False, island=0, moved=False)
res['P1'] = run('P1', 'proposal (chamber, island, power top left)')
res['N0'] = run('N0', 'today, no chamber', mirror=False, island=0, moved=False, no_chamber=True, humidity=True, t_end=4 * 3600)
res['N1'] = run('N1', 'proposal without chamber (island, power top left)', no_chamber=True, humidity=True, t_end=4 * 3600)
json.dump(res, open(os.path.join(out, 'variants3.json'), 'w'), indent=1)
