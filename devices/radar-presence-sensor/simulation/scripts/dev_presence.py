"""radar-presence-sensor (24 GHz radar HLK-LD2410S, ambient light sensor BH1730FVC, PY32F003 at 3.3 V) - test definitions.

Board-specific parts modelled here (flat netlist lines, so every clamp current can be probed):
  U1 HLK-LD2410S   radar module on the 3.3 V rail: clamp diodes on OT1/RX/OT2, idle current plus transmit bursts
                   (118 mA for 0.75 ms, 0.5...8 Hz, from the hardware reference; the module datasheet gives only
                   averages: 45...446 uA by refresh rate, 0.6 mA max)
  U2 BH1730FVC     light sensor: SDA, SCL and INT are rated to 7 V (no diode to VCC), so only the clamps to 0 V are
                   modelled; supply current 150 uA measuring / 0.85 uA asleep
  U7 MST5633BTE    3.3 V LDO, behavioral PI loop with a 10 us nominal model coefficient and 3 / 30 us sensitivity cases
  U3 PY32F003      shared PY32 model (clamp diodes on every I/O, driven pins through 40 ohm), running from 2.0 V;
                   TX_OFF is open-drain as in the firmware (released while transmitting, low = fast turn-off)
Ratings and sources: see IC_LIMITS below.
"""
import sys, os, math
import numpy as np
from bench import SUPPLY_RETURN, surge, short, pullup20mA, esd, cable3, supply
from dd import V, vdiff, cur, net, ename, integ
import common
from common import T0, W

DEV = 'radar-presence-sensor'
TITLE = 'Presence sensor (24 GHz radar, ambient light)'
TERM = dict(v24='24V_CONN', gnd='GND', data='DATA')
RAILS24 = ['VBUS', '24V_CONN']
PTC_MIN, PTC_MAX = 3.8, 30.0
GROUPS = {'H1': 'DATA shorted to 0 V', 'N': 'Normal operation: power-up, supply sag, radar bursts, transmitter edges'}
IC_PREFIXES = ('U1 ', 'U2 ')
VDD_NET = '3.3V'
LDO_VIN_MIN = 5.0
LDO_TAU_NOMINAL = 10e-6
LDO_VIN_CHECK = 'LDO input minimum during the radar bursts'
REPORT_INTRO = (
    'The MST5633BTE loop uses a 10 µs nominal model coefficient and 3 µs and 30 µs sensitivity cases. '
    'Milestone publishes typical 0–90 mA load-step plots at 5 V input. The plots give approximate excursions of '
    '−220 mV and +180 mV, with different recovery shapes and timescales. The model approximates their amplitude '
    'and does not reproduce their timing. During a radar burst, U7 input is checked separately against its 5 V '
    'operating minimum. Rail results below that input voltage are extrapolations.'
)

# PY32F003 (U3) pins: 19 TX_INV (push-pull), 20 TX_OFF (open-drain), 8 LED, 1 RADAR_RX (USART1 TX, idles high).
# Not listed: inputs (Hi-Z): 2 RADAR_TX, 3 RADAR_IO, 4 RX, 13/14 I2C (open-drain, released here), 16/17 crystal, 18 NRST.
MCU = {'19': '0', '20': 'OD:1', '8': '0', '1': '3.3'}

# 3.3 V loads (mA): PY32F003 run at 16 MHz from the HSE crystal: 1.1 mA (HSI 16 MHz, flash on, Table 5-7) plus about
# 0.6 mA for the crystal oscillator (Table 5-12) = 1.7 mA typical; 2.5 mA allowed for peripherals and temperature.
# Radar idle (between bursts): 0.12 mA typical, 0.6 mA (datasheet maximum average). BH1730: 0.15 mA while measuring.
LOAD_TYP = dict(mcu_rload=3.3 / 1.7e-3, radar_idle=0.12e-3, bh=0.0)
LOAD_MAX = dict(mcu_rload=3.3 / 2.5e-3, radar_idle=0.6e-3, bh=0.15e-3, led_on=True)
BASE = dict(corner='typ', tvs='TYP', ptc=6.0, mcu=MCU, mcu_vrun=2.0, ldo=dict(tau=LDO_TAU_NOMINAL), **LOAD_MAX)
LOAD_ON = dict(LOAD_MAX, mcu=dict(MCU))
LOAD_OFF = dict(LOAD_TYP, mcu=dict(MCU), led_on=False)
ICS = {'VBUS': 24, '24V_CONN': 24, 'DATA': 23.6}

BURST_A, BURST_T = 0.118, 0.75e-3

def tx_cfg(tx):
    """Firmware (bus.cpp of the LED drivers / contact relay): transmit = TX_INV high and TX_OFF released;
    release = TX_INV low and TX_OFF low (open-drain)."""
    if isinstance(tx, str):
        return {'mcu': {'19': '(%s) ? 3.3 : 0' % tx, '20': 'OD:!(%s)' % tx}}
    return {'mcu': {'19': '3.3' if tx else '0', '20': 'OD:0' if tx else 'OD:1'}}

def pullup(n24, ndata, ref0=None):
    return pullup20mA(n24, ndata)

# ------------------------------------------------------------------ board-specific IC models
def clamps(ref, pins, vdd, vss, cap=5e-12, high=True):
    L = []
    for num_, n in pins:
        nn = net(n)
        if high:
            L.append('%s %s %s DCLAMP' % (ename('D', '%s_P%sH' % (ref, num_)), nn, net(vdd)))
        L.append('%s %s %s DCLAMP' % (ename('D', '%s_P%sL' % (ref, num_)), net(vss), nn))
        L.append('%s %s %s %g' % (ename('C', '%s_P%s' % (ref, num_)), nn, net(vss), cap))
    return L

def burst_expr(bursts, tr=10e-6):
    """Sum of trapezoid current pulses: [(t_start, duration, amplitude)]."""
    if not bursts:
        return '0'
    terms = ['%g*min(1,max(0,(time-%g)/%g))*min(1,max(0,(%g-time)/%g))' % (a, t, tr, t + w, tr) for t, w, a in bursts]
    return '+'.join(terms)

CLAMPED = {}
_COMPS = {}

def get_comps():
    if not _COMPS:
        import kisch
        root = os.environ.get('DD_SCH', '/mnt/user-data/uploads/github/devices')
        _COMPS.update(kisch.load(os.path.join(root, DEV, DEV + '.kicad_sch')))
    return _COMPS

def extras(T, cfg):
    comps = get_comps()
    L = ['* ---- presence sensor ICs (dev_presence.py)']
    # U1 HLK-LD2410S: 1 3V3, 2 GND, 3 OT1 (UART TX), 4 RX (UART RX), 5 OT2 (occupancy output)
    p = comps['U1']['pins']
    io = [(k, p[k]) for k in ('3', '4', '5')]
    L += clamps('U1', io, p['1'], p['2'])
    supply_f = 'min(1, max(0, (V(%s,%s)-2.0)/0.5))' % (net(p['1']), net(p['2']))
    L.append('%s %s %s I=(%g + %s)*%s' % (ename('B', 'U1ld'), net(p['1']), net(p['2']), cfg.get('radar_idle', 0.12e-3),
                                          burst_expr(cfg.get('bursts', [])), supply_f))
    CLAMPED['U1'] = [k for k, _ in io]
    # U2 BH1730FVC: 1 VCC, 2 INT, 3 GND, 4 SDA, 5 DVI (3.3 V), 6 SCL, 7 EP (0 V)
    p = comps['U2']['pins']
    io = [(k, p[k]) for k in ('2', '4', '6')]
    L += clamps('U2', io, p['1'], p['3'], high=False)
    L.append('%s %s %s I=%g*min(1, max(0, (V(%s,%s)-1.5)/1.0))' % (ename('B', 'U2ld'), net(p['1']), net(p['3']),
                                                                   max(cfg.get('bh', 0.0), 0.85e-6), net(p['1']), net(p['3'])))
    CLAMPED['U2'] = [k for k, _ in io]
    # The shared PY32 model drives its outputs from ideal sources referenced to VSS; draw the sourced current from the
    # 3.3 V rail as well, so the LED, transmitter gate and radar RX line load the supply as on the board.
    pm = comps['U3']['pins']; vdd = net(pm['9'])
    for num_ in sorted(cfg.get('mcu', {}), key=int):
        if str(cfg['mcu'][num_]).startswith('OD:'):
            continue
        L.append('BU3_vdd%s %s 0 I=(V(%s)>%g) ? max(0, V(nU3_d%s, %s)/40) : 0' % (num_, vdd, vdd, cfg.get('mcu_vrun', 2.0),
                                                                              num_, net(pm[num_])))
    if cfg.get('led_on'):
        L.append('RLEDload %s 0 4.85k' % vdd)   # LED4 on: about 0.68 mA from the 3.3 V rail (pin 8 kept static)
    return L

def loads(T, cfg):
    return []

def bench(T, cfg):
    return common.bench(sys.modules[__name__], T, cfg)

# ------------------------------------------------------------------ ratings of the board-specific ICs
IC_LIMITS = {
    'U1': dict(part='HLK-LD2410S', vdd_max=3.6, vdd_min=3.0, i_dc=0.005, hbm=2000,
               src='HLK-LD2410S user manual V1.2: supply 3.0...3.6 V (operating; no absolute maximum ratings are published), '
                   'pins 0...3.3 V; pin current and ESD ratings not published: 5 mA and 2 kV HBM assumed (estimate)'),
    'U2': dict(part='BH1730FVC', vdd_max=4.5, i_dc=0.007, hbm=2000,
               src='ROHM BH1730FVC datasheet: VCC abs max 4.5 V, SDA/SCL/INT/DVI -0.3...7 V, SDA/INT sink 7 mA; '
                   'ESD rating not published: 2 kV HBM assumed (estimate)'),
}

def clamp_current(d, ref, nums):
    t = d['time']
    worst_peak, worst_dc = 0.0, 0.0
    for n in nums:
        for side in 'HL':
            key = 'i(@%s[id])' % ename('D', '%s_P%s%s' % (ref, n, side)).lower()
            if key not in d:
                continue
            i = np.clip(d[key], 0, None)
            if len(t) > 3 and t[-1] - t[0] > 200e-9:
                tg = np.arange(t[0], t[-1], 5e-9)
                pk = float(np.convolve(np.interp(tg, t, i), np.ones(20) / 20, mode='valid').max())
                if t[-1] - t[0] > 20e-6:
                    tg2 = np.arange(t[0], t[-1], 100e-9)
                    dc = float(np.convolve(np.interp(tg2, t, i), np.ones(100) / 100, mode='valid').max())
                else:
                    dc = None
            else:
                pk = dc = float(i.max())
            worst_peak = max(worst_peak, pk)
            if dc is not None:
                worst_dc = max(worst_dc, dc)
    return worst_peak, worst_dc

def ic_measure(d, T):
    out = {}; win = T.get('window')
    if win:
        m = (d['time'] >= win[0]) & (d['time'] <= win[1])
        d = {k: v[m] for k, v in d.items()}
    vdd = V(d, VDD_NET)
    for ref, lim in IC_LIMITS.items():
        out['%s VDD max' % ref] = float(vdd.max())
        pk, dc = clamp_current(d, ref, CLAMPED.get(ref, []))
        out['%s pin clamp current, ESD-scale peak (100 ns average)' % ref] = pk
        if d['time'][-1] - d['time'][0] > 20e-6:
            out['%s pin clamp current, 10 us average' % ref] = dc
    return out

def ic_limits():
    L = {}
    for ref, lim in IC_LIMITS.items():
        L['%s VDD max' % ref] = (ref, lim['part'], lim['vdd_max'], 'V', lim['src'])
        L['%s pin clamp current, ESD-scale peak (100 ns average)' % ref] = (
            ref, lim['part'], lim['hbm'] / 1500.0, 'A',
            'limit = peak current of its %g V human-body-model rating (estimate); %s' % (lim['hbm'], lim['src']))
        L['%s pin clamp current, 10 us average' % ref] = (ref, lim['part'], lim['i_dc'], 'A', lim['src'])
    return L

# ------------------------------------------------------------------ signals and plots
SIG = {
    'V(VBUS)': lambda d: V(d, 'VBUS'),
    'V(LDO in)': lambda d: V(d, 'N_C12_1'),
    'V(3.3V)': lambda d: V(d, '3.3V'),
    'I(D9)': lambda d: cur(d, 'i(@d.xd9.d1[id])'),
    'I(F2)': lambda d: cur(d, 'i(v.xf2.vs)'),
    'V(DATA)': lambda d: V(d, 'DATA'),
    'Vds(Q7)': lambda d: V(d, 'N_C22_2'),
    'Vgs(Q7)': lambda d: V(d, 'N_R33_2'),
    'I(Q7)': lambda d: cur(d, 'i(@mq7[id])'),
    'V(RX pin)': lambda d: V(d, 'RX'),
    'V(TX_INV)': lambda d: V(d, 'TX_INV'),
    'V(24V terminal)': lambda d: V(d, '24V_CONN'),
}
PLOTS = {
    'S1': [('Bus input', ['V(24V terminal)', 'V(VBUS)'], 'V'), ('TVS D9', ['I(D9)'], 'A')],
    'S2': [('DATA', ['V(DATA)', 'Vds(Q7)'], 'V'), ('Transmit FET', ['I(Q7)'], 'A')],
    'E1': [('Pins', ['V(DATA)', 'Vds(Q7)', 'V(3.3V)'], 'V')],
    'M2': [('Transmit FET', ['I(Q7)'], 'A'), ('Drain and gate', ['Vds(Q7)', 'Vgs(Q7)'], 'V')],
    'P1': [('Input', ['V(24V terminal)', 'V(VBUS)', 'V(LDO in)', 'V(3.3V)'], 'V'), ('TVS D9 / fuse F2', ['I(D9)', 'I(F2)'], 'A')],
}

# ------------------------------------------------------------------ 3.3 V rail measurements
def rail_ramp(d, T):
    t = d['time']; v = V(d, '3.3V'); vb = V(d, 'VBUS')
    t_on = t[np.argmax(vb > 1.0)] if (vb > 1.0).any() else t[0]
    up = v >= 3.0
    t_up = float(t[np.argmax(up)] - t_on) * 1e3 if up.any() else float('nan')
    return {'3.3 V max': float(v.max()), 'Time from bus power-on to 3.3 V >= 3.0 V (ms)': t_up}

RAMP_LIMITS = {
    '3.3 V max': ('3.3V rail', 'HLK-LD2410S', 3.6, 'V', 'limit: 3.6 V maximum supply of the radar module (operating range 3.0...3.6 V)'),
}

def with_ic(T, extra_measure=None, extra_limits=None):
    T = dict(T)
    def m(d, T=T, f=extra_measure):
        out = ic_measure(d, T)
        if f:
            out.update(f(d, T))
        return out
    T['measure'] = m
    lim = ic_limits(); lim.update(extra_limits or {}); lim.update(T.get('limits') or {})
    T['limits'] = lim
    if T.get('kind') == 'custom' and 'event' not in T:
        T['event'] = custom_bench
    return T

def bus_pwl(pwl, name='SUPR'):
    """Bus supply following a PWL waveform (bus controller output), 1 m of cable, 20 mA DATA pull-up."""
    return ([f'V{name} sup24 {SUPPLY_RETURN} PWL({pwl})'] +
            cable3('sup24', SUPPLY_RETURN, 'datac', TERM['v24'], TERM['gnd'], TERM['data'], 1.0) + pullup20mA('sup24', 'datac'))

def custom_bench(T):
    if T.get('tx_bench'):
        return tx_bench(T)
    return bus_pwl(T['pwl'])

def sag_measure(d, T):
    t = d['time']; vb = vdiff(d, 'sup24', SUPPLY_RETURN); v3 = V(d, '3.3V')
    m = t > T['sag_from']
    below = m & (v3 < 3.234)
    vdrop = float(vb[below][0]) if below.any() else float(vb[m].min())
    b30 = m & (v3 < 3.0)
    v30 = float(vb[b30][0]) if b30.any() else float(vb[m].min())
    return {'Lowest bus voltage with 3.3 V regulated (>= 3.234 V)': vdrop, 'Lowest bus voltage with 3.3 V >= 3.0 V': v30}

def burst_measure(d, T):
    t = d['time']; v3 = V(d, '3.3V'); vin = SIG['V(LDO in)'](d)
    a, b = T['burst_win']; m = (t >= a) & (t <= b)
    return {'3.3 V dip below 3.3 V during the radar bursts': 3.3 - float(v3[m].min()), '3.3 V maximum after the radar bursts': float(v3[m].max()),
            LDO_VIN_CHECK: float(vin[m].min()),
            'LDO input before the first burst': float(np.interp(a, t, vin)),
            'LDO input time below 5 V (µs)': 1e6 * integ(t[m], (vin[m] < LDO_VIN_MIN).astype(float))}

BURST_LIMITS = {
    LDO_VIN_CHECK: ('U7', 'MST5633BTE', LDO_VIN_MIN, 'V',
        'Milestone MST56XXB p. 4 lists 5–60 V operating VIN. This is a regulation range check; '
        'the simulated rail below 5 V input is an extrapolation', 'min'),
    '3.3 V dip below 3.3 V during the radar bursts': ('3.3V rail', 'HLK-LD2410S', 0.3, 'V',
        'limit: the radar module needs at least 3.0 V, i.e. a dip of at most 0.3 V below the nominal 3.3 V'),
    '3.3 V maximum after the radar bursts': ('3.3V rail', 'HLK-LD2410S', 3.6, 'V',
        'limit: 3.6 V maximum supply of the radar module; the LDO cannot sink current, so the rail overshoots when a burst ends'),
}

# ------------------------------------------------------------------ transmitter edge bench
def tx_bench(T):
    """24 V bus supply, controller pull-up (20 mA source) and a lumped cable capacitance on DATA; the device sends one
    0 bit (100 us) starting at T0."""
    L = supply('sup24', SUPPLY_RETURN, v=24.0)
    L += cable3('sup24', SUPPLY_RETURN, None, TERM['v24'], TERM['gnd'], None, 1.0)
    L += pullup20mA('sup24', 'datac') + ['RDT datac %s 0.2' % net(TERM['data']), 'CCAB %s 0 %g' % (net(TERM['data']), T['cload'])]
    return L

def tx_measure(d, T):
    t = d['time']; v = V(d, 'DATA'); rx = V(d, 'RX')
    hi, lo = 0.9 * 23.6, 0.1 * 23.6
    def cross(sig, level, after, falling):
        m = t > after
        idx = np.nonzero(m & ((sig < level) if falling else (sig > level)))[0]
        return float(t[idx[0]]) if len(idx) else float('nan')
    tf1 = cross(v, hi, T0, True); tf2 = cross(v, lo, T0, True)
    trel = T0 + 100e-6
    tr1 = cross(v, lo, trel, False); tr2 = cross(v, hi, trel, False)
    d_fall = cross(v, 8.3, T0, True) - T0; d_rise = cross(v, 8.3, trel, False) - trel
    rx_f = cross(rx, 1.65, T0, True) - T0; rx_r = cross(rx, 1.65, trel, False) - trel
    vlow = float(np.interp(T0 + 90e-6, t, v))
    return {'DATA fall time 90 -> 10 % (us)': (tf2 - tf1) * 1e6, 'DATA rise time 10 -> 90 % (us)': (tr2 - tr1) * 1e6,
            'Delay TX_INV high -> DATA below 8.3 V (us)': d_fall * 1e6, 'Delay TX release -> DATA above 8.3 V (us)': d_rise * 1e6,
            'Delay TX_INV high -> RX pin below VDD/2 (us)': rx_f * 1e6, 'Delay TX release -> RX pin above VDD/2 (us)': rx_r * 1e6,
            'DATA low level while sending (V)': vlow}

# ------------------------------------------------------------------ tests
def presence_tests():
    t = []; S = SIG
    # ---- N1: power-up from the bus controller's soft start (2.5 V/ms to 24 V)
    t.append(dict(id='N1_power_up_2.5Vms', kind='custom', group='N', unpowered=True, cfg=dict(LOAD_MAX, mcu=dict(MCU)),
                  pwl='0 0 %g 0 %g 24' % (T0, T0 + 24 / 2.5e3),
                  desc='Power-up from 0 V with the bus controller soft start (2.5 V/ms to 24 V); MCU 2.5 mA, LED on, radar idle 0.6 mA',
                  tstop=T0 + 40e-3, tstep=500e-9, maxstep=20e-6, window=W(0, 39.9e-3), t0=T0, signals=S,
                  measure=rail_ramp, limits=RAMP_LIMITS,
                  plot=[('Supply', ['V(VBUS)', 'V(LDO in)', 'V(3.3V)'], 'V')], xlim=(T0 - 0.5e-3, T0 + 40e-3)))
    # ---- N2: slow bus sag 24 -> 8 V without radar bursts (typical and maximum background load)
    for name, cfg, extra in (('typ', LOAD_TYP, 'typical background load (MCU 1.7 mA, radar idle 0.12 mA)'),
                             ('max', LOAD_MAX, 'maximum background load (MCU 2.5 mA, LED on, radar idle 0.6 mA, light sensor measuring)')):
        t.append(dict(id='N2_supply_sag_%s' % name, kind='custom', group='N', cfg=dict(cfg, mcu=dict(MCU)),
                      pwl='0 24 %g 24 %g 8' % (5e-3, 5e-3 + 0.32), sag_from=5e-3,
                      desc='Bus voltage falling slowly from 24 V to 8 V (0.05 V/ms), %s, no radar bursts' % extra,
                      tstop=0.33, tstep=2e-6, maxstep=100e-6, window=(5e-3, 0.33), t0=0.0, signals=S,
                      measure=sag_measure, limits={},
                      plot=[('Supply', ['V(VBUS)', 'V(LDO in)', 'V(3.3V)'], 'V')] if name == 'max' else None))
    # ---- N3: radar transmit bursts at several bus voltages and modeled loop coefficients
    def burst_test(tid, vbus, tau, bursts, desc, cfg=None, tstop=None, plot=False):
        c = dict(LOAD_MAX, mcu=dict(MCU), ldo=dict(tau=tau), bursts=bursts)
        c.update(cfg or {})
        tl = bursts[-1][0] + 3e-3
        return dict(id=tid, kind='custom', group='N', cfg=c, pwl='0 %g' % vbus, ics={'VBUS': vbus, '24V_CONN': vbus, 'DATA': vbus - 0.4},
                    burst_win=(bursts[0][0] - 50e-6, tl - 0.2e-3), desc=desc,
                    tstop=tstop or tl, tstep=200e-9, maxstep=10e-6, window=(bursts[0][0] - 60e-6, tl - 0.1e-3), t0=bursts[0][0], signals=S,
                    measure=burst_measure, limits=BURST_LIMITS,
                    plot=[('Supply during a radar burst', ['V(LDO in)', 'V(3.3V)'], 'V')] if plot else None,
                    xlim=(bursts[0][0] - 0.2e-3, bursts[0][0] + 2.5e-3))
    TB = 0.25        # first burst after the reservoir has settled
    for vbus in (24, 20, 19, 18):
        test = burst_test('N3_radar_burst_%dV' % vbus, vbus, LDO_TAU_NOMINAL, [(TB, BURST_T, BURST_A)],
                          'Radar transmit burst (118 mA, 0.75 ms) at a %d V bus, maximum background load, nominal LDO model coefficient 10 µs' % vbus,
                          plot=(vbus in (19, 20)))
        if vbus == 20:
            test['cfg']['capacitor_models'] = dict.fromkeys(('C8', 'C10', 'C11', 'C12'), 'GRM21BR61H106KE43')
            test['ics_drop_above'] = 0.0  # let ngspice establish a consistent DC state for the nonlinear capacitors
            test['desc'] += ', Murata input reservoir DC-bias curve at 25 °C'
        t.append(test)
    for tau in (3e-6, 30e-6):
        t.append(burst_test('N3_radar_burst_24V_ldo%dus' % round(tau * 1e6), 24, tau, [(TB, BURST_T, BURST_A)],
                            'Radar transmit burst (118 mA, 0.75 ms) at 24 V, LDO model coefficient %g µs (sensitivity case)' % (tau * 1e6)))
    t.append(burst_test('N3_radar_bursts_8Hz_19V', 19, LDO_TAU_NOMINAL, [(TB + k * 0.125, BURST_T, BURST_A) for k in range(3)],
                        'Three radar bursts at 8 Hz (the fastest refresh) at a 19 V bus, maximum background load, nominal LDO model coefficient 10 µs'))
    # ---- N2: dip to 12 V for 20 ms with a radar burst in the middle, and a drop-out with soft-start recovery
    t.append(dict(id='N2_dip_12V_20ms_burst', kind='custom', group='N',
                  cfg=dict(LOAD_MAX, mcu=dict(MCU), bursts=[(TB + 10e-3, BURST_T, BURST_A)]),
                  pwl='0 24 %g 24 %g 12 %g 12 %g 24' % (TB, TB + 10e-6, TB + 20e-3, TB + 20.01e-3),
                  desc='Bus dip from 24 V to 12 V for 20 ms with a radar burst 10 ms into the dip, maximum background load',
                  measure=lambda d, T: {'3.3 V dip below 3.3 V during the bus dip': 3.3 - float(V(d, '3.3V')[d['time'] > TB].min())},
                  tstop=TB + 40e-3, tstep=500e-9, maxstep=20e-6, window=(TB - 1e-3, TB + 39e-3), t0=TB, signals=S,
                  limits={'3.3 V dip below 3.3 V during the bus dip': ('3.3V rail', 'HLK-LD2410S', 0.3, 'V', 'limit: the radar module needs at least 3.0 V (dip of at most 0.3 V)')},
                  plot=[('Supply', ['V(VBUS)', 'V(LDO in)', 'V(3.3V)'], 'V')], xlim=(TB - 2e-3, TB + 35e-3)))
    t.append(dict(id='N2_dropout_restart', kind='custom', group='N', cfg=dict(LOAD_MAX, mcu=dict(MCU)),
                  pwl='0 24 %g 24 %g 0 %g 0 %g 24' % (TB, TB + 10e-6, TB + 4e-3, TB + 4e-3 + 24 / 2.5e3),
                  desc='Bus drop-out for 4 ms, then the controller soft start (2.5 V/ms) back to 24 V, maximum background load',
                  tstop=TB + 40e-3, tstep=500e-9, maxstep=20e-6, window=(TB - 1e-3, TB + 39.9e-3), t0=TB, signals=S,
                  measure=lambda d, T: {'3.3 V max': float(V(d, '3.3V').max()),
                                        '3.3 V minimum during the drop-out': float(V(d, '3.3V')[d['time'] > TB].min())},
                  limits={'3.3 V max': RAMP_LIMITS['3.3 V max']}))
    # ---- N4: transmitter edges into three cable loads (1 nF ~ 10 m, 10 nF ~ 100 m, 40 nF), FET corners
    for cl, corner in ((1e-9, 'typ'), (10e-9, 'typ'), (40e-9, 'typ'), (40e-9, 'high'), (1e-9, 'low')):
        tx = '(time>%g && time<%g)' % (T0, T0 + 100e-6)
        c = common.txmerge(dict(LOAD_TYP, mcu=dict(MCU), corner=corner), tx_cfg(tx))
        t.append(dict(id='N4_tx_edges_%gnF_%s' % (cl * 1e9, corner), kind='custom', group='N', cfg=c, tx_bench=True, cload=cl,
                      desc='One 0 bit (100 us) sent into %g nF of cable capacitance with the 20 mA controller pull-up, FET %s threshold' % (cl * 1e9, corner),
                      tstop=T0 + 300e-6, tstep=20e-9, maxstep=0.5e-6, window=W(-1e-6, 290e-6), t0=T0, signals=S,
                      measure=tx_measure, limits={},
                      plot=[('DATA and drain', ['V(DATA)', 'Vds(Q7)'], 'V'), ('Gate, TX_INV and RX pin', ['Vgs(Q7)', 'V(TX_INV)', 'V(RX pin)'], 'V')] if (cl == 10e-9 and corner == 'typ') else None,
                      xlim=(T0 - 5e-6, T0 + 250e-6)))
    # ---- H1: DATA shorted to 0 V (idle and transmitting)
    for tx in (False, True):
        cfg = common.txmerge(dict(LOAD_ON), tx_cfg(tx))
        t.append(dict(id='H1_data_to_0V_%s' % ('tx' if tx else 'idle'), kind='normal', group='H1', cfg=cfg,
                      event=lambda T: short(TERM['data'], 'GND', T0, name='DZ', r=0.05, l=1e-6),
                      desc='DATA shorted to 0 V at the terminal (1 uH), transmitter %s' % ('on' if tx else 'off'),
                      tstop=T0 + 300e-6, tstep=5e-9, maxstep=0.5e-6, window=W(-1e-6, 290e-6), t0=T0, signals=S))
    return t

def _common():
    return common.common_tests(sys.modules[__name__], SIG, PLOTS)

TESTS = []
for _t in presence_tests() + _common():
    if 'measure' in _t:
        _t = with_ic(_t, _t['measure'], _t.get('limits'))
    else:
        _t = with_ic(_t)
    TESTS.append(_t)
