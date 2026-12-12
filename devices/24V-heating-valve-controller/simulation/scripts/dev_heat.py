"""24V-heating-valve-controller (8 channels) - test definitions."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lib'))
from bench import SUPPLY_RETURN, load_cable, surge, short, pullup20mA
from dd import V, vdiff, cur, net
import common
from common import T0, W

DEV = '24V-heating-valve-controller'
TITLE = '24 V heating valve controller (8 channels)'
TERM = dict(v24='24V_CONN', gnd='GND', data='DATA')
RAILS24 = ['VBUS', '+24V', '24V_CONN']
PTC_MIN, PTC_MAX = 3.8, 30.0
# channel -> (MCU pin, drain net, gate net)
CH = {1: ('11', 'N_Q1_5', 'N_C1_1'), 2: ('12', 'N_U11_3', 'N_R34_2'), 3: ('8', 'N_C27_1', 'N_R35_2'), 4: ('16', 'N_Q4_5', 'N_Q4_4'),
      5: ('17', 'N_C29_1', 'N_C8_1'), 6: ('2', 'N_C30_1', 'N_C9_1'), 7: ('1', 'N_C31_1', 'N_R47_2'), 8: ('20', 'N_C32_1', 'N_R48_2')}
# PY32F002B: 13 TX_INV, 14 -> R21 -> eFuse SHDN (PWR EN), 18 SWCLK/LED, 19 PWR_BREAK (COMP2+, 188 mV internal ref),
# 15 CURRENT_SENSE (IMON), 10 EFUSE FAULT. Channel 3 gate is on pin 8 = PB6/SWDIO.
STOP = '(V(brk)<0.5)'
def gates(on):
    return {CH[c][0]: ('%s ? 5 : 0' % STOP) if c in on else '0' for c in CH}
MCU = dict(gates(()), **{'13': '0', '14': '5', '18': '0'})
# C25...C32 carry '100nF 100V' (LCSC C28233) in the schematic since 10 Nov 20:31: no override needed
VOVR = {}
if os.environ.get('DD_HEAT_COUT') == '10n':      # earlier variant (C15195, 10 nF 50 V 0402), for comparison only
    VOVR = {'C%d' % n: '10nF 50V' for n in range(25, 33)}
BASE = dict(corner='typ', tvs='TYP', ptc=6.0, mcu=MCU, efuse=dict(ilim=2.14, ifast=4.0, tft='250n'), value_override=VOVR)
LOAD_ON = dict(mcu=dict(MCU, **gates((1, 2, 3, 4))))
LOAD_OFF = dict(mcu=dict(MCU))
ICS = {'VBUS': 24, '+24V': 24, '24V_CONN': 24, '5V': 5, 'N_C12_1': 19.0, 'N_R53_1': 21.5, 'N_R53_2': 23.4,
       'PWR EN': 2.5, 'DATA': 23.6}

def tx_cfg(tx):
    return {'mcu': {'13': ('(%s) ? 5 : 0' % tx) if isinstance(tx, str) else ('5' if tx else '0')}}

def pullup(n24, ndata, ref0=None):
    return pullup20mA(n24, ndata)

def extras(T, cfg):
    """COMP2 (PWR_BREAK > 188 mV internal reference, 200 ns) -> EXTI -> ISR drives every gate low
    about 2 us later (project notes). Latch 'brk' releases nothing until firmware re-arms."""
    vth = T.get('vth', 0.188)
    if T.get('brk_dead'):
        return ['Vbrk brk 0 0']
    return ['Bbt 0 bt I=(V(n5V)>3) ? (1n/2.2u*0.5*(1+tanh((V(PWR_BREAK)-%g)/2m)) - V(bt)*1n/0.1u*0.5*(1-tanh((V(PWR_BREAK)-%g)/2m))) : -V(bt)*1n/0.1u' % (vth, vth),
            'Cbt bt 0 1n', 'Rbt bt 0 1G', 'Bbrk 0 brk I=(V(bt)>1) ? 1m*min(1,max(0,(1.05-V(brk))/0.05)) : 0', 'Cbrk brk 0 1n', 'Rbrk brk 0 1G',
            '.ic v(bt)=0 v(brk)=0']

def loads(T, cfg):
    """Thermoelectric actuators, 80 ohm cold, on 5 m of 0.75 mm2 cable, on all eight outputs."""
    if not T.get('lamp', True):
        return []
    L = []
    for c, (pin, drain, gate) in CH.items():
        L += load_cable('+24V', 'act%dp' % c, 5.0, name='LA%dP' % c) + load_cable(drain, 'act%dn' % c, 5.0, name='LA%dN' % c)
        L.append('Ract%d act%dp act%dn 80' % (c, c, c))
    return L

def bench(T, cfg):
    return common.bench(sys.modules[__name__], T, cfg)

SIG = {
    'I(Q1)': lambda d: cur(d, 'i(@mq1[id])'),
    'Vds(Q1)': lambda d: vdiff(d, 'N_Q1_5', 'GNDPWR'),
    'Vgs(Q1)': lambda d: vdiff(d, 'N_C1_1', 'GNDPWR'),
    'I(eFuse)': lambda d: cur(d, 'i(v.xu7.vs)'),
    'V(+24V rail)': lambda d: V(d, '+24V'),
    'V(VBUS)': lambda d: V(d, 'VBUS'),
    'UVLO-RTN(eFuse)': lambda d: vdiff(d, 'UVLO', 'RTN'),
    'OUT-RTN(eFuse)': lambda d: vdiff(d, '+24V', 'RTN'),
    'IN-OUT(eFuse)': lambda d: vdiff(d, 'VBUS', '+24V'),
    'V(5V)': lambda d: V(d, '5V'),
    'PWR_BREAK (mV)': lambda d: 1e3 * V(d, 'PWR_BREAK'),
    'I(D9)': lambda d: cur(d, 'i(@dd9[id])'),
    'I(F4)': lambda d: cur(d, 'i(v.xf4.vs)'),
    'I(D1)': lambda d: cur(d, 'i(@d.xd1.d1[id])'),
    'V(DATA)': lambda d: V(d, 'DATA'),
    'Vds(Q6)': lambda d: V(d, 'N_R24_1'),
    'I(Q6)': lambda d: cur(d, 'i(@mq6[id])'),
    'V(OUT1)': lambda d: V(d, 'N_Q1_5'),
    'V(24V terminal)': lambda d: V(d, '24V_CONN'),
}
PLOTS = {
    'S1': [('Bus input', ['V(24V terminal)', 'V(VBUS)', 'V(+24V rail)'], 'V'), ('eFuse pin stress', ['IN-OUT(eFuse)', 'OUT-RTN(eFuse)', 'UVLO-RTN(eFuse)'], 'V'), ('TVS D1', ['I(D1)'], 'A')],
    'S2': [('DATA', ['V(DATA)', 'Vds(Q6)'], 'V'), ('Transmit FET', ['I(Q6)'], 'A')],
    'E1': [('Pins', ['V(DATA)', 'Vds(Q6)', 'V(5V)'], 'V')],
    'M2': [('Transmit FET', ['I(Q6)'], 'A'), ('Drain', ['Vds(Q6)'], 'V')],
    'P1': [('Input', ['V(24V terminal)', 'V(VBUS)', 'V(+24V rail)', 'V(5V)'], 'V'), ('TVS D1 / fuse F4', ['I(D1)', 'I(F4)'], 'A')],
}

def out_tests():
    t = []; S = SIG; me = sys.modules[__name__]
    for c in ('typ', 'low', 'high'):
        t.append(dict(id='H1_short_actuator_terminals_%s' % c, kind='normal', group='H1', cfg=dict(LOAD_ON, corner=c),
                      event=lambda T: short('+24V', 'N_Q1_5', T0),
                      desc='Hard short across actuator 1 at the terminals (rail + to OUT1), channels 1-4 on, FET %s' % c,
                      tstop=T0 + 1.5e-3, tstep=5e-9, maxstep=2e-6, window=W(-5e-6, 1.4e-3), t0=T0, signals=S,
                      plot=[('Currents', ['I(Q1)', 'I(eFuse)', 'I(D9)'], 'A'), ('Break comparator input', ['PWR_BREAK (mV)'], 'mV'),
                            ('Q1 gate and drain, rail', ['Vgs(Q1)', 'Vds(Q1)', 'V(+24V rail)'], 'V')] if c == 'typ' else None,
                      xlim=(T0 - 2e-6, T0 + 20e-6)))
    for vth, nm in ((0.141, 'refmin'), (0.235, 'refmax')):
        t.append(dict(id='H1_short_actuator_terminals_%s' % nm, kind='normal', group='H1', cfg=LOAD_ON, vth=vth,
                      event=lambda T: short('+24V', 'N_Q1_5', T0),
                      desc='Hard short across actuator 1, COMP2 internal reference at its %s (%.0f mV)' % ('minimum' if nm == 'refmin' else 'maximum', vth * 1e3),
                      tstop=T0 + 1.5e-3, tstep=5e-9, maxstep=2e-6, window=W(-5e-6, 1.4e-3), t0=T0, signals=S))
    t.append(dict(id='H1_short_actuator_farend_typ', kind='normal', group='H1', cfg=LOAD_ON, event=lambda T: short('act1p', 'act1n', T0),
                  desc='Hard short at the far end of 5 m of actuator cable, channels 1-4 on', tstop=T0 + 1.5e-3, tstep=5e-9,
                  maxstep=2e-6, window=W(-5e-6, 1.4e-3), t0=T0, signals=S))
    for c in ('typ', 'low', 'high'):
        t.append(dict(id='H2_short_break_dead_%s' % c, kind='normal', group='H2', brk_dead=True, cfg=dict(LOAD_ON, corner=c),
                      event=lambda T: short('+24V', 'N_Q1_5', T0),
                      desc='Double fault: hard short across actuator 1 with COMP2/ISR dead (gates stay on); eFuse only, FET %s' % c,
                      tstop=T0 + 6e-3, tstep=10e-9, maxstep=2e-6, window=W(-5e-6, 5.8e-3), t0=T0, signals=S,
                      plot=[('Currents', ['I(Q1)', 'I(eFuse)'], 'A'), ('Rail', ['V(+24V rail)', 'V(VBUS)'], 'V')] if c == 'typ' else None,
                      xlim=(T0 - 10e-6, T0 + 5.5e-3)))
    for l, r, nm, what in ((20e-9, 0.01, 'dead_short', 'a dead short at the terminal (20 nH)'), (0.3e-6, 0.02, '30cm', '30 cm of wire'),
                           (1e-6, 0.03, '1m', '1 m of wire')):
        for dio in (('SS56', 'MAX') if nm in ('30cm', '1m') else ('SS56',)):
            t.append(dict(id='H3_rail_to_0V_%s%s' % (nm, '_D9max' if dio == 'MAX' else ''), kind='normal', group='H3',
                          cfg=dict(LOAD_ON, value_override={'D9': 'SS56MAX'}) if dio == 'MAX' else LOAD_ON,
                          event=lambda T, l=l, r=r: short('+24V', 'GND', T0, r=r, l=l),
                          desc='Actuator + terminal (eFuse output rail) shorted to bus 0 V through %s%s' % (what, ', D9 at its maximum forward voltage' if dio == 'MAX' else ''),
                          tstop=T0 + 6e-3, tstep=10e-9, maxstep=2e-6, window=W(-5e-6, 5.8e-3), t0=T0, signals=S,
                          plot=[('Currents', ['I(eFuse)', 'I(D9)'], 'A'), ('Rail', ['V(+24V rail)'], 'V')] if (nm == '1m' and dio == 'SS56') else None,
                          xlim=(T0 - 2e-6, T0 + 60e-6)))
    t.append(dict(id='H1_short_actuator_farend_D9max', kind='normal', group='H1', cfg=dict(LOAD_ON, value_override={'D9': 'SS56MAX'}),
                  event=lambda T: short('act1p', 'act1n', T0),
                  desc='Hard short at the far end of 5 m of actuator cable, channels 1-4 on, D9 at its maximum forward voltage', tstop=T0 + 1.5e-3, tstep=5e-9,
                  maxstep=2e-6, window=W(-5e-6, 1.4e-3), t0=T0, signals=S))
    t.append(dict(id='H4_out1_to_0V', kind='normal', group='H3', cfg=LOAD_OFF, event=lambda T: short('N_Q1_5', 'GND', T0),
                  desc='OUT1 shorted to bus 0 V (FET bypassed): actuator 1 runs', tstop=T0 + 2e-3, tstep=10e-9, maxstep=5e-6,
                  window=W(-5e-6, 1.9e-3), t0=T0, signals=S))
    for cab, nm in ((1.0, '1m'), (40.0, '40m')):
        t.append(dict(id='H5_out1_to_bus24V_%s' % nm, kind='normal', group='H3', cfg=LOAD_ON, cable=cab,
                      event=lambda T: short('N_Q1_5', '24V_CONN', T0),
                      desc='OUT1 shorted to the bus 24 V terminal (bypasses the eFuse), channel on, %s bus cable, stiff supply' % nm,
                      tstop=T0 + 1e-3, tstep=5e-9, maxstep=1e-6, window=W(-5e-6, 0.9e-3), t0=T0, signals=S,
                      plot=[('Currents', ['I(Q1)'], 'A'), ('Q1 gate and drain', ['Vgs(Q1)', 'Vds(Q1)'], 'V'), ('Break comparator input', ['PWR_BREAK (mV)'], 'mV')] if nm == '1m' else None,
                      xlim=(T0 - 2e-6, T0 + 30e-6)))
    for pol in (+1, -1):
        for on in (True, False):
            t.append(dict(id='S3_actuator_surge_%s500V_%s' % ('+' if pol > 0 else '-', 'on' if on else 'off'), kind='normal', group='S3',
                          cfg=dict(LOAD_ON if on else LOAD_OFF, tvs='PES'),
                          event=lambda T, pol=pol: surge('N_Q1_5', 'GND', 500 * pol, T0, coupling='42ohm', name='OS'),
                          desc='Surge %+d V / 42 ohm on actuator wire OUT1 to 0 V, channel %s' % (500 * pol, 'on' if on else 'off'),
                          tstop=T0 + 300e-6, tstep=5e-9, maxstep=0.5e-6, window=W(-1e-6, 290e-6), t0=T0, signals=S,
                          plot=[('Output', ['V(OUT1)', 'V(+24V rail)'], 'V'), ('FET', ['I(Q1)'], 'A')] if (pol > 0 and not on) else None,
                          xlim=(T0 - 2e-6, T0 + 100e-6)))
    for node, nm in (('N_Q1_5', 'OUT1'), ('+24V', 'ACTplus')):
        for kv in (8, -8, 4, -4):
            t.append(common.esd_test(me, node, nm, kv, S, [('Pins', ['V(OUT1)', 'Vgs(Q1)', 'V(+24V rail)'], 'V')] if (kv == 8 and nm == 'OUT1') else None))
    # ESD into an output with the source-path inductance of the layout (Q1 sits at the far end of the GNDPWR plane,
    # estimated 5...10 nH), with and without a 10 nF capacitor from the output pin to GND at the terminal block
    for ls in (5e-9, 10e-9):
        for fix in (False,):
            for kv in (4, -4, 8, -8):
                T = common.esd_test(me, 'N_Q1_5', 'OUT1', kv, S, None, cfg=dict(LOAD_OFF))
                T['id'] = 'E1_esd_OUT1_%+dkV_Ls%dnH%s' % (kv, round(ls * 1e9), '_10nF' if fix else '')
                T['desc'] = 'ESD %+d kV contact into OUT1, channel off, Q1 source path %d nH (layout estimate)' % (kv, round(ls * 1e9))
                T['cfg'] = dict(T['cfg'], src_l={'Q1': ls})
                if fix:
                    ev = T['event']
                    T['event'] = lambda TT, ev=ev: ev(TT) + ['Cfix N_Q1_5 0 10n']
                if kv == 8 and ls == 10e-9:
                    T['plot'] = [('Q1', ['Vgs(Q1)', 'Vds(Q1)'], 'V')]
                    T['xlim'] = (T0 - 5e-9, T0 + 200e-9)
                t.append(T)
    return t

def switching_tests():
    """Normal switching: four cold actuators (0.3 A each, the firmware budget is 1.5 A) switched on and, 3 ms later, off.
    Firmware rule: outputs are switched on one at a time, at least 100 us apart, because each FET discharges its
    100 nF output capacitor (C25...C32) through the shunt at turn-on. The 'together' run shows why."""
    import numpy as np
    t = []
    def m(d):
        tt = d['time']; w = tt >= T0 - 1e-6
        ish = np.abs(cur(d, 'i(@mq1[id])') + cur(d, 'i(@mq2[id])') + cur(d, 'i(@mq3[id])') + cur(d, 'i(@mq4[id])'))[w]
        e1 = np.trapezoid(np.clip(vdiff(d, 'N_Q1_5', 'GNDPWR') * cur(d, 'i(@mq1[id])'), 0, None)[w], tt[w])
        return {'Break latch tripped (1 = all outputs off)': float(V(d, 'brk')[w].max() > 0.5),
                'PWR_BREAK peak (mV, trip 141...235 mV)': float(1e3 * V(d, 'PWR_BREAK')[w].max()),
                'Shunt current peak, four FETs (A)': float(ish.max()),
                'eFuse current peak (A, limit 2.14 A)': float(np.abs(cur(d, 'i(v.xu7.vs)'))[w].max()),
                'Q1 energy per on/off cycle (mJ)': float(e1 * 1e3)}
    lim = {'Break latch tripped (1 = all outputs off)': ('U8', 'PY32F002B COMP2', 0.5, '', 'a trip switches every output off'),
           'PWR_BREAK peak (mV, trip 141...235 mV)': ('U8', 'PY32F002B COMP2', 141.0, 'mV', 'lowest trip threshold (internal 2/16 x 1.5 V, -25 %)')}
    for mode, gap in (('staggered', 100e-6), ('together', 0.0)):
        exprs = {CH[c][0]: '((time > %g) && (time < %g) && (V(brk)<0.5)) ? 5 : 0' % (T0 + i * gap, T0 + 3e-3 + i * gap) for i, c in enumerate((1, 2, 3, 4))}
        for corner in ('typ', 'low', 'high'):
            t.append(dict(id='N1_switch_4ch_%s_%s' % (mode, corner), kind='normal', group='N',
                          cfg=dict(LOAD_OFF, corner=corner, mcu=dict(MCU, **exprs)), event=lambda T: [],
                          desc='Normal switching: channels 1-4 (cold actuators) switched on %s, off 3 ms later, FET %s corner%s' % (
                              'one at a time 100 us apart (firmware rule)' if mode == 'staggered' else 'at the same instant',
                              corner, '' if mode == 'staggered' else ' (not allowed by the firmware rule; shown for reference)'),
                          tstop=T0 + 6.5e-3, tstep=10e-9, maxstep=0.5e-6, window=W(-5e-6, 6.4e-3), t0=T0, signals=SIG, measure=m,
                          limits=lim if mode == 'staggered' else {},
                          plot=[('Q1', ['I(Q1)'], 'A'), ('Break comparator input', ['PWR_BREAK (mV)'], 'mV'), ('Q1 drain and gate', ['Vds(Q1)', 'Vgs(Q1)'], 'V')] if corner == 'typ' else None,
                          xlim=(T0 - 10e-6, T0 + 500e-6)))
    return t

def burst_pwl(v, starts, t1=3.291e-9, t2=55.61e-9):
    """IEC 61000-4-4 5/50 ns pulse (open circuit), double exponential fitted to 5 ns rise / 50 ns width."""
    import numpy as np
    k = 1.0 / 0.78754
    tt = np.concatenate([np.arange(0, 20e-9, 0.25e-9), np.arange(20e-9, 100e-9, 1e-9), np.arange(100e-9, 500e-9, 5e-9)])
    pts = []
    for s in starts:
        pts.append((s - 1e-12, 0.0))
        for x in tt:
            pts.append((s + x, v * k * (np.exp(-x / t2) - np.exp(-x / t1))))
        pts.append((s + 501e-9, 0.0))
    return 'PWL(0 0 ' + ' '.join('%.12g %.6g' % p_ for p_ in pts) + ')'

def burst_tests():
    """Burst (EFT), IEC 61000-4-4 with a capacitive coupling clamp on one actuator cable, 5 kHz (two pulses 200 us
    apart). The 1 m bus cable has a capacitance at each DATA end. The controller adds an estimated 100 pF on DATA.
    The board (20 pF to earth) is connected to the supply, whose return is earthed or coupled through 2 nF plus
    lead parasitics. Clamp coupling 100 pF, split over both wires,
    applied at the board end of the cable. Q1 and Q5 with 5 nH source path (layout estimate)."""
    import numpy as np
    burst_start = 20e-3  # EFT bench starts after the eFuse soft start and cable charging.
    t = []; S = SIG
    def meas_for(ch_on, ch_off):
        def m(d):
            tt = d['time']; w = tt >= burst_start - 1e-6
            g_on = vdiff(d, CH[ch_on][2], 'LSQ%d' % ch_on)[w]; g_off = vdiff(d, CH[ch_off][2], 'LSQ%d' % ch_off)[w]   # at the die
            dt = np.diff(tt[w])
            t_on_low = float(np.sum(dt[(g_on < 2.4)[:-1]]))      # on output below VGS(th) max
            t_off_high = float(np.sum(dt[(g_off > 1.4)[:-1]]))   # off output above VGS(th) min
            return {'Break latch tripped (1 = all outputs off)': float(V(d, 'brk')[w].max() > 0.5),
                    'Output state disturbed, longest (us)': max(t_on_low, t_off_high) * 1e6,
                    'On-channel Vgs minimum (V)': float(g_on.min()),
                    'Off-channel Vgs maximum (V)': float(g_off.max()),
                    'Off-channel drain current peak (A)': float(np.abs(cur(d, 'i(@mq%d[id])' % ch_off)[w]).max()),
                    'RX minimum (V, bus idle high; VIL 1.5 V)': float(V(d, 'RX')[w].min()),
                    'VDD minimum (V)': float(V(d, '5V')[w].min())}
        return m
    lim = {'Break latch tripped (1 = all outputs off)': ('U8', 'PY32F002B COMP2', 0.5, '', 'any trip switches every output off'),
           'Output state disturbed, longest (us)': ('Q1/Q5', 'AON7264E', 1.0, 'us', 'time an on output spends below VGS(th) max 2.4 V or an off output above VGS(th) min 1.4 V; nanosecond blips do not change the actuator state')}
    for kv in (0.5, -0.5, 1.0, -1.0):
        for ch_inj, state in ((1, 'on'), (5, 'off')):
            for fix in (False,):
                earth_path = [f'Lbret {SUPPLY_RETURN} bret 1u']
                returns = [('earthed', earth_path + ['Rbret bret PE 1'])]
                if abs(kv) == 1.0:
                    returns.append(('2nF', earth_path + ['Cbret bret PE 2n', 'Rbretd bret PE 10k']))
                for ret in returns:
                    drain = CH[ch_inj][1]
                    def ev(T, kv=kv, drain=drain, fix=fix, ret=ret):
                        L = ['* burst generator, 50 ohm, coupling clamp 100 pF on both wires of the actuator cable',
                             'Vburst bgen PE %s' % burst_pwl(1000 * kv, (burst_start, burst_start + 200e-6)), 'Rburst bgen bcl 50',
                             'Cbcl1 bcl %s 50p' % net(drain), 'Cbcl2 bcl %s 50p' % net('+24V'),
                             'Cbrdpe 0 PE 20p', 'Rpe PE 0 1G',
                             f'CPadEFT datac {SUPPLY_RETURN} 100p', f'CPElead {SUPPLY_RETURN} PE 3p'] + ret[1]
                        if fix:
                            L += ['Cfix1 N_Q1_5 0 10n', 'Cfix5 N_Q5_5 0 10n']
                        return L
                    t.append(dict(id='B1_burst_%+gkV_ch%d_%s%s%s' % (kv, ch_inj, state, '_10nF' if fix else '', '' if ret[0] == 'earthed' else '_supply2nF'),
                                  kind='normal', group='B1', cfg=dict(LOAD_ON, efuse_state=None, src_l={'Q1': 5e-9, 'Q5': 5e-9}), event=ev,
                                  ics_drop_above=0.0, split_data_cap=True, solver_options={'klu': True},
                                  desc='Burst %+g kV on the actuator cable of channel %d (output %s)%s, bus supply %s' % (
                                      kv, ch_inj, state, ', 10 nF OUTn to GND' if fix else '', '0 V earthed' if ret[0] == 'earthed' else '2 nF to earth'),
                                  tstop=burst_start + 260e-6, tstep=0.25e-9, maxstep=1e-6,
                                  window=(burst_start - 1e-6, burst_start + 255e-6), t0=burst_start, signals=S,
                                  measure=meas_for(1, 5), limits=lim,
                                  plot=[('Q1 (on) and Q5 (off)', ['Vgs(Q1)', 'Vds(Q1)'], 'V'), ('Break comparator input', ['PWR_BREAK (mV)'], 'mV')] if (kv == 1.0 and ch_inj == 1 and not fix and ret[0] == 'earthed') else None,
                                  xlim=(burst_start - 20e-9, burst_start + 1e-6)))
    return t

TESTS = out_tests() + switching_tests() + common.common_tests(sys.modules[__name__], SIG, PLOTS) + burst_tests()

# Let the powered rails and cable find their DC operating point before this strike.
# Forcing 24 V and DATA initial voltages here can stall the transient at startup.
next(test for test in TESTS if test['id'] == 'E1_esd_DATA_-4kV')['ics_drop_above'] = 15.0
