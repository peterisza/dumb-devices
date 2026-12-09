"""Compare input fuse pulse stress on both LED drivers with the inferred clamp.

Replay the bus decks with each candidate resistance. The fuse stays intact so
even unsuited candidates show the full prospective pulse. No arc model.
"""
from concurrent.futures import ThreadPoolExecutor
import csv
import compare

# Resistance in milliohms. The comparison uses published nominal melting
# integrals at the manufacturers' respective conditions, not guaranteed minima.
def stress(r):
    return max(compare.replay(job)['F2_A2s'] for job in jobs(r))


def jobs(r):
    for watts, name in compare.BOARDS.items():
        cases = sorted((compare.DEVICES/name/'simulation/netlist').glob('S1_bus_surge_*_pes.cir'))
        assert len(cases)==4
        for case in cases:
            yield watts,case,r,'estimated',25


if __name__ == '__main__':
    with (compare.HERE/'fuse-options.csv').open() as f:
        rows = list(csv.DictReader(f))
    compare.TVS['estimated'] = (34.4,(45.4-34.4)/110.1*.0366/.1009,.001)
    values = sorted({float(row['mohm']) for row in rows})
    # replay uses a fixed resistance. A large placeholder prevents its nominal
    # melt assertion from censoring candidates above 100% in this comparison.
    compare.FUSES.update({r:(r/1000,1000.) for r in values})
    with ThreadPoolExecutor(5) as pool:
        peaks = dict(zip(values,pool.map(stress,values)))
    for row in rows:
        peak = peaks[float(row['mohm'])]
        row['pulse_A2s'] = peak
        row['percent_nominal'] = round(100*peak/float(row['nominal_A2s']),1)
    compare.write(compare.HERE/'fuse-options.csv',rows)
