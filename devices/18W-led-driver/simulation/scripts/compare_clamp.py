"""Negative surge sensitivity on the 18 W board. Run after generating S1.

The optional 16 ohm load approximates TI SLVA833D's operating point.
The board, output reservoir and eFuse model remain those of the driver.
The resistance sweep is hypothetical and retains the high breakdown corner.
"""
import os
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def measure(bus, loaded, corner, resistance=None):
    path = ROOT / 'netlist' / f'S1_bus_surge_-500V_loadoff_{corner}.cir'
    deck = path.read_text().split('.options')[0]
    if 'RSG1 SG_x 0' not in deck:
        raise ValueError('Regenerate S1 with the corrected generator first')
    deck = re.sub(r'VSUP SUP_s 0 \d+', f'VSUP SUP_s 0 {bus}', deck)
    deck = re.sub(r'=(24|26)(?=\s)', f'={bus}', deck)
    deck = deck.replace('XD1 VBUS 0', 'Vsense VBUS tv 0\nXD1 tv 0')
    if loaded:
        deck += 'Rload _24V 0 16\n'
        # Let the operating point establish the loaded rail and inductor current.
        deck = re.sub(r'v\((VBUS|_24V|N_F1_2|n24V_CONN)\)=[0-9.]+', '', deck)
    if resistance is not None:
        model = (ROOT / 'models/models.lib').read_text()
        assert corner == 'pes' and model.count('RS=0.052 BV=33.8') == 1
        model = model.replace('RS=0.052 BV=33.8', f'RS={resistance / 2} BV=33.8')
        deck = deck.replace('.include ../models/models.lib', model)
    deck += """
.options method=gear itl4=60
.tran 20n 200u 99u 20n
.control
run
wrdata trace v(VBUS) v(_24V) i(Vsense)
quit
.endc
.end
"""
    with tempfile.TemporaryDirectory() as tmp:
        deck = deck.replace('.include ../models/', '.include ' + str(ROOT / 'models') + '/')
        Path(tmp, 'case.cir').write_text(deck)
        p = subprocess.run([os.environ.get('NGSPICE', 'ngspice'), '-b', 'case.cir'],
                           cwd=tmp, capture_output=True, text=True)
        if p.returncode or 'aborted' in p.stderr:
            raise RuntimeError(p.stdout + p.stderr)
        t, vin, _, vout, _, current = np.loadtxt(Path(tmp, 'trace')).T
    if t[-1] < 199e-6 or abs(vout[0] - bus) > 0.7:
        raise ValueError(f'Check operating point or convergence, OUT started at {vout[0]} V')
    i = np.argmax(vout - vin)
    # At the differential peak this is the largest negative clamp magnitude
    # compatible with TI's 70 V transient absolute maximum at 25 °C.
    allowance = 70 - vout[i]
    power = np.maximum(vin * current, 0)
    print(f'{bus:g},{16 if loaded else "off"},{corner},{resistance or "default"},'
          f'{vout[0]:.2f},{vin[i]:.2f},{vout[i]:.2f},{vout[i]-vin[i]:.2f},{max(abs(current)):.1f},'
          f'{allowance:.2f},{power.max()/1000:.2f}')


if __name__ == '__main__':
    print('bus_V,load_ohm,TVS,override_ohm,initial_OUT_V,IN_V,OUT_V,peak_OUT_minus_IN_V,peak_TVS_A,allowed_negative_clamp_V,peak_TVS_kW')
    for corner in ('typ', 'pes'):
        for bus, loaded in ((20, False), (24, True), (24, False), (26, False), (26.4, False)):
            measure(bus, loaded, corner)
    for slope in (0.030, 0.045, 0.050, 0.055):
        measure(26, False, 'pes', slope)
