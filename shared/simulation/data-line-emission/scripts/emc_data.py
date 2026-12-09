"""Bus-port common-mode emission caused by a device transmitting on DATA.

Usage: python3 emc_data.py <device folder> <device module> [out folder]

Bench (one device = EUT, the rest of the bus = AE):
  EUT: the board built from its schematic, idle (outputs off), transmitting a continuous 0x55 stream (DATA alternates
       every bit, 10 kbaud: the most edges per second). The board floats: its 0 V has C_STRAY to the reference plane.
  Cable: 1 m of 3 x 1.5 mm2 (4 sections) between EUT and AE, each wire 5 pF/m to the plane, DATA-0V 100 pF/m.
  AE:  bus supply 24 V whose 0 V is tied to the plane through 150 ohm (the common-mode impedance the limits assume);
       the bus controller pull-up at transistor level (BCP53 / MMBT5401, 33 ohm, 22k, 1 nF + 220 ohm slope limiter,
       5 x 100 ohm), the rest of the bus as lumped capacitance (BUS_M x 100 pF/m) and 30 node receivers (5.7 kOhm).
  Probe at the AE end of the 1 m cable: common-mode current (sum of the three wire currents) and common-mode voltage
       (mean of the three wire potentials against the plane), as a current probe and a capacitive voltage probe see them.
Traffic: continuous, and 20-byte frames (20 ms) every 100 ms and every 1 s; receiver: CISPR 16 band B emulation.
For the bus controller (EUT = controller, module dev_ctrl) the AE pull-up is left out (the controller has its own).
"""
import os, sys, json, copy
import numpy as np
DEVDIR = os.path.abspath(sys.argv[1]); MODNAME = sys.argv[2]
PKG = os.path.join(DEVDIR, 'simulation'); HERE = os.path.join(PKG, 'scripts')
OUT = os.path.abspath(sys.argv[3]) if len(sys.argv) > 3 else os.path.join(PKG, 'emc_data')
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ['DD_SCH'] = os.path.dirname(DEVDIR)
import importlib
import dd, runner, kisch
import receiver
from dd import net
dd.LIBS = [os.path.join(PKG, 'models', 'models.lib'), os.path.join(PKG, 'models', 'efuse_at8236.lib')]
dev = importlib.import_module(MODNAME)

BIT = 100e-6; T1 = 0.3e-3; NCYC = 14
PAT = 2 * BIT                     # 0x55 stream: DATA low one bit, high one bit
CTRL = MODNAME == 'dev_ctrl'

MODELS_EXTRA = ['.model BCP53X PNP(IS=200f BF=110 VAF=80 IKF=1.0 ISE=50f NE=1.5 BR=10 RC=0.15 RB=3 RE=0.05 CJC=25p CJE=90p TF=1n TR=50n)',
                '.model MMBT5401X PNP(IS=21f BF=120 VAF=100 IKF=0.2 BR=5 RC=1 RB=10 CJC=6p CJE=20p TF=500p TR=50n)']

def controller_pullup(v24, data, gnd):
    return ['* bus controller pull-up (Q3 BCP53, Q5 MMBT5401, R16 33, R18 22k, C25 1n + R19 220, R52-56 500)',
            'Rpu16 %s q3e 33' % v24, 'Qpu3 q3c q3b q3e BCP53X', 'Qpu5 q3b q3e %s MMBT5401X' % v24,
            'Rpu18 q3b %s 22k' % gnd, 'Cpu25 %s q3m %s' % (data, os.environ.get('CTRL_SLOPE', '1n')), 'Rpu19 q3m q3b 220', 'Rpu52 q3c %s 500' % data,
            'Rpurx %s %s 133k' % (data, gnd)]

def cable(eut, ae, length=1.0, n=4):
    """3-wire cable EUT terminals -> AE nodes, with capacitance of every wire to the plane (node pe)."""
    L = []
    r = 0.0121 * length / n; l = 0.33e-6 * length / n; cd = 100e-12 * length / n; cg = 5e-12 * length / n
    prev = dict(eut)
    for i in range(n):
        nxt = {k: ('cb%s%d' % (k, i) if i < n - 1 else ae[k]) for k in eut}
        for k in eut:
            L += ['Rcb%s%d %s cbm%s%d %g' % (k, i, prev[k], k, i, r), 'Lcb%s%d cbm%s%d %s %g' % (k, i, k, i, nxt[k], l),
                  'Ccg%s%d %s pe %g' % (k, i, nxt[k], cg)]
        L.append('Ccd%d %s %s %g' % (i, nxt['d'], nxt['g'], cd))
        prev = nxt
    return L

def build(bus_m, c_stray):
    comps, src = runner.load_device(dev.DEV)
    cfg = copy.deepcopy(dev.BASE)
    for k, v in (getattr(dev, 'LOAD_OFF', {}) or {}).items():
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            cfg[k] = dict(cfg[k], **v)
        else:
            cfg[k] = v
    tx = 'V(txd)>2.5'
    if CTRL:
        cfg['iso_out'] = dict(cfg.get('iso_out', {}), U6='(%s) ? 5 : 0' % tx)
        term = dict(p='N_CN1_1', g='GND', d='DATA1')
    else:
        mcu = [r for r, c in comps.items() if 'PY32' in str(c['value'])][0]
        pins = {v: k for k, v in comps[mcu]['pins'].items()}
        vdrv = 3.3 if '3.3' in str(comps[mcu]['pins'].get('9', '')) or 'F003' in comps[mcu]['value'] else 5
        cfg['mcu'] = dict(cfg['mcu'], **{pins['TX_INV']: '(%s) ? %g : 0' % (tx, vdrv)})
        if 'TX_OFF' in pins:
            cfg['mcu'][pins['TX_OFF']] = 'OD:!(%s)' % tx
        term = dict(p=dev.TERM['v24'], g='GND', d=dev.TERM['data'])
    if dev.DEV == 'radar-presence-sensor':
        # the current schematic uses an MST5633BTE 3.3 V LDO, which this harness has no model for; the DATA edges
        # do not depend on it, so the earlier JTD75U33S model (same pinout) stands in
        cfg.setdefault('value_override', {})['U7'] = 'JTD75U33S'
    if os.environ.get('MILLER'):        # what-if: bigger Miller capacitor on the transmit FET (C22 on most boards)
        cfg.setdefault('value_override', {})[os.environ.get('MILLER_REF', 'C22')] = os.environ['MILLER']
    lines, meta = dd.build(comps, cfg)
    T = {}
    L = list(dev.extras(T, cfg)) if hasattr(dev, 'extras') else []
    od = [k for k, v in cfg.get('mcu', {}).items() if str(v).startswith('OD:')]
    L = [x for x in L if not any(x.startswith('BU8_vdd%s ' % k) for k in od)]   # supply draw only for push-pull pins
    if getattr(dev, 'loads', None) and not CTRL:
        pass                                   # outputs idle: no lamp/valve load needed for the DATA study
    ae = dict(p='aep', g='aeg', d='aed')
    L += ['* ---- AE: bus supply, controller, rest of the bus',
          'Vsup aep_s aeg 24', 'Rsup aep_s aep 0.05', 'Csup aep aeg 100u', 'Rcm aeg pe 150', 'Rpe pe 0 100Meg',
          'Cstray 0 pe %g' % c_stray]
    for k in ('p', 'g', 'd'):
        L += ['Vpr%s %s_p %s 0' % (k, {'p': 'aep', 'g': 'aeg', 'd': 'aed'}[k], ae[k])]
    L += cable({k: net(v) for k, v in term.items()}, {k: '%s_p' % ae[k] for k in ae}, 1.0)
    if not CTRL:
        L += controller_pullup('aep', 'aed', 'aeg')
    L += ['Cbus aed aeg %g' % (bus_m * 100e-12), 'Rnodes aed aeg 5.7k']
    L += ['Vtxd txd 0 PULSE(0 5 %g 1n 1n %g %g)' % (T1, BIT, PAT)]
    L += MODELS_EXTRA
    ics = dict(dev.ICS)
    if not CTRL:
        ics.update({'aed': 23.0, 'aep': 24.0})
    return lines + L + [runner.dd_ic(ics)], term

def run(bus_m, c_stray, name):
    allines, term = build(bus_m, c_stray)
    d = None
    for opts, uic in (({}, False), ({'method': 'trap'}, False), ({'reltol': '3e-3', 'method': 'trap'}, False), ({}, True)):
        try:
            d = dd.run(name, allines, T1 + NCYC * PAT, 10e-9, os.path.join(PKG, '_emcdata', name), maxstep=0.1e-6, opts=opts, uic=uic)
            break
        except Exception as e:
            err = e
    if d is None:
        raise err
    t = d['time']
    t0 = T1 + (NCYC - 5) * PAT - 10e-6          # 5 whole cycles, starting just before a falling edge
    dt = 10e-9; N = int(round(5 * PAT / dt)); tu = t0 + np.arange(N) * dt
    icm = sum(dd.cur(d, 'i(vpr%s)' % k) for k in ('p', 'g', 'd'))
    vcm = (d['v(aep_p)'] + d['v(aeg_p)'] + d['v(aed_p)']) / 3 - d['v(pe)']
    sig = {'Icm': np.interp(tu, t, icm), 'Vcm': np.interp(tu, t, vcm),
           'V(DATA) at EUT': np.interp(tu, t, dd.V(d, term['d'])), 'Ieut_stray': np.interp(tu, t, dd.cur(d, 'i(@cstray[i])'))}
    return sig, dt

def lims(f, kind):
    base = 40.0 if kind == 'I' else 84.0
    qp = np.where(f < 0.5e6, base - 10 * np.log10(f / 0.15e6) / np.log10(0.5 / 0.15), base - 10)
    return qp, qp - 10

def framed(x, dt, period, frame=20e-3):
    """x: whole number of pattern periods of continuous traffic; build one period of 'frame' traffic then idle."""
    n_per = int(round(period / dt)); n_frame = int(round(frame / dt))
    reps = int(np.ceil(n_frame / len(x)))
    y = np.full(n_per, x[0]); seg = np.tile(x, reps)[:n_frame]; y[:n_frame] = seg
    return y

def analyse(sig, dt):
    res = {}
    for k, unit in (('Icm', 'I'), ('Vcm', 'V')):
        x = sig[k] - np.mean(sig[k])
        out = {}
        for traffic, period, step in (('continuous', None, 1), ('frame every 100 ms', 0.1, 5), ('frame every 1 s', 1.0, 10)):
            if period is None:
                y, ddt = x, dt; freqs = np.geomspace(150e3, 30e6, 60)
            else:
                xd = x[::step]; ddt = dt * step
                y = framed(xd, ddt, period); y = y - y.mean()
                freqs = np.geomspace(150e3, 4e6, 30)
            n_env = 1 << int(np.ceil(np.log2(max(2048, (len(y) * ddt) * 80e3))))
            r = receiver.readings(y, ddt, freqs, n_env=n_env)
            qp, av, pk = receiver.db(r[:, 1]), receiver.db(r[:, 2]), receiver.db(r[:, 0])
            lq, la = lims(freqs, unit)
            i, j = np.argmin(lq - qp), np.argmin(la - av)
            out[traffic] = dict(freqs=freqs.tolist(), qp=qp.tolist(), av=av.tolist(), pk=pk.tolist(),
                                qp_margin=float(lq[i] - qp[i]), qp_f=float(freqs[i]), av_margin=float(la[j] - av[j]), av_f=float(freqs[j]))
        res[k] = out
    return res

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    cases = [('bus10m_stray20p', 10, 20e-12), ('bus100m_stray20p', 100, 20e-12), ('bus10m_stray100p', 10, 100e-12)]
    only = os.environ.get('CASES')
    allres = {}
    for name, bus_m, cs in cases:
        if only and name not in only.split(','):
            continue
        sig, dt = run(bus_m, cs, name)
        res = analyse(sig, dt)
        v = sig['V(DATA) at EUT']
        fall = np.where(np.diff(np.sign(v - 12)) < 0)[0]; rise = np.where(np.diff(np.sign(v - 12)) > 0)[0]
        def slope(idx, sgn):
            if not len(idx): return None
            i = idx[0]; w = int(5e-6 / dt)
            return float(abs(v[min(i + w, len(v) - 1)] - v[max(i - w, 0)]) / 10e-6 / 1e6)
        res['edges'] = dict(high=float(v.max()), low=float(v.min()), fall_V_per_us=slope(fall, -1), rise_V_per_us=slope(rise, 1))
        allres[name] = res
        json.dump(dict(res=res, wf={k: s[::50].tolist() for k, s in sig.items()}, dt=dt * 50), open(os.path.join(OUT, name + '.json'), 'w'))
        print(name, 'DATA %.1f..%.1f V, fall %.2f V/us, rise %.2f V/us' % (res['edges']['low'], res['edges']['high'],
              res['edges']['fall_V_per_us'] or 0, res['edges']['rise_V_per_us'] or 0))
        for k in ('Vcm', 'Icm'):
            for tr, o in res[k].items():
                print('   %-4s %-20s QP margin %6.1f dB @ %.2f MHz   AV margin %6.1f dB @ %.2f MHz' % (k, tr, o['qp_margin'], o['qp_f'] / 1e6, o['av_margin'], o['av_f'] / 1e6))
