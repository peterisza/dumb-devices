"""24V-ac-valve-driver (4 x AT8236 for 24 VAC irrigation valves) - test definitions.
Older design generation: no PTC in the DATA transmitter, 5 x 20 mm fuse holders (fuse ratings
not in the BOM, modelled as 50 mOhm links), P-FET reverse-polarity protection."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lib'))
from bench import surge, short, pullup20mA, load_cable, esd
from dd import V, vdiff, cur, net
import common
from common import T0, W

DEV = '24V-ac-valve-driver'
TITLE = '24 V AC irrigation valve driver (4 channels)'
TERM = dict(v24='N_U9_3', gnd='GND', data='N_U9_2')
RAILS24 = ['N_U9_3', 'VBUS']
PTC_MIN, PTC_MAX = 3.8, 30.0   # (no PTC on this board; M2 runs twice with the same circuit)
# PY32F002B: 12/13 valve 1 IN1/IN2, 16/17 valve 2, 19/20 valve 3, 1/2 valve 4, 10 TX_INV, 3 LED1, 11 LED2
MCU = {'12': '0', '13': '0', '16': '0', '17': '0', '19': '0', '20': '0', '1': '0', '2': '0', '10': '0', '3': '0', '11': '0'}
BASE = dict(corner='typ', tvs='TYP', mcu=MCU)
# valve 1 driven (OUT1 high / OUT2 low), switched on 1 us into the run: the operating point does not
# converge with the bridge driving the inductive valve, so every run starts with the valves off
LOAD_ON = dict(mcu=dict(MCU, **{'12': '(time > 1e-6) ? 5 : 0'}))
LOAD_OFF = dict(mcu=dict(MCU))
ICS = {'N_U9_3': 24, 'VBUS': 24, 'N_Q1_2': 23.95, 'VPP': 23.6, '5V': 5, 'N_C4_1': 23.2, 'VREF': 0.868, 'DATA': 23.6, 'N_U9_2': 23.6}

def tx_cfg(tx):
    return {'mcu': {'10': ('(%s) ? 5 : 0' % tx) if isinstance(tx, str) else ('5' if tx else '0')}}

def pullup(n24, ndata, ref0=None):
    return pullup20mA(n24, ndata)

def extras(T, cfg):
    # 5 x 20 mm fuse holders: F2/F4 bridge the 24 V terminal to VBUS, F5/F6 the DATA terminal to DATA
    return ['Rfuse_in N_U9_3 VBUS 0.05', 'Rfuse_data N_U9_2 DATA 0.05']

def loads(T, cfg):
    """24 VAC solenoid valves: 30 ohm, 0.15 H, each on 100 m of buried 2 x 1 mm2 cable (10 nF cable capacitance)."""
    L = []
    for v in (1, 2, 3, 4):
        L += load_cable('%d_O1' % v, 'vlv%da' % v, 100.0, area=1.0, name='LV%dA' % v)
        L += ['Rv%d vlv%da vlv%dm 30' % (v, v, v), 'Lv%d vlv%dm vlv%db 0.15' % (v, v, v), 'Rv%db vlv%db %s 0.01' % (v, v, net('%d_O2' % v))]
        L += ['Cv%d vlv%da vlv%db 10n' % (v, v, v)]      # cable capacitance, lumped at the valve end
    return L

def bench(T, cfg):
    return common.bench(sys.modules[__name__], T, cfg)

SIG = {
    'V(1_O1)': lambda d: V(d, '1_O1'),
    'V(1_O2)': lambda d: V(d, '1_O2'),
    'I(valve 1)': lambda d: cur(d, 'i(lv1)'),
    'V(VPP)': lambda d: V(d, 'VPP'),
    'V(VBUS)': lambda d: V(d, 'VBUS'),
    'V(ISEN) mV': lambda d: 1e3 * V(d, 'ISEN'),
    'V(5V)': lambda d: V(d, '5V'),
    'I(D3)': lambda d: cur(d, 'i(@d.xd3.d1[id])'),
    'I(U1 high side 1)': lambda d: cur(d, 'i(v.xu1.vh1)'),
    'V(DATA)': lambda d: V(d, 'DATA'),
    'Vds(Q2)': lambda d: V(d, 'N_Q2_3'),
    'I(Q2)': lambda d: cur(d, 'i(@mq2[id])'),
    'V(24V terminal)': lambda d: V(d, 'N_U9_3'),
}
PLOTS = {
    'S1': [('Bus input and motor supply', ['V(24V terminal)', 'V(VBUS)', 'V(VPP)'], 'V'), ('TVS D3', ['I(D3)'], 'A')],
    'S2': [('DATA', ['V(DATA)', 'Vds(Q2)'], 'V'), ('Transmit FET', ['I(Q2)'], 'A')],
    'E1': [('Pins', ['V(DATA)', 'Vds(Q2)', 'V(5V)'], 'V')],
    'M2': [('Transmit FET Q2 (no PTC)', ['I(Q2)'], 'A'), ('Drain', ['Vds(Q2)'], 'V')],
    'P1': [('Input', ['V(24V terminal)', 'V(VBUS)', 'V(VPP)', 'V(5V)'], 'V'), ('TVS D3', ['I(D3)'], 'A')],
}

def out_tests():
    t = []; S = SIG; me = sys.modules[__name__]
    t.append(dict(id='N1_normal_120Hz', kind='normal', group='N', cfg=dict(LOAD_OFF, mcu=dict(MCU, **{'12': '(time > 1e-6) && (sin(2*pi*60*time) > 0) ? 5 : 0', '13': '(time > 1e-6) && (sin(2*pi*60*time) <= 0) ? 5 : 0'})),
                  desc='Normal operation: valve 1 driven with 60 Hz polarity reversal (120 Hz switching), 50 ms', tstop=50e-3, tstep=200e-9,
                  maxstep=10e-6, window=(10e-3, 50e-3), t0=0.0, signals=S, xlim=(5e-3, 50e-3),
                  plot=[('Valve 1', ['I(valve 1)'], 'A'), ('Outputs', ['V(1_O1)', 'V(1_O2)', 'V(VPP)'], 'V'), ('Current sense', ['V(ISEN) mV'], 'mV')]))
    t.append(dict(id='H1_valve_terminals_shorted', kind='normal', group='H1', cfg=LOAD_ON, event=lambda T: short('1_O1', '1_O2', T0),
                  desc='Valve 1 terminals shorted while driven', tstop=T0 + 150e-6, tstep=10e-9, maxstep=0.5e-6,
                  window=W(-1e-6, 145e-6), t0=T0, signals=S,
                  plot=[('Driver current', ['I(U1 high side 1)'], 'A'), ('ISEN', ['V(ISEN) mV'], 'mV')], xlim=(T0 - 5e-6, T0 + 50e-6)))
    t.append(dict(id='H1_valve_short_farend', kind='normal', group='H1', cfg=LOAD_ON, event=lambda T: short('vlv1a', 'vlv1b', T0),
                  desc='Valve 1 shorted at the far end of 100 m of cable while driven', tstop=T0 + 150e-6, tstep=10e-9, maxstep=0.5e-6,
                  window=W(-1e-6, 145e-6), t0=T0, signals=S))
    t.append(dict(id='H2_valve_wire_to_0V', kind='normal', group='H2', cfg=LOAD_ON, event=lambda T: short('1_O1', 'GND', T0),
                  desc='Valve 1 wire (driven high) shorted to bus 0 V', tstop=T0 + 150e-6, tstep=10e-9, maxstep=0.5e-6,
                  window=W(-1e-6, 145e-6), t0=T0, signals=S))
    t.append(dict(id='H3_valve_wire_to_bus24V', kind='normal', group='H2', cfg=LOAD_ON, event=lambda T: short('1_O2', 'N_U9_3', T0),
                  desc='Valve 1 wire (driven low) shorted to the bus 24 V terminal', tstop=T0 + 150e-6, tstep=10e-9, maxstep=0.5e-6,
                  window=W(-1e-6, 145e-6), t0=T0, signals=S))
    for pol in (+1, -1):
        for on in (True, False):
            t.append(dict(id='S3_valve_surge_%s1kV_%s' % ('+' if pol > 0 else '-', 'on' if on else 'off'), kind='normal', group='S3',
                          cfg=dict(LOAD_ON if on else LOAD_OFF, tvs='PES'),
                          event=lambda T, pol=pol: surge('1_O1', 'GND', 1000 * pol, T0, coupling='42ohm', name='OS'),
                          desc='Surge %+d V / 42 ohm on valve wire 1_O1 to 0 V (outdoor buried cable), valve %s' % (1000 * pol, 'driven' if on else 'off'),
                          tstop=T0 + 300e-6, tstep=5e-9, maxstep=0.5e-6, window=W(-1e-6, 290e-6), t0=T0, signals=S,
                          plot=[('Valve output and supply', ['V(1_O1)', 'V(VPP)'], 'V'), ('ISEN', ['V(ISEN) mV'], 'mV')] if (pol > 0 and not on) else None,
                          xlim=(T0 - 2e-6, T0 + 100e-6)))
    for kv in (8, -8, 4, -4):
        t.append(common.esd_test(me, '1_O1', 'VALVE1', kv, S, [('Pins', ['V(1_O1)', 'V(VPP)', 'V(ISEN) mV'], 'V')] if kv == 8 else None))
    return t

TESTS = out_tests() + common.common_tests(sys.modules[__name__], SIG, PLOTS)
