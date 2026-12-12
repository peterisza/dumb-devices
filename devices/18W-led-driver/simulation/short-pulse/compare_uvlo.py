"""Hold the surge source, RTN approximation and D1 model fixed. Compare UVLO networks and F2."""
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
    supply, load, fuse, network = job
    case = f'S1_hjc_-500V_load{load}_{supply}V_25C'
    deck = (ROOT / 'netlist' / (case + '.cir')).read_text().split('.control')[0]
    assert 'XD1 VBUS 0 SMDJ28_HJC25' in deck and 'BU2RTN RTN 0 V=min(V(VBUS,0),0)' in deck
    if fuse == 'Hongda':
        deck = substitute(deck, r'^XF2 .*$', 'XF2 n24V_CONN VBUS FUSEX params: r=0.047 i2t=1.5')
    if network == 'factory':
        for ref in ('RR50', 'RR51', 'CC27'):
            deck = substitute(deck, '^' + ref + ' .*$', '')
        deck = substitute(deck, r'^XU2 (.*) UVLO RTN TPS26600 (.*)$', r'XU2 \1 RTN RTN TPS26600 \2')
        # TI TPS2660x §7.5, typical internal 14.9 V rising and 13.8 V falling.
        model = (ROOT / 'models/efuse_at8236.lib').read_text()
        model = substitute(model, r'^Buvok .*$', 'Buvok 0 valid I=1m*(0.5+0.5*tanh((V(in,gnd)-14.9+1.1*V(valid))/0.005)-V(valid))')
        deck = substitute(deck, r'^\.include ../models/efuse_at8236.lib$', model)
    deck = deck.replace('../models/', 'models/').replace('savecurrents ', '') + """
.control
save v(vbus) v(_24v) v(rtn) v(n5v)
run
set wr_singlescale
wrdata readings v(vbus) v(_24v) v(rtn) v(n5v)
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
        t, vin, out, rtn, logic = np.loadtxt(folder / 'readings', unpack=True)
        if t[-1] < .000699:
            raise RuntimeError(case + result.stderr[-500:])
    before = np.searchsorted(t, 99.9e-6) - 1
    assert min(vin[before], out[before]) > supply - 0.6 and logic[before] > 4.75
    sel = t >= 100e-6
    vals = [vin[before], out[before], vin[sel].min(), (out-vin)[sel].max(), (out-rtn)[sel].max()]
    return [*job, *(round(float(v), 6) for v in vals)]


if __name__ == '__main__':
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(run, product([24, 26], ['off', 'on'], ['Hongda', '452'], ['factory', 'divider'])))
    w = csv.writer(sys.stdout, lineterminator='\n')
    w.writerow('supply_V load F2 UVLO IN_pre_V OUT_pre_V IN_min_V OUT_IN_peak_V OUT_RTN_peak_V'.split())
    w.writerows(rows)
