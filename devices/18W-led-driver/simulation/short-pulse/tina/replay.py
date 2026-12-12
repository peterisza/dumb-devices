"""Reproduce the two matched TINA comparisons and the paired 18 W surge runs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import os
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SIGNALS = 'IN_V OUT_V RTN_V UVLO_RTN_V OUT_IN_V IN_RTN_V OUT_RTN_V'.split()


def replace(src, pattern, repl):
    result, count = re.subn(pattern, repl, src, flags=re.M)
    if count != 1:
        raise ValueError(f'{pattern} matched {count} lines')
    return result


def make_deck(name, fitted, step):
    board = name.startswith('S1_')
    if board:
        pins = ('vbus', '_24v', 'rtn', 'uvlo')
        deck = (ROOT / 'netlist' / (name + '.cir')).read_text().split('.control')[0]
        if 'XD1 VBUS 0 SMDJ28_HJC' not in deck or 'CC27 UVLO RTN 1e-10' not in deck:
            raise ValueError(name)
        deck = deck.replace('../models/', 'models/').replace('savecurrents ', '')
        deck = replace(deck, r'^\.tran .*', f'.tran 5n 700u 0 {step}n')
        deck = replace(deck, r'^BU2RTN .*', '')
        start, stop = 1e-4, 7e-4
    else:
        pins = ('10', '12', '20', '30')
        deck = (HERE / (name + '.cir')).read_text().split('.TRAN')[0]
        deck = replace(deck, r'^XU2 .*', 'XU2 10 12 22 21 0 28 30 20 TPS26600 params: ilim=2.14 ifast=4.0 tft=250n')
        if name.startswith(('closed', 'bleed')):
            # Translate the PSpice supply limiter and switch thresholds to ngspice.
            deck = deck.replace('Gsupply 1 2 VALUE={LIMIT(V(1,2)/0.01,-6,6)}',
                                'Bsupply 1 2 I=min(6,max(-6,V(1,2)/0.01))')
            deck = deck.replace('VSWITCH(RON=1m ROFF=1G VON=0.6 VOFF=0.4)',
                                'SW(RON=1m ROFF=1G VT=0.5 VH=0.1)')
        deck += f""".include models/efuse_at8236.lib
.options reltol=1e-3 abstol=1e-9 vntol=1e-5 method=gear itl4=60 chgtol=1e-15
.tran 5n 20.1m 19.99m {step}n uic
"""
        start, stop = .020, .0201
    vin, out, rtn, uv = pins
    if fitted:
        deck = replace(deck, r'^(XU2 .*)$', r'\1 revfit=1 trev=996n')
        deck += f'.include models/tps26600_rtn_fit.lib\nXreturn {vin} {rtn} 0 TPS26600_RTN\n'
    else:
        deck += f'BU2RTN {rtn} 0 V=min(V({vin},0),0)\n'
    probes = f'v({vin}) v({out}) v({rtn}) v({uv},{rtn}) i(v.xu2.vs)'
    return deck + f"""
.control
save v({vin}) v({out}) v({rtn}) v({uv}) i(v.xu2.vs)
run
set wr_singlescale
set numdgt=14
wrdata readings {probes}
quit
.endc
.end
""", start, stop


def simulate(name, fitted, step):
    deck, start, stop = make_deck(name, fitted, step)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / 'models').symlink_to(ROOT / 'models', target_is_directory=True)
        (folder / 'case.cir').write_text(deck)
        result = subprocess.run([os.environ.get('NGSPICE', 'ngspice'), '-b', 'case.cir'],
                                cwd=folder, capture_output=True, text=True, check=True)
        if 'aborted' in result.stderr or not (folder / 'readings').exists():
            raise RuntimeError(f'{name} fit={fitted} ' + result.stderr[-700:])
        data = np.loadtxt(folder / 'readings')
        if not np.isfinite(data).all() or data[-1, 0] < stop-1e-10 or data[0, 0] >= start:
            raise RuntimeError(name + result.stderr[-500:])
    t, vin, out, rtn, uv, current = data.T
    if min(np.interp(start-1e-6, t, v) for v in (vin, out)) < 22:
        raise ValueError('Initial state ' + name)
    if name.startswith('ti'):
        check_input(name, 1e6*(t-start), vin, out)
    return 1e6*(t-start), np.array([vin, out, rtn, uv, out-vin, vin-rtn, out-rtn]), current


def check_input(name, t, vin, out):
    source = (HERE / (name + '.cir')).read_text()
    knots = re.findall(r'^\+ (?:PWL\()?([0-9.]+)m ([-0-9.]+)', source, re.M)
    times, volts = np.array(knots, dtype=float).T
    target = np.interp(t, (times-20)*1e3, volts)
    if np.max(abs(vin-target)) > 1e-4:
        raise ValueError(f'{name} input does not match the PWL source')
    supply = int(name[2:])
    if max(abs(np.interp(-1, t, node)-supply) for node in [vin, out]) > .01:
        raise ValueError(f'{name} incorrect pre-event charge')


def reference(name):
    filename = 'ti26partial.csv' if name == 'ti26' else name + '.csv'
    trace = np.genfromtxt(HERE / filename, delimiter=',', names=True)
    time = 1e6*(trace['time_s']-.020)
    signals = np.array([trace[k] for k in SIGNALS])
    vin, out, rtn, _, oi, ir, ort = signals
    end = 1.2 if name == 'ti26' else 99.99
    if (time[-1] < end or time[0] > -1 or np.any(np.diff(time) < 0)
            or not np.isfinite(signals).all() or abs(ort-out+rtn).max() > 1e-6
            or abs(ir-vin+rtn).max() > 1e-6 or abs(oi-out+vin).max() > 1e-6):
        raise ValueError('Invalid reference ' + name)
    if name.startswith('ti'):
        check_input(name, time, vin, out)
    return time, signals


def metrics(t, signals):
    vin, out, rtn, uv, oi, ir, ort = signals[:, t >= 0]
    dt = np.diff(t[t >= 0])
    slew = np.max(-np.diff(vin)[dt > 1e-7]/dt[dt > 1e-7])
    return [np.interp(-1, t, signals[1]), vin.min(), vin.max(), slew, out.min(), out.max(), rtn.max(), ir.min(), oi.max(),
            ort.max(), uv.min(), np.interp(8.325, t, signals[1])]


def edge(results):
    # The 26 V imposed-input TI run only reached the first rebound.
    # No later values or extrema are inferred from this trace.
    times = np.arange(0, 1.2001, .001)
    rows = []
    for name in ('ti24', 'ti26'):
        t0, s0 = reference(name)
        expected = np.interp(times, t0, s0[1])
        for fitted in (False, True):
            t, signals, _ = results[name, fitted]
            out = np.interp(times, t, signals[1])
            err = out - expected
            rows.append([name, 'fit' if fitted else 'base', expected.min(), out.min(),
                         expected.max(), out.max(), np.sqrt(np.mean(err**2)), abs(err).max()])
    return rows


def compare(name, results):
    if name == 'ti26':
        raise ValueError('Partial TI trace, use edge()')
    ref_t, ref = reference(name)
    rows = [[name, 'TI', *metrics(ref_t, ref), *(['']*4)]]
    # Uniform sample times avoid weighting the dense solver samples at turn-off.
    grid = np.arange(0, 25.0001, .001)
    for fitted in (False, True):
        t, signals, _ = results[name, fitted]
        errors = []
        for i in [1, 2, 6, 3]:
            delta = np.interp(grid, t, signals[i]) - np.interp(grid, ref_t, ref[i])
            errors.append(np.sqrt(np.mean(delta**2)))
        rows.append([name, 'fit' if fitted else 'base', *metrics(t, signals), *errors])
    return rows


def board(job):
    name, step = job
    result = []
    for fitted in (False, True):
        t, signals, amps = simulate(name, fitted, step)
        result.append([name, 'fit' if fitted else 'base', *metrics(t, signals), -min(amps)])
    return result


def write(folder, name, groups, extra, edge_only=False):
    groups = list(groups)  # Keep the last complete report on failed runs.
    with (folder / name).open('w', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(extra.split() if edge_only else ('case model OUT_pre_V IN_min_V IN_max_V fall_V_per_us OUT_min_V OUT_max_V RTN_max_V IN_RTN_min_V '
                         'OUT_IN_max_V OUT_RTN_max_V UVLO_RTN_min_V OUT_at_8p325us_V ' + extra).split())
        for group in groups:
            for row in group:
                writer.writerow([x if isinstance(x, str) else f'{x:.6f}' for x in row])


def reports(folder, results):
    cases = [name for name, fit in results if fit and name != 'ti26']
    write(folder, 'matched.csv', [compare(n, results) for n in cases],
          'OUT_rms_V RTN_rms_V OUT_RTN_rms_V UVLO_RTN_rms_V')
    write(folder, 'edge.csv', [edge(results)],
          'case model TI_min_V NG_min_V TI_max_V NG_max_V OUT_rms_V OUT_error_max_V', True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=HERE)
    parser.add_argument('--step', type=float, default=10, help='maximum ngspice step in ns')
    parser.add_argument('--only', choices=['board', 'reference'])
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        if args.only != 'reference':
            cases = sorted(p.stem for p in (ROOT / 'netlist').glob('S1_hjc_*.cir'))
            if len(cases) != 16:
                raise ValueError('Expected 16 HJC cases')
            write(args.out, 'board.csv', pool.map(board, [(n, args.step) for n in cases]), 'reverse_peak_A')
        if args.only != 'board':
            names = ('ti24', 'ti26', 'closed24', 'closed26', 'bleed24', 'bleed26')
            jobs = {(name, fitted): pool.submit(simulate, name, fitted, args.step)
                    for name in names for fitted in (False, True)}
            results = {key: job.result() for key, job in jobs.items()}
            reports(args.out, results)
