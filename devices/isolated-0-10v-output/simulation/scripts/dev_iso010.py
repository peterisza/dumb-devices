"""isolated-0-10v-output (bus node with a galvanically isolated 0-10 V output) - test definitions. Rev C: 24 V DC only.

Isolated side (refs >= 100): 24V_ISO_IN -> D100 5.0SMDJ28CA + C116, R100 100R, D101 M7 -> VCC_ISO (C100 10 uF, C105) feeds
U102 LM2904 directly and, through R103 + R112 (2 x 1k 1206), U100 CJ431 (VREF_ISO 3.318 V) -> U101 CA-IS3721 VDDB.
PA0 PWM (5.86 kHz) -> U101 VI1 -> VO1 chops VREF_ISO -> 22k/100n/22k/100n -> U102A x4 with R108 + R109 (2 x 2k, inside
the loop) -> OUT_ISO (D105 SMAJ26CA, C112 100 nF). D104 BAT54S clamps the op-amp output.

Test groups: the harmonised bus tests (S1 S2 E1 M1-M4 P1) plus
  N   normal operation (accuracy, ripple, supply range 20.4-26.4 V, load range, cable capacitance)
  H1  OUT_ISO miswired (+26.4 V DC powered and unpowered, short) and supply faults on the isolated pins
  S3  surge on the isolated pins (42 ohm on OUT, 2 ohm and 42 ohm on 24V_ISO_IN)
  E2  ESD into the isolated pins
  P2  hot plug of the isolated supply
"""
import sys, os, math
import numpy as np
from bench import surge, short, pullup20mA, esd
from dd import V, vdiff, cur, net
import common
from common import T0, W

DEV = 'isolated-0-10v-output'
TITLE = 'Isolated 0-10 V output'
TERM = dict(v24='24V_CONN', gnd='GND', data='DATA')
RAILS24 = ['VBUS', '24V_CONN']
PTC_MIN, PTC_MAX = 3.8, 30.0
F_PWM = 24e6 / 4096          # TIM1, 12 bit at 24 MHz = 5.86 kHz
DUTY_FS = 3087 / 4096        # 75.4 %: 10.0 V with VREF_ISO = 3.318 V
# PY32F002B: 13 TX_INV, 14 TX_OFF, 15 LED, 16 PA0 = PWM_ISO (TIM1_CH1), 17 PA1 = ISO_OK (input)
MCU = {'13': '0', '14': '0', '15': '0', '16': '0'}
BASE = dict(corner='typ', tvs='TYP', ptc=6.0, mcu=MCU)

def pwm_cfg(duty):
    if duty <= 0:
        return {'mcu': dict(MCU, **{'16': '0'}), 'duty': 0.0}
    if duty >= 1:
        return {'mcu': dict(MCU, **{'16': '5'}), 'duty': 1.0}
    return {'mcu': dict(MCU, **{'16': 'V(pwmsrc)'}), 'duty': duty}

LOAD_ON = pwm_cfg(DUTY_FS)
LOAD_OFF = pwm_cfg(0)
ICS = {'VBUS': 24, '24V_CONN': 24, 'DATA': 23.6}
# operating-point hints for the surge runs (GND_ISO is tied to 0 V through the generator return there; output at 13.3 V)
ICS_ISO = {'24V_ISO_IN': 23.99, 'VCC_ISO': 22.6, 'VREF_ISO': 3.32, 'PWM_REF': 3.32,
           'OPP': 3.32, 'OPN': 3.32, 'OUT_ISO': 13.27, 'OPO': 18.6}
GROUPS = {'N': 'Normal operation of the 0-10 V output', 'H1': 'Isolated-pin miswiring and faults',
          'S3': 'Surge on the isolated pins', 'E2': 'ESD into the isolated pins', 'P2': 'Hot plug of the isolated supply'}
TRANSIENT_GROUPS = {'S1', 'S2', 'S3', 'E1', 'E2', 'P1', 'P2'}

def tx_cfg(tx):
    if isinstance(tx, str):
        return {'mcu': {'13': '(%s) ? 5 : 0' % tx, '14': 'OD:!(%s)' % tx}}
    return {'mcu': {'13': '5' if tx else '0', '14': 'OD:0' if tx else 'OD:1'}}

def pullup(n24, ndata, ref0=None):
    return pullup20mA(n24, ndata)

# ------------------------------------------------------------------ isolated supply, load and cable
def iso_supply(kind, v, phase=90.0, r=0.5, l=2e-6, t_on=None):
    """kind 'dc' (v volts) or 'ac' (v volts rms, 50 Hz, transformer 1 ohm + 2 mH), between 24V_ISO_IN and GND_ISO.
    t_on: connect at that time through a switch (hot plug)."""
    L = ['* isolated supply: %s %g V' % (kind, v)]
    if kind == 'dc':
        L.append('Visup isrc GND_ISO DC %g' % v)
    elif kind == 'ac':
        L.append('Visup isrc GND_ISO SIN(0 %g 50 0 0 %g)' % (v * math.sqrt(2), phase))
        r, l = 1.0, 2e-3
    elif kind == 'none':
        return L
    end = net('24V_ISO_IN')
    if t_on is not None:
        L += ['Sison isw %s isctl 0 SWISO' % net('24V_ISO_IN'), 'Visctl isctl 0 PWL(0 0 %g 0 %g 1)' % (t_on, t_on + 1e-9),
              '.model SWISO SW(Ron=5m Roff=1G Vt=0.5 Vh=0.1)']
        end = 'isw'
    L += ['Risup isrc isrc_r %g' % r, 'Lisup isrc_r %s %g' % (end, l)]
    return L

def out_cable(length, rload, cload=0.0):
    """0-10 V signal cable OUT_ISO -> far end, 2 x 0.75 mm2, 100 pF/m, 0.7 uH/m loop, far-end load R (and C)."""
    L = ['* output cable %g m, load %s' % (length, rload)]
    n = 'OUT_ISO'
    if length > 0:
        sec = 4
        for i in range(sec):
            nxt = 'ofar' if i == sec - 1 else 'oc%d' % i
            L += ['Roc%d %s oc%d_r %g' % (i, n, i, 2 * 0.0181 / 0.75 * length / sec),
                  'Loc%d oc%d_r %s %g' % (i, i, nxt, 0.7e-6 * length / sec),
                  'Coc%d %s GND_ISO %g' % (i, nxt, 100e-12 * length / sec)]
            n = nxt
    if rload:
        L.append('Rload %s GND_ISO %g' % (n, rload))
    if cload:
        L.append('Cload %s GND_ISO %g' % (n, cload))
    return L

def extras(T, cfg):
    L = ['* isolation: GND_ISO floats; 10 Mohm keeps the DC operating point defined', 'Riso GND_ISO 0 10Meg']
    duty = cfg.get('duty', 0.0)
    if 0 < duty < 1:
        per = 1.0 / F_PWM
        L.append('Vpwm pwmsrc 0 PULSE(0 5 0 20n 20n %g %g)' % (duty * per - 20e-9, per))
    iso = T.get('iso', ('dc', 24.0))
    L += iso_supply(*iso) if not isinstance(iso, dict) else iso_supply(**iso)
    return L

def loads(T, cfg):
    if T.get('out_wiring') is not None:
        return T['out_wiring'](T)
    return out_cable(T.get('ocable', 20.0), T.get('rload', 10e3), T.get('cload', 0.0))

def bench(T, cfg):
    return common.bench(sys.modules[__name__], T, cfg)

def vi(d, n):
    return vdiff(d, n, 'GND_ISO')

SIG = {
    'V(OUT_ISO)': lambda d: vi(d, 'OUT_ISO'),
    'V(OPO)': lambda d: vi(d, 'OPO'),
    'V(OPP) x4': lambda d: 4 * vi(d, 'OPP'),
    'V(VCC_ISO)': lambda d: vi(d, 'VCC_ISO'),
    'V(VREF_ISO)': lambda d: vi(d, 'VREF_ISO'),
    'I(U100)': lambda d: cur(d, 'i(@b.xu100.bk[i])'),
    'V(24V_ISO_IN)': lambda d: vi(d, '24V_ISO_IN'),
    'I(D105)': lambda d: cur(d, 'i(@d.xd105.d1[id])'),
    'I(D100)': lambda d: cur(d, 'i(@d.xd100.d1[id])'),
    'I(R108)': lambda d: cur(d, 'i(@rr108[i])'),
    'V(ISO_OK)': lambda d: V(d, 'ISO_OK'),
    'V(VBUS)': lambda d: V(d, 'VBUS'),
    'V(5V)': lambda d: V(d, '5V'),
    'I(D9)': lambda d: cur(d, 'i(@d.xd9.d1[id])'),
    'I(F2)': lambda d: cur(d, 'i(v.xf2.vs)'),
    'V(DATA)': lambda d: V(d, 'DATA'),
    'Vds(Q7)': lambda d: V(d, 'N_Q7_3'),
    'I(Q7)': lambda d: cur(d, 'i(@mq7[id])'),
    'V(24V terminal)': lambda d: V(d, '24V_CONN'),
}
PLOTS = {
    'S1': [('Bus input', ['V(24V terminal)', 'V(VBUS)', 'V(5V)'], 'V'), ('TVS D9', ['I(D9)'], 'A')],
    'S2': [('DATA', ['V(DATA)', 'Vds(Q7)'], 'V'), ('Transmit FET', ['I(Q7)'], 'A')],
    'E1': [('Pins', ['V(DATA)', 'Vds(Q7)', 'V(5V)'], 'V')],
    'M2': [('Transmit FET', ['I(Q7)'], 'A'), ('Drain', ['Vds(Q7)'], 'V')],
    'P1': [('Input', ['V(24V terminal)', 'V(VBUS)', 'V(5V)'], 'V'), ('TVS D9 / fuse F2', ['I(D9)', 'I(F2)'], 'A')],
}

# ------------------------------------------------------------------ measurements
RPOW = {'R100': ('24V_ISO_IN', 'N_R100_2', 100.0, 0.25), 'R103': ('VCC_ISO', 'RREF', 1000.0, 0.25), 'R112': ('RREF', 'VREF_ISO', 1000.0, 0.25),
        'R108': ('OPO', 'RS1', 2000.0, 0.25), 'R109': ('RS1', 'OUT_ISO', 2000.0, 0.25)}

def rvals(cfg):
    return {k: v[2] for k, v in RPOW.items()}

def measure_out(tail=5e-3, duty=None, cfg=None):
    def m(d):
        t = d['time']; sel = t >= t[-1] - tail
        out = vi(d, 'OUT_ISO')[sel]; vref = vi(d, 'VREF_ISO')[sel]; vcc = vi(d, 'VCC_ISO')
        res = {'OUT mean (V)': float(np.mean(out)), 'OUT ripple p-p (mV)': float(1e3 * (out.max() - out.min())),
               'VREF_ISO mean (V)': float(np.mean(vref)), 'VCC_ISO min (V)': float(vcc[sel].min()),
               'VCC_ISO max (V)': float(vcc.max()), 'U100 IKA min (mA)': float(1e3 * cur(d, 'i(@b.xu100.bk[i])')[sel].min())}
        if duty is not None:
            ideal = 4.0 * float(np.mean(vref)) * duty
            res['OUT error vs 4 x VREF x duty (mV)'] = 1e3 * (res['OUT mean (V)'] - ideal)
        rv = rvals(cfg or {})
        for ref, (a, b, _, prated) in RPOW.items():
            v = vdiff(d, a, b)[sel]
            res['%s power (W)' % ref] = float(np.mean(v * v) / rv[ref])
        return res
    return m

def limits_out(cfg=None):
    L = {}
    for ref, (a, b, r, prated) in RPOW.items():
        L['%s power (W)' % ref] = (ref, 'chip resistor', prated * 0.7, 'W', 'rated %g W, 70 %% used as the continuous limit (60 degC ambient)' % prated)
    return L

def measure_fault(tail=20e-3, cfg=None):
    def m(d):
        t = d['time']; sel = t >= t[-1] - tail
        res = measure_out(tail, None, cfg)(d)
        for k in ('I(D105)', 'I(R108)'):
            res['%s rms over last %g ms (mA)' % (k, tail * 1e3)] = float(1e3 * np.sqrt(np.mean(SIG[k](d)[sel] ** 2)))
        i5 = SIG['I(D105)'](d)[sel]; v5 = vi(d, 'OUT_ISO')[sel]
        res['D105 average power (W)'] = float(np.mean(np.abs(i5 * v5)))
        return res
    return m

def lim_fault(cfg=None):
    L = limits_out(cfg)
    L['D105 average power (W)'] = ('D105', 'SMAJ40CA', 0.5, 'W', 'steady-state power of an SMA TVS: about 1 W on a good pad (est.); 0.5 W used as the limit')
    return L

# ------------------------------------------------------------------ test list
def iso_tests():
    t = []; S = SIG
    PL_N = [('Output', ['V(OUT_ISO)', 'V(OPP) x4', 'V(OPO)'], 'V'), ('Isolated supply', ['V(VCC_ISO)', 'V(VREF_ISO)'], 'V'), ('Reference', ['I(U100)'], 'A')]
    def ntest(tid, desc, duty, iso=('dc', 24.0), tstop=45e-3, tail=5e-3, plot=None, **kw):
        cfg = dict(pwm_cfg(duty), tvs='TYP')
        cfg.update(kw.pop('cfg', {}))
        return dict(id=tid, kind='normal', group='N', cfg=cfg, iso=iso, desc=desc,
                    tstop=tstop, tstep=50e-9, maxstep=2e-6, window=(tstop - tail, tstop), t0=0.0, signals=S,
                    measure=measure_out(tail, duty, cfg), limits=limits_out(cfg), plot=plot, xlim=(0, tstop), **kw)
    for duty, nm in ((0.0, '0'), (0.25, '25'), (0.5, '50'), (DUTY_FS, 'FS')):
        t.append(ntest('N1_dc24_duty%s' % nm, 'Normal: 24 V DC iso supply, duty %.1f %%, 10 k load on 20 m cable' % (100 * duty), duty,
                       plot=PL_N if nm == 'FS' else None))
    for v in (20.4, 26.4):
        t.append(ntest('N2_dc%g_FS' % v, 'Supply range: %g V DC, full scale, 10 k load' % v, DUTY_FS, iso=('dc', v)))
    t.append(ntest('N2_dc20.4_FS_isomax', 'Supply 20.4 V DC, full scale, 10 k load, isolator supply current at datasheet maximum',
                   DUTY_FS, iso=('dc', 20.4), cfg=dict(iso_idd='max')))
    for rl, v in ((10e3, 20.4), (6.8e3, 20.4), (4.7e3, 24.0)):
        t.append(ntest('N4_load%gk_dc%g' % (rl / 1e3, v), 'Load %g k at full scale, %g V DC' % (rl / 1e3, v),
                       DUTY_FS, iso=('dc', v), rload=rl))
    # loop stability: R107 left out, OPP driven through 1 ohm by a step (small: 8.0 -> 8.8 V, large: 1 -> 11 V at OUT)
    for cl, nm in ((0, 'none'), (10e-9, '10nF'), (100e-9, '100nF'), (1e-6, '1uF')):
        for amp, an in (((2.0, 2.2), 'small'), ((0.25, 2.75), 'large')):
            cfg = dict(pwm_cfg(0.0), tvs='TYP', skip={'R107'})
            t.append(dict(id='N5_step_%s_cload_%s' % (an, nm), kind='normal', group='N', cfg=cfg, iso=('dc', 24.0), ocable=0, cload=cl,
                          desc='Loop stability: %s step at the op-amp input (OUT %.1f -> %.1f V), load 10 k || %s at the terminal' % (an, 4 * amp[0], 4 * amp[1], nm),
                          event=lambda T, amp=amp: ['Vstep stp GND_ISO PWL(0 %g 1m %g 1.0005m %g)' % (amp[0], amp[0], amp[1]), 'Rstp stp OPP 1'],
                          tstop=4e-3, tstep=10e-9, maxstep=0.5e-6, window=(0.5e-3, 4e-3), t0=1e-3, signals=S,
                          measure=measure_step(1e-3, 4e-3),
                          plot=[('Output step', ['V(OUT_ISO)', 'V(OPO)', 'V(OPP) x4'], 'V')] if (nm in ('none', '100nF', '1uF')) else None,
                          xlim=(0.95e-3, 1.6e-3)))
    # ------------------------------------------------ faults on the isolated pins
    PL_H = [('Output pin', ['V(OUT_ISO)', 'V(OPO)', 'V(VCC_ISO)'], 'V'), ('Currents', ['I(R108)', 'I(D105)'], 'A')]
    def htest(tid, desc, duty, wiring, iso=('dc', 24.0), tstop=60e-3, tail=20e-3, plot=None, cfg=None):
        c = dict(pwm_cfg(duty), tvs='TYP'); c.update(cfg or {})
        return dict(id=tid, kind='normal', group='H1', cfg=c, iso=iso, out_wiring=wiring, desc=desc,
                    tstop=tstop, tstep=50e-9, maxstep=5e-6, window=(0.0, tstop), t0=0.0, signals=S,
                    measure=measure_fault(tail, c), limits=lim_fault(c), plot=plot, xlim=(0, tstop))
    dc24 = lambda T: ['Vmw OUT_ISO GND_ISO DC 26.4']
    for duty in (0.0, DUTY_FS):
        t.append(htest('H1_out_to_26V_DC_duty%s' % ('0' if duty == 0 else 'FS'),
                       'OUT_ISO wired to +26.4 V DC (24 V +10 %%), duty %s' % ('0' if duty == 0 else 'full scale'), duty, dc24))
    t.append(htest('H1_out_short_FS', 'OUT_ISO shorted to GND_ISO at full scale', DUTY_FS, lambda T: ['Rmw OUT_ISO GND_ISO 0.05']))
    t.append(htest('H1_unpowered_out_to_26V', 'Isolated side unpowered, OUT_ISO wired to +26.4 V DC', 0.0, dc24, iso=('none', 0)))
    t.append(htest('H1_iso_supply_reversed', '24V_ISO_IN at -26.4 V DC (supply wires swapped), OUT loaded 10 k', 0.0,
                   None, iso=('dc', -26.4), tstop=30e-3, tail=10e-3))
    t.append(htest('H1_iso_supply_on_out_and_in_swapped', 'Supply wire on OUT_ISO, actuator input (10 k) on 24V_ISO_IN: iso side unpowered',
                   DUTY_FS, lambda T: ['Vmw OUT_ISO GND_ISO DC 26.4'], iso=('none', 0), tstop=30e-3, tail=10e-3))
    # ------------------------------------------------ surge / ESD / hot plug on the isolated pins
    # the isolated supply is fed through a 1.5 mH decoupling inductor (CDN) in the surge runs, as the bus supply in S1
    ISO_CDN = {'kind': 'dc', 'v': 24.0, 'r': 0.05, 'l': 1.5e-3}
    for node, nm in (('OUT_ISO', 'OUT'), ('24V_ISO_IN', '24Viso')):
        for kv in (0.5, -0.5, 1.0, -1.0):
            c = dict(pwm_cfg(1.0), tvs='PES')
            t.append(dict(id='S3_%s_surge_%+gkV_42ohm' % (nm, kv), kind='normal', group='S3', cfg=c, iso=ISO_CDN, ocable=0, ics=ICS_ISO,
                          event=lambda T, node=node, kv=kv: surge(node, 'GND_ISO', kv * 1000, T0, coupling='42ohm', name='IS'),
                          desc='Surge %+g kV / 42 ohm, %s to GND_ISO, output at 13.3 V (duty 100 %%), TVS PES' % (kv, node),
                          tstop=T0 + 300e-6, tstep=5e-9, maxstep=0.05e-6, window=W(-1e-6, 290e-6), t0=T0,
                          signals=S, plot=[('Isolated pins', ['V(OUT_ISO)', 'V(24V_ISO_IN)', 'V(OPO)', 'V(VCC_ISO)'], 'V'),
                                           ('TVS', ['I(D105)', 'I(D100)'], 'A')] if kv == 1.0 else None,
                          xlim=(T0 - 2e-6, T0 + 100e-6)))
    for kv in (0.5, -0.5):
        c = dict(pwm_cfg(1.0), tvs='PES')
        t.append(dict(id='S3_24Viso_surge_%+gkV_2ohm' % kv, kind='normal', group='S3', cfg=c, iso=ISO_CDN, ocable=0, ics=ICS_ISO,
                      event=lambda T, kv=kv: surge('24V_ISO_IN', 'GND_ISO', kv * 1000, T0, coupling='2ohm', name='IS'),
                      desc='Surge %+g kV / 2 ohm (DC power port class), 24V_ISO_IN to GND_ISO' % kv,
                      tstop=T0 + 300e-6, tstep=5e-9, maxstep=0.05e-6, window=W(-1e-6, 290e-6), t0=T0,
                      signals=S, expect={('D100', 'Peak power (sqrt-t rating)'): 'SMAJ40CA is sized for 42 ohm coupling; 2 ohm needs a 5.0SMDJ40CA (see report)',
                              ('C116', '|V| max'): 'follows the overloaded SMAJ40CA clamp at 2 ohm'},
                      plot=None, xlim=(T0 - 2e-6, T0 + 100e-6)))
    for node, nm in (('OUT_ISO', 'OUT'), ('24V_ISO_IN', '24Viso')):
        for kv in (8, -8, 4, -4):
            c = dict(pwm_cfg(1.0), tvs='PES')
            t.append(dict(id='E2_esd_%s_%+dkV' % (nm, kv), kind='normal', group='E2', cfg=c, iso=('dc', 24.0), ocable=0,
                          event=lambda T, node=node, kv=kv: esd(node, 'GND_ISO', kv, T0),
                          desc='ESD %+d kV contact into %s, return GND_ISO, output at 13.3 V' % (kv, node),
                          tstop=T0 + 3e-6, tstep=0.05e-9, maxstep=2e-9, window=W(-0.1e-6, 2.9e-6), t0=T0,
                          signals=S, plot=[('Isolated pins', ['V(OUT_ISO)', 'V(24V_ISO_IN)', 'V(OPO)', 'V(VCC_ISO)'], 'V')] if kv == 8 else None,
                          xlim=(T0 - 5e-9, T0 + 300e-9)))
    for iso, nm in (({'kind': 'dc', 'v': 26.4, 't_on': 1e-3}, 'dc26.4'),):
        c = dict(pwm_cfg(0.0), tvs='PES')
        t.append(dict(id='P2_iso_hot_plug_%s' % nm, kind='normal', group='P2', cfg=c, iso=iso,
                      desc='Isolated supply plugged in live (%s), duty 0: OUT must stay near 0 V' % nm, tstop=40e-3, tstep=10e-9, maxstep=2e-6,
                      window=(0.0, 40e-3), t0=iso['t_on'], signals=S, measure=measure_plug(iso['t_on']),
                      plot=[('Isolated side', ['V(24V_ISO_IN)', 'V(VCC_ISO)', 'V(VREF_ISO)', 'V(OUT_ISO)'], 'V')] if nm == 'dc26.4' else None,
                      xlim=(0, 40e-3)))
    return t

def measure_step(ts_, tend):
    def m(d):
        t = d['time']; out = vi(d, 'OUT_ISO')
        pre = out[(t > ts_ - 0.3e-3) & (t < ts_)].mean()
        post = out[t > tend - 0.5e-3].mean()
        sel = t > ts_
        o = out[sel]; tt = t[sel]
        step = post - pre
        over = (o.max() - post) / step * 100 if step > 0 else 0.0
        band = np.abs(o - post) > 0.01 * abs(step)
        tset = (tt[band][-1] - ts_) * 1e6 if band.any() else 0.0
        return {'step from (V)': float(pre), 'step to (V)': float(post), 'overshoot (%)': float(over), 'settling to 1 % (us)': float(tset)}
    return m

def measure_plug(t_on):
    def m(d):
        t = d['time']; sel = t >= t_on
        res = {'OUT max after plug-in (V)': float(vi(d, 'OUT_ISO')[sel].max()),
               'VCC_ISO max (V)': float(vi(d, 'VCC_ISO').max())}
        v = vdiff(d, '24V_ISO_IN', 'N_R100_2')
        p = v * v / 100.0
        res['R100 energy (mJ)'] = float(np.trapezoid(p[sel], t[sel]) * 1e3)
        res['R100 peak power (W)'] = float(p.max())
        return res
    return m

TESTS = iso_tests()
_common = common.common_tests(sys.modules[__name__], SIG, PLOTS)
TESTS += _common
