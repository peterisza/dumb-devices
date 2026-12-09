"""Emission study of the switched pull-ups (scan: on 2.5 ms every 20 ms).

Bench: 24 V supply -> two 50 uH / 50 ohm V-AMNs (CISPR 16-1-2 style) -> bus terminals; DATA idle with the
controller pull-up; all four inputs wired through 30 m of 2 x 0.5 mm2 alarm cable to contacts (all closed or
all open). Three scan periods are simulated; the last one is analysed with a CISPR band B receiver emulation.
Outputs: emc_results.json and charts in ../emc/.
"""
import os, sys, json, copy
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); PKG = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.environ.setdefault('DD_SCH', os.path.dirname(os.path.dirname(PKG)))
import dd, runner, receiver
from dd import net
from bench import pullup20mA
dd.LIBS = [os.path.join(PKG, 'models', 'models.lib'), os.path.join(PKG, 'models', 'efuse_at8236.lib')]
import dev_input as dev
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt

PER, TON, T1 = 20e-3, 2.5e-3, 1e-3
NPER = 3
LEN = float(os.environ.get('EMC_LEN', '30'))

def amn(eut, sup, tag):
    """CISPR 16-1-2 50 ohm / 50 uH + 5 ohm V-AMN: supply -> 250 uH -> S; S -> 8 uF + 5 ohm -> reference;
    S -> 50 uH -> EUT; EUT -> 0.1 uF -> 50 ohm receiver -> reference."""
    return ['Lfeed%s %s amn%s_s 250u' % (tag, sup, tag), 'Camns%s amn%s_s amn%s_x 8u' % (tag, tag, tag),
            'Ramns%s amn%s_x pe 5' % (tag, tag), 'Lamn%s amn%s_s %s 50u' % (tag, tag, net(eut)),
            'Camn%s %s amn%s_c 0.1u' % (tag, net(eut), tag), 'Rmeas%s amn%s_c pe 50' % (tag, tag)]

def bench(contacts, slow):
    L = ['Vsup sp sn 24', 'Rsupdc sn pe 10Meg'] + amn('24V_CONN', 'sp', 'P') + amn('GND', 'sn', 'N') + ['Rpe pe 0 10Meg']
    L += pullup20mA('24V_CONN', 'DATA')
    L += ['Vpuctl puctl 0 PULSE(0 5 %g 20n 20n %g %g)' % (T1, TON, PER)]
    for i in range(1, 5):
        L += ['Vsc%d IN%d c%din 0' % (i, i, i)]
        L += dev.in_cable('c%din' % i, LEN, 'k%dfar' % i, 'CA%d' % i)
        L += ['Rk%d k%dfar 0 %s' % (i, i, '0.05' if contacts == 'closed' else '1G')]
    return L

def run_case(name, contacts, slow=None, r18=None):
    comps, src = runner.load_device(dev.DEV)
    cfg = copy.deepcopy(dev.BASE)
    cfg['mcu'] = dict(dev.MCU, **{'17': 'V(puctl)'})
    cfg.setdefault('value_override', {})
    if r18:                                  # 'nofix': the circuit before C10 was added (R18 47 k, no C10)
        cfg['value_override']['R18'] = r18
        cfg['skip'] = {'C10'}
    lines, meta = dd.build(comps, cfg)
    allines = lines + bench(contacts, slow) + [runner.dd_ic(dict(dev.ICS))]
    work = os.path.join(PKG, '_emc', name)
    d = dd.run(name, allines, T1 + NPER * PER, 20e-9, work, maxstep=0.5e-6)
    return d

def analyse(d, name):
    t = d['time']
    t0 = T1 + (NPER - 1) * PER - 0.2e-3
    dt = 25e-9; N = int(round(PER / dt))
    tu = t0 + np.arange(N) * dt
    sig = {
        'I bus 24 V wire': np.interp(tu, t, dd.cur(d, 'i(lamnp)')),
        'I input cable 1': np.interp(tu, t, dd.cur(d, 'i(vsc1)')),
        'V IN1 (half = CM)': np.interp(tu, t, dd.V(d, 'IN1')) / 2,
    }
    # AMN measurement voltage is across Rmeas: node amnP_c to pe
    sig['V AMN 24 V line'] = np.interp(tu, t, dd.cur(d, 'i(@rmeasp[i])')) * 50
    freqs = np.geomspace(150e3, 30e6, 70)
    res = {'freqs': freqs.tolist()}
    for k, x in sig.items():
        # remove the slow drift across the analysed period (the AMN's 250 uH / 8 uF and the board's bulk
        # capacitors settle over many ms); otherwise the wrap-around step of the periodic analysis leaks into the band
        x = x - (x[0] + (x[-1] - x[0]) * np.arange(len(x)) / len(x)); x = x - x.mean()
        r = receiver.readings(x, dt, freqs)
        res[k] = dict(pk=receiver.db(r[:, 0]).tolist(), qp=receiver.db(r[:, 1]).tolist(), av=receiver.db(r[:, 2]).tolist())
    wf = {k: v[::40].tolist() for k, v in sig.items()}
    wf['t'] = (tu[::40] - t0).tolist()
    return res, wf

def lim_current(f):
    """EN 55032 Table A.12 class B asymmetric current limits (dBuA)."""
    f = np.asarray(f)
    qp = np.where(f < 0.5e6, 40 - 10 * np.log10(f / 0.15e6) / np.log10(0.5 / 0.15), 30.0)
    return qp, qp - 10

def lim_voltage(f):
    f = np.asarray(f)
    qp = np.where(f < 0.5e6, 84 - 10 * np.log10(f / 0.15e6) / np.log10(0.5 / 0.15), 74.0)
    return qp, qp - 10

def lim_mains(f):
    """EN 55032 Table A.10 class B AC mains (used here only as a yardstick for the DC port)."""
    f = np.asarray(f)
    qp = np.where(f < 0.5e6, 66 - 10 * np.log10(f / 0.15e6) / np.log10(0.5 / 0.15), np.where(f < 5e6, 56.0, 60.0))
    return qp, qp - 10

if __name__ == '__main__':
    cases = [('closed_nofix', 'closed', None, '47k'), ('open_nofix', 'open', None, '47k'),
             ('closed', 'closed', None, None), ('open', 'open', None, None)]
    only = sys.argv[1:]
    out = os.path.join(PKG, 'emc'); os.makedirs(out, exist_ok=True)
    allres = {}
    for name, cont, slow, r18 in cases:
        if only and name not in only:
            continue
        d = run_case(name, cont, slow, r18)
        res, wf = analyse(d, name)
        allres[name] = res
        json.dump(dict(res=res, wf=wf), open(os.path.join(out, name + '.json'), 'w'))
        print(name, 'done')
