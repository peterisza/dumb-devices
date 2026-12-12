#!/usr/bin/env python3
"""Exercise a model of the 452 and UVLO branch in the saved LED driver fixtures."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import re

from layout_review import CANDIDATE, FUSES, fault_module, with_fuse
from measured_clamp import PEAK_SAMPLES, tvs_block
from uvlo_ramp import R51

BOARDS = {w: fault_module(w) for w in (8, 18)}


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f"Expected exactly one {before}")
    return text.replace(before, after)


def supervisor(deck, bridge):
    # The device netlist already has the parts and comparator. Fail on stale
    # decks instead of accidentally simulating a second network in parallel.
    if BOARDS[18].check_board(deck) != 18:
        raise ValueError("Expected the 18 W divider and eFuse")
    if bridge:
        # Force the actual external pin to IN. R51 and C27 stay in circuit.
        deck = replace_once(deck, "RR50 VBUS UVLO", "Vbridge VBUS UVLO 0\nRR50 VBUS UVLO")
    return deck


def jobs():
    for watts, mode in [(8, 'none'), (18, 'intact'), (18, 'bridge')]:
        for model in PEAK_SAMPLES:
            yield watts, mode, 'P1_hot_plug_26V', 26, model
            if watts == 18:
                for supply, sign, load in product((24, 26), ('+', '-'), ('off', 'on')):
                    yield watts, mode, f'S1_bus_surge_{sign}500V_load{load}_pes', supply, model
        # The 8/20 µs knee is not characterised for an ESD edge.
        for kv in (-8, -4, 4, 8):
            yield watts, mode, f'E1_esd_24V_{kv:+d}kV', 24, 'pes'


def run(job, recovery=False):
    watts, mode, name, supply, model = job
    board = BOARDS[watts]
    deck = (board.NET / (name + '.cir')).read_text().split('.control')[0]
    deck = with_fuse(deck, CANDIDATE).replace('savecurrents ', '')
    if watts == 18:
        deck = supervisor(deck, mode == 'bridge')
    if model in PEAK_SAMPLES:
        deck = replace_once(deck, 'XD1 VBUS 0 SMDJ28_PES', tvs_block(model))
    if name.startswith('S1'):
        deck = re.sub(r'(?m)^(VSUP SUP_s 0 |CSUP .* IC=)(24|26)$', rf'\g<1>{supply}', deck)
        # For long runs keep the same fine step and save the last 100 µs only.
        tran = '.tran 5n 20m 19.9m 50n' if recovery else '.tran 5n 700u 0 50n'
        end = .020 if recovery else 700e-6
    elif name.startswith('P1'):
        # Follow the full output ramp. Preserve sub-µs steps for the plug edge.
        tran = '.tran 10n 20m 0 500n'
        end = .020
    else:
        tran = '.tran 50p 103u 0 2n'
        end = .000103
    deck, count = re.subn(r'(?m)^\.tran .*$', tran, deck)
    if count != 1:
        raise ValueError(name)
    signals = 'v(vbus) v(_24v) i(v.xf2.vs) v(n5v)'
    if watts == 18:
        signals += ' v(uvlo) v(rtn) v(xu2.lock_ok) v(xu2.en)'
    rows = board.run(deck, signals, end)
    if recovery:
        # Filtered enable also depends on the reverse-current comparator.
        # A charged output can sit slightly above IN with the load disconnected.
        last = rows[-1]
        return dict(board_W=watts, mode=mode, case=name, supply_V=supply, D1=model,
                    time_ms=20, VBUS_end_V=round(last[1], 6), OUT_end_V=round(last[2], 6),
                    OUT_IN_end_mV=round(1000*(last[2]-last[1]), 3),
                    UVLO_RTN_end_V=round(last[5]-last[6], 6), VDD_end_V=round(last[4], 6),
                    lock_end=int(last[7] > .5), enabled_end=int(last[8] > .5))
    pre = next(p for p in reversed(rows) if p[0] < board.START - 1e-7)
    if abs(pre[1] - (0 if name.startswith('P1') else supply)) > .6:
        raise ValueError(f'{job}: unexpected starting VBUS {pre[1]}')
    peak, i2t, _ = board.stress(rows, 3, FUSES[CANDIDATE][1])
    event = [p for p in rows if p[0] >= board.START]
    rec = dict(board_W=watts, mode=mode, case=name, supply_V=supply, D1=model,
               pre_VBUS=pre[1], VBUS_min_V=min(p[1] for p in event),
               VBUS_max_V=max(p[1] for p in event), F2_peak_A=peak, F2_I2t_A2s=i2t,
               F2_pct_nominal=100*i2t/FUSES[CANDIDATE][1],
               OUT_min_V=min(p[2] for p in event), OUT_end_V=event[-1][2],
               VDD_min_V=min(p[4] for p in event), VDD_end_V=event[-1][4])
    if watts == 18:
        pin = [p[5]-p[6] for p in event]
        rec.update(OUT_IN_max_V=max(p[2]-p[1] for p in event),
                   OUT_RTN_max_V=max(p[2]-p[6] for p in event),
                   UVLO_RTN_min_V=min(pin), UVLO_RTN_max_V=max(pin),
                   R51_peak_mW=1e3*max(map(abs, pin))**2/R51,
                   lock_end=int(event[-1][7] > .5), enabled_end=int(event[-1][8] > .5))
        if mode == 'bridge' and max(abs(p[1]-p[5]) for p in event) > 1e-5:
            raise ValueError(f'{job}: unexpected bridge voltage')
    return {k:round(v, 9) if isinstance(v, float) else v for k,v in rec.items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--recovery', action='store_true', help='check the 26 V hot-TVS surge cases at 20 ms')
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    selected = list(jobs())
    if args.recovery:
        selected = [j for j in selected if j[2].startswith('S1') and j[3:] == (26, 'samples_85C')]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(lambda j: run(j, args.recovery), selected))
    dest = args.out or Path(__file__).with_name('input-recovery.csv' if args.recovery else 'input-events.csv')
    with dest.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[-1]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print(f'{len(rows)} results written to {dest}')
