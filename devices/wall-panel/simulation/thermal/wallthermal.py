"""Wall panel: 3D finite-volume heat-conduction and vapour-diffusion model of the room-sensor arrangement.

Geometry comes from the KiCad boards (outline, copper, vias, part positions) and the OpenSCAD enclosure
dimensions (enclosure/dimensions.scad). Coordinates are the enclosure's: X = x_pcb - 108.2, Y = 87.24 - y_pcb (mm),
Z towards the wall, room-side faceplate face at Z = -4, main PCB top copper at Z = 10.7.

Physics: steady and transient conduction in solids and still air (air conductivity raised by an equivalent
radiation term across each gap), convection plus radiation to the room and the junction box through heat-transfer
coefficients, water-vapour diffusion in the sensor air path (vent grooves, throat, chamber). No air movement inside
the enclosure (natural convection in mm-scale gaps is weak at these temperature differences); this is stated as an
assumption in the results.
"""
import os, sys, math, json
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from matplotlib.path import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))
import kisch

OX, OY = 108.2, 87.24
def to_model(x, y):
    return x - OX, OY - y

# ------------------------------------------------------------------ grid
DXY = 0.5e-3                      # in-plane cell size (m)
NXY = 160                         # 80 mm / 0.5 mm
xc = (np.arange(NXY) + 0.5) * 0.5 - 40.0       # cell centres, mm
X2, Y2 = np.meshgrid(xc, xc, indexing='ij')

# z layers: (z0, z1, n, region) in mm
ZSPEC = [(-4.0, -2.0, 2, 'faceplate'), (-2.0, -1.2, 1, 'frontpcb'), (-1.2, -0.1, 2, 'groove'),
         (-0.1, 1.2, 2, 'frame'), (1.2, 6.7, 5, 'roof'), (6.7, 10.7, 4, 'chamber'), (10.7, 12.3, 2, 'pcb'),
         (12.3, 17.3, 4, 'rear'), (17.3, 18.5, 1, 'back')]
zedges = []; zreg = []
for z0, z1, n, reg in ZSPEC:
    e = np.linspace(z0, z1, n + 1)
    if not zedges: zedges.append(e[0])
    zedges += list(e[1:]); zreg += [reg] * n
zedges = np.array(zedges); NZ = len(zreg)
zc = 0.5 * (zedges[1:] + zedges[:-1]); DZ = np.diff(zedges) * 1e-3

# ------------------------------------------------------------------ materials (k W/mK, rho*c J/m3K)
K_FR4_XY, K_FR4_Z, RC_FR4 = 0.8, 0.3, 1850 * 1100
K_CU, RC_CU, T_CU = 390.0, 3.45e6, 35e-6
K_PC, RC_PC = 0.20, 1200 * 1200          # 3D-printed PC-FR (solid; infill would lower it)
K_PMMA, RC_PMMA = 0.19, 1190 * 1420
K_AIR, RC_AIR = 0.026, 1.2 * 1005
H_RAD = 5.0                               # 4*eps*sigma*T^3, eps 0.9 at 20 degC (W/m2K)
D_VAP = 2.5e-5                            # water vapour in air, m2/s

# ------------------------------------------------------------------ copper rasters
def raster_board(fn, layers=('F.Cu', 'B.Cu'), res=0.1):
    t = kisch.parse(open(fn, encoding='utf-8').read())
    n = int(80 / res); fx = (np.arange(n) + 0.5) * res - 40
    FX, FY = np.meshgrid(fx, fx, indexing='ij'); pts = np.c_[FX.ravel(), FY.ravel()]
    out = {l: np.zeros((n, n), bool) for l in layers}
    def add_poly(layer, poly):
        if layer not in out or len(poly) < 3: return
        poly = np.array(poly); xmin, ymin = poly.min(0); xmax, ymax = poly.max(0)
        m = (pts[:, 0] >= xmin - res) & (pts[:, 0] <= xmax + res) & (pts[:, 1] >= ymin - res) & (pts[:, 1] <= ymax + res)
        idx = np.nonzero(m)[0]
        inside = Path(poly).contains_points(pts[idx])
        flat = out[layer].ravel(); flat[idx[inside]] = True
    def add_seg(layer, a, b, w):
        if layer not in out: return
        (x1, y1), (x2, y2) = a, b
        xmin, xmax = min(x1, x2) - w, max(x1, x2) + w; ymin, ymax = min(y1, y2) - w, max(y1, y2) + w
        m = (pts[:, 0] >= xmin) & (pts[:, 0] <= xmax) & (pts[:, 1] >= ymin) & (pts[:, 1] <= ymax)
        idx = np.nonzero(m)[0]; P = pts[idx]
        d = np.array([x2 - x1, y2 - y1]); L2 = max(d @ d, 1e-12)
        s = np.clip(((P - [x1, y1]) @ d) / L2, 0, 1)
        dist = np.hypot(*(P - ([x1, y1] + np.outer(s, d))).T)
        flat = out[layer].ravel(); flat[idx[dist <= w / 2]] = True
    for z in kisch.kids(t, 'zone'):
        lay = kisch.kid(z, 'layer') or kisch.kid(z, 'layers')
        for fp in kisch.kids(z, 'filled_polygon'):
            l = kisch.kid(fp, 'layer')[1]
            pts_ = [to_model(float(q[1]), float(q[2])) for q in kisch.kids(kisch.kid(fp, 'pts'), 'xy')]
            add_poly(l, pts_)
    for s in kisch.kids(t, 'segment'):
        l = kisch.kid(s, 'layer')[1]
        add_seg(l, to_model(*map(float, kisch.kid(s, 'start')[1:3])), to_model(*map(float, kisch.kid(s, 'end')[1:3])),
                float(kisch.kid(s, 'width')[1]))
    vias = []
    for v in kisch.kids(t, 'via'):
        at = to_model(*map(float, kisch.kid(v, 'at')[1:3])); sz = float(kisch.kid(v, 'size')[1])
        for l in layers: add_seg(l, at, at, sz)
        vias.append((at, float(kisch.kid(v, 'drill')[1])))
    parts = {}
    for fp in kisch.kids(t, 'footprint'):
        ref = [p[2] for p in kisch.kids(fp, 'property') if p[1] == 'Reference']
        ref = ref[0] if ref else '?'
        fat = kisch.kid(fp, 'at'); fx0, fy0 = float(fat[1]), float(fat[2]); frot = float(fat[3]) if len(fat) > 3 else 0.0
        pads = []
        for pd in kisch.kids(fp, 'pad'):
            pat = kisch.kid(pd, 'at'); px, py = float(pat[1]), float(pat[2]); prot = float(pat[3]) if len(pat) > 3 else frot
            size = kisch.kid(pd, 'size'); w, h = float(size[1]), float(size[2])
            a = math.radians(frot)
            ax = fx0 + px * math.cos(a) + py * math.sin(a); ay = fy0 - px * math.sin(a) + py * math.cos(a)
            b = math.radians(prot); c, s_ = math.cos(b), math.sin(b)
            corners = [(ax + dx * c + dy * s_, ay - dx * s_ + dy * c) for dx, dy in ((-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2))]
            poly = [to_model(*q) for q in corners]
            lays = [x for x in (kisch.kid(pd, 'layers') or [])[1:]]
            ptype = pd[2]
            for l in layers:
                if l in lays or '*.Cu' in lays or (ptype == 'thru_hole'):
                    add_poly(l, poly)
            pads.append(poly)
        parts[ref] = dict(at=to_model(fx0, fy0), pads=pads)
    frac = {l: out[l].reshape(NXY, int(round(0.5 / res)), NXY, int(round(0.5 / res))).mean(axis=(1, 3)) for l in layers}
    return frac, vias, parts

# ------------------------------------------------------------------ geometry helpers (mm, model coordinates)
def rect(x0, x1, y0, y1):
    return (X2 >= x0) & (X2 <= x1) & (Y2 >= y0) & (Y2 <= y1)

def rounded_box(size, radius):
    return (np.abs(X2) <= size / 2) & (np.abs(Y2) <= size / 2) & (np.hypot(X2, Y2) <= radius)

BOX_OUT = rounded_box(46.0, 28.8)
BOX_IN = rounded_box(42.8, 27.2)
PCB = rect(93.8 - OX, 122.6 - OX, OY - 108.34, OY - 66.14) | rect(87.1 - OX, 129.3 - OX, OY - 101.65, OY - 72.85)
SL_C = (101.35 - OX, OY - 101.20)                      # sensor landing centre
WALL_OUT = rect(SL_C[0] - 5.75, SL_C[0] + 5.75, SL_C[1] - 6.05, SL_C[1] + 6.05)
WALL_IN = rect(SL_C[0] - 4.25, SL_C[0] + 4.25, SL_C[1] - 4.55, SL_C[1] + 4.55)
THROAT = rect(SL_C[0] - 4.0, SL_C[0] + 4.0, -17.33 - 1.05, -17.33 + 1.05)
G_W = 7.5                                              # groove width (7 mm floor, 8 mm at the front PCB)
VENT_GROOVE = rect(-40, -1.25, -19.7 - G_W / 2, -19.7 + G_W / 2) | rect(-19.2 - G_W / 2, -19.2 + G_W / 2, -40, -16.8)
ELEC_GROOVE = (rect(-40, 40, 19.2 - G_W / 2, 19.2 + G_W / 2) | rect(19.2 - G_W / 2, 19.2 + G_W / 2, -40, 40) |
               rect(-19.2 - G_W / 2, -19.2 + G_W / 2, -14.3, 40) | rect(4.35, 40, -19.7 - G_W / 2, -19.7 + G_W / 2))
SOCKETS = rect(-19.3 - 2.5, -19.3 + 2.5, -14.3, 14.3) | rect(19.3 - 2.5, 19.3 + 2.5, -14.3, 14.3)
HEADERS = rect(-19.3 - 1.25, -19.3 + 1.25, -12.7, 12.7) | rect(19.3 - 1.25, 19.3 + 1.25, -12.7, 12.7)
CLAMPS = np.zeros_like(BOX_IN)
BOSSES = np.zeros_like(BOX_IN)
for sx in (-17.7, 17.7):
    for sy in (-17.7, 17.7):
        CLAMPS |= rect(sx - 3.4, sx + 3.4, sy - 3.4, sy + 3.4)
        BOSSES |= rect(sx - 4.25, sx + 4.25, sy - 4.25, sy + 4.25)
CLAMPS &= rounded_box(42.2, 26.95); BOSSES &= BOX_IN
LIP = rounded_box(42.2, 26.9) & ~rounded_box(40.6, 26.1)
THROAT_GAP, CHAMBER_GAP = 2.1, 4.0                     # gap used for the radiation term in the vent air
GEOMETRY = 'rev1'

def use_geometry(rev):
    """rev1: chamber bottom left with a solid top and an 8 x 2.1 mm throat (layout of 23 Nov, 19:09).
    rev2: chamber bottom right (sensor_landing_center = pcb_xy(115.80, 101.75)), open tube: the 8.5 x 9.1 mm port runs
    from the front PCB to the main PCB; vent grooves on the lower right (layout of 23 Nov, 22:40)."""
    global SL_C, WALL_OUT, WALL_IN, THROAT, VENT_GROOVE, ELEC_GROOVE, THROAT_GAP, CHAMBER_GAP, GEOMETRY
    if rev == 'rev2':
        SL_C = (115.80 - OX, OY - 101.75)
        WALL_OUT = rect(SL_C[0] - 5.75, SL_C[0] + 5.75, SL_C[1] - 6.05, SL_C[1] + 6.05)
        WALL_IN = rect(SL_C[0] - 4.25, SL_C[0] + 4.25, SL_C[1] - 4.55, SL_C[1] + 4.55)
        THROAT = WALL_IN.copy()
        VENT_GROOVE = (rect(1.25, 40, -19.7 - G_W / 2, -19.7 + G_W / 2) | rect(19.2 - G_W / 2, 19.2 + G_W / 2, -40, -16.8))
        ELEC_GROOVE = (rect(-40, 40, 19.2 - G_W / 2, 19.2 + G_W / 2) | rect(-19.2 - G_W / 2, -19.2 + G_W / 2, -40, 40) |
                       rect(19.2 - G_W / 2, 19.2 + G_W / 2, -14.3, 40) | rect(-40, -4.35, -19.7 - G_W / 2, -19.7 + G_W / 2))
        THROAT_GAP = CHAMBER_GAP = 8.5
    GEOMETRY = rev

def build(params, main_frac, main_vias, front_frac):
    """Return per-cell arrays: kxy, kz, rc, kind (0 inactive, 1 solid, 2 enclosed air, 3 vent air)."""
    kxy = np.zeros((NXY, NXY, NZ)); kz = np.zeros_like(kxy); rc = np.zeros_like(kxy); kind = np.zeros(kxy.shape, np.int8)
    rad = params.get('radiation', True)
    def air_k(gap_mm):
        return K_AIR + (H_RAD * gap_mm * 1e-3 if rad else 0.0)
    via_area = np.zeros((NXY, NXY))
    for (vx, vy), drill in main_vias:
        i = int((vx + 40) / 0.5); j = int((vy + 40) / 0.5)
        if 0 <= i < NXY and 0 <= j < NXY:
            via_area[i, j] += math.pi * (drill * 1e-3) * 25e-6          # plated barrel, 25 um
    for k in range(NZ):
        reg, z = zreg[k], zc[k]; dz = DZ[k]
        def put(mask, kx, kzz, r, kd):
            kxy[..., k][mask] = kx; kz[..., k][mask] = kzz; rc[..., k][mask] = r; kind[..., k][mask] = kd
        full = np.ones((NXY, NXY), bool)
        if reg == 'faceplate':
            put(full, K_PMMA, K_PMMA, RC_PMMA, 1)
        elif reg == 'frontpcb':
            f = front_frac['F.Cu']
            kx = (K_FR4_XY * (dz - T_CU * f) + K_CU * T_CU * f) / dz
            put(full, 0, 0, 0, 1); kxy[..., k] = kx; kz[..., k] = K_FR4_Z; rc[..., k] = RC_FR4
        elif reg in ('groove', 'frame'):
            put(full, K_PC, K_PC, RC_PC, 1)
            if reg == 'groove':
                put(ELEC_GROOVE, air_k(1.1), air_k(1.1), RC_AIR, 2)
                put(VENT_GROOVE, air_k(1.1), air_k(1.1), RC_AIR, 3)
            put(SOCKETS, air_k(5.0), air_k(5.0), RC_AIR, 2)
            put(HEADERS, K_PC, params['k_header_z'], RC_PC, 1)
            put(THROAT, air_k(THROAT_GAP), air_k(THROAT_GAP), RC_AIR, 3)
        elif reg in ('roof', 'chamber'):
            put(BOX_OUT, K_PC, K_PC, RC_PC, 1)                      # rear-box wall ring
            put(BOX_IN, air_k(9.5), air_k(9.5), RC_AIR, 2)
            put(CLAMPS, K_PC, K_PC, RC_PC, 1)
            if z < 3.7: put(LIP, K_PC, K_PC, RC_PC, 1)
            put(HEADERS & BOX_IN, K_PC, params['k_header_z'], RC_PC, 1)
            if reg == 'roof':
                put(WALL_OUT, K_PC, K_PC, RC_PC, 1)
                put(THROAT, air_k(THROAT_GAP), air_k(THROAT_GAP), RC_AIR, 3)
            else:
                put(WALL_OUT & ~WALL_IN, K_PC, K_PC, RC_PC, 1)
                put(WALL_IN, air_k(CHAMBER_GAP), air_k(CHAMBER_GAP), RC_AIR, 3)
        elif reg == 'pcb':
            put(BOX_OUT, K_PC, K_PC, RC_PC, 1)
            put(BOX_IN, air_k(1.0), air_k(1.0), RC_AIR, 2)
            top = k == min(i for i in range(NZ) if zreg[i] == 'pcb')
            f = main_frac['F.Cu' if top else 'B.Cu']
            kx = (K_FR4_XY * (dz - T_CU * f) + K_CU * T_CU * f) / dz
            kzz = K_FR4_Z + K_CU * via_area / (DXY * DXY)
            m = PCB & BOX_IN
            kxy[..., k][m] = kx[m]; kz[..., k][m] = kzz[m]; rc[..., k][m] = RC_FR4; kind[..., k][m] = 1
        elif reg == 'rear':
            put(BOX_OUT, K_PC, K_PC, RC_PC, 1)
            put(BOX_IN, air_k(5.0), air_k(5.0), RC_AIR, 2)
            put(BOSSES, K_PC, K_PC, RC_PC, 1)
        elif reg == 'back':
            put(BOX_OUT, K_PC, K_PC, RC_PC, 1)
    return kxy, kz, rc, kind

def assemble(kxy, kz, kind, params, which='heat'):
    """Conductance matrix (sparse, SPD) and boundary vectors.

    which='heat': all active cells; which='vapour': vent-air cells only, D in place of k.
    Returns A, idx (cell -> unknown), and boundary conductance arrays G_room, G_wall, G_box (per unknown)."""
    if which == 'heat':
        act = kind > 0
        KX, KZ = kxy, kz
    else:
        act = kind == 3
        KX = np.where(act, D_VAP, 0.0); KZ = KX
    idx = -np.ones(act.shape, np.int64); n = int(act.sum()); idx[act] = np.arange(n)
    rows, cols, vals = [], [], []
    diag = np.zeros(n)
    def couple(a_mask, b_slice_a, b_slice_b, Ga):
        ia = idx[b_slice_a][a_mask]; ib = idx[b_slice_b][a_mask]; g = Ga[a_mask]
        rows.extend([ia, ib]); cols.extend([ib, ia]); vals.extend([-g, -g])
        np.add.at(diag, ia, g); np.add.at(diag, ib, g)
    dzm = DZ[None, None, :]
    # x neighbours
    for axis in (0, 1):
        sa = [slice(None)] * 3; sb = [slice(None)] * 3; sa[axis] = slice(0, -1); sb[axis] = slice(1, None)
        sa, sb = tuple(sa), tuple(sb)
        ka, kb = KX[sa], KX[sb]
        both = act[sa] & act[sb] & (ka > 0) & (kb > 0)
        area = DXY * np.broadcast_to(dzm, ka.shape)
        G = np.zeros(ka.shape)
        G[both] = area[both] / (0.5 * DXY / ka[both] + 0.5 * DXY / kb[both])
        couple(both, sa, sb, G)
    sa, sb = (slice(None), slice(None), slice(0, -1)), (slice(None), slice(None), slice(1, None))
    ka, kb = KZ[sa], KZ[sb]
    both = act[sa] & act[sb] & (ka > 0) & (kb > 0)
    G = np.zeros(ka.shape)
    da = np.broadcast_to(DZ[:-1][None, None, :], ka.shape); db = np.broadcast_to(DZ[1:][None, None, :], ka.shape)
    G[both] = DXY * DXY / (0.5 * da[both] / ka[both] + 0.5 * db[both] / kb[both])
    couple(both, sa, sb, G)
    # boundaries
    G_room = np.zeros(n); G_wall = np.zeros(n); G_box = np.zeros(n)
    def bnd(target, mask3, area, half, kcell, h):
        ii = idx[mask3]; kk = kcell[mask3]; a = area if np.isscalar(area) else area[mask3]; hh = half if np.isscalar(half) else half[mask3]
        if h is None:     # open air contact (vent openings): conduction/diffusion over half a cell
            g = a * kk / hh
        else:
            g = a / (hh / kk + 1.0 / h)
        np.add.at(target, ii, g)
    zfront = np.zeros(act.shape, bool); zfront[..., 0] = True
    if which == 'heat':
        bnd(G_room, act & zfront, DXY * DXY, 0.5 * DZ[0], KZ, params['h_front'])
    # side faces of the 80 x 80 stack (faceplate, front PCB, frame): room
    side_layers = np.array([z < 1.2 for z in zc])
    for axis, end in ((0, 0), (0, -1), (1, 0), (1, -1)):
        m = np.zeros(act.shape, bool)
        if axis == 0: m[end, :, :] = True
        else: m[:, end, :] = True
        m &= act & side_layers[None, None, :]
        area = np.broadcast_to(DXY * DZ[None, None, :], act.shape)
        vent = m & (kind == 3)
        solid = m & (kind != 3)
        if which == 'heat':
            bnd(G_room, solid, area, 0.5 * DXY, KX, params['h_front'])
            bnd(G_room, vent, area, 0.5 * DXY, KX, None)
        else:
            bnd(G_room, vent, area, 0.5 * DXY, KX, None)
    if which == 'heat':
        # frame back face (z = 1.2) outside the rear box: against the wall surface
        kf = [i for i in range(NZ) if zedges[i + 1] <= 1.2 + 1e-9][-1]
        m = np.zeros(act.shape, bool); m[..., kf] = ~BOX_OUT
        m &= act
        bnd(G_wall, m, DXY * DXY, 0.5 * DZ[kf], KZ, params['h_wall'])
        # rear box: outer side walls and back plate, into the junction box
        inside = np.zeros(act.shape, bool)
        for k in range(NZ):
            if zc[k] > 1.2: inside[..., k] = BOX_OUT
        for axis in (0, 1):
            for d in (1, -1):
                nb = np.roll(inside, d, axis=axis)
                m = inside & ~nb & act
                bnd(G_box, m, np.broadcast_to(DXY * DZ[None, None, :], act.shape), 0.5 * DXY, KX, params['h_box'])
        m = np.zeros(act.shape, bool); m[..., -1] = BOX_OUT; m &= act
        bnd(G_box, m, DXY * DXY, 0.5 * DZ[-1], KZ, params['h_box'])
    rows = np.concatenate(rows) if rows else np.array([], int); cols = np.concatenate(cols) if cols else np.array([], int)
    vals = np.concatenate(vals) if vals else np.array([])
    A = sp.csr_matrix((np.r_[vals, diag + G_room + G_wall + G_box], (np.r_[rows, np.arange(n)], np.r_[cols, np.arange(n)])), shape=(n, n))
    return A, idx, G_room, G_wall, G_box

def solve(A, b, x0=None, tol=1e-10):
    M = sp.diags(1.0 / A.diagonal())
    x, info = spla.cg(A, b, x0=x0, rtol=tol, atol=0.0, maxiter=200000, M=M)
    if info != 0:
        raise RuntimeError('CG did not converge (%d)' % info)
    return x
