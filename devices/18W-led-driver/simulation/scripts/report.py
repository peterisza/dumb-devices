"""Builds one device's simulation package (README, CSVs, charts, netlists, models, scripts)."""
import subprocess
import os, sys, json, csv, glob, shutil, re, datetime, importlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

ORDER = ['S1nom', 'S1max', 'S1hot', 'S1ref', 'S2', 'S3', 'E1', 'B1', 'H1', 'H2', 'H3', 'N', 'M1', 'M2', 'M3', 'M4', 'P1']
GROUP_NAME = {'S1nom': 'Bus surge, 24 V, 25 °C D1 fit', 'S1max': 'Supply check, 26 V, 25 °C D1 fit', 'S1hot': 'Sensitivity, 24/26 V, 85 °C D1 fit', 'S1ref': 'Bus surge sensitivity (older TVS curves)', 'S2': 'DATA surge', 'S3': 'Output-port surge', 'E1': 'ESD', 'B1': 'Burst (EFT) on an actuator cable', 'H1': 'Output hard shorts',
              'H2': 'Double faults (fast protection dead)', 'H3': 'Output wires to 0 V / 24 V', 'N': 'Normal operation', 'M1': 'Reverse polarity',
              'M2': 'DATA shorted to +24 V while transmitting', 'M3': '24 V and DATA swapped', 'M4': 'DATA and 0 V swapped', 'P1': 'Hot plug'}
BAD = ('FAIL', 'MARGINAL')
NOTE_V = ('AVALANCHE', 'EXPECTED')

def result_label(row):
    if row['verdict'] == 'EXPECTED' and row['quantity'] == 'I2t in window':
        return row['ref'] + ' nominal melting I²t exceeded. Interruption unverified'
    return '%s %s' % (row['ref'], row['verdict'].lower())

def fmt(v, unit=''):
    if v is None:
        return ''
    a = abs(v)
    if a == 0:
        s = '0'
    elif a >= 1000 or a < 0.01:
        s = '%.3g' % v
    elif a >= 100:
        s = '%.0f' % v
    elif a >= 10:
        s = '%.1f' % v
    else:
        s = '%.2f' % v
    return s + ((' ' + unit) if unit else '')

def build(mod, outroot, pkgroot, src, comments=None, intro=None):
    dev = mod.DEV
    dout = os.path.join(outroot, dev)
    runs = {}
    for f in glob.glob(os.path.join(dout, 'runs', '*.json')):
        r = json.load(open(f)); runs[os.path.basename(f)[:-5]] = r
    tests = [T for T in mod.TESTS if T['id'] in runs]
    missing = [T['id'] for T in mod.TESTS if T['id'] not in runs]
    pkg = pkgroot
    if os.path.exists(pkg):
        shutil.rmtree(pkg)
    for sub in ('charts', 'waveforms', 'netlist', 'models', 'scripts'):
        os.makedirs(os.path.join(pkg, sub), exist_ok=True)
    # ------------- copy files
    for f in glob.glob(os.path.join(dout, 'charts', '*.png')):
        shutil.copy(f, os.path.join(pkg, 'charts'))
    charted = {os.path.basename(f)[:-4] for f in glob.glob(os.path.join(dout, 'charts', '*.png'))}
    for f in glob.glob(os.path.join(dout, 'waveforms', '*.csv')):
        if os.path.basename(f)[:-4] in charted:
            shutil.copy(f, os.path.join(pkg, 'waveforms'))
    json.dump({T['id']: runs[T['id']] for T in tests}, open(os.path.join(pkg, 'runs.json'), 'w'), indent=1, default=float)
    for f in glob.glob(os.path.join(dout, 'netlist', '*.cir')):
        s = open(f).read()
        s = re.sub(r'\.include \S*/(models\.lib|efuse_at8236\.lib)', r'.include ../models/\1', s)
        s = re.sub(r'write \S+\.raw', 'write %s.raw' % os.path.basename(f)[:-4], s)
        open(os.path.join(pkg, 'netlist', os.path.basename(f)), 'w').write(s)
    import dd
    for f in dd.LIBS:
        shutil.copy(f, os.path.join(pkg, 'models', os.path.basename(f)))
    def first(*c):
        return next(x for x in c if os.path.exists(x))
    for f in ('dd.py', 'bench.py', 'checks.py', 'ratings.py', 'common.py', 'runner.py', 'report.py', 'emc_led.py', 'receiver.py'):
        shutil.copy(os.path.join(HERE, f), os.path.join(pkg, 'scripts', f))
    shutil.copy(first(os.path.join(HERE, 'kisch.py'), os.path.join(ROOT, 'tools', 'kisch.py')), os.path.join(pkg, 'scripts', 'kisch.py'))
    shutil.copy(sys.modules[mod.__name__].__file__, os.path.join(pkg, 'scripts', os.path.basename(mod.__file__)))
    shutil.copy(first(os.path.join(HERE, 'METHOD.md'), os.path.join(ROOT, 'METHOD.md')), os.path.join(pkg, 'METHOD.md'))
    open(os.path.join(pkg, '.gitignore'), 'w').write('_build/\n*.raw\n__pycache__/\n')
    open(os.path.join(pkg, 'scripts', 'run.py'), 'w').write(RUNPY % dict(mod=mod.__name__))
    shutil.copy(os.path.join(HERE, 'compare_clamp.py'), os.path.join(pkg, 'scripts'))
    # ------------- tables
    allrows = []
    for T in tests:
        for r in runs[T['id']]['rows']:
            allrows.append(dict(r, run=T['id']))
    with open(os.path.join(pkg, 'results.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['run', 'ref', 'part', 'quantity', 'value', 'limit', 'unit', 'percent_of_limit', 'verdict', 'note'])
        for r in allrows:
            w.writerow([r['run'], r['ref'], r['part'], r['quantity'], '%.6g' % r['value'], '' if r['limit'] is None else '%.6g' % r['limit'],
                        r['unit'], '' if r['ratio'] is None else '%.1f' % (100 * r['ratio']), r['verdict'], r['note']])
    worst = {}
    rank = {'FAIL': 6, 'MARGINAL': 5, 'AVALANCHE': 4, 'EXPECTED': 3, 'PASS': 2, 'EXC': 1, 'INFO': 0}
    for r in allrows:
        key = (r['ref'], r['quantity'])
        score = (1 if r['verdict'] in BAD else 0, r['ratio'] if r['ratio'] is not None else -1, rank[r['verdict']])
        if key not in worst or score > worst[key][0]:
            worst[key] = (score, r)
    wl = [v[1] for v in worst.values()]
    def refkey(r):
        m = re.match(r'([A-Z]+)(\d+)', r['ref'])
        return (m.group(1), int(m.group(2))) if m else (r['ref'], 0)
    wl.sort(key=lambda r: (refkey(r), r['quantity']))
    with open(os.path.join(pkg, 'worst_case.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['ref', 'part', 'quantity', 'worst_value', 'limit', 'unit', 'percent_of_limit', 'verdict', 'worst_run', 'note'])
        for r in wl:
            w.writerow([r['ref'], r['part'], r['quantity'], '%.6g' % r['value'], '' if r['limit'] is None else '%.6g' % r['limit'], r['unit'],
                        '' if r['ratio'] is None else '%.1f' % (100 * r['ratio']), r['verdict'], r['run'], r['note']])
    # ------------- README
    L = []
    L.append('# %s: fault, surge and ESD simulations' % mod.TITLE)
    L.append('')
    L.append('Generated %s from `%s`%s. The schematic netlist matched the PCB netlist (`production/netlist.ipc`) %s.' % (
        datetime.date.today().isoformat(), os.path.basename(src['sch']), (' at commit `%s`' % src['commit']) if src.get('commit') else '',
        'with no differences' if src['ipc_diffs'] == 0 and not src['only_sch'] and not src['only_pcb'] else
        'with %d differing pin groups' % src['ipc_diffs']))
    L.append('')
    version = subprocess.check_output([os.environ.get('NGSPICE', 'ngspice'), '--version'], text=True)
    simulator = re.search(r'ngspice-([0-9.]+)', version)
    label = 'ngspice ' + simulator[1] if simulator else 'ngspice'
    L.append(f'Simulator: {label}. Method, models, generators and how limits are judged: [METHOD.md](METHOD.md). '
             'Results are simulations with estimated models. They do not establish conformity.')
    L.append('')
    if intro:
        L += [intro, '']
    # A partial run may omit bus surges. Only attach reproducible evidence.
    study = os.path.join(ROOT, 'input-fault')
    if (os.path.isdir(study) and len(glob.glob(os.path.join(pkg, 'netlist', 'S1_hjc_*.cir'))) == 16
            and os.path.isfile(os.path.join(pkg, 'netlist', 'S1_bus_surge_+500V_loadon_pes.cir'))):
        target = os.path.join(pkg, 'input-fault')
        os.makedirs(target, exist_ok=True)
        for name in ('README.md', 'check.py'):
            shutil.copy(os.path.join(study, name), target)
        subprocess.run([sys.executable, os.path.join(target, 'check.py')], check=True)
        L += ['**Input fuse breaking capacity** · The fitted 2 A 0452002.MRL is rated to interrupt 300 A at 32 V DC. This covers the 160–176 A prospective supply at up to 26 V without interpolation. See the [DC fault study](input-fault/README.md) for the IEC 61347-1:2024 clause 11.3 setup, individual fault results and fuse comparisons.', '']
    # summary by group
    nfail = len({(r['ref'], r['quantity']) for r in allrows if r['verdict'] in BAD})
    L.append('## Summary')
    L.append('')
    L.append('%d simulation runs, %d part checks in total. %s' % (len(tests), len(allrows),
             ('**%d part check%s exceeded or marginal**, listed under Findings.' % (nfail, ' is' if nfail == 1 else 's are')) if nfail else 'No part limit is exceeded.'))
    L.append('')
    L.append('| Group | Test | Runs | Result | Worst stress (percent of its limit) |')
    L.append('| --- | --- | --- | --- | --- |')
    def section(test):
        if test.get('group') != 'S1':
            return test.get('group')
        if test['id'].endswith('_85C'):
            return 'S1hot'
        return 'S1nom' if test['id'].endswith('_24V_25C') else 'S1max'

    for g in ORDER:
        gt = [T for T in tests if section(T) == g]
        if not gt:
            continue
        rows = [dict(r, run=T['id']) for T in gt for r in runs[T['id']]['rows']]
        bad = [r for r in rows if r['verdict'] in BAD]
        notes = [r for r in rows if r['verdict'] in NOTE_V]
        judged = [r for r in rows if r['ratio'] is not None and r['verdict'] in ('PASS', 'FAIL', 'MARGINAL', 'AVALANCHE')]
        top = max(judged, key=lambda r: r['ratio']) if judged else None
        res = 'pass' if not bad else '%s' % ', '.join(sorted({'%s %s' % (r['ref'], r['verdict'].lower()) for r in bad}))
        if g == 'S1nom' and res == 'U2 marginal':
            res = 'U2 above 60 V, within 25 °C transient limit'
        if notes:
            detail = ', '.join(sorted({result_label(r) for r in notes}))
            if not bad and any(r['verdict'] == 'EXPECTED' for r in notes):
                res = detail
            else:
                res += ' (' + detail + ')'
        L.append('| %s | %s | %d | %s | %s |' % (g, dict(GROUP_NAME, **getattr(mod, 'GROUPS', {})).get(g, g), len(gt), res,
                 '' if not top else '%s %s: %.0f %%' % (top['ref'], top['quantity'], 100 * top['ratio'])))
    L.append('')
    # findings
    L.append('## Findings')
    L.append('')
    fg = {}
    for r in allrows:
        if r['verdict'] in BAD + NOTE_V:
            k = (r['ref'], r['quantity'], r['verdict'])
            if k not in fg or (r['ratio'] or 0) > (fg[k]['ratio'] or 0):
                fg[k] = r
    fl = list(fg.values())
    if not fl:
        L.append('Nothing exceeds a rating in any run.')
    for r in sorted(fl, key=lambda r: (-rank[r['verdict']], -(r['ratio'] or 0))):
        runs_hit = sorted({x['run'] for x in allrows if x['ref'] == r['ref'] and x['quantity'] == r['quantity'] and x['verdict'] == r['verdict']})
        L.append('- **%s %s, %s: %s against %s (%s)** in %d run%s, worst `%s`.%s' % (
            r['ref'], r['part'], r['quantity'], fmt(r['value'], r['unit']), fmt(r['limit'], r['unit']), r['verdict'],
            len(runs_hit), '' if len(runs_hit) == 1 else 's', r['run'], (' ' + r['note'] + '.') if r['note'] else ''))
        c = (comments or {}).get((r['ref'], r['quantity']))
        if c:
            L.append('  ' + c)
    excs = [r for r in allrows if r['verdict'] == 'EXC']
    for ref, quantity in sorted({(r['ref'], r['quantity']) for r in excs}):
        group = [r for r in excs if r['ref'] == ref and r['quantity'] == quantity]
        e = max(group, key=lambda r: r['value'])
        nrun = len({r['run'] for r in group})
        if e['part'].startswith('PY32'):
            L.append('- %s on %s reached %s against the project limit of %s in `%s` (%s).' % (
                quantity, e['part'], fmt(e['value'] * 1e3, 'mA'), fmt(e['limit'] * 1e3, 'mA'), e['run'], e['note'].split('. ')[0]))
        else:
            L.append('- Accepted exception: %s %s, %s up to %s against %s in %d run%s, worst `%s`. %s.' % (
                e['ref'], e['part'], e['quantity'], fmt(e['value'], e['unit']), fmt(e['limit'], e['unit']), nrun, '' if nrun == 1 else 's', e['run'], e['note']))
            c = (comments or {}).get((e['ref'], e['quantity']))
            if c:
                L.append('  ' + c)
    L.append('')
    # charts
    L.append('## Charts')
    L.append('')
    for T in tests:
        if T['id'] in charted:
            L.append('**%s** (`%s`)' % (T['desc'], T['id']))
            L.append('')
            L.append('![%s](charts/%s.png)' % (T['id'], T['id']))
            L.append('')
    # worst case table
    L.append('## Worst case per part')
    L.append('')
    L.append('Highest value of each check over all runs. Full data: [worst_case.csv](worst_case.csv) and [results.csv](results.csv) (every check of every run).')
    L.append('')
    L.append('| Part | Value | Check | Worst | Limit | % | Verdict | Run |')
    L.append('| --- | --- | --- | --- | --- | --- | --- | --- |')
    for r in wl:
        if r['verdict'] == 'INFO' and r['unit'] in ('V',) and r['quantity'] == '|V| max':
            continue
        if r['limit'] is None and r['verdict'] not in ('EXC',):
            continue
        L.append('| %s | %s | %s | %s | %s | %s | %s | `%s` |' % (r['ref'], r['part'], r['quantity'], fmt(r['value'], r['unit']),
                 fmt(r['limit'], r['unit']), '' if r['ratio'] is None else '%.0f' % (100 * r['ratio']), r['verdict'], r['run']))
    L.append('')
    # test list
    L.append('## Runs')
    L.append('')
    L.append('| Run | Description | Result |')
    L.append('| --- | --- | --- |')
    for g in ORDER:
        for T in [T for T in tests if T.get('group') == g]:
            rows = runs[T['id']]['rows']
            bad = sorted({result_label(r) for r in rows if r['verdict'] in BAD + NOTE_V})
            extra = runs[T['id']].get('extra') or {}
            ex = '; '.join('%s = %s' % (k, fmt(v)) for k, v in extra.items())
            L.append('| `%s` | %s | %s%s |' % (T['id'], T['desc'], ', '.join(bad) if bad else 'pass', ('; ' + ex) if ex else ''))
    if missing:
        L.append('')
        L.append('Not in this package (not run or did not converge): ' + ', '.join('`%s`' % m for m in missing))
    L.append('')
    L.append('## Files')
    L.append('')
    L.append('| Path | Contents |')
    L.append('| --- | --- |')
    L.append('| `results.csv` | every check of every run |')
    L.append('| `worst_case.csv` | worst value of every check |')
    L.append('| `runs.json` | every run: test definition, all checks with notes, model notes, solver settings |')
    L.append('| `charts/*.png` | charts shown above |')
    L.append('| `waveforms/*.csv` | waveforms behind the charts (decimated) |')
    L.append('| `netlist/*.cir` | complete ngspice netlist of every run; `cd netlist && ngspice -b <run>.cir` reruns one |')
    L.append('| `models/` | part and IC models used by the netlists |')
    L.append('| `scripts/` | netlister, test bench, test definitions and checks; `python3 scripts/run.py [test-id prefixes]` reruns the tests from the schematic into `_build/` (needs ngspice, numpy, matplotlib) |')
    # Absolute-value bars in quantities must not split Markdown table cells.
    lines = [re.sub(r'\|([A-Za-z][A-Za-z0-9_()]*)\|', r'abs(\1)', line)
             if line.startswith('| ') else line for line in L]
    open(os.path.join(pkg, 'README.md'), 'w').write('\n'.join(lines) + '\n')
    return dict(runs=len(tests), missing=missing, fails=[(r['ref'], r['quantity'], r['verdict'], r['run']) for r in fl])

RUNPY = '''"""Regenerate this simulation folder from the device schematic (needs ngspice on PATH or NGSPICE=...).
Usage: python3 scripts/run.py [test-id prefixes]"""
import os, sys, importlib
HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.environ.setdefault('DD_SCH', os.path.dirname(os.path.dirname(PKG)))
os.environ.setdefault('NGSPICE', 'ngspice')
import dd
dd.LIBS = [os.path.join(PKG, 'models', 'models.lib'), os.path.join(PKG, 'models', 'efuse_at8236.lib')]
import runner, report
mod = importlib.import_module('%(mod)s')
work = os.path.join(PKG, '_build')
res, src = runner.run_tests(mod, work, only=sys.argv[1:] or None)
print(report.build(mod, work, os.path.join(work, 'package'), src))
print('New package written to', os.path.join(work, 'package'), '- compare it with this folder, then copy it over')
'''
