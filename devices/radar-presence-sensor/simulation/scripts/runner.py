"""Runs a device's test list and writes the package for one device.

Each device script provides:
  DEV (folder name), BASE (build cfg), ICS (initial node voltages),
  bench(test) -> extra netlist lines, TESTS (list of dicts), PLOTS, EXTRA_SECTIONS
Output: <out>/<DEV>/ {README.md, results.csv, worst_case.csv, runs/*.json, waveforms/*.csv, charts/*.png, netlist/*.cir}
"""
import os, sys, json, csv, time, copy, shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

import dd, checks, kisch
from dd import net

SCH_ROOT = os.environ.get('DD_SCH', '/mnt/user-data/uploads/github/devices')

def load_device(dev):
    path = os.path.join(SCH_ROOT, dev, dev + '.kicad_sch')
    comps = kisch.load(path)
    ipc = os.path.join(SCH_ROOT, dev, 'production', 'netlist.ipc')
    if os.path.exists(ipc):
        diffs, a, b = kisch.check_ipc(comps, ipc)
        return comps, dict(sch=path, ipc_diffs=len(diffs), only_sch=a, only_pcb=b, pcb_ref='production/netlist.ipc')
    # no production export yet: compare with the pads of the .kicad_pcb itself
    import pcbnet
    pcb = os.path.join(SCH_ROOT, dev, dev + '.kicad_pcb')
    a, b, gs, gp = pcbnet.compare(comps, pcbnet.load(pcb))
    return comps, dict(sch=path, ipc_diffs=len(gs) + len(gp), only_sch=a, only_pcb=b, pcb_ref=os.path.basename(pcb),
                       diff_groups=[gs, gp])

def merge(a, b):
    out = copy.deepcopy(a)
    for k, v in (b or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k].update(v)
        else:
            out[k] = v
    return out

def run_tests(mod, outdir, only=None):
    comps, src = load_device(mod.DEV)
    dout = os.path.join(outdir, mod.DEV)
    for sub in ('runs', 'waveforms', 'charts', 'netlist'):
        os.makedirs(os.path.join(dout, sub), exist_ok=True)
    work = os.path.join(dout, '_work'); os.makedirs(work, exist_ok=True)
    results = {}
    for T in mod.TESTS:
        if only and not any(T['id'].startswith(o) for o in only):
            continue
        cfg = merge(mod.BASE, T.get('cfg'))
        lines, meta = dd.build(comps, cfg)
        bench = mod.bench(T, cfg)
        ics = {} if T.get('unpowered') else dict(mod.ICS)
        ics.update(T.get('ics', {}))
        if T.get('ics_drop_above') is not None:      # let the operating point solve the supplied rails
            ics = {k: v for k, v in ics.items() if '.' in k or abs(v) <= T['ics_drop_above']}
        allines = ['* ---- board (generated from %s)' % os.path.basename(src['sch'])] + lines + ['* ---- test bench: ' + T['desc']] + bench
        if ics:
            allines.append(dd_ic(ics))
        t0 = time.time()
        d = None; solver = None
        ladder = [({}, 1.0), ({'method': 'trap'}, 1.0), ({'reltol': '3e-3'}, 1.0), ({'method': 'trap'}, 0.25)]
        for opts, ms in ladder:
            try:
                d = dd.run(T['id'], allines, T['tstop'], T.get('tstep', 10e-9), work, maxstep=(T.get('maxstep') or T.get('tstep', 10e-9)) * ms,
                           uic=bool(T.get('uic', False)), opts=opts)
                if d['time'][-1] < 0.999 * T['tstop']:
                    d = None
                    raise RuntimeError('simulation stopped before tstop')
                solver = dict(opts, maxstep_factor=ms); break
            except Exception as e:
                err = str(e)
        if d is None:
            results[T['id']] = dict(test={k: v for k, v in T.items() if not callable(v) and k not in ('signals', 'cfg', 'measure', 'expect', 'accept')}, error=err[-2000:])
            print('FAILED', T['id'], err[-300:]); continue
        shutil.copy(os.path.join(work, T['id'] + '.cir'), os.path.join(dout, 'netlist', T['id'] + '.cir'))
        # Only the stimulus window gets the transient allowance. Keep the
        # lower limit for sustained faults and the traces before and after it.
        transient = T.get('group') in ('S1', 'S2', 'S3', 'E1', 'P1', 'B1')
        injection_event = (T['t0'], T['window'][1]) if transient else None
        if T.get('group', '').startswith('H') or T.get('group') == 'M2':
            # Treat only the first 10 us of fault onset as a brief event.
            injection_event = (T['t0'], T['t0'] + 10e-6)
        rows = checks.stress(d, meta, window=T.get('window'), skip=T.get('skip_checks', ()), expect=T.get('expect'), accept=T.get('accept'),
                             injection_event=injection_event)
        extra = {}
        if 'measure' in T:
            extra = T['measure'](d)
            for name, (ref, part, lim, unit, note, *kinds) in T.get('limits', {}).items():
                if name in extra:
                    q = name[len(ref) + 1:] if name.startswith(ref + ' ') else name
                    kind = kinds[0] if kinds else 'abs'
                    rows.append(checks.row(ref, part, q, extra[name], lim, unit, note=note, kind=kind))
            for r in rows:     # expected results also apply to the measured checks
                why = (T.get('expect') or {}).get((r['ref'], r['quantity']))
                if why and r['verdict'] == 'FAIL':
                    r['verdict'] = 'EXPECTED'; r['note'] = (r['note'] + '; ' if r['note'] else '') + why
            checks.apply_accept(rows, T.get('accept'))
            # per-IC values are already in the checks; keep the run summary to the test's own measurements
            extra = {k: v for k, v in extra.items() if not k.startswith(tuple(getattr(mod, 'IC_PREFIXES', ('U1 ', 'U2 ', 'U3 ', 'U11 '))))}
        # waveform extract for the plotted signals
        sig = {}
        for name, fn in T.get('signals', {}).items():
            try:
                sig[name] = fn(d)
            except Exception as e:
                sig[name] = None
        tt = d['time']
        keep = np.unique(np.linspace(0, len(tt) - 1, min(len(tt), 4000)).astype(int))
        with open(os.path.join(dout, 'waveforms', T['id'] + '.csv'), 'w', newline='') as f:
            w = csv.writer(f); names = [k for k, v in sig.items() if v is not None]
            w.writerow(['time_s'] + names)
            for i in keep:
                w.writerow(['%.9g' % tt[i]] + ['%.6g' % sig[n][i] for n in names])
        results[T['id']] = dict(test={k: v for k, v in T.items() if not callable(v) and k not in ('signals', 'cfg', 'measure', 'expect', 'accept')},
                                rows=rows, extra=extra, seconds=round(time.time() - t0, 1), notes=meta['notes'], solver=solver)
        json.dump(results[T['id']], open(os.path.join(dout, 'runs', T['id'] + '.json'), 'w'), indent=1, default=float)
        if T.get('plot'):
            plot(T, tt, sig, os.path.join(dout, 'charts', T['id'] + '.png'))
        fails = [r for r in rows if r['verdict'] == 'FAIL']
        print('%-28s %5.1fs  %d rows, %d FAIL %s' % (T['id'], time.time() - t0, len(rows), len(fails),
              '; '.join('%s %s %.3g/%s' % (r['ref'], r['quantity'], r['value'], r['limit']) for r in fails[:4])))
    if not any("error" in r for r in results.values()):
        shutil.rmtree(work, ignore_errors=True)
    return results, src

def dd_ic(ics):
    parts = []
    for k, v in ics.items():
        parts.append('v(%s)=%g' % (k if '.' in k else net(k), v))
    return '.ic ' + ' '.join(parts)

def plot(T, tt, sig, path):
    groups = T['plot']  # list of (title, [signal names], unit)
    fig, axes = plt.subplots(len(groups), 1, figsize=(8, 2.4 * len(groups)), sharex=True)
    if len(groups) == 1:
        axes = [axes]
    t0 = T.get('t0', 0.0)
    scale, unit = (1e6, 'us') if T['tstop'] - t0 < 5e-3 else (1e3, 'ms')
    if T['tstop'] - t0 < 5e-6:
        scale, unit = 1e9, 'ns'
    xmin, xmax = T.get('xlim', (tt[0], tt[-1]))
    m = (tt >= xmin) & (tt <= xmax)
    for ax, (title, names, yunit) in zip(axes, groups):
        for n in names:
            if sig.get(n) is not None:
                ax.plot((tt[m] - t0) * scale, sig[n][m], label=n, lw=1.2)
        ax.set_ylabel(yunit); ax.set_title(title, fontsize=9, loc='left')
        ax.grid(alpha=0.3); ax.legend(fontsize=7, loc='best')
    axes[-1].set_xlabel(('time after event (%s)' if t0 else 'time (%s)') % unit)
    fig.suptitle(T['desc'], fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)
