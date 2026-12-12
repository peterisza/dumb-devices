#!/usr/bin/env python3
"""Fit positive-IN negative-OUT conduction on TI H3 1 m only and validate independently.

Requires Python >=3.10, ngspice 47 and a checkout with the LED and heating-valve fixtures.
Run from the repository root or pass --repo. Writes only under --out. Does not fit
reverse-input, VBUS surge, forward-current limiting, or hardware stress ratings.
"""
import argparse
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor
import csv
from math import sqrt, isfinite
import os
from pathlib import Path
import re
from statistics import linear_regression
import subprocess

TRAIN='h3-1m'
FIXTURES={TRAIN:'H3_rail_to_0V_1m','h3-direct':'H3_rail_to_0V_dead_short',
          'h1-far-end':'H1_short_actuator_farend_typ'}


def ti_export(file):
    lines=file.read_text().strip().splitlines()
    lines[0]='seconds\t'+lines[0].split('\t',1)[1]
    return [{k:float(v.replace(',','.')) for k,v in x.items()}
            for x in csv.DictReader(lines,delimiter='\t')]


def off_points(rows):
    # Positive bus, clamp on, at most 2 mA IN current. Use the same selection in validation.
    return [x for x in rows if x['V10_8']>5.2 and abs(x['IVINPIN'])<.002
            and x['V12_20']<-.65 and x['IVOUTPIN']>.08]


def fit(rows):
    pts=off_points(rows)
    i=[x['IVOUTPIN'] for x in pts]
    r,knee=linear_regression(i,[-x['V12_20'] for x in pts])
    # RTN drops below board GND. Force zero return offset at zero clamp current.
    rr=sum(y*(x['V12_20']-x['V12_8']) for x,y in zip(pts,i))/sum(y*y for y in i)
    print(f'{len(pts)} training samples {min(i):.5f}..{max(i):.5f} A, knee {knee:.7f} V, slope {r:.7f} ohm, return {rr:.7f} ohm')
    return knee,r,rr


def branch(par):
    knee,r,rr=par
    return f"""* Fitted only for positive IN with negative OUT. RTN is a real external pin.
* rtn_base retains the prior reverse approximation, replace it for an independent IN fit.
Brtnbase rtn_base gnd V=min(V(in,gnd),0)
Rrtnbase rtn_base rtn {rr:.8g}
Bneg rtn out I=min(1,max(0,V(in,gnd)-4.2))*max(0,(V(rtn,out)-{knee:.8g})/{r:.8g})
"""


def patch_library(source,par):
    marker='* --- outputs: FLT'
    assert source.count(marker)==1 and 'imon uvlo rtn params:' in source
    assert 'Brtnbase ' not in source and 'Bneg rtn ' not in source
    block=branch(par) if par else 'Brtnbase rtn gnd V=min(V(in,gnd),0)\n'
    return source.replace(marker,block+marker)


def launch(folder,body,signals,cmd='run'):
    folder.mkdir(exist_ok=True,parents=True)
    (folder/'test.cir').write_text(body+f"""
.control
set wr_singlescale
set numdgt=14
save all
{cmd}
wrdata values.txt {signals}
quit
.endc
.end
""")
    proc=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-b','test.cir'],cwd=folder,
                        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=60)
    (folder/'ngspice.log').write_text(proc.stdout)
    if proc.returncode or 'aborted' in proc.stdout or 'Error:' in proc.stdout:
        raise RuntimeError(f'{folder}: {proc.stdout[-700:]}')
    with (folder/'values.txt').open() as f:
        rows=[tuple(map(float,line.split())) for line in f]
    if not rows or not all(isfinite(x) for row in rows for x in row):
        raise ValueError(f'Bad trace {folder}')
    return rows


def dc_sweep(work,lib):
    # Force board-referenced OUT, keep the pass element disabled. Measure the actual
    # subcircuit clamp current and its RTN drop without the external SS56.
    body=f"""Disabled pass path, positive IN, negative OUT
.include "{lib}"
Vin vbus 0 24
Vout out 0 0
R50 vbus uvlo 1meg
R51 uvlo rtn 100k
C27 uvlo rtn 100p
Rimon imon rtn 10k
Rflt flt 0 1meg
XU2 vbus out 0 flt 0 imon uvlo rtn TPS26600
"""
    data=launch(work,body,'i(Vout) v(rtn) v(out,rtn) i(Vin)','dc Vout -6 -0.4999 0.001')
    assert abs(data[0][0]+6)<1e-8 and abs(data[-1][0]+.5)<1e-8
    return data


def errors(data,pts):
    xs=[r[0] for r in data]
    errors=[]
    for p in pts:
        x=p['V12_8']
        k=bisect_left(xs,x)
        assert 0<k<len(data)
        a,b=data[k-1:k+1]
        point=[v+(w-v)*(x-a[0])/(b[0]-a[0]) for v,w in zip(a,b)]
        errors.append((point[1]-p['IVOUTPIN'], point[2]-(x-p['V12_20'])))
    return [sqrt(sum(e[i]**2 for e in errors)/len(errors)) for i in (0,1)]


def transient(valve,fixture,work,lib,step):
    # Use the saved valve fault fixture with the LED eFuse, UVLO network and C27.
    # Remove the valve 1-ohm RTN tie. No external voltage source drives RTN.
    body=(valve/'netlist'/f'{FIXTURES[fixture]}.cir').read_text().split('.save ')[0]
    assert body.count('RU7RTN RTN 0 1\n')==1 and 'BU2RTN' not in body
    body=body.replace('RU7RTN RTN 0 1\n','Rled50 VBUS UVLO 1meg\nRled51 UVLO RTN 100k\nCled27 UVLO RTN 100p\n')
    assert body.count('N_U7_10 TPS26600 params:')==1
    body=body.replace('N_U7_10 TPS26600 params:', 'N_U7_10 UVLO RTN TPS26600 params:')
    # Probe the entire current leaving the modeled OUT pin as well as the pass branch.
    assert body.count('XU7 VBUS _24V ')==1
    body=body.replace('XU7 VBUS _24V ','Vledout led_pin _24V 0\nXU7 VBUS led_pin ')
    body=body.replace('../models/models.lib',f'"{valve / "models/models.lib"}"')
    body=body.replace('../models/efuse_at8236.lib',f'"{lib}"')
    # Keep only logic initial conditions and allow the operating point to set powered rails.
    body=re.sub(r'(?m)^\.ic v\(VBUS\)=.*$', '.ic v(n5V)=5 v(PWR_EN)=2.5',body)
    body+=f"""
.options reltol=1e-3 abstol=1e-9 vntol=1e-5 method=gear itl4=80 chgtol=1e-15
.tran 1n 140u 99u {step}n
"""
    data=launch(work,body,'v(_24V,rtn) v(_24V) v(vbus) v(rtn) i(v.xu7.vs) v(uvlo) i(vledout)')
    if data[-1][0]<139.999e-6 or abs(data[0][2]-23.73)>.25 or abs(data[0][6]-data[0][3]/11)>.02:
        raise RuntimeError(f'Unpowered or incomplete trace {work}, start {data[0]}, end {data[-1]}')
    event=[x for x in data if x[0]>=100e-6]
    low=min(event,key=lambda x:x[1])
    if min(row[3] for row in event) <= 5.2:
        raise RuntimeError(f'{fixture}: input outside positive-bus clamp domain')
    return low,max(row[5] for row in event)


def led_case(led,case,work,lib):
    # Regression only, unrelated to the fit. Do not retain the old external RTN source.
    body=(led/'netlist'/f'{case}.cir').read_text().split('.save ')[0]
    assert body.count('BU2RTN RTN 0 V=min(V(VBUS,0),0)\n')==1
    body=body.replace('BU2RTN RTN 0 V=min(V(VBUS,0),0)\n','')
    assert 'RR50 VBUS UVLO 1e+06' in body and 'CC27 UVLO RTN 1e-10' in body
    body=body.replace('../models/models.lib',f'"{led / "models/models.lib"}"')
    body=body.replace('../models/efuse_at8236.lib',f'"{lib}"')
    end,step=(700,50) if case.startswith('S1') else (140,2)
    body+=f"""
.options reltol=1e-3 abstol=1e-9 vntol=1e-5 method=gear itl4=80 chgtol=1e-15
.tran 1n {end}u 99u {step}n
"""
    data=launch(work,body,'v(_24V,rtn) v(_24V,vbus) v(vbus) v(rtn) v(uvlo,rtn)')
    if data[-1][0]<end*1e-6-1e-10 or data[0][3]<23:
        raise RuntimeError('Incomplete LED replay')
    event=[x for x in data if x[0]>=100e-6]
    return dict(case=case,mode=lib.stem,out_rtn_min_V=round(min(x[1] for x in event),6),
                out_rtn_max_V=round(max(x[1] for x in event),6),
                out_in_max_V=round(max(x[2] for x in event),6),
                uvlo_rtn_pre_V=round(data[0][5],6))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path.cwd())
    parser.add_argument('--out',type=Path,required=True,help='dedicated directory for scratch decks, logs, traces and summary')
    parser.add_argument('--led',action='store_true',help='Also replay LED H3 onset and 26 V negative-input S1 for isolation checks')
    parser.add_argument('--step',type=float,default=2.0,help='max transient step, ns')
    a=parser.parse_args()
    if a.step <= 0:
        parser.error('Time step must be positive')
    devices=a.repo.resolve()/'devices'
    valve=devices/'24V-heating-valve-controller/simulation'
    led=devices/'18W-led-driver/simulation'
    out=a.out.resolve()
    out.mkdir(exist_ok=True,parents=True)
    data={name:ti_export(valve/'tina-tps26600'/f'{name}.txt') for name in FIXTURES}
    par=fit(data[TRAIN])
    (out/'negative-out.inc').write_text(branch(par))
    libtext=(led/'models/efuse_at8236.lib').read_text()
    results=[]
    for mode,fitted in [('before',None),('after',par)]:
        lib=out/(mode+'.lib')
        lib.write_text(patch_library(libtext,fitted))
        dc=dc_sweep(out/f'dc-{mode}',lib)
        with ThreadPoolExecutor(max_workers=3) as pool:
            cases={key:pool.submit(transient,valve,key,out/f'{key}-{mode}',lib,a.step) for key in FIXTURES}
            for name,run in cases.items():
                samples=off_points(data[name])
                i_err,rtn_err=errors(dc,samples)
                target=min(data[name],key=lambda x:x['V12_20'])
                low,pass_peak=run.result()
                clamp=low[7]-low[5]
                expected=max(0,(-low[1]-par[0])/par[1]) if fitted else 0
                if abs(expected-clamp)>.0001:
                    raise RuntimeError(f'{name} OUT current inconsistent with clamp law')
                rec=dict(case=name,role='fit' if name==TRAIN else 'holdout',mode=mode,n=len(samples),
                         dc_current_rmse_A=i_err,dc_rtn_rmse_V=rtn_err,
                         ti_min_V=target['V12_20'],ng_min_V=low[1],error_V=low[1]-target['V12_20'],
                         ti_min_us=1e6*target['seconds']-20000,ng_min_us=1e6*low[0]-100,
                         ti_out_A=target['IVOUTPIN'],ng_out_A=low[7],ng_neg_A=clamp,
                         ti_in_A=target['IVINPIN'],
                         ng_rtn_V=low[4],ng_pass_A=low[5],ng_pass_peak_A=pass_peak,
                         ti_forward_peak_A=max(x['IVOUTPIN'] for x in data[name] if x['V12_20']>0))
                results.append({k:round(v,7) if isinstance(v,float) else v for k,v in rec.items()})
                print(results[-1],flush=True)
    with (out/'summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=results[0],lineterminator='\n');w.writeheader();w.writerows(results)


    if a.led:
        cases=['H3_ledplus_to_0V','S1_hjc_-500V_loadoff_26V_25C','S1_hjc_-500V_loadoff_26V_85C']
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs=[pool.submit(led_case,led,k,out/f'led-{k}-{m}',out/(m+'.lib'))
                  for k in cases for m in ['before','after']]
            rows=[j.result() for j in jobs]
        with (out/'led-check.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
        print(rows)


if __name__=='__main__':
    main()
