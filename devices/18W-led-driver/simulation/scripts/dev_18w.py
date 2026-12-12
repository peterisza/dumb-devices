"""18W-led-driver (two channels, common LED+) - test definitions."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lib'))
import numpy as np
from bench import load_cable, surge, esd, short, pullup20mA, surge_source
from dd import tvs_current, V, vdiff, cur, net
import common
from common import T0, W

DEV = '18W-led-driver'
TITLE = '18 W PWM LED driver (two channels)'
LEDP = 'N_F1_2'       # LED+ terminal (U3 pin 1, behind F1)
TERM = dict(v24='24V_CONN', gnd='GND', data='DATA')
RAILS24 = ['VBUS', '+24V', LEDP, '24V_CONN']
PTC_MIN, PTC_MAX = 3.8, 30.0

# PY32F002B pins: 1 TX_INV, 2 TX_OFF, 10 LED, 12 OVER 1A N (COMP1 output, open drain),
# 13 PWM2, 16 PWM1, 17 PA1 -> R21 -> eFuse SHDN. COMP2 + TIM1 break are modelled in extras().
BRK = '(V(brk)<0.5)'
MCU = {'1': '0', '2': '0', '10': '0', '13': '0', '16': '0', '17': '5', '12': 'OD:V(SENSE) > V(n1A_LIMIT)'}
BASE = dict(corner='typ', tvs='TYP', ptc=6.0, mcu=MCU, efuse=dict(ilim=2.14, ifast=4.0, tft='250n'))
LOAD_ON = dict(mcu=dict(MCU, **{'16': '%s ? 5 : 0' % BRK}))
LOAD_OFF = dict(mcu=dict(MCU))
ICS = {'VBUS': 24, '+24V': 24, LEDP: 24, '5V': 5, 'N_U7_3': 19.5, 'N_R53_1': 21.8, 'N_D2_1': 23.4,
       'ADAPTIVE LIMIT': 0.1737, '1A LIMIT': 0.0589, 'PWR EN': 2.5, 'DATA': 23.6, '24V_CONN': 24}

def tx_cfg(tx):
    return {'mcu': {'1': ('(%s) ? 5 : 0' % tx) if isinstance(tx, str) else ('5' if tx else '0')}}

def pullup(n24, ndata, ref0=None):
    return pullup20mA(n24, ndata)

def extras(T, cfg):
    """COMP2 -> TIM1 break: SENSE above ADAPTIVE LIMIT for the 1 us digital filter plus
    200 ns comparator delay sets latch 'brk'; both PWM pins are then driven low (OSSI = 1)."""
    if T.get('brk_dead'):
        return ['Vbrk brk 0 0']
    return ['Bbt 0 bt I=(V(n5V)>3) ? (1n/1.2u*0.5*(1+tanh((V(SENSE)-V(ADAPTIVE_LIMIT))/1m)) - V(bt)*1n/0.1u*0.5*(1-tanh((V(SENSE)-V(ADAPTIVE_LIMIT))/1m))) : -V(bt)*1n/0.1u',
            'Cbt bt 0 1n', 'Rbt bt 0 1G', 'Bbrk 0 brk I=(V(bt)>1) ? 1m*min(1,max(0,(1.05-V(brk))/0.05)) : 0', 'Cbrk brk 0 1n', 'Rbrk brk 0 1G',
            '.ic v(bt)=0 v(brk)=0']

def loads(T, cfg):
    if not T.get('lamp', True):
        return []
    L = load_cable(LEDP, 'lampp', 3.0, name='LCP') + load_cable('OUT1', 'lampn', 3.0, name='LCN')
    L.append('Rlamp lampp lampn 32')
    if T.get('lamp2'):
        L += load_cable(LEDP, 'lampp2', 3.0, name='LCP2') + load_cable('OUT2', 'lampn2', 3.0, name='LCN2')
        L.append('Rlamp2 lampp2 lampn2 32')
    return L

def surge_float(node_a, node_b, voc, t0, name='OF'):
    """Surge between two lamp wires (line to line), 40 ohm + 0.5 uF coupling, generator
    floating: the calibrated ground-referenced generator drives an ideal 1:1 isolator
    (E copies its output voltage, F returns the load current to it)."""
    a, b = net(node_a), net(node_b)
    source = surge_source(voc, t0, name)
    return ['* floating surge %+g V 42ohm %s -> %s at %g s' % (voc, node_a, node_b, t0)] + source + [
            'E%siso %s_e %s %s_o 0 1' % (name, name, b, name),
            'V%siso %s_e %s_e2 0' % (name, name, name),
            'F%siso %s_o 0 V%siso 1' % (name, name, name),
            'R%sk %s_e2 %s_k 40' % (name, name, name),
            'C%sk %s_k %s 0.5u' % (name, name, a)]

def bench(T, cfg):
    return common.bench(sys.modules[__name__], T, cfg)

SIG = {
    'I(Q1)': lambda d: cur(d, 'i(@mq1[id])'),
    'Vds(Q1)': lambda d: vdiff(d, 'OUT1', 'GNDPWR'),
    'Vgs(Q1)': lambda d: vdiff(d, 'N_Q1_4', 'GNDPWR'),
    'UVLO relative to RTN': lambda d: vdiff(d, 'UVLO', 'RTN'),
    'V(R50)': lambda d: vdiff(d, 'VBUS', 'UVLO'),
    'I(eFuse)': lambda d: cur(d, 'i(v.xu2.vs)'),
    'V(+24V rail)': lambda d: V(d, '+24V'),
    'V(VBUS)': lambda d: V(d, 'VBUS'),
    'IN-OUT(eFuse)': lambda d: vdiff(d, 'VBUS', '+24V'),
    'V(5V)': lambda d: V(d, '5V'),
    'SENSE (mV)': lambda d: 1e3 * V(d, 'SENSE'),
    'ADAPTIVE LIMIT (mV)': lambda d: 1e3 * V(d, 'ADAPTIVE LIMIT'),
    'I(F1)': lambda d: cur(d, 'i(v.xf1.vs)'),
    'I(F2)': lambda d: cur(d, 'i(v.xf2.vs)'),
    'I(D1)': lambda d: tvs_current(d, 'xd1'),
    'V(DATA)': lambda d: V(d, 'DATA'),
    'Vds(Q6)': lambda d: V(d, 'N_Q6_3'),
    'I(Q6)': lambda d: cur(d, 'i(@mq6[id])'),
    'V(OUT1)': lambda d: V(d, 'OUT1'),
    'I(D6)': lambda d: cur(d, 'i(@dd6[id])'),
    'V(24V terminal)': lambda d: V(d, '24V_CONN'),
}
PLOTS = {
    'S1': [('Bus input', ['V(24V terminal)', 'V(VBUS)', 'V(+24V rail)'], 'V'), ('eFuse IN-OUT', ['IN-OUT(eFuse)'], 'V'), ('TVS D1', ['I(D1)'], 'A')],
    'S2': [('DATA', ['V(DATA)', 'Vds(Q6)'], 'V'), ('Transmit FET', ['I(Q6)'], 'A')],
    'E1': [('Pins', ['V(DATA)', 'Vds(Q6)', 'V(5V)'], 'V')],
    'M2': [('Transmit FET', ['I(Q6)'], 'A'), ('Drain', ['Vds(Q6)'], 'V')],
    'P1': [('Input', ['V(24V terminal)', 'V(VBUS)', 'V(+24V rail)', 'V(5V)'], 'V'), ('TVS D1 / fuse F2', ['I(D1)', 'I(F2)'], 'A')],
}

def out_tests():
    t = []; S = SIG
    for c in ('typ', 'low', 'high'):
        t.append(dict(id='H1_short_lamp_terminals_%s' % c, kind='normal', group='H1', cfg=dict(LOAD_ON, corner=c),
                      event=lambda T: short(LEDP, 'OUT1', T0),
                      desc='Hard short LED+ to OUT1 at the terminals, channel 1 on, FET %s' % c,
                      tstop=T0 + 1.5e-3, tstep=5e-9, maxstep=2e-6, window=W(-5e-6, 1.4e-3), t0=T0, signals=S,
                      plot=[('Currents', ['I(Q1)', 'I(eFuse)', 'I(F1)'], 'A'), ('Comparator inputs', ['SENSE (mV)', 'ADAPTIVE LIMIT (mV)'], 'mV'),
                            ('Q1 gate and drain', ['Vgs(Q1)', 'Vds(Q1)'], 'V')] if c == 'typ' else None,
                      xlim=(T0 - 2e-6, T0 + 20e-6)))
    t.append(dict(id='H1_short_lamp_farend_typ', kind='normal', group='H1', cfg=LOAD_ON,
                  event=lambda T: short('lampp', 'lampn', T0),
                  desc='Hard short at the far end of 3 m of lamp cable, channel 1 on', tstop=T0 + 1.5e-3, tstep=5e-9,
                  maxstep=2e-6, window=W(-5e-6, 1.4e-3), t0=T0, signals=S))
    for c in ('typ', 'low', 'high'):
        t.append(dict(id='H2_short_break_dead_%s' % c, kind='normal', group='H2', brk_dead=True, cfg=dict(LOAD_ON, corner=c),
                      event=lambda T: short(LEDP, 'OUT1', T0),
                      expect={('F1', 'I2t in window'): 'double fault: F1 may open, both outcomes safe (design decision)'},
                      desc='Double fault: hard short LED+ to OUT1 with comparators/break dead (gate held on), FET %s' % c,
                      tstop=T0 + 6e-3, tstep=10e-9, maxstep=5e-6, window=W(-5e-6, 5.8e-3), t0=T0, signals=S,
                      plot=[('Currents', ['I(Q1)', 'I(F1)', 'I(eFuse)'], 'A'), ('Rail', ['V(+24V rail)', 'V(VBUS)'], 'V')] if c == 'typ' else None,
                      xlim=(T0 - 10e-6, T0 + 5.5e-3)))
    t.append(dict(id='H3_ledplus_to_0V', kind='normal', group='H3', lamp=False, cfg=LOAD_OFF,
                  event=lambda T: short(LEDP, 'GND', T0),
                  expect={('F1', 'I2t in window'): 'C2 discharge reaches the nominal F1 melting integral. Interruption remains unverified'},
                  desc='LED+ terminal shorted to bus 0 V (lamp disconnected)', tstop=T0 + 6e-3, tstep=10e-9, maxstep=5e-6,
                  window=W(-5e-6, 5.8e-3), t0=T0, signals=S,
                  plot=[('Currents', ['I(F1)', 'I(eFuse)'], 'A'), ('Rail', ['V(+24V rail)'], 'V')], xlim=(T0 - 10e-6, T0 + 5.5e-3)))
    t.append(dict(id='H4_out1_to_0V', kind='normal', group='H3', cfg=LOAD_OFF,
                  event=lambda T: short('OUT1', 'GND', T0),
                  desc='OUT1 shorted to bus 0 V (FET bypassed): lamp runs at full current', tstop=T0 + 2e-3, tstep=10e-9,
                  maxstep=5e-6, window=W(-5e-6, 1.9e-3), t0=T0, signals=S))
    t.append(dict(id='H5_out1_to_24V', kind='normal', group='H3', cfg=LOAD_ON,
                  event=lambda T: short('OUT1', '24V_CONN', T0),
                  desc='OUT1 shorted to the bus 24 V terminal (bypasses F2, eFuse and F1), channel on', tstop=T0 + 1.5e-3, tstep=5e-9,
                  maxstep=2e-6, window=W(-5e-6, 1.4e-3), t0=T0, signals=S,
                  plot=[('Currents', ['I(Q1)'], 'A'), ('Comparator inputs', ['SENSE (mV)', 'ADAPTIVE LIMIT (mV)'], 'mV')], xlim=(T0 - 2e-6, T0 + 20e-6)))
    for pol in (+1, -1):
        for on in (True, False):
            t.append(dict(id='S3_lamp_surge_%s500V_%s' % ('+' if pol > 0 else '-', 'on' if on else 'off'), kind='normal', group='S3',
                          cfg=dict(LOAD_ON if on else LOAD_OFF, tvs='PES'),
                          event=lambda T, pol=pol: surge('OUT1', 'GND', 500 * pol, T0, coupling='42ohm', name='OS'),
                          desc='Surge %+d V / 42 ohm on the lamp wire OUT1 to 0 V, channel %s' % (500 * pol, 'on' if on else 'off'),
                          tstop=T0 + 300e-6, tstep=5e-9, maxstep=10e-9, window=W(-1e-6, 290e-6), t0=T0, signals=S,
                          plot=[('Lamp terminal', ['V(OUT1)', 'V(+24V rail)'], 'V'), ('Freewheel diode D6', ['I(D6)'], 'A')] if (pol > 0 and not on) else None,
                          xlim=(T0 - 2e-6, T0 + 100e-6)))
    # S3b: line to line on the lamp cable (floating generator), added 20 Nov 2026
    for pol in (+1, -1):
        for on in (True, False):
            t.append(dict(id='S3_lamp_surge_OUT1-LEDplus_%s500V_%s' % ('+' if pol > 0 else '-', 'on' if on else 'off'), kind='normal', group='S3',
                          cfg=dict(LOAD_ON if on else LOAD_OFF, tvs='PES'),
                          event=lambda T, pol=pol: surge_float('OUT1', LEDP, 500 * pol, T0),
                          desc='Surge %+d V / 42 ohm line to line, OUT1 to LED+ (lamp wires), channel %s' % (500 * pol, 'on' if on else 'off'),
                          tstop=T0 + 300e-6, tstep=5e-9, maxstep=10e-9, window=W(-1e-6, 290e-6), t0=T0, signals=S,
                          plot=[('Lamp terminal', ['V(OUT1)', 'V(+24V rail)'], 'V'), ('Q1 and D6', ['I(Q1)', 'I(D6)'], 'A'),
                                ('Q1 gate', ['Vgs(Q1)'], 'V')] if on else None,
                          xlim=(T0 - 2e-6, T0 + 100e-6)))
        t.append(dict(id='S3_lamp_surge_OUT1-OUT2_%s500V_on' % ('+' if pol > 0 else '-'), kind='normal', group='S3', lamp2=True,
                      cfg=dict(LOAD_ON, tvs='PES'),
                      event=lambda T, pol=pol: surge_float('OUT1', 'OUT2', 500 * pol, T0),
                      desc='Surge %+d V / 42 ohm line to line, OUT1 to OUT2 (two lamps), channel 1 on, channel 2 off' % (500 * pol),
                      tstop=T0 + 300e-6, tstep=5e-9, maxstep=10e-9, window=W(-1e-6, 290e-6), t0=T0, signals=S,
                      xlim=(T0 - 2e-6, T0 + 100e-6)))
    for node, nm in (('OUT1', 'OUT1'), (LEDP, 'LEDplus')):
        for kv in (8, -8, 4, -4):
            t.append(common.esd_test(sys.modules[__name__], node, nm, kv, S,
                                     [('Pins', ['V(OUT1)', 'Vgs(Q1)', 'V(+24V rail)'], 'V')] if (kv == 8 and nm == 'OUT1') else None))
    return t

TESTS = out_tests() + common.common_tests(sys.modules[__name__], SIG, PLOTS)
