"""Test supply tolerance, capacitance and reverse-blocking timing with the 25 °C D1 fit."""
from concurrent.futures import ThreadPoolExecutor
import csv
from itertools import product
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def substitute(deck, pattern, replacement):
    new, count = re.subn(pattern, replacement, deck, flags=re.MULTILINE)
    assert count == 1, (pattern, count)
    return new


def run(job):
    supply, load, vin_cap, out_cap, polarity, trev = job
    case = f'S1_hjc_{polarity}500V_load{load}_26V_25C'
    deck = (ROOT / 'netlist' / (case + '.cir')).read_text().split('.control')[0]
    deck = substitute(deck, r'^VSUP SUP_s 0 26$', f'VSUP SUP_s 0 {supply}')
    deck = substitute(deck, r'^CSUP SUP_c SUP_e 0.001 IC=26$', f'CSUP SUP_c SUP_e 0.001 IC={supply}')
    deck = substitute(deck, r'^CC19 VBUS 0 3.5e-07$', f'CC19 VBUS 0 {vin_cap}u')
    deck = substitute(deck, r'^CC2 c_C2_n 0 0.0001$', f'CC2 c_C2_n 0 {out_cap}u')
    deck = substitute(deck,r'^(XU2 .*)$',rf'\1 trev={trev}u')
    assert "RCC2 _24V c_C2_m 0.08" in deck and "LCC2 c_C2_m c_C2_n 1.5e-08" in deck
    deck = substitute(deck,r'^\.tran .*$', '.tran 5n 800u 0 50n')
    deck = deck.replace('../models/' , 'models/').replace('savecurrents ', '') + """
.control
save v(vbus) v(_24v) v(rtn) v(n5v) i(v.xu2.vs)
run
set wr_singlescale
wrdata readings v(vbus) v(_24v) v(rtn) v(n5v) i(v.xu2.vs)
quit
.endc
.end
"""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / 'models').symlink_to(ROOT / 'models', target_is_directory=True)
        (folder / 'case.cir').write_text(deck)
        result = subprocess.run([os.environ.get('NGSPICE', 'ngspice'), '-b', 'case.cir'],
                                cwd=folder, capture_output=True, text=True, check=True)
        t, vin, out, rtn, logic, current = np.loadtxt(folder / 'readings', unpack=True)
        if t[-1] < .000799:
            raise RuntimeError(case + result.stderr[-500:])
    before = np.searchsorted(t, 99.9e-6) - 1
    assert min(vin[before], out[before]) > supply - 0.6 and logic[before] > 4.75
    sel = t >= 100e-6
    late = t >= 120e-6
    vals = [(out-vin)[sel].max(), (out-rtn)[sel].max(), out[sel].min(), out[sel].max(),
            (out-vin)[late].max(), out[late].min(), current[sel].min(),
            (t[sel][np.argmax((out-vin)[sel])]-100e-6)*1e6,
            np.trapezoid(np.maximum(0,-current[sel]),t[sel])*1e6,
            -1e-6*min(np.diff(vin[sel])/np.diff(t[sel]))]
    return [*job, *(round(float(v), 5) for v in vals)]


if __name__ == '__main__':
    jobs = list(product([26], ['off','on'], [0.35], [10,22,100], ['-','+'], [0.3,1.5,3.0]))
    jobs += list(product([24,24.24,24.48,24.60,24.70,25], ['off','on'], [0.35], [100], ['-'], [1.5]))
    jobs += list(product([26], ['off','on'], [1,2.2,4.7,10], [100], ['-','+'], [1.5]))
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(run, jobs))
    w = csv.writer(sys.stdout, lineterminator='\n')
    w.writerow('supply_V load C19_eff_uF C2_uF polarity trev_us OUT_IN_peak_V OUT_RTN_peak_V OUT_min_V OUT_max_V late_OUT_IN_peak_V late_OUT_min_V reverse_peak_A time_of_peak_us reverse_uC fall_V_per_us'.split())
    w.writerows(rows)
