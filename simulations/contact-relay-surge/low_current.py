"""Screen lower-current contact ratings. Resistance is fixed for the surge."""
from concurrent.futures import ThreadPoolExecutor
from compare import HERE, FUSES, run
import csv

# label, output mA, PTC resistance used, series resistance, multiplier
# Rmin and R1max are different datasheet conditions, not hot/cold bounds.
options = [
    ('0603L002/60',10,12,0,1),
    ('0603L002/60',10,12,18,.95),
    ('0603L002/60 R1max example',10,70,18,1.05),
    ('1206L005/60',30,3.6,0,1),
    ('1206L005/60',30,3.6,27,.95),
    ('1206L005/60 R1max example',30,20,27,1.05),
    ('PTCTT95R500GTE nominal',30,50,0,1),
    ('PTCTT95R500GTE low at 25 C',30,40,0,1),
]


def check(job):
    (name,ma,r,rs,scale),level,pol,ron=job
    extra=rs*scale
    x=run((f'S3_contact_surge_{pol}500V_closed','BH250',extra,ron),
          level=level,rf_scale=r/FUSES['BH250'][0])
    path=r+extra+ron
    return dict(part=name,rating_mA=ma,ptc_ohm=r,series_nom_ohm=rs,series_actual_ohm=round(extra,3),
                relay_ohm=ron,surge_V=int(pol+str(level)),relay_peak_A=x['relay_peak_A'],
                ptc_mJ=round(1000*r*x['fuse_A2s'],3),series_mJ=x['resistor_mJ'],
                drop_V=round(path*ma/1000,3),initial_24V_A=round(24/(path+.07),3),
                initial_33V_A=round(33/(path+.07),3))


if __name__=='__main__':
    jobs=[(o,v,p,r) for o in options for v in (500,550) for p in '+-' for r in (.18,.35)]
    with ThreadPoolExecutor(4) as pool:
        rows=list(pool.map(check,jobs))
    with (HERE/'low-current.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
