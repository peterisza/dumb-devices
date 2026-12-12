"""Compare simulated D1 stress with Hongjiacheng 5.0SMDJ rev 2.2 figures 1–4.
Run with Python, numpy and ngspice after generating the 18 W S1 netlists.
"""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import subprocess
import tempfile
import numpy as np
from compare import HERE, DEVICES, replace_f2, write

SIM = DEVICES / "18W-led-driver/simulation"
# Approximate log-log endpoints read from Figure 1. Use only for screening.
def rating(us, ambient):
    assert .1 <= us <= 1000 and 25 <= ambient <= 150
    return 115 * (5/115)**(np.log10(us/.1)/4) * (150-ambient)/125


def measure(job):
    source, ambient, cap_nf = job
    text = source.read_text().split(".options")[0]
    # Preserve the Walter baseline of this historical TVS comparison.
    text = replace_f2(text, "Walter")
    assert 'RSG1 SG_x 0' in text and 'VSUP SUP_s 0 26' in text
    lib = (SIM / 'models/models.lib').read_text()
    # The model's two junctions include a forward diode. Apply the data sheet
    # temperature estimate to the total breakdown, holding slope and other parts fixed.
    shift = .001 * 34.4 * (ambient-25)
    sub = re.search(r'(?ms)^\.subckt SMDJ28_PES a k\n.*?^\.ends',lib)[0]
    assert 'BV=33.8' in sub and 'C1 a k 4n' in sub
    updated = sub.replace('BV=33.8', f'BV={33.8+shift}').replace('C1 a k 4n',f'C1 a k {cap_nf}n')
    if text.count('.include ../models/models.lib') != 1:
        raise ValueError("Use the packaged model includes for the temperature override")
    text = text.replace('.include ../models/models.lib',lib.replace(sub,updated))
    text = text.replace('XD1 VBUS 0','Vs VBUS clamp 0\nXD1 clamp 0')
    text = re.sub(r'(?m)^\.save .*\n','',text)
    with tempfile.TemporaryDirectory() as d:
        trace = Path(d)/'trace'
        deck = Path(d)/'case.cir'
        deck.write_text(text+f"""
.options method=gear itl4=60
.tran 10n 250u 99u 10n
.control
set wr_singlescale
set numdgt=12
save v(VBUS) v(_24V) i(Vs)
run
wrdata {trace} v(VBUS) v(_24V) i(Vs)
quit
.endc
.end
""")
        p=subprocess.run([os.getenv('NGSPICE','ngspice'),'-b',str(deck)],cwd=source.parent,
                         text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        if p.returncode or not trace.exists() or 'aborted' in p.stdout:
            raise RuntimeError(p.stdout[-700:])
        data=np.loadtxt(trace)
    assert np.isfinite(data).all() and data[-1,0]>=249.99e-6
    t,v,out,i=data[data[:,0]>=.0001].T
    peak=max(abs(i))
    # Figure 3 defines duration from the pulse origin to half peak on the tail.
    us=(t[abs(i)>=peak/2][-1]-.0001)*1e6
    kw=max(v*i)/1000
    limit=rating(us,ambient)
    return dict(case=source.stem,ambient_C=ambient,C_nF=cap_nf,
                peak_A=round(peak,2),duration_us=round(us,2),peak_kW=round(kw,2),
                approx_rating_kW=round(limit,2),percent=round(100*kw/limit,1),
                peak_abs_input_V=round(max(abs(v)),3),peak_abs_differential_V=round(max(abs(out-v)),3))


if __name__=='__main__':
    sources=sorted((SIM/'netlist').glob('S1_bus_surge_*_pes.cir'))
    assert len(sources)==4
    jobs=[(src,temp,c) for src in sources for temp,c in [(25,4),(25,2),(60,2),(85,2)]]
    with ThreadPoolExecutor(4) as pool:
        write(HERE/'pulse-curve.csv',pool.map(measure,jobs))
