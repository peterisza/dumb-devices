"""Compare 28 V TVS short-pulse hypotheses at 26 V supply, with the historical Walter fuse."""
from concurrent.futures import ThreadPoolExecutor
from compare import HERE, DEVICES, BOARDS, TVS, replay, write

# ST DS13845 table 2. For the inferred row scale the Hongjiacheng
# 10/1000 chord by the ST short/long ratio. For the subsequent HJC data see measured_clamp.py.
inferred = (45.4-34.4)/110.1 * .0366/.1009
TVS.update({
    'SMC50J28CA': (34.3,.0366,.00098),
    'HJC_ST_ratio': (34.4,inferred,.001),
    'HJC_045': (34.4,.045,.001),
    'HJC_055': (34.4,.055,.001),
    'HJC_060': (34.4,.060,.001),
})


def jobs():
    for watts, name in BOARDS.items():
        cases = sorted((DEVICES/name/'simulation/netlist').glob('S1_bus_surge_*_pes.cir'))
        assert len(cases)==4
        for case in cases:
            for part in ('SMC50J28CA','SMC30J28CA','HJC_ST_ratio','HJC_045','HJC_055','HJC_060'):
                for temp in (25,60,85):
                    yield watts,case,'Walter',part,temp


if __name__ == '__main__':
    with ThreadPoolExecutor(5) as pool:
        write(HERE/'short-pulse.csv',pool.map(replay,jobs()))
