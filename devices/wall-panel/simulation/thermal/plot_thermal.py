"""Charts for the wall-panel room-sensor model. Usage: python3 plot_thermal.py <outdir>"""
import os, sys, json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wallthermal as W

out = sys.argv[1]
d = np.load(os.path.join(out, 'fields.npz'))
res = json.load(open(os.path.join(out, 'thermal_results.json')))
W.use_geometry(res.get('geometry', 'rev1'))
F = d['base']; zc = d['zc']; xc = d['xc']
k_top = min(i for i in range(W.NZ) if W.zreg[i] == 'pcb')
plt.rcParams.update({'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False})
ext = [xc[0] - 0.25, xc[-1] + 0.25, xc[0] - 0.25, xc[-1] + 0.25]

# 1. board top layer and faceplate, temperature rise
fig, axs = plt.subplots(1, 2, figsize=(9.5, 4.2), constrained_layout=True)
for ax, k, title in ((axs[0], k_top, 'Main board, top copper side'), (axs[1], 0, 'Faceplate, room side')):
    im = ax.imshow(F[..., k].T, origin='lower', extent=ext, cmap='inferno', vmin=0,
                   vmax=np.nanpercentile(F[..., k], 99.5))
    ax.set_title(title); ax.set_xlabel('x (mm, seen from the room)'); ax.set_ylabel('y (mm)')
    if k == k_top:
        ax.set_xlim(-23, 23); ax.set_ylim(-23, 23)
        for ref, lab in (('U1', 'T/RH sensor'), ('U3', 'CO2 sensor'), ('U7', 'regulator')):
            pass
    fig.colorbar(im, ax=ax, shrink=0.85, label='temperature rise (K)')
r = res['cases']['base']
axs[0].plot(W.SL_C[0], W.SL_C[1], marker='s', mfc='none', mec='#4cc9f0', ms=26, mew=1.2)
axs[0].annotate('sensor chamber', (W.SL_C[0], W.SL_C[1] - 6.5), color='#4cc9f0', ha='center', fontsize=8)
fig.suptitle('Self-heating at %.0f mW average dissipation (inner wall, still air): T/RH sensor +%.2f K' % (
    1e3 * res['total_W'], r['U1 board under sensor']), fontsize=10)
fig.savefig(os.path.join(out, 'temperature_map.png'), dpi=150); plt.close(fig)

# 2. cross-section through the sensor chamber (y = sensor landing centre)
j = int((W.SL_C[1] + 40) / 0.5)
sec = F[:, j, :]
fig, ax = plt.subplots(figsize=(9.5, 3.2), constrained_layout=True)
zg = np.concatenate([[W.zedges[0]], W.zedges[1:]])
im = ax.pcolormesh(np.r_[xc - 0.25, xc[-1] + 0.25], W.zedges, sec.T, cmap='inferno', vmin=0, vmax=np.nanpercentile(sec, 99.5), shading='flat')
ax.invert_yaxis(); ax.set_xlabel('x (mm)'); ax.set_ylabel('z (mm, room at top)')
ax.set_title('Section through the sensor chamber (y = %.1f mm); blank = outside the enclosure' % W.SL_C[1])
fig.colorbar(im, ax=ax, label='temperature rise (K)')
fig.savefig(os.path.join(out, 'section.png'), dpi=150); plt.close(fig)

# 3. step responses
INK = '#1d2330'; MUTED = '#6b7280'
fig, axs = plt.subplots(1, 2, figsize=(10.5, 4.0), constrained_layout=True)
ts = d['ts'] / 60; tsb = d['ts_all'] / 60
st = res['temperature_step']; hs = res['humidity_step']
ax = axs[0]
ax.plot(tsb, d['all_board'], color='#2a6f97', lw=2, label='room, wall and junction box all +1 K')
ax.plot(ts, d['room_board'], color='#e07a5f', lw=2, label='room air only +1 K (wall not yet followed)')
for t63, t90, y, c in ((st['everything']['t63_s'], st['everything']['t90_s'], 1.0, '#2a6f97'),
                       (st['room_only']['t63_s'], st['room_only']['t90_s'], st['room_only']['final_fraction'], '#e07a5f')):
    for t, f in ((t63, 0.632), (t90, 0.9)):
        ax.plot([t / 60], [f * y], 'o', color=c, ms=4)
        ax.annotate('%d%% at %.0f min' % (round(f * 100), t / 60), (t / 60, f * y), xytext=(6, -10), textcoords='offset points',
                    fontsize=7.5, color=c)
ax.set_xlim(0, 120); ax.set_ylim(0, 1.08)
ax.set_xlabel('time (min)'); ax.set_ylabel('change in the T/RH sensor reading (K)')
ax.set_title('Temperature step of +1 K', loc='left', color=INK, weight='bold')
ax.legend(frameon=False, fontsize=8, loc='center right')
ax = axs[1]
tv = d['tv']
ax.plot(tv, d['vap_u1'], color='#2a6f97', lw=2, label='at the T/RH sensor')
ax.plot(tv, d['vap_u3'], color='#81b29a', lw=1.4, ls='--', label='at the CO2 sensor')
for t, f in ((hs['t63_s'], 0.632), (hs['t90_s'], 0.9)):
    ax.plot([t], [f], 'o', color='#2a6f97', ms=4)
    ax.annotate('%d%% at %.0f s' % (round(f * 100), t), (t, f), xytext=(7, -10), textcoords='offset points', fontsize=7.5, color='#2a6f97')
ax.set_xlim(0, 600); ax.set_ylim(0, 1.08)
ax.set_xlabel('time (s)'); ax.set_ylabel('fraction of the room change')
ax.set_title('Humidity step, diffusion through the vent (still air)', loc='left', color=INK, weight='bold')
ax.legend(frameon=False, fontsize=8, loc='lower right')
fig.savefig(os.path.join(out, 'step_responses.png'), dpi=160); plt.close(fig)
print('charts written')
