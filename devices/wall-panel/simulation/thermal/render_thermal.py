"""Presentation renders for the wall-panel room-sensor model.

Usage: python3 render_thermal.py <main.kicad_pcb> <front.kicad_pcb> <outdir>
Needs <outdir>/fields.npz and thermal_results.json from run_thermal.py. Writes:
  render_cutaway.png      3D cutaway through the sensor chamber, coloured by temperature rise
  render_board.png        main board top side with part outlines
  render_section.png      section through the sensor chamber with materials outlined
  humidity_spread.gif/mp4 vapour step spreading from the vent openings into the chamber
  humidity_frames.png     four stills of the same
"""
import os, sys, json
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import cm, colors
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wallthermal as W

main_fn, front_fn, out = sys.argv[1:4]
res0 = json.load(open(os.path.join(out, 'thermal_results.json')))
W.use_geometry(res0.get('geometry', 'rev1'))
d = np.load(os.path.join(out, 'fields.npz'))
res = json.load(open(os.path.join(out, 'thermal_results.json')))
F = d['base']
BASE = res['cases']['base']['params']
main_frac, main_vias, parts = W.raster_board(main_fn)
front_frac, _, _ = W.raster_board(front_fn, layers=('F.Cu',))
kxy, kz, rc, kind = W.build(BASE, main_frac, main_vias, front_frac)

INK = '#1d2330'; MUTED = '#6b7280'; BG = 'white'
plt.rcParams.update({'font.size': 9, 'font.family': 'DejaVu Sans', 'axes.edgecolor': '#9aa1ac',
                     'axes.labelcolor': INK, 'xtick.color': MUTED, 'ytick.color': MUTED,
                     'axes.spines.top': False, 'axes.spines.right': False})
dT_u1 = res['cases']['base']['U1 board under sensor']
VMAX = float(np.nanpercentile(F, 99.7))
norm = colors.Normalize(0, VMAX); cmap = plt.get_cmap('inferno')
xe = np.arange(W.NXY + 1) * 0.5 - 40.0; ze = W.zedges
K_TOP = min(i for i in range(W.NZ) if W.zreg[i] == 'pcb')
xs, ys = W.SL_C
RIGHT = xs > 0                      # chamber on the right-hand side (rev2)

# ------------------------------------------------------------------ 1. 3D cutaway
def _cut_polys(removed):
    act = np.isfinite(F) & (kind == 1)          # solids only: air gaps and the chamber show as voids
    act[np.repeat(removed[..., None], W.NZ, 2)] = False
    pad = np.zeros((W.NXY + 2, W.NXY + 2, W.NZ + 2), bool); pad[1:-1, 1:-1, 1:-1] = act
    polys, vals, shades = [], [], []
    I, J, K = np.nonzero(act)
    x0, x1, y0, y1, z0, z1 = xe[I], xe[I + 1], xe[J], xe[J + 1], ze[K], ze[K + 1]
    v = F[I, J, K]
    faces = [  # (neighbour offset, corner builder, shade)
        ((0, 0, -1), lambda: [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], 1.00),
        ((0, 0, 1), lambda: [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], 0.70),
        ((-1, 0, 0), lambda: [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], 0.80),
        ((1, 0, 0), lambda: [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], 0.80),
        ((0, -1, 0), lambda: [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], 0.88),
        ((0, 1, 0), lambda: [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], 0.92)]
    for (di, dj, dk), corners, shade in faces:
        exposed = ~pad[I + 1 + di, J + 1 + dj, K + 1 + dk]
        q = np.stack([np.stack(c, -1) for c in corners()], 1)[exposed]      # n x 4 x 3 (model x, y, z)
        polys.append(q[..., [0, 2, 1]]); vals.append(v[exposed]); shades.append(np.full(exposed.sum(), shade))
    polys = np.concatenate(polys); vals = np.concatenate(vals); shades = np.concatenate(shades)
    cols = cmap(norm(vals)); cols[:, :3] *= shades[:, None]
    return polys, cols

def render_cutaway():
    """Quadrant cut through the sensor-chamber centre. Plot axes: X = model x, Y = model z (depth, room at the
    front), Z = model y (up), so neither view is mirrored. Left: from the room. Right: from the wall side."""
    ic = int(round((xs + 40) / 0.5)); jc = int(round((ys + 40) / 0.5))
    fig = plt.figure(figsize=(15, 8.2), facecolor=BG)
    views = (('From the room, upper left quarter removed', (slice(None, ic), slice(jc, None)), 26, -138),
             ('From the wall side, upper right quarter removed', (slice(None, ic), slice(jc, None)), 26, 132))
    for n, (title, cut, elev, azim) in enumerate(views):
        removed = np.zeros((W.NXY, W.NXY), bool); removed[cut] = True
        polys, cols = _cut_polys(removed)
        ax = fig.add_axes([0.0 + 0.47 * n, 0.04, 0.5, 0.78], projection='3d')
        ax.add_collection3d(Poly3DCollection(polys, facecolors=cols, edgecolors=cols, linewidths=0.05, antialiased=False))
        ax.set_xlim(-40, 40); ax.set_ylim(ze[0], ze[-1]); ax.set_zlim(-40, 40)
        ax.set_box_aspect((80, (ze[-1] - ze[0]) * 2.0, 80), zoom=1.1)
        ax.set_proj_type('ortho'); ax.view_init(elev=elev, azim=azim); ax.set_axis_off()
        fig.text(0.05 + 0.47 * n, 0.85, title, fontsize=10.5, color=INK)
    sm = cm.ScalarMappable(norm=norm, cmap=cmap)
    cax = fig.add_axes([0.94, 0.25, 0.012, 0.42])
    cb = fig.colorbar(sm, cax=cax); cb.set_label('temperature rise above the room (K)', color=INK); cb.outline.set_visible(False)
    fig.text(0.03, 0.94, 'Wall panel, cut through the sensor chamber', fontsize=16, color=INK, weight='bold')
    fig.text(0.03, 0.905, 'Self-heating from %.0f mW average dissipation, inner wall, still air. The T/RH sensor reads +%.2f K.'
             % (1e3 * res['total_W'], dT_u1), fontsize=10.5, color=MUTED)
    fig.text(0.03, 0.03, 'Solid parts only (air gaps and the sensor chamber are empty space). Depth drawn 2x. '
             'The box behind the frame sits in the junction box.', fontsize=8.5, color=MUTED)
    fig.savefig(os.path.join(out, 'render_cutaway.png'), dpi=180, facecolor=BG)
    plt.close(fig)

# ------------------------------------------------------------------ 2. board map with parts
def render_board():
    fig, ax = plt.subplots(figsize=(8, 7.2), facecolor=BG, constrained_layout=True)
    top = np.where(kind[..., K_TOP] == 1, F[..., K_TOP], np.nan)
    vmax = np.nanpercentile(top, 99.8)
    im = ax.imshow(top.T, origin='lower', extent=[-40, 40, -40, 40], cmap=cmap, vmin=np.nanmin(top), vmax=vmax,
                   interpolation='bilinear')
    lv = np.linspace(np.nanmin(top), vmax, 12)
    ax.contour(W.xc, W.xc, np.nan_to_num(top, nan=np.nanmin(top)).T, levels=lv, colors='white', linewidths=0.4, alpha=0.45)
    label = {'U1': 'T/RH sensor', 'U3': 'CO2 sensor', 'U7': 'regulator', 'U8': 'MCU', 'U2': 'touch controller',
             'R38': None, 'R39': None, 'D2': None, 'R10': None, 'R11': None}
    for ref, p in parts.items():
        for poly in p['pads']:
            ax.fill(*np.array(poly).T, fc='none', ec='white', lw=0.35, alpha=0.5)
    for ref, txt in label.items():
        if ref not in parts: continue
        x, y = parts[ref]['at']
        pw = res['power_W'].get(ref)
        s = ref + ('  ' + txt if txt else '') + ('\n%.1f mW' % (1e3 * pw) if pw and pw > 2e-4 else '')
        off = {'U1': (-70, -30), 'U3': (10, -26), 'R10': (8, 14), 'R11': (8, -18), 'U8': (-60, 8)}.get(ref, (6, 6))
        ax.plot([x], [y], 'o', ms=2.5, color='white')
        ax.annotate(s, (x, y), xytext=off, textcoords='offset points', arrowprops=dict(arrowstyle='-', color='white', lw=0.5), color='white', fontsize=7.5,
                    bbox=dict(boxstyle='round,pad=0.25', fc=(0, 0, 0, 0.45), ec='none'))
    ax.set_xlim(-23.5, 23.5); ax.set_ylim(-23.5, 23.5); ax.set_aspect('equal')
    ax.set_xlabel('x (mm)'); ax.set_ylabel('y (mm)')
    cb = fig.colorbar(im, ax=ax, shrink=0.8); cb.set_label('temperature rise (K)'); cb.outline.set_visible(False)
    ax.set_title('Main board, sensor side: where the heat comes from', loc='left', color=INK, fontsize=12, weight='bold')
    fig.savefig(os.path.join(out, 'render_board.png'), dpi=200, facecolor=BG); plt.close(fig)

# ------------------------------------------------------------------ 3. section with materials
def render_section():
    j = int((ys + 40) / 0.5)
    sec = F[:, j, :]; kd = kind[:, j, :]
    fig, ax = plt.subplots(figsize=(11, 4.0), facecolor=BG, constrained_layout=True)
    im = ax.pcolormesh(xe, ze, sec.T, cmap=cmap, norm=norm, shading='flat')
    ax.pcolormesh(xe, ze, np.where(kd > 1, 1.0, np.nan).T, cmap=colors.ListedColormap([(1, 1, 1, 0.16)]), shading='flat')
    # material boundaries: solid vs air, drawn as outlines on the cell edges
    mat = np.where(kd == 1, 1, np.where(kd > 1, 2, 0))
    for i in range(W.NXY):
        for k in range(W.NZ):
            if i + 1 < W.NXY and mat[i, k] != mat[i + 1, k]:
                ax.plot([xe[i + 1]] * 2, [ze[k], ze[k + 1]], color='white', lw=0.5, alpha=0.7)
            if k + 1 < W.NZ and mat[i, k] != mat[i, k + 1]:
                ax.plot([xe[i], xe[i + 1]], [ze[k + 1]] * 2, color='white', lw=0.5, alpha=0.7)
    lx = -28 if RIGHT else 28
    for txt, x, z in (('acrylic faceplate', lx, -3.0), ('front PCB', lx, -1.6), ('frame', lx, 0.6),
                      ('sensor chamber', xs, 8.7), ('main PCB', 12, 11.5), ('air inside the rear box', 4, 15.5)):
        ax.text(x, z, txt, color='white', fontsize=8, ha='center', va='center',
                bbox=dict(boxstyle='round,pad=0.2', fc=(0, 0, 0, 0.35), ec='none'))
    ax.text(-39, -4.6, 'ROOM', color=INK, fontsize=8, weight='bold'); ax.text(-39, 19.3, 'WALL / JUNCTION BOX', color=INK, fontsize=8, weight='bold')
    ax.set_ylim(ze[-1] + 1.5, ze[0] - 1.5); ax.set_xlim(-40, 40)
    ax.set_xlabel('x (mm)'); ax.set_ylabel('z (mm)')
    cb = fig.colorbar(im, ax=ax, shrink=0.9, pad=0.01); cb.set_label('temperature rise (K)'); cb.outline.set_visible(False)
    ax.text(40, 20.3, 'lighter tint = air', ha='right', color=MUTED, fontsize=8)
    ax.set_title('Section through the sensor chamber, y = %.1f mm (true scale)' % ys, loc='left', color=INK, fontsize=12, weight='bold')
    ax.set_aspect('equal')
    fig.savefig(os.path.join(out, 'render_section.png'), dpi=200, facecolor=BG); plt.close(fig)

# ------------------------------------------------------------------ 4. humidity spreading
def render_humidity():
    Av, idxv, Grv, _, _ = W.assemble(kxy, kz, kind, BASE, which='vapour')
    act = idxv >= 0
    capv = ((W.DXY * W.DXY) * W.DZ[None, None, :] * np.ones(idxv.shape))[act]
    order = np.zeros(Av.shape[0]); order[idxv[act]] = capv; capv = order
    t90 = res['humidity_step']['t90_s']
    t_end = max(1.6 * t90, 30.0) if np.isfinite(t90) else 600.0
    frames_t = np.r_[0, np.geomspace(0.5, t_end, 59)]
    c = np.zeros(Av.shape[0]); t = 0.0; snaps = [c.copy()]
    for tf in frames_t[1:]:
        while t < tf - 1e-9:
            dt = min(tf - t, max(0.05, t / 15))
            c = spla.spsolve((Av + sp.diags(capv / dt)).tocsc(), capv / dt * c + Grv); t += dt
        snaps.append(c.copy())
    def full(cv):
        f = np.full(idxv.shape, np.nan); f[act] = cv[idxv[act]]; return f
    kg = [k for k in range(W.NZ) if W.zreg[k] == 'groove'][0]
    ic = int((xs + 40) / 0.5)
    solid_plan = (kind[..., kg] > 0)
    solid_sec = (kind[ic] > 0)
    vcm = plt.get_cmap('viridis')
    import imageio.v2 as imageio
    imgs = []
    def frame(ci, tt, axs):
        f = full(ci)
        a0, a1 = axs
        a0.imshow(np.where(solid_plan, 0.0, np.nan).T, origin='lower', extent=[-40, 40, -40, 40], cmap='Greys', vmin=-1, vmax=3)
        a0.imshow(f[..., kg].T, origin='lower', extent=[-40, 40, -40, 40], cmap=vcm, vmin=0, vmax=1, interpolation='nearest')
        a0.add_patch(plt.Rectangle((xs - 4.25, ys - 4.55), 8.5, 9.1, fill=False, ec='#ff7b54', lw=1.2, ls='--'))
        if not RIGHT:
            a0.add_patch(plt.Rectangle((xs - 4.0, -18.38), 8.0, 2.1, fill=False, ec='white', lw=0.8))
        a0.annotate('sensor chamber\n(further back)', (xs, ys + 4.55), xytext=(0, 8), textcoords='offset points', ha='center',
                    fontsize=7.5, color='#ff7b54')
        if not RIGHT:
            a0.annotate('throat', (xs + 4.0, -17.3), xytext=(8, -2), textcoords='offset points', fontsize=7.5, color=INK, va='center')
        a0.text(39 if RIGHT else -39, -39, 'open groove ends\nat the panel edge', fontsize=7, color=INK, va='bottom',
                ha='right' if RIGHT else 'left')
        a0.set_xlim((-5, 40) if RIGHT else (-40, 5)); a0.set_ylim(-40, 5); a0.set_aspect('equal')
        a0.set_title('Vent grooves behind the faceplate (plan)', loc='left', fontsize=9, color=INK)
        a1.pcolormesh(xe, ze, np.where(solid_sec, 0.0, np.nan).T, cmap='Greys', vmin=-1, vmax=3, shading='flat')
        a1.pcolormesh(xe, ze, f[ic].T, cmap=vcm, vmin=0, vmax=1, shading='flat')
        a1.set_xlim(-40, 0); a1.set_ylim(ze[-1], ze[0]); a1.set_aspect('equal')
        a1.set_title(('Section x = %.1f mm: groove, port, chamber' if RIGHT else 'Section x = %.1f mm: groove, throat, chamber') % xs, loc='left', fontsize=9, color=INK)
        a1.set_xlabel('y (mm)'); a1.set_ylabel('z (mm)')
        a1.plot([ys], [10.4], marker='s', ms=6, color='#ff7b54'); a1.annotate('T/RH sensor', (ys, 10.4), xytext=(6, 6),
                                                                               textcoords='offset points', fontsize=7.5, color='#ff7b54')
        k_ch = K_TOP - 1
        m = (np.abs(W.X2 - xs) < 1.0) & (np.abs(W.Y2 - ys) < 1.0)
        u1 = np.nanmean(f[..., k_ch][m])
        return u1
    for n, (tt, ci) in enumerate(zip(frames_t, snaps)):
        fig, axs = plt.subplots(1, 2, figsize=(10, 4.4), facecolor=BG, gridspec_kw=dict(width_ratios=[1, 1.15]))
        u1 = frame(ci, tt, axs)
        fig.suptitle('Room humidity step: t = %5.1f s, sensor sees %3.0f %% of the change' % (tt, 100 * np.nan_to_num(u1)),
                     x=0.02, ha='left', fontsize=12, color=INK, weight='bold')
        sm = cm.ScalarMappable(norm=colors.Normalize(0, 1), cmap=vcm)
        cb = fig.colorbar(sm, ax=axs, shrink=0.8, pad=0.02); cb.set_label('fraction of the room change'); cb.outline.set_visible(False)
        fig.canvas.draw(); imgs.append(np.asarray(fig.canvas.buffer_rgba())[..., :3].copy()); plt.close(fig)
    imageio.mimsave(os.path.join(out, 'humidity_spread.gif'), imgs, duration=0.12, loop=0)
    try:
        imageio.mimsave(os.path.join(out, 'humidity_spread.mp4'), imgs, fps=10, codec='libx264', quality=8,
                        macro_block_size=1)
    except Exception as e:
        print('mp4 skipped:', e)
    # stills
    pick = [np.argmin(np.abs(frames_t - x)) for x in (1.0, 0.3 * t_end, 0.6 * t_end, t_end)]
    fig, axs = plt.subplots(2, 4, figsize=(14, 6.2), facecolor=BG, gridspec_kw=dict(height_ratios=[1, 0.8]))
    for col, p in enumerate(pick):
        u = frame(snaps[p], frames_t[p], (axs[0, col], axs[1, col]))
        axs[0, col].set_title('t = %.0f s: sensor at %.0f %%' % (frames_t[p], 100 * np.nan_to_num(u)), loc='left', fontsize=10, color=INK, weight='bold')
        axs[1, col].set_title('')
    fig.suptitle('Humidity step reaching the T/RH sensor by diffusion (still air)', x=0.01, ha='left', fontsize=13, color=INK, weight='bold')
    fig.tight_layout(); fig.savefig(os.path.join(out, 'humidity_frames.png'), dpi=170, facecolor=BG); plt.close(fig)

which = sys.argv[4:] or ['cutaway', 'board', 'section', 'humidity']
for w in which:
    globals()['render_' + w](); print(w, 'done')
