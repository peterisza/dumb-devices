"""Recheck nominal surge and recovery on the assembled-circuit model, including TI's 16 ohm load."""
import csv
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def run(job):
    sign, load = job
    case = f'S1_hjc_{sign:+d}V_load{"on" if load == "lamp" else "off"}_24V_25C'
    deck = (ROOT / 'netlist' / (case + '.cir')).read_text().split('.control')[0]
    deck = re.sub(r'(?m)^\.include ../models/(\S+)$', r'.include "models/\1"', deck)
    assert 'XD1 VBUS 0 SMDJ28_HJC25' in deck and 'CC2 c_C2_n 0 0.0001' in deck
    deck, count = re.subn(r'(?m)^\.tran .*$', '.tran 5n 20m 0 50n', deck)
    assert count == 1
    if load == '16ohm':
        deck += 'Rcomparison _24V 0 16\n'
    deck = deck.replace('savecurrents ', '') + """
.control
save v(vbus) v(_24v) v(rtn) v(n5v) v(xu2.en) v(xu2.lock_ok)
run
set wr_singlescale
wrdata readings v(vbus) v(_24v) v(rtn) v(n5v) v(xu2.en) v(xu2.lock_ok)
quit
.endc
.end
"""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / 'models').symlink_to(ROOT / 'models', target_is_directory=True)
        (folder / 'replay.cir').write_text(deck)
        result = subprocess.run([os.environ.get('NGSPICE', 'ngspice'), '-b', 'replay.cir'],
                                cwd=folder, capture_output=True, text=True, check=True)
        t, vin, out, rtn, logic, enable, uvok = np.loadtxt(folder / 'readings', unpack=True)
        if t[-1] < .019999:
            raise RuntimeError(case + result.stderr[-500:])
    before = np.searchsorted(t, 99.9e-6) - 1
    assert min(vin[before], out[before]) > 23 and logic[before] > 4.75
    sel = t >= 100e-6
    vals = [vin[before], out[before], vin[sel].min(), vin[sel].max(), (out-vin)[sel].max(),
            (out-rtn)[sel].max(), out[sel].min(), logic[sel].min(), out[-1], 1000*(out[-1]-vin[-1])]
    return [sign, load, *(round(float(v), 5) for v in vals), int(uvok[-1] > .5), int(enable[-1] > .5)]


if __name__ == '__main__':
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(run, product([-500, 500], ['off', 'lamp', '16ohm'])))
    w = csv.writer(sys.stdout, lineterminator='\n')
    w.writerow('surge_V load IN_pre_V OUT_pre_V IN_min_V IN_max_V OUT_IN_peak_V OUT_RTN_peak_V OUT_min_V VDD_min_V OUT_20ms_V OUT_IN_20ms_mV UVLO_ok_20ms enabled_20ms'.split())
    w.writerows(rows)
