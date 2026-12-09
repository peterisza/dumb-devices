"""4ch-contact-input (four contact inputs to COM = bus 0 V, switched 24 V pull-ups) - test definitions.

Variants (cfg key 'variant'), so the input protection choices can be compared on the same schematic:
  'tvs'    as drawn: SMAJ26CA (D1) + 100 nF, 100 V (C1) at the IN1 terminal
  'notvs'  D1 left out: only C1 100 nF, then R5 into the MCU clamp diode
  'steer'  D1 left out, two DSK110 steering diodes instead: IN1 -> VBUS (onto the bus TVS D9) and 0 V -> IN1
"""
import sys, os
import numpy as np
from bench import surge, short, pullup20mA, esd
from dd import V, vdiff, cur, net
import common
from common import T0, W

DEV = '4ch-contact-input'
TITLE = '4-channel contact input'
TERM = dict(v24='24V_CONN', gnd='GND', data='DATA')
RAILS24 = ['VBUS', '24V_CONN']
PTC_MIN, PTC_MAX = 3.8, 30.0
# PY32F002B: 13 TX_INV, 14 TX_OFF, 15 LED, 17 PU_EN (high = pull-ups on); 19/20/1/2 = IN1..IN4_MCU (inputs)
MCU = {'13': '0', '14': '0', '15': '0', '17': '0'}
BASE = dict(corner='typ', tvs='TYP', ptc=6.0, mcu=MCU)
if __import__('os').environ.get('DIV200'):
    BASE['value_override'] = {'R5': '200k', 'R14': '100k'}
LOAD_ON = dict(mcu=dict(MCU, **{'17': '5'}))      # pull-ups on
LOAD_OFF = dict(mcu=dict(MCU))                     # pull-ups off
ICS = {'VBUS': 24, '24V_CONN': 24, 'DATA': 23.6}
GROUPS = {'S3': 'Input surge (IN1 to COM)', 'E1': 'ESD', 'H1': 'Input miswiring', 'H2': 'Input miswiring'}
TRANSIENT_GROUPS = {'S1', 'S2', 'S3', 'E1', 'P1'}

def tx_cfg(tx):
    """Firmware: transmit = TX_INV (pin 13) high and TX_OFF (pin 14) released; release = TX_INV low and TX_OFF
    pulled low (open drain). (The contact relay's harness kept TX_OFF low, so its FET never conducted in 'tx' runs.)"""
    if isinstance(tx, str):
        return {'mcu': {'13': '(%s) ? 5 : 0' % tx, '14': 'OD:!(%s)' % tx}}
    return {'mcu': {'13': '5' if tx else '0', '14': 'OD:0' if tx else 'OD:1'}}

def pullup(n24, ndata, ref0=None):
    return pullup20mA(n24, ndata)

def variant_lines(cfg):
    v = cfg.get('variant', 'tvs')
    if v == 'steer':
        return ['* steering diodes instead of D1', 'Dst1 IN1 VBUS DSK110', 'Dst2 0 IN1 DSK110']
    return []

def extras(T, cfg):
    return variant_lines(cfg)

def in_cable(node, length, far, name, area=0.5, sections=8):
    """Two-wire input cable from terminal `node` (return = COM = board 0 V) to a contact at `far`.
    Unshielded, untwisted alarm cable 2 x 0.5 mm2: 72 mOhm/m loop, 0.7 uH/m loop, 70 pF/m."""
    r = 2 * 0.0181 / area * length / sections
    l = 0.7e-6 * length / sections
    c = 70e-12 * length / sections
    L = ['* input cable %s, %g m' % (name, length)]
    prev = net(node)
    for i in range(sections):
        nxt = far if i == sections - 1 else '%s_%d' % (name, i)
        L += ['R%s%d %s %s_r%d %g' % (name, i, prev, name, i, r), 'L%s%d %s_r%d %s %g' % (name, i, name, i, nxt, l),
              'C%s%d %s 0 %g' % (name, i, nxt, c)]
        prev = nxt
    return L

def loads(T, cfg):
    """Default wiring: IN1 to a closed contact over 10 m, IN2 to an open contact over 10 m, IN3/IN4 unconnected."""
    if T.get('in_wiring') is not None:
        return T['in_wiring'](T)
    return (in_cable('IN1', 10, 'k1far', 'CA') + ['Rk1 k1far 0 0.05'] +
            in_cable('IN2', 10, 'k2far', 'CB') + ['Rk2 k2far 0 1G'])

def bench(T, cfg):
    return common.bench(sys.modules[__name__], T, cfg)

SIG = {
    'V(IN1)': lambda d: V(d, 'IN1'),
    'V(IN1_MCU)': lambda d: V(d, 'IN1_MCU'),
    'V(PU)': lambda d: V(d, 'PU'),
    'I(D1 TVS)': lambda d: cur(d, 'i(@d.xd1.d1[id])'),
    'I(R1)': lambda d: cur(d, '@rr1[i]'),
    'I(R5)': lambda d: cur(d, '@rr5[i]'),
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
    'S1': [('Bus input', ['V(24V terminal)', 'V(VBUS)', 'V(PU)'], 'V'), ('TVS D9', ['I(D9)'], 'A')],
    'S2': [('DATA', ['V(DATA)', 'Vds(Q7)'], 'V'), ('Transmit FET', ['I(Q7)'], 'A')],
    'E1': [('Pins', ['V(DATA)', 'Vds(Q7)', 'V(5V)'], 'V')],
    'M2': [('Transmit FET', ['I(Q7)'], 'A'), ('Drain', ['Vds(Q7)'], 'V')],
    'P1': [('Input', ['V(24V terminal)', 'V(VBUS)', 'V(5V)'], 'V'), ('TVS D9 / fuse F2', ['I(D9)', 'I(F2)'], 'A')],
}

# R1 is the 0.1 W, 10 kΩ ±1% UNI-ROYAL 0603WAF1002T5E. Use its low
# resistance corner and the 2.5× rated continuous voltage overload test.
R1_VOLTAGE = (0.1 * 9900) ** 0.5
RLIM = {'R1': (R1_VOLTAGE, 2.5 * R1_VOLTAGE, '0603'),
        'R5': (75.0, 150.0, '0603'), 'R14': (50.0, 100.0, '0402')}

def in_measure(d, variant):
    out = {}
    t = d['time']
    for ref, (a, b) in {'R1': ('PU', 'IN1'), 'R5': ('IN1', 'IN1_MCU'), 'R14': ('IN1_MCU', 'GND')}.items():
        out['%s |V| max (V)' % ref] = float(np.max(np.abs(vdiff(d, a, b))))
    out['C1 |V| max (V)'] = float(np.max(np.abs(V(d, 'IN1'))))
    if variant == 'steer':
        for k in ('dst1', 'dst2'):
            i = np.abs(cur(d, 'i(@%s[id])' % k))
            out['%s peak current (A)' % k.upper()] = float(i.max())
            # width at half energy-equivalent: 0.69 * integral(i^2) / ipk^2 ... use I2t
            out['%s I2t (A2s)' % k.upper()] = float(np.trapezoid(i ** 2, t))
    return out

def in_limits(variant):
    L = {}
    for ref, (vw, vo, pkg) in RLIM.items():
        L['%s |V| max (V)' % ref] = (ref, 'chip resistor %s' % pkg, vo, 'V',
                                     'short-time overload amplitude screen for a %s chip resistor '
                                     '(%.3g V; %.3g V continuous working voltage)' % (pkg, vo, vw))
    if variant == 'steer':
        # DSK110: IFSM 25 A for 8.3 ms -> I2t = 25^2 * 8.3e-3 / 2 (half sine) = 2.6 A2s
        for k in ('DST1', 'DST2'):
            L['%s I2t (A2s)' % k] = (k, 'DSK110', 2.6, 'A2s', 'IFSM 25 A 8.3 ms half sine = 2.6 A2s')
    return L

def in_tests():
    t = []; S = SIG
    variants = (('tvs', 'as drawn: SMAJ26CA + 100 nF'), ('notvs', 'without the TVS: 100 nF only'),
                ('steer', 'steering diodes to VBUS / 0 V instead of the TVS'))
    def vcfg(base, v):
        c = dict(base, tvs='PES', variant=v)
        if v != 'tvs':
            c['skip'] = {'D1'}
        return c
    for v, vdesc in variants:
        polarities = (0.5, -0.5, 1.0, -1.0)
        cases = [(kv, True) for kv in polarities]
        if v == 'tvs':
            cases.extend((kv, False) for kv in polarities)
        for kv, pu in cases:
            tid = 'S3_in_surge_%s%gkV_%s_%s' % ('+' if kv > 0 else '-', abs(kv), 'puon' if pu else 'puoff', v)
            t.append(dict(id=tid, kind='normal', group='S3', cfg=vcfg(LOAD_ON if pu else LOAD_OFF, v),
                          in_wiring=lambda T: [],     # generator straight on the terminal (worst case)
                          event=lambda T, kv=kv: surge('IN1', 'GND', kv * 1000, T0, coupling='42ohm', name='IS'),
                          desc='Surge %+g kV / 42 ohm, IN1 to COM, pull-ups %s, %s' % (kv, 'on' if pu else 'off', vdesc),
                          measure=lambda d, v=v: in_measure(d, v), limits=in_limits(v),
                          tstop=T0 + 300e-6, tstep=5e-9, maxstep=0.5e-6, window=W(-1e-6, 290e-6), t0=T0, signals=S,
                          plot=[('IN1 terminal and MCU pin', ['V(IN1)', 'V(IN1_MCU)', 'V(PU)'], 'V'), ('Currents', ['I(D1 TVS)', 'I(R1)'], 'A')]
                          if pu and (kv == 0.5 or (v == 'tvs' and abs(kv) == 1)) else None,
                          xlim=(T0 - 2e-6, T0 + 100e-6)))
    for v, vdesc in variants:
        for kv in (8, -8, 4, -4):
            t.append(dict(id='E1_esd_IN1_%+dkV_%s' % (kv, v), kind='normal', group='E1', cfg=vcfg(LOAD_ON, v),
                          in_wiring=lambda T: [],
                          event=lambda T, kv=kv: esd('IN1', 'GND', kv, T0),
                          desc='ESD %+d kV contact into IN1, return COM, pull-ups on, %s' % (kv, vdesc),
                          measure=lambda d, v=v: in_measure(d, v), limits=in_limits(v),
                          tstop=T0 + 3e-6, tstep=0.05e-9, maxstep=2e-9, window=W(-0.1e-6, 2.9e-6), t0=T0, signals=S,
                          plot=[('IN1 terminal and MCU pin', ['V(IN1)', 'V(IN1_MCU)'], 'V')] if kv == 8 else None,
                          xlim=(T0 - 5e-9, T0 + 300e-9)))
    for pu in (True, False):
        t.append(dict(id='H1_in1_to_24V_%s' % ('puon' if pu else 'puoff'), kind='normal', group='H1', cfg=dict(LOAD_ON if pu else LOAD_OFF, tvs='TYP'),
                      in_wiring=lambda T: [], vbus=26.0, ics={'VBUS': 26, '24V_CONN': 26},
                      event=lambda T: short('IN1', 'sup24', T0, name='HS', r=0.05, l=1e-6),
                      desc='IN1 wired to the bus +26 V wire, pull-ups %s' % ('on' if pu else 'off'),
                      tstop=T0 + 2e-3, tstep=20e-9, maxstep=5e-6, window=W(-1e-6, 1.9e-3), t0=T0, signals=S))
    t.append(dict(id='H2_in1_to_DATA_tx', kind='normal', group='H2', cfg=common.txmerge(dict(LOAD_ON, tvs='TYP'), tx_cfg(True)),
                  in_wiring=lambda T: [],
                  event=lambda T: short('IN1', 'DATA', T0, name='HS', r=0.05, l=1e-6),
                  desc='IN1 wired to DATA, pull-ups on, transmitter holding DATA low',
                  tstop=T0 + 2e-3, tstep=20e-9, maxstep=5e-6, window=W(-1e-6, 1.9e-3), t0=T0, signals=S))
    # Exercise effective capacitance separately from the 100 V working rating.
    stress_cases = [test for test in t if test['id'].endswith('_tvs')
                    and ('1kV_' in test['id'] or '8kV_' in test['id'])]
    for test in stress_cases:
        for nf in (10, 140):
            t.append(dict(test, id=f'{test["id"]}_cap{nf}n',
                          cfg=dict(test['cfg'], cap_override={'C1': nf * 1e-9}),
                          desc=f'{test["desc"]}, {nf} nF effective C1', plot=None))
    t.extend(dict(test, id=f'{test["id"]}_bus26', vbus=26.0, plot=None,
                  desc=f'{test["desc"]}, 26 V bus')
             for test in t[:] if test['group'] == 'S3' and '1kV_' in test['id'] and '_tvs' in test['id'])
    return t

TESTS = in_tests() + common.common_tests(sys.modules[__name__], SIG, PLOTS)
