"""Charts and summary table for the pull-up switching emission study (reads ../emc/*.json)."""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); PKG = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from emc import lim_current, lim_voltage, lim_mains
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt

OUT = os.path.join(PKG, 'emc')
CASES = [('closed_nofix', 'without C10 (R18 47k), contacts closed'), ('open_nofix', 'without C10, contacts open'),
         ('closed', 'as drawn (C10 4.7 nF, R18 10k), contacts closed'), ('open', 'as drawn, contacts open')]
SIGS = [('I bus 24 V wire', 'Bus current, 24 V wire (dBuA)', lim_current,
         'EN 55032 A.12 class B asymmetric current limit, as if all of it were common mode'),
        ('V AMN 24 V line', 'Bus 24 V line, 50 uH / 50 ohm AMN (dBuV)', lim_mains,
         'EN 55032 A.10 class B mains-port limit, used as a yardstick for the DC port'),
        ('I input cable 1', 'Input cable current, IN1 (dBuA)', lim_current,
         'EN 55032 A.12 class B asymmetric current limit, as if all of it were common mode'),
        ('V IN1 (half = CM)', 'Input wire voltage, half of V(IN1) (dBuV)', lim_voltage,
         'EN 55032 A.12 class B asymmetric voltage limit')]

D = {c: json.load(open(os.path.join(OUT, c + '.json'))) for c, _ in CASES}
f = np.array(D['closed']['res']['freqs'])
rows = []
fig, axes = plt.subplots(2, 2, figsize=(12, 8))
for ax, (k, title, limf, limnote) in zip(axes.flat, SIGS):
    lq, la = limf(f)
    ax.semilogx(f / 1e6, lq, 'k-', lw=1.5, label='QP limit'); ax.semilogx(f / 1e6, la, 'k--', lw=1, label='AV limit')
    for (c, desc), col in zip(CASES, ('tab:red', 'tab:orange', 'tab:blue', 'tab:cyan')):
        r = D[c]['res'][k]
        qp, av, pk = np.array(r['qp']), np.array(r['av']), np.array(r['pk'])
        ax.semilogx(f / 1e6, qp, '-', color=col, lw=1.2, label=c + ' QP')
        ax.semilogx(f / 1e6, av, ':', color=col, lw=1)
        i = np.argmin(lq - qp); j = np.argmin(la - av)
        rows.append((k, c, lq[i] - qp[i], f[i], qp[i], la[j] - av[j], f[j]))
    ax.set_title(title, fontsize=9, loc='left'); ax.set_ylim(-40, 100); ax.grid(alpha=0.3, which='both')
    ax.set_xlabel('MHz'); ax.legend(fontsize=6, ncol=2)
fig.suptitle('Pull-up scan 2.5 ms every 20 ms, 4 inputs on 30 m of 2 x 0.5 mm2 cable: CISPR band B receiver emulation '
             '(QP solid, AV dotted)', fontsize=9)
fig.tight_layout(); fig.savefig(os.path.join(OUT, 'spectra.png'), dpi=100)

fig, ax = plt.subplots(3, 1, figsize=(9, 8), sharex=True)
for (c, desc), col in zip(CASES, ('tab:red', 'tab:orange', 'tab:blue', 'tab:cyan')):
    wf = D[c]['wf']; t = np.array(wf['t']) * 1e3
    ax[0].plot(t, np.array(wf['I bus 24 V wire']) * 1e3, color=col, lw=1, label=desc)
    ax[1].plot(t, np.array(wf['I input cable 1']) * 1e3, color=col, lw=1)
    ax[2].plot(t, np.array(wf['V IN1 (half = CM)']) * 2, color=col, lw=1)
ax[0].set_title('Bus current, 24 V wire (mA)', fontsize=9, loc='left'); ax[0].legend(fontsize=7)
ax[1].set_title('Current into the IN1 cable (mA)', fontsize=9, loc='left')
ax[2].set_title('V(IN1) (V)', fontsize=9, loc='left'); ax[2].set_xlabel('ms'); ax[2].set_xlim(0, 4.5)
for a in ax: a.grid(alpha=0.3)
fig.tight_layout(); fig.savefig(os.path.join(OUT, 'waveforms.png'), dpi=100)

with open(os.path.join(OUT, 'summary.csv'), 'w') as fh:
    fh.write('signal,case,worst_qp_margin_db,at_mhz,qp_dbu,worst_av_margin_db,at_mhz\n')
    for r in rows:
        fh.write('%s,%s,%.1f,%.3f,%.1f,%.1f,%.3f\n' % (r[0], r[1], r[2], r[3] / 1e6, r[4], r[5], r[6] / 1e6))
for r in rows:
    print('%-20s %-13s QP margin %6.1f dB @ %.2f MHz (QP %.1f)   AV margin %6.1f dB' % (r[0], r[1], r[2], r[3] / 1e6, r[4], r[5]))
