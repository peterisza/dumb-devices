"""Run the wall-panel room-sensor cases. Usage: python3 run_thermal.py <main.kicad_pcb> <front.kicad_pcb> <outdir>"""
import os, sys, json, math, time
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wallthermal as W

main_fn, front_fn, out = sys.argv[1], sys.argv[2], sys.argv[3]
W.use_geometry(sys.argv[4] if len(sys.argv) > 4 else 'rev1')
os.makedirs(out, exist_ok=True)
t0 = time.time()
main_frac, main_vias, parts = W.raster_board(main_fn)
front_frac, _, _ = W.raster_board(front_fn, layers=('F.Cu',))
print('rasterised %.1fs; copper cover main F %.2f B %.2f, front %.2f' % (time.time() - t0, main_frac['F.Cu'][W.PCB].mean(),
      main_frac['B.Cu'][W.PCB].mean(), front_frac['F.Cu'].mean()))

# Average dissipation, MCU running, touch EMC on, sensors staggered (hardware reference section 6: 1.72 mA on 5 V)
I5 = 1.72e-3; VBUS = 24.0
VIN = VBUS - 0.7 - 2000 * I5
POWER = {  # W
    'U7': (VIN - 5.0) * I5, 'R38': 1000 * I5 ** 2, 'R39': 1000 * I5 ** 2, 'D2': 0.7 * I5,
    'R10': 23.6 ** 2 * 120e3 / 171e3 ** 2, 'R11': 23.6 ** 2 * 51e3 / 171e3 ** 2,
    'U8': 5.0 * 1.1e-3, 'U2': 5.0 * 0.6e-3,
}
K_TOP = min(i for i in range(W.NZ) if W.zreg[i] == 'pcb')
K_CHAMBER_LOW = K_TOP - 1

def part_cells(ref):
    from matplotlib.path import Path
    m = np.zeros((W.NXY, W.NXY), bool)
    pts = np.c_[W.X2.ravel(), W.Y2.ravel()]
    for poly in parts[ref]['pads']:
        m |= Path(poly).contains_points(pts, radius=0.3).reshape(W.NXY, W.NXY)
    if not m.any():
        x, y = parts[ref]['at']; i, j = int((x + 40) / 0.5), int((y + 40) / 0.5); m[i, j] = True
    return m

def heat_vector(idx, power):
    q = np.zeros(int(idx.max()) + 1)
    for ref, p in power.items():
        m = part_cells(ref)
        ii = idx[..., K_TOP][m]; ii = ii[ii >= 0]
        q[ii] += p / len(ii)
    return q

U1 = part_cells('U1'); U3 = part_cells('U3')
def readings(T, idx):
    full = np.full(idx.shape, np.nan); full[idx >= 0] = T[idx[idx >= 0]]
    r = {'U1 board under sensor': float(np.nanmean(full[..., K_TOP][U1])),
         'U1 chamber air above': float(np.nanmean(full[..., K_CHAMBER_LOW][U1])),
         'U3 board under sensor': float(np.nanmean(full[..., K_TOP][U3])),
         'hottest point': float(np.nanmax(full)),
         'faceplate mean': float(np.nanmean(full[..., 0]))}
    return r, full

BASE = dict(h_front=7.5, h_wall=10.0, h_box=6.0, k_header_z=8.0, radiation=True)
CASES = {
    'base': {},
    'low_h': dict(h_front=5.0, h_wall=5.0, h_box=3.0),
    'high_h': dict(h_front=10.0, h_wall=20.0, h_box=10.0),
    'no_radiation_inside': dict(radiation=False),
    'header_poor': dict(k_header_z=1.0),
}
results = {'geometry': W.GEOMETRY, 'power_W': POWER, 'total_W': sum(POWER.values()), 'cases': {}}
print('total dissipation %.1f mW' % (1e3 * sum(POWER.values())))
fields = {}
for name, over in CASES.items():
    p = dict(BASE, **over)
    kxy, kz, rc, kind = W.build(p, main_frac, main_vias, front_frac)
    A, idx, Gr, Gw, Gb = W.assemble(kxy, kz, kind, p)
    q = heat_vector(idx, POWER)
    t1 = time.time(); T = W.solve(A, q); r, full = readings(T, idx)
    results['cases'][name] = dict(params=p, **r)
    print('%-22s n=%d solve %.1fs  U1 board %.3f K  U1 air %.3f K  U3 %.3f K  max %.2f K  faceplate %.3f K' % (
        name, len(T), time.time() - t1, r['U1 board under sensor'], r['U1 chamber air above'], r['U3 board under sensor'],
        r['hottest point'], r['faceplate mean']))
    if name == 'base':
        fields['base'] = full; base_model = (kxy, kz, rc, kind, A, idx, Gr, Gw, Gb, q, T)

# per-source sensitivity (base): how much each part contributes at U1
kxy, kz, rc, kind, A, idx, Gr, Gw, Gb, q, Tb = base_model
contrib = {}
for ref, pw in POWER.items():
    T = W.solve(A, heat_vector(idx, {ref: pw}), x0=Tb * pw / results['total_W'])
    contrib[ref] = readings(T, idx)[0]['U1 board under sensor']
results['contribution_at_U1_K'] = contrib
print('contributions at U1:', {k: round(v, 3) for k, v in contrib.items()})

# ------------------------------------------------------------------ transients (base geometry)
C = rc[idx >= 0] if False else None
act = idx >= 0
cap = np.zeros(int(idx.max()) + 1)
vol = (W.DXY * W.DXY) * W.DZ[None, None, :] * np.ones(idx.shape)
cap[idx[act]] = (rc * vol)[act]

def step_response(G_hot, G_cold_list, t_end, label):
    """Room-side boundaries jump by 1 K at t=0; returns times and U1 reading (board) and chamber air."""
    b = G_hot.copy()
    T = np.zeros_like(cap); ts = [0.0]; ys = [0.0]; ya = [0.0]
    t = 0.0; dt = 1.0
    full_idx = idx
    while t < t_end:
        M = A + sp.diags(cap / dt)
        T = W.solve(M, cap / dt * T + b, x0=T, tol=1e-9)
        t += dt
        r, _ = readings(T, idx)
        ts.append(t); ys.append(r['U1 board under sensor']); ya.append(r['U1 chamber air above'])
        dt = min(dt * 1.25, 120.0)
    return np.array(ts), np.array(ys), np.array(ya)

def t_frac(ts, ys, final, f):
    target = f * final
    k = np.argmax(ys >= target)
    if ys[k] < target: return float('nan')
    return float(np.interp(target, [ys[k - 1], ys[k]], [ts[k - 1], ts[k]]))

T_END = 4 * 3600
# (a) room air and room-facing surfaces +1 K; wall and junction box unchanged (first hours after a change)
Ssteady_a = readings(W.solve(A, Gr.copy()), idx)[0]['U1 board under sensor']
ts, ya_b, ya_a = step_response(Gr, [Gw, Gb], T_END, 'room')
# (b) room, wall and junction box all +1 K (slow seasonal / whole-room change)
ts_b, yb_b, yb_a = step_response(Gr + Gw + Gb, [], T_END, 'all')
results['temperature_step'] = {
    'room_only': dict(final_fraction=Ssteady_a, t63_s=t_frac(ts, ya_b, Ssteady_a, 0.632), t90_s=t_frac(ts, ya_b, Ssteady_a, 0.9),
                      value_at_30min=float(np.interp(1800, ts, ya_b)), value_at_2h=float(np.interp(7200, ts, ya_b))),
    'everything': dict(t63_s=t_frac(ts_b, yb_b, 1.0, 0.632), t90_s=t_frac(ts_b, yb_b, 1.0, 0.9),
                       value_at_30min=float(np.interp(1800, ts_b, yb_b))),
}
print('temperature step:', json.dumps(results['temperature_step'], indent=0))

# (c) humidity: vapour diffusion in the vent air path, concentration step at the openings
Av, idxv, Grv, _, _ = W.assemble(kxy, kz, kind, BASE, which='vapour')
capv = np.full(Av.shape[0], W.DXY * W.DXY * 1.0)
volv = ((W.DXY * W.DXY) * W.DZ[None, None, :] * np.ones(idxv.shape))[idxv >= 0]
capv[idxv[idxv >= 0]] = volv
def vap_reading(c):
    full = np.full(idxv.shape, np.nan); full[idxv >= 0] = c[idxv[idxv >= 0]]
    return float(np.nanmean(full[..., K_CHAMBER_LOW][U1])), float(np.nanmean(full[..., K_CHAMBER_LOW][U3]))
c = np.zeros(Av.shape[0]); tv = [0.0]; yv1 = [0.0]; yv3 = [0.0]; t = 0.0; dt = 0.2
lu = None
while t < 1800:
    M = (Av + sp.diags(capv / dt)).tocsc()
    c = spla.spsolve(M, capv / dt * c + Grv)
    t += dt; a1, a3 = vap_reading(c); tv.append(t); yv1.append(a1); yv3.append(a3)
    dt = min(dt * 1.2, 20.0)
tv, yv1, yv3 = map(np.array, (tv, yv1, yv3))
results['humidity_step'] = dict(t63_s=t_frac(tv, yv1, 1.0, 0.632), t90_s=t_frac(tv, yv1, 1.0, 0.9),
                                U3_t63_s=t_frac(tv, yv3, 1.0, 0.632), vent_cells=int((idxv >= 0).sum()))
print('humidity step:', results['humidity_step'])

# RH reading error from the self-heating offset (Magnus formula), at 22 degC / 50 %RH
def es(T): return 6.112 * math.exp(17.62 * T / (243.12 + T))
dT = results['cases']['base']['U1 board under sensor']
results['rh_error_at_50pct'] = 50.0 * es(22.0) / es(22.0 + dT) - 50.0
json.dump(results, open(os.path.join(out, 'thermal_results.json'), 'w'), indent=1, default=float)
np.savez_compressed(os.path.join(out, 'fields.npz'), base=fields['base'], zc=W.zc, xc=W.xc,
                    ts=ts, room_board=ya_b, room_air=ya_a, ts_all=ts_b, all_board=yb_b, tv=tv, vap_u1=yv1, vap_u3=yv3)
print('done %.0fs' % (time.time() - t0))
