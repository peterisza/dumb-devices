"""Cold-resistance screening only. No PPTC thermal, trip or reset model."""
import csv
from concurrent.futures import ThreadPoolExecutor
from compare import run, HERE, FUSES


def check(job):
    r, keep, polarity, ron = job
    case = f'S3_contact_surge_{polarity}500V_closed'
    rf = FUSES['BH250'][0]
    # S3 replaces the fuse by its cold resistance. Reuse that position
    # for the PPTC alone, discarding the fictitious melt comparison.
    x = run((case, 'BH250', r if keep else 0, ron), rf_scale=1 if keep else r/rf)
    path = ron + r + (rf if keep else 0)
    return dict(ptc_ohm=r, keep_BH250=keep, polarity=polarity, relay_ohm=ron,
                closed_V_at_80mA=round(.08*path, 3),
                surge_relay_peak_A=x['relay_peak_A'],
                surge_ptc_mJ=round(1000*r*x['fuse_A2s'], 3),
                pct_typ_melt=x['pct_typ_melt'] if keep else '',
                cold_24V_A=round(24/(path+.07), 3))


if __name__ == '__main__':
    jobs = [(r, keep, p, ron) for r in (1.5, 4, 9, 16, 22, 27)
            for keep in (False, True) for p in '+-' for ron in (.18, .35)]
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(check, jobs))
    with (HERE/'ptc.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
