"""Sensitivity checks. The high setting is illustrative, not a tolerance guarantee."""
from concurrent.futures import ThreadPoolExecutor
import csv
from compare import HERE, run

def jobs():
    for ratio in (1.5, 2, 3, 4, 5):
        for sign in ('+', '-'):
            yield ('S3_contact_surge_' + sign + '500V_closed','BH250',0,.18), dict(step='20n',hot_ratio=ratio)
    for fuse, series in [('BH250',0), ('BH500',0), ('BH250',15), ('BH250',27),
                         ('BH500',4.7), ('BH500',8.2), ('Bourns500',2.7)]:
        for sign in ('+', '-'):
            case = 'S3_contact_surge_' + sign + '500V_closed'
            yield (case,fuse,series,.18), dict(step='5n')
            yield (case,fuse,series,.18), dict(step='10n',level=550,rf_scale=.75,rs_scale=.95)
        yield ('H2_contact_on_24V_supply_ron0.18',fuse,series,.18), dict(step='20n',fault_v=33)

def measure(job):
    spec, options = job
    return run(spec, **options)

if __name__ == '__main__':
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(measure, jobs()))
    with (HERE / 'sensitivity.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
