"""Replay the LED board bus surges with the measured TVS sample envelope."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from itertools import product
import os
from pathlib import Path
import re
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
DEVICES = HERE.parents[1] / 'devices'

# Published long-pulse chord, scaled by the ST short-to-long pulse ratio.
# Retain this slope and move the knee to cover the measured points at each temperature.
SLOPE = (45.4 - 34.4) / 110.1 * (36.6 / 100.9)
PEAK_SAMPLES = {
    'samples_25C': ((175, 37.66), (200, 37.73)),
    'samples_85C': ((175, 40.26), (200, 40.14)),
}
MODELS = ('typ', 'pes', 'prior_estimate', *PEAK_SAMPLES)


def tvs_block(model):
    if model in ('typ', 'pes'):
        return f'Vd1 VBUS clamp 0\nXD1 clamp 0 SMDJ28_{model.upper()}'
    knee = 34.4 if model == 'prior_estimate' else max(
        volts - SLOPE * amps for amps, volts in PEAK_SAMPLES[model]
    )
    return (
        'Vd1 VBUS clamp 0\n'
        f'Bclamp clamp 0 I=(max(V(clamp)-{knee:.12g},0)'
        f'+min(V(clamp)+{knee:.12g},0))/{SLOPE:.12g}\n'
        'Cclamp VBUS 0 4n'
    )


def simulate(job):
    watts, supply, sign, load, model = job
    case = f'{watts} W, {supply} V, {sign}500 V, load {load}, {model}'
    sim = DEVICES / f'{watts}W-led-driver' / 'simulation'
    corner = 'typ' if model == 'typ' else 'pes'
    source = sim / 'netlist' / f'S1_bus_surge_{sign}500V_load{load}_{corner}.cir'
    deck = source.read_text().split('.control')[0]
    deck = re.sub(r'(?m)^\.include ../models/(\S+)$',
                  lambda m: f'.include "{sim / "models" / m[1]}"', deck)
    deck = re.sub(r'(?m)^(VSUP SUP_s 0 |CSUP .* IC=)(24|26)$', rf'\g<1>{supply}', deck)
    # Read each candidate's nominal melting integral from the simulated deck.
    fuses = re.findall(r'(?m)^XF2 n24V_CONN VBUS FUSEX params: r=\S+ i2t=(\S+)$', deck)
    if len(fuses) != 1 or float(fuses[0]) <= 0:
        raise ValueError(f'{source}: expected a single F2 model')
    melt = float(fuses[0])
    if '.ic v(VBUS)=' in deck:
        raise ValueError('Regenerate the powered fixtures before changing supply voltage')
    original = f'XD1 VBUS 0 SMDJ28_{corner.upper()}'
    if deck.count(original) != 1:
        raise ValueError(f'{source}: expected one bus TVS')
    deck = deck.replace(original, tvs_block(model))
    deck = re.sub(r'(?m)^\.save[^\n]*\n', '', deck).replace('savecurrents ', '')
    deck = re.sub(r'(?m)^(\.tran \S+ \S+ 0 )\S+$', r'\g<1>50n', deck)
    signals = 'v(vbus) v(_24v) i(vd1) i(v.xf2.vs)'
    with tempfile.TemporaryDirectory() as dirname:
        directory = Path(dirname)
        deck_path = directory / 'case.cir'
        trace = directory / 'trace'
        deck_path.write_text(deck + f'''
.save {signals}
.control
set wr_singlescale
set numdgt=12
run
wrdata trace {signals}
quit
.endc
.end
''')
        result = subprocess.run([os.environ.get('NGSPICE', 'ngspice'), '-b', str(deck_path)],
                                cwd=directory, capture_output=True, text=True)
        if result.returncode or not trace.is_file():
            raise RuntimeError(f'{case}: {result.stderr[-800:]}')
        with trace.open() as stream:
            rows = [tuple(map(float, line.split())) for line in stream]

    pre = next(row for row in reversed(rows) if row[0] < 99.9e-6)
    if rows[-1][0] < 699.99e-6 or abs(supply - pre[1]) >= 0.6:
        raise RuntimeError(f'{case}: trace ended at {rows[-1][0]:.6g} s or unsettled VBUS {pre[1]:.3f} V')

    event = [row for row in rows if row[0] >= 100e-6]
    i2t = sum((b[0] - a[0]) * (a[4] ** 2 + b[4] ** 2) / 2 for a, b in zip(event, event[1:]))
    return dict(board_W=watts, supply_V=supply, surge_V=int(f'{sign}500'), load=load, model=model,
                pre_VBUS=round(pre[1], 3), VBUS_min_V=round(min(row[1] for row in event), 3),
                VBUS_max_V=round(max(row[1] for row in event), 3),
                peak_TVS_A=round(max(abs(row[3]) for row in event), 3),
                peak_TVS_kW=round(max(row[1] * row[3] for row in event) / 1000, 3),
                peak_OUT_minus_IN_V=round(max(row[2] - row[1] for row in event), 3) if watts == 18 else '',
                fuse_I2t_A2s=round(i2t, 6), fuse_pct_of_melt=round(100 * i2t / melt, 3))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=HERE / 'measured-clamp.csv')
    args = parser.parse_args()
    jobs = product((8, 18), (24, 26), ('-', '+'), ('off', 'on'), MODELS)
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(simulate, jobs))
    with args.out.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print(f'{len(rows)} runs written to {args.out}')


if __name__ == '__main__':
    main()
