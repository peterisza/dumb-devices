#!/usr/bin/env python3
"""Re-run controller S1/P1 SPICE decks with the fitted Murata MLCC DC bias curve."""

import argparse
import csv
import hashlib
from itertools import accumulate
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np


# GRM21BR61H106KE43, Murata Product Search Data Sheet p.3, 25 degC, digitized.
# Voltage in V and incremental capacitance in uF. The 100 V knot only
# extrapolates the last slope so overvoltage can be reported above 50 V.
CAP_CURVE = (
    (0, 10.00), (2, 9.11), (5, 6.48), (8, 4.18), (10, 3.26),
    (12, 2.60), (15, 2.07), (20, 1.61), (22, 1.48), (24, 1.35),
    (26, 1.22), (28, 1.09), (30, 0.99), (35, 0.86), (40, 0.82),
    (45, 0.86), (50, 0.69), (100, 0.69),
)
# The protected +24 V bulk, LDO input bulk, LDO output bulk, and fuse.
CHANNELS = {
    1: ('C10', 'C8', 'C9', 'F1'),
    2: ('C14', 'C12', 'C13', 'F2'),
    3: ('C38', 'C39', 'C40', 'F3'),
    4: ('C48', 'C49', 'C50', 'F4'),
}
DECK = re.compile(r'^L([1-4])_(S1|P1)_')
CAPACITOR = re.compile(r'^C(C\d+)\s+(\S+)\s+(\S+)\s+(\S+)\s*$', re.IGNORECASE)
INCLUDE = re.compile(r"^\s*\.include\s+(.*)$", re.IGNORECASE | re.MULTILINE)
CONTROL = re.compile(r'^\s*\.control\b.*?^\s*\.endc\b', re.IGNORECASE | re.MULTILINE | re.DOTALL)
TRANSIENT = re.compile(r'^(\s*\.tran\s+\S+\s+)(\S+)', re.IGNORECASE | re.MULTILINE)
HOTPLUG_START = 100e-6


def charge_expression(voltage):
    """The slope of Q(V) in each interval is average small-signal C(V)."""
    increments = ((b-a)*(ca+cb)/2 for (a, ca), (b, cb) in zip(CAP_CURVE, CAP_CURVE[1:]))
    positive = [(v, q) for (v, _), q in zip(CAP_CURVE, accumulate(increments, initial=0.0))]
    negative = [(-v, -q) for v, q in reversed(positive[1:])]
    return 'pwl(' + voltage + ',' + ','.join(f'{v},{q:.6f}u' for v, q in negative + positive) + ')'


def include_path(match, deck):
    include = (deck.parent / match[1].strip().strip('"\'')).resolve(strict=True)
    return f'.include "{include}"'


def prepare_deck(source, deck, channel, scenario):
    caps = {}
    rail, ldo, logic, fuse = CHANNELS[channel]
    observed = (rail, ldo, logic)
    lines = []
    for line in source.splitlines():
        match = CAPACITOR.match(line)
        if match and match[1].upper() in observed:
            ref, node_pos, node_neg, value = match.groups()
            ref = ref.upper()
            assert ref not in caps
            caps[ref] = (node_pos, node_neg, value)
            if scenario == 'murata-Cv':
                expr = charge_expression(f'v({node_pos},{node_neg})')
                line = f'Cbias_{ref} {node_pos} {node_neg} Q={{{expr}}}'
            elif scenario == 'fixed-0.8uF' and ref in (rail, ldo):
                line = f'C{ref} {node_pos} {node_neg} 0.8u'
        lines.append(line)
    assert set(observed) == set(caps), (deck.name, observed, set(caps))
    vect = [f'v({p},{n})' if n != '0' else f'v({p})' for p, n, _ in (caps[ref] for ref in observed)]
    vect.append(f'i(v.x{fuse.lower()}.vs)')
    control = '\n.control\nset wr_singlescale\nrun\nwrdata wave.dat ' + ' '.join(vect) + '\nquit\n.endc'
    updated, count = CONTROL.subn(control, '\n'.join(lines) + '\n')
    assert count == 1, (deck.name, 'Missing .control')
    updated = INCLUDE.sub(lambda m: include_path(m, deck), updated)
    return updated, caps


def seconds(token):
    match = re.fullmatch(r'([\d.]+(?:e[+-]?\d+)?)([munp]?)', token, re.IGNORECASE)
    value, suffix = match.groups()
    return float(value) * {'': 1, 'm': 1e-3, 'u': 1e-6, 'n': 1e-9, 'p': 1e-12}[suffix.lower()]


def run(deck, channel, scenario, ngspice, out_dir):
    original = deck.read_text()
    tweaked, caps = prepare_deck(original, deck, channel, scenario)
    hotplug = DECK.match(deck.stem)[2] == 'P1'
    if hotplug:
        # Retain short-term peaks and let the off-board feed/LDO settle.
        tweaked = TRANSIENT.sub(r'\g<1>0.0301', tweaked, count=1)
    if scenario == 'murata-Cv':
        # Gear suppresses numerical step-current ringing for PWL Q(V).
        tweaked = re.sub(r'\bmethod=trap\b', 'method=gear', tweaked, flags=re.IGNORECASE)
        if hotplug:
            # The piecewise charge knees can differ by roundoff across channels.
            tweaked = tweaked.replace('reltol=1e-3', 'reltol=3e-3').replace('abstol=1e-9', 'abstol=1e-8')
    with tempfile.TemporaryDirectory(prefix='bc-cap-bias-') as name:
        scratch = Path(name)
        (scratch / 'deck.cir').write_text(tweaked)
        process = subprocess.run([ngspice, '-b', 'deck.cir'], cwd=scratch,
                                 text=True, capture_output=True, timeout=100)
        wave = scratch / 'wave.dat'
        if process.returncode or not wave.is_file():
            log = out_dir / f'{deck.stem}-CH{channel}-{scenario}.log'
            log.write_text(process.stdout + '\n' + process.stderr)
            raise RuntimeError(f'{deck.name}, {scenario} failed: {log}')
        time, v_rail, v_ldo, v_logic, i_fuse = np.loadtxt(wave).T
    expected = seconds(TRANSIENT.search(tweaked)[2])
    if not np.isfinite(np.array((time, v_rail, v_ldo, v_logic, i_fuse))).all() or time[-1] < expected * 0.999:
        raise RuntimeError(f'{deck.name}, {scenario}: incomplete transient {time[-1]} / {expected}')
    rail, ldo, logic, fuse = CHANNELS[channel]
    last_below = np.flatnonzero((time >= HOTPLUG_START) & (v_logic < 4.75))
    settled_ms = ''
    if hotplug and last_below.size and last_below[-1]+1 < len(time):
        settled_ms = round(float(time[last_below[-1]+1] - HOTPLUG_START) * 1e3, 5)
    return {
        'deck': deck.stem, 'channel': channel, 'scenario': scenario,
        'deck_sha256': hashlib.sha256(original.encode()).hexdigest(),
        'bulk_ref': rail, 'ldo_input_ref': ldo, 'ldo_out_ref': logic,
        'bulk_deck_f': caps[rail][2], 'ldo_input_deck_f': caps[ldo][2], 'ldo_out_deck_f': caps[logic][2],
        'bulk_peak_abs_v (50 V max)': round(float(np.max(np.abs(v_rail))), 4),
        'ldo_input_peak_abs_v (50 V max)': round(float(np.max(np.abs(v_ldo))), 4),
        'ldo_out_peak_v': round(float(np.max(v_logic)), 4),
        'ldo_out_end_v': round(float(v_logic[-1]), 4),
        'hotplug_ldo_out_settle_to_4.75_v_ms': settled_ms,
        'fuse_ref': fuse, 'fuse_abs_peak_a': round(float(np.max(np.abs(i_fuse))), 4),
        'fuse_i2t_a2s': round(float(np.sum(np.diff(time) * (i_fuse[:-1]**2 + i_fuse[1:]**2)/2)), 8),
        'elapsed_sim_s': round(float(time[-1]), 10),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('decks', nargs='+', type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--ngspice', default='ngspice')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    results = []
    for deck in sorted(args.decks):
        match = DECK.match(deck.stem)
        if not match or deck.stem.endswith('_low_cap'):
            continue
        channel = int(match[1])
        for scenario in ('generated-baseline', 'murata-Cv', 'fixed-0.8uF'):
            record = run(deck, channel, scenario, args.ngspice, args.out)
            results.append(record)
            peak = record['bulk_peak_abs_v (50 V max)']
            print(f"{deck.name} {scenario} {peak:.3f} V on {record['bulk_ref']}", flush=True)
    if not results:
        parser.error('No S1/P1 decks found')
    with (args.out / 'results.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=results[0].keys(), lineterminator='\n')
        writer.writeheader()
        writer.writerows(results)


if __name__ == '__main__':
    main()
