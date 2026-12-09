"""0V-contact-driver (two GAQY212GSX photorelay contacts) - test definitions."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lib'))
from bench import surge, short, pullup20mA, esd
from dd import V, vdiff, cur
import common
from common import T0, W

DEV = '0V-contact-driver'
TITLE = '0 V contact driver (two photorelay contacts)'
TERM = dict(v24='24V_CONN', gnd='GND', data='DATA')
RAILS24 = ['VBUS', '24V_CONN']
PTC_MIN, PTC_MAX = 3.8, 30.0
K1 = ('N_D6_2', 'N_U1_4')   # U4 pins 5/6, photorelay U1, TVS D6, fuse F1, C20
K2 = ('N_D7_2', 'N_U2_4')   # U4 pins 7/8, photorelay U2, TVS D7, fuse F3, C19
# PY32F002B: 1 OUTM (PA5), 2 OUT2 (PA6), 20 OUT1 (PA4); the two photorelay LEDs are in series:
# OUT2 - R25 - U2 LED - node (R26 - OUTM) - U1 LED - R36 - OUT1. K1 on: OUTM high, OUT1 low, OUT2 Hi-Z;
# K2 on: OUT2 high, OUTM low, OUT1 Hi-Z; both on: OUT2 high, OUT1 low, OUTM Hi-Z.
# 13 TX_INV, 14 TX_OFF (open drain), 15 LED. Unlisted pins are inputs (Hi-Z).
MCU = {'13': '0', '14': 'OD:1', '15': '0'}
def _pin(cfg, n):
    return str(cfg['mcu'].get(n, 'Z'))
RELAY_ON = {'U1': lambda cfg: _pin(cfg, '20') == '0' and (_pin(cfg, '1') == '5' or (_pin(cfg, '1') == 'Z' and _pin(cfg, '2') == '5')),
            'U2': lambda cfg: _pin(cfg, '2') == '5' and (_pin(cfg, '1') == '0' or (_pin(cfg, '1') == 'Z' and _pin(cfg, '20') == '0'))}
GROUPS = {'H1': 'Normal contact load', 'H2': 'Closed contact wired across a 24 V supply', 'H3': 'Open contact on 24 VAC'}
OUTPUT_PARTS = ('U1', 'D6', 'F1', 'C20', 'U2', 'D7', 'F3', 'C19')
RON_TYP, RON_MAX = 0.18, 0.35     # GAQY212GSX datasheet
BASE = dict(corner='typ', tvs='TYP', ptc=6.0, mcu=MCU, tlp_ron=RON_TYP)
LOAD_ON = dict(mcu=dict(MCU, **{'1': '5', '20': '0'}))      # K1 closed (OUT2 Hi-Z)
LOAD_OFF = dict(mcu=dict(MCU))
ICS = {'VBUS': 24, '24V_CONN': 24, 'DATA': 23.6}   # the 5 V supply (R38, R39, D2, C8, U7) is left to the operating point

def tx_cfg(tx):
    asserted = tx if isinstance(tx, str) else str(int(tx))
    return {'mcu': {'13': '(%s) ? 5 : 0' % asserted, '14': 'OD:!(%s)' % asserted}}

def pullup(n24, ndata, ref0=None):
    return pullup20mA(n24, ndata)

def extras(T, cfg):
    return []

def loads(T, cfg):
    """Each contact switches a gate-opener style dry-contact input: external 24 V SELV with
    2.2 k pull-up (about 10 mA). The external circuit floats against the bus (10 Meg)."""
    L = []
    if T.get('k1_load', 'dry') == 'dry':
        L += ['Vext1 ext1 x1ret 24', 'Rext1 ext1 %s 2.2k' % K1[0], 'Rx1 %s x1ret 0.01' % K1[1], 'Rx1fl x1ret 0 10Meg']
    L += ['Vext2 ext2 x2ret 24', 'Rext2 ext2 %s 2.2k' % K2[0], 'Rx2 %s x2ret 0.01' % K2[1], 'Rx2fl x2ret 0 10Meg']
    return L

def bench(T, cfg):
    return common.bench(sys.modules[__name__], T, cfg)

SIG = {
    'V(K1 contact)': lambda d: vdiff(d, K1[0], K1[1]),
    'V(U1 output)': lambda d: vdiff(d, 'N_U1_3', K1[1]),
    'I(K1 relay)': lambda d: cur(d, 'i(@b.xu1.bout[i])'),
    'I(D6 TVS)': lambda d: cur(d, 'i(@d.xd6.d1[id])'),
    'I(F1 fuse)': lambda d: cur(d, 'i(v.xf1.vs)'),
    'I(K1 LED)': lambda d: cur(d, 'i(v.xu1.vsense)'),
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
    'S1': [('Bus input', ['V(24V terminal)', 'V(VBUS)'], 'V'), ('TVS D9', ['I(D9)'], 'A')],
    'S2': [('DATA', ['V(DATA)', 'Vds(Q7)'], 'V'), ('Transmit FET', ['I(Q7)'], 'A')],
    'E1': [('Pins', ['V(DATA)', 'Vds(Q7)', 'V(5V)'], 'V')],
    'M2': [('Transmit FET', ['I(Q7)'], 'A'), ('Drain', ['Vds(Q7)'], 'V')],
    'P1': [('Input', ['V(24V terminal)', 'V(VBUS)', 'V(5V)'], 'V'), ('TVS D9 / fuse F2', ['I(D9)', 'I(F2)'], 'A')],
}

# Die heating of the GAQY212GSX output MOSFETs (thermal.py). The active area is not published:
# Ron 0.35 ohm max over two MOSFETs with a specific on-resistance of 2...4 mOhm cm2 gives about
# 1.1...2.3 mm2 per MOSFET; the check uses 1.0 mm2 and Ron max (both pessimistic). The datasheet gives
# no junction limit (operating -40...85 degC ambient); 125 degC is assumed.
GAQY_AREA_MM2 = 1.0
TJ_LIMITS = {'Tj peak, die model (degC)': ('U1', 'GAQY212GSX', 125.0, 'degC',
             'thermal.py: disc source on silicon, 1.0 mm2 per MOSFET and Ron 0.35 ohm (pessimistic estimates), start 50 degC; 125 degC assumed limit'),
             'Tj peak if the current lasted 10x longer (degC)': ('U1', 'GAQY212GSX', 125.0, 'degC',
             'sensitivity: the peak current held flat for 10x the simulated pulse width (covers fuse arcing time and model error)')}

def relay_heat(d):
    import numpy as np, thermal
    t = d['time']; i = np.abs(cur(d, 'i(@b.xu1.bout[i])'))
    tj = thermal.relay_tj(t, i, RON_MAX, area_mm2=GAQY_AREA_MM2)
    m = i > 0.1 * i.max()
    w = (t[m].max() - t[m].min()) if m.any() else 0.0
    tt = np.linspace(0, 10 * max(w, 1e-7), 400)
    tj10 = thermal.relay_tj(tt, np.full_like(tt, i.max()), RON_MAX, area_mm2=GAQY_AREA_MM2)
    return {'Tj peak, die model (degC)': float(tj), 'Tj peak if the current lasted 10x longer (degC)': float(tj10)}

def out_tests():
    t = []; S = SIG; me = sys.modules[__name__]
    t.append(dict(id='H1_contact_normal_load', kind='normal', group='H1', cfg=LOAD_ON,
                  desc='K1 closed into a 24 V / 2.2 k dry-contact input (normal use)', tstop=2e-3, tstep=20e-9, maxstep=5e-6,
                  window=(1e-3, 2e-3), t0=0.0, signals=S))
    for ron in (RON_TYP, RON_MAX):
        t.append(dict(id='H2_contact_on_24V_supply_ron%g' % ron, kind='normal', group='H2', cfg=dict(LOAD_ON, tlp_ron=ron), k1_load=None,
                      event=lambda T: ['Vstiff s24 x1r 24', 'Rstiff s24 sw1 0.05', 'Rx1r x1r %s 0.01' % K1[1], 'Rx1rfl x1r 0 10Meg',
                                       'Sk1 sw1 %s k1c 0 SWK' % K1[0], 'Vk1c k1c 0 PWL(0 0 %g 0 %g 1)' % (T0, T0 + 1e-9),
                                       '.model SWK SW(Ron=10m Roff=1G Vt=0.5 Vh=0.1)'],
                      desc='K1 (closed) wired straight across a stiff 24 V supply instead of a dry-contact input, photorelay Ron %g ohm; the fuse model opens at its melting I2t' % ron,
                      expect={('F1', 'I2t in window'): 'the fuse opens: that is its job in this miswiring (it then has to be replaced)'},
                      accept={('U1', 'Output current peak'): ('the 2 A rating is for a 100 ms pulse; here the current flows for microseconds until F1 opens and is judged by the die thermal estimate',
                                                              ('U1', 'Tj peak, die model (degC)'))},
                      measure=lambda d: relay_heat(d),
                      limits=TJ_LIMITS,
                      tstop=T0 + 2e-3, tstep=20e-9, maxstep=5e-6, window=W(-1e-6, 1.9e-3), t0=T0, signals=S,
                      plot=[('Contact', ['V(K1 contact)'], 'V'), ('Relay and fuse current', ['I(K1 relay)', 'I(F1 fuse)'], 'A')] if ron == RON_TYP else None,
                      xlim=(T0 - 5e-6, T0 + 40e-6)))
    t.append(dict(id='H3_contact_open_on_24VAC', kind='normal', group='H3', cfg=dict(LOAD_OFF, tvs='TYP'), k1_load=None,
                  event=lambda T: ['Vac acx x1r SIN(0 %g 50)' % (26.4 * 1.4142), 'Racs acx %s 1' % K1[0], 'Rx1r x1r %s 0.01' % K1[1], 'Rx1rfl x1r 0 10Meg'],
                  desc='K1 open, wired to a 24 VAC thermostat circuit at +10 % (26.4 V rms, 37.3 V peak), nominal TVS',
                  tstop=40e-3, tstep=200e-9, maxstep=20e-6, window=(0.0, 40e-3), t0=0.0, signals=S,
                  plot=[('Contact voltage', ['V(K1 contact)'], 'V'), ('TVS D6 current', ['I(D6 TVS)'], 'A')],
                  limits={'Average power over 2 cycles (W)': ('D6', 'SMAJ33CA', 1.0, 'W', 'repetitive every half-cycle; SMA package about 1 W steady state (estimate)')},
                  measure=lambda d: {'Average power over 2 cycles (W)': float(abs(sum(
                      __import__('numpy').trapezoid(vdiff(d, K1[0], K1[1]) * cur(d, 'i(@d.xd6.d1[id])'), d['time']) for _ in [0])) / 40e-3)}))
    t.append(dict(id='H3_contact_open_on_24VAC_pes', kind='normal', group='H3', cfg=dict(LOAD_OFF, tvs='PES'), k1_load=None,
                  event=lambda T: ['Vac acx x1r SIN(0 %g 50)' % (26.4 * 1.4142), 'Racs acx %s 1' % K1[0], 'Rx1r x1r %s 0.01' % K1[1], 'Rx1rfl x1r 0 10Meg'],
                  desc='K1 open, wired to a 24 VAC thermostat circuit at +10 % (37.3 V peak), TVS at its maximum breakdown',
                  tstop=40e-3, tstep=200e-9, maxstep=20e-6, window=(0.0, 40e-3), t0=0.0, signals=S,
                  limits={'Average power over 2 cycles (W)': ('D6', 'SMAJ33CA', 1.0, 'W', 'repetitive every half-cycle; SMA package about 1 W steady state (estimate)')},
                  measure=lambda d: {'Average power over 2 cycles (W)': float(abs(__import__('numpy').trapezoid(vdiff(d, K1[0], K1[1]) * cur(d, 'i(@d.xd6.d1[id])'), d['time'])) / 40e-3)}))
    t.append(dict(id='H3_contact_open_on_24VAC_min', kind='normal', group='H3', cfg=dict(LOAD_OFF, tvs='TYP', tvs_ref={'D6': 'MIN'}), k1_load=None,
                  event=lambda T: ['Vac acx x1r SIN(0 %g 50)' % (26.4 * 1.4142), 'Racs acx %s 1' % K1[0], 'Rx1r x1r %s 0.01' % K1[1], 'Rx1rfl x1r 0 10Meg'],
                  desc='K1 open, wired to a 24 VAC thermostat circuit at +10 % (37.3 V peak), D6 at its minimum breakdown (36.7 V)',
                  tstop=40e-3, tstep=200e-9, maxstep=20e-6, window=(0.0, 40e-3), t0=0.0, signals=S,
                  limits={'Average power over 2 cycles (W)': ('D6', 'SMAJ33CA', 1.0, 'W', 'repetitive every half-cycle; SMA package about 1 W steady state (estimate)')},
                  measure=lambda d: {'Average power over 2 cycles (W)': float(abs(__import__('numpy').trapezoid(vdiff(d, K1[0], K1[1]) * cur(d, 'i(@d.xd6.d1[id])'), d['time'])) / 40e-3)}))
    for pol in (+1, -1):
        t.append(dict(id='S3_contact_surge_%s500V' % ('+' if pol > 0 else '-'), kind='normal', group='S3', cfg=dict(LOAD_OFF, tvs='PES'),
                      event=lambda T, pol=pol: surge(K1[0], K1[1], 500 * pol, T0, coupling='42ohm', name='OS'),
                      desc='Surge %+d V / 42 ohm across the open K1 contact (gate-opener wiring outdoors)' % (500 * pol),
                      accept={('C20', '|V| max'): ('a brief excursion above the 50 V operating rating, set by D6; '
                                                  'Fenghua specifies a 125 V dielectric withstand test for this class of 50 V X7R MLCCs '
                                                  '(1-5 s under the manufacturer test conditions)', ('U1', '|V| output max'))},
                      tstop=T0 + 300e-6, tstep=5e-9, maxstep=0.5e-6, window=W(-1e-6, 290e-6), t0=T0, signals=S,
                      plot=[('Contact terminal and photorelay output', ['V(K1 contact)', 'V(U1 output)'], 'V'), ('TVS D6', ['I(D6 TVS)'], 'A')] if pol > 0 else None,
                      xlim=(T0 - 2e-6, T0 + 100e-6)))
    for pol in (+1, -1):
        t.append(dict(id='S3_contact_surge_%s500V_closed' % ('+' if pol > 0 else '-'), kind='normal', group='S3', cfg=dict(LOAD_ON, tvs='PES', tlp_ron=RON_TYP),
                      event=lambda T, pol=pol: surge(K1[0], K1[1], 500 * pol, T0, coupling='42ohm', name='OS'),
                      desc='Surge %+d V / 42 ohm across the closed K1 contact (photorelay Ron %g ohm typ: highest fuse current; die heating taken with Ron %g ohm max)' % (500 * pol, RON_TYP, RON_MAX),
                      accept={('U1', 'Output current peak'): ('the 2 A rating is for a 100 ms pulse; this surge lasts tens of microseconds and is judged by the die thermal estimate',
                                                              ('U1', 'Tj peak, die model (degC)'))},
                      measure=lambda d: relay_heat(d),
                      limits=TJ_LIMITS,
                      tstop=T0 + 300e-6, tstep=5e-9, maxstep=0.5e-6, window=W(-1e-6, 290e-6), t0=T0, signals=S,
                      plot=[('Contact terminal and photorelay output', ['V(K1 contact)', 'V(U1 output)'], 'V'), ('Currents', ['I(K1 relay)', 'I(F1 fuse)', 'I(D6 TVS)'], 'A')] if pol > 0 else None,
                      xlim=(T0 - 2e-6, T0 + 100e-6)))
    for kv in (8, -8, 4, -4):
        t.append(dict(id='E1_esd_K1_%+dkV' % kv, kind='normal', group='E1', cfg=dict(LOAD_OFF, tvs='PES'),
                      event=lambda T, kv=kv: esd(K1[0], K1[1], kv, T0),
                      desc='ESD %+d kV contact into K1 terminal 5, return K1 terminal 6' % kv,
                      tstop=T0 + 3e-6, tstep=0.05e-9, maxstep=2e-9, window=W(-0.1e-6, 2.9e-6), t0=T0, signals=S,
                      plot=[('Contact terminal and photorelay output', ['V(K1 contact)', 'V(U1 output)'], 'V')] if kv == 8 else None, xlim=(T0 - 5e-9, T0 + 300e-9)))
    return t

TESTS = out_tests() + common.common_tests(sys.modules[__name__], SIG, PLOTS)
