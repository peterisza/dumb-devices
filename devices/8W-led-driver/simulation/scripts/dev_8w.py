"""8W-led-driver (single channel) - test definitions."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lib'))
from bench import load_cable, surge, short, pullup20mA
from dd import tvs_current, V, vdiff, cur
import common
from common import T0, W

DEV = '8W-led-driver'
TITLE = '8 W PWM LED driver (single channel)'
LEDP = '+24V'          # LED+ terminal (U1 pin 4) sits directly behind F3
TERM = dict(v24='24V_CONN', gnd='GND', data='DATA')
RAILS24 = ['VBUS', '+24V', '24V_CONN']
PTC_MIN, PTC_MAX = 3.8, 30.0

# PY32F002B pins: 11 TX_INV, 13 TX_OFF, 16 PWM, 17 LED, 12 OVER 400mA N (COMP1 out, open drain),
# 14 400mA LIMIT (COMP1+), 15 SENSE, 19 ADAPTIVE LIMIT (COMP2+), 20 SENSE (COMP2-), 4 NRST.
# Hardware reset latch: shunt -> R33 1k / C17 100 nF -> Q1 MMBT3904 pulls NRST low -> all pins released,
# R14 10k then pulls the gate down.
BRK = '(V(brk)<0.5)'
MCU = {'11': '0', '13': '0', '16': '0', '17': '0', '12': 'OD:V(SENSE) > V(n400mA_LIMIT)'}
BASE = dict(corner='typ', tvs='TYP', ptc=6.0, mcu=MCU, reset_node='NRST')
LOAD_ON = dict(mcu=dict(MCU, **{'16': '%s ? 5 : 0' % BRK}))
LOAD_OFF = dict(mcu=dict(MCU))
ICS = {'VBUS': 24, '+24V': 24, '24V_CONN': 24, '5V': 5, 'N_U7_3': 18.4, 'N_R53_1': 21.0, 'N_R53_2': 23.4,
       'ADAPTIVE LIMIT': 0.4918, '400mA LIMIT': 0.2041, 'NRST': 5, 'DATA': 23.6}

def tx_cfg(tx):
    return {'mcu': {'11': ('(%s) ? 5 : 0' % tx) if isinstance(tx, str) else ('5' if tx else '0')}}

def pullup(n24, ndata, ref0=None):
    return pullup20mA(n24, ndata)

def extras(T, cfg):
    L = ['Rnrst_pu NRST n5V 50k']   # PY32 internal NRST pull-up (about 50 k)
    if T.get('brk_dead'):
        return L + ['Vbrk brk 0 0']
    return L + ['Bbt 0 bt I=(V(n5V)>3) ? (1n/1.2u*0.5*(1+tanh((V(SENSE)-V(ADAPTIVE_LIMIT))/1m)) - V(bt)*1n/0.1u*0.5*(1-tanh((V(SENSE)-V(ADAPTIVE_LIMIT))/1m))) : -V(bt)*1n/0.1u',
                'Cbt bt 0 1n', 'Rbt bt 0 1G', 'Bbrk 0 brk I=(V(bt)>1) ? 1m*min(1,max(0,(1.05-V(brk))/0.05)) : 0', 'Cbrk brk 0 1n', 'Rbrk brk 0 1G',
                '.ic v(bt)=0 v(brk)=0']

def loads(T, cfg):
    if not T.get('lamp', True):
        return []
    return load_cable(LEDP, 'lampp', 3.0, name='LCP') + load_cable('OUT', 'lampn', 3.0, name='LCN') + ['Rlamp lampp lampn 72']

def bench(T, cfg):
    return common.bench(sys.modules[__name__], T, cfg)

SIG = {
    'I(Q7)': lambda d: cur(d, 'i(@mq7[id])'),
    'Vds(Q7)': lambda d: vdiff(d, 'OUT', 'GNDPWR'),
    'Vgs(Q7)': lambda d: vdiff(d, 'N_D8_2', 'GNDPWR'),
    'V(+24V)': lambda d: V(d, '+24V'),
    'V(VBUS)': lambda d: V(d, 'VBUS'),
    'V(5V)': lambda d: V(d, '5V'),
    'V(NRST)': lambda d: V(d, 'NRST'),
    'SENSE (mV)': lambda d: 1e3 * V(d, 'SENSE'),
    'ADAPTIVE LIMIT (mV)': lambda d: 1e3 * V(d, 'ADAPTIVE LIMIT'),
    'I(F3)': lambda d: cur(d, 'i(v.xf3.vs)'),
    'I(F2)': lambda d: cur(d, 'i(v.xf2.vs)'),
    'I(D1)': lambda d: tvs_current(d, 'xd1'),
    'I(D5)': lambda d: cur(d, 'i(@d.xd5.d1[id])'),
    'V(DATA)': lambda d: V(d, 'DATA'),
    'Vds(Q6)': lambda d: V(d, 'N_R10_1'),
    'I(Q6)': lambda d: cur(d, 'i(@mq6[id])'),
    'V(OUT)': lambda d: V(d, 'OUT'),
    'V(24V terminal)': lambda d: V(d, '24V_CONN'),
}
PLOTS = {
    'S1': [('Bus input', ['V(24V terminal)', 'V(VBUS)', 'V(+24V)'], 'V'), ('TVS D1', ['I(D1)'], 'A')],
    'S2': [('DATA', ['V(DATA)', 'Vds(Q6)'], 'V'), ('Transmit FET', ['I(Q6)'], 'A')],
    'E1': [('Pins', ['V(DATA)', 'Vds(Q6)', 'V(5V)'], 'V')],
    'M2': [('Transmit FET', ['I(Q6)'], 'A'), ('Drain', ['Vds(Q6)'], 'V')],
    'P1': [('Input', ['V(24V terminal)', 'V(VBUS)', 'V(5V)'], 'V'), ('TVS D1 / fuse F2', ['I(D1)', 'I(F2)'], 'A')],
}

def out_tests():
    t = []; S = SIG; me = sys.modules[__name__]
    for c in ('typ', 'low', 'high'):
        t.append(dict(id='H1_short_lamp_terminals_%s' % c, kind='normal', group='H1', cfg=dict(LOAD_ON, corner=c),
                      event=lambda T: short(LEDP, 'OUT', T0),
                      desc='Hard short LED+ to OUT at the terminals, channel on, FET %s' % c,
                      tstop=T0 + 1.5e-3, tstep=5e-9, maxstep=2e-6, window=W(-5e-6, 1.4e-3), t0=T0, signals=S,
                      plot=[('Currents', ['I(Q7)', 'I(F3)'], 'A'), ('Comparator inputs', ['SENSE (mV)', 'ADAPTIVE LIMIT (mV)'], 'mV'),
                            ('Q7 gate and drain', ['Vgs(Q7)', 'Vds(Q7)'], 'V')] if c == 'typ' else None,
                      xlim=(T0 - 2e-6, T0 + 20e-6)))
    t.append(dict(id='H1_short_lamp_farend_typ', kind='normal', group='H1', cfg=LOAD_ON, event=lambda T: short('lampp', 'lampn', T0),
                  desc='Hard short at the far end of 3 m of lamp cable, channel on', tstop=T0 + 1.5e-3, tstep=5e-9,
                  maxstep=2e-6, window=W(-5e-6, 1.4e-3), t0=T0, signals=S))
    for c in ('typ', 'low', 'high'):
        t.append(dict(id='H2_short_break_dead_%s' % c, kind='normal', group='H2', brk_dead=True, cfg=dict(LOAD_ON, corner=c),
                      event=lambda T: short(LEDP, 'OUT', T0),
                      desc='Double fault: hard short LED+ to OUT with the TIM1 break dead; only the NRST latch (Q1) acts, FET %s' % c,
                      tstop=T0 + 2e-3, tstep=10e-9, maxstep=2e-6, window=W(-5e-6, 1.9e-3), t0=T0, signals=S,
                      plot=[('Currents', ['I(Q7)', 'I(F3)'], 'A'), ('Reset latch', ['V(NRST)', 'Vgs(Q7)'], 'V')] if c == 'typ' else None,
                      xlim=(T0 - 10e-6, T0 + 400e-6)))
    t.append(dict(id='H3_ledplus_to_0V', kind='normal', group='H3', lamp=False, cfg=LOAD_OFF, event=lambda T: short(LEDP, 'GND', T0),
                  expect={('F3', 'I2t in window'): 'F3 is the LED+ fuse; it opens and isolates the short (board needs a new fuse)'},
                  desc='LED+ terminal shorted to bus 0 V (lamp disconnected)', tstop=T0 + 3e-3, tstep=10e-9, maxstep=2e-6,
                  window=W(-5e-6, 2.9e-3), t0=T0, signals=S, plot=[('Currents', ['I(F3)', 'I(F2)'], 'A'), ('Rails', ['V(VBUS)', 'V(+24V)'], 'V')],
                  xlim=(T0 - 5e-6, T0 + 300e-6)))
    t.append(dict(id='H4_out_to_0V', kind='normal', group='H3', cfg=LOAD_OFF, event=lambda T: short('OUT', 'GND', T0),
                  desc='OUT shorted to bus 0 V (FET bypassed): lamp runs at full current', tstop=T0 + 2e-3, tstep=10e-9,
                  maxstep=5e-6, window=W(-5e-6, 1.9e-3), t0=T0, signals=S))
    t.append(dict(id='H5_out_to_24V', kind='normal', group='H3', cfg=LOAD_ON, event=lambda T: short('OUT', '24V_CONN', T0),
                  desc='OUT shorted to the bus 24 V terminal (bypasses F2 and F3), channel on', tstop=T0 + 1.5e-3, tstep=5e-9,
                  maxstep=2e-6, window=W(-5e-6, 1.4e-3), t0=T0, signals=S,
                  plot=[('Currents', ['I(Q7)'], 'A'), ('Comparator inputs', ['SENSE (mV)', 'ADAPTIVE LIMIT (mV)'], 'mV')], xlim=(T0 - 2e-6, T0 + 20e-6)))
    for pol in (+1, -1):
        for on in (True, False):
            t.append(dict(id='S3_lamp_surge_%s500V_%s' % ('+' if pol > 0 else '-', 'on' if on else 'off'), kind='normal', group='S3',
                          cfg=dict(LOAD_ON if on else LOAD_OFF, tvs='PES'),
                          event=lambda T, pol=pol: surge('OUT', 'GND', 500 * pol, T0, coupling='42ohm', name='OS'),
                          desc='Surge %+d V / 42 ohm on the lamp wire OUT to 0 V, channel %s' % (500 * pol, 'on' if on else 'off'),
                          tstop=T0 + 300e-6, tstep=5e-9, maxstep=10e-9, window=W(-1e-6, 290e-6), t0=T0, signals=S,
                          plot=[('Lamp terminal', ['V(OUT)', 'V(+24V)'], 'V'), ('Output TVS D5', ['I(D5)'], 'A')] if (pol > 0 and not on) else None,
                          xlim=(T0 - 2e-6, T0 + 100e-6)))
    for node, nm in (('OUT', 'OUT'), (LEDP, 'LEDplus')):
        for kv in (8, -8, 4, -4):
            t.append(common.esd_test(me, node, nm, kv, S, [('Pins', ['V(OUT)', 'Vgs(Q7)', 'V(+24V)'], 'V')] if (kv == 8 and nm == 'OUT') else None))
    return t

TESTS = out_tests() + common.common_tests(sys.modules[__name__], SIG, PLOTS)
