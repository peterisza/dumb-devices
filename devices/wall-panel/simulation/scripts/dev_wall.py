"""wall-panel (16-pad touch panel, T/RH sensor, optional CO2 sensor, piezo click) - test definitions.

Board-specific parts modelled here (flat netlist lines, so every clamp current can be probed):
  U2 CY8CMBR3116  touch controller: clamp diodes on every I/O, 1.8 V core regulator on VCC (pin 6),
                  supply current from 5 V
  U1 GXHT30C      temperature / humidity sensor (SHT30 copy): clamp diodes, supply current
  U3 STCC4-D-R3   CO2 sensor: clamp diodes, supply current by mode (sleep / idle / measuring peak)
  BUZZER1         piezo transducer: 12 nF +/-30 % (15.6 nF in the click tests)
  CS0..CS15       front-PCB electrodes: 15 pF each to 0 V (project target 10...20 pF)
Ratings and sources: see IC_LIMITS below.
"""
import sys, os, math
import numpy as np
from bench import SUPPLY_RETURN, surge, short, pullup20mA, esd, cable3
from dd import V, vdiff, cur, net, ename
import common
from common import T0, W

DEV = 'wall-panel'
TITLE = 'Wall panel (touch controls, room sensors)'
TERM = dict(v24='24V_CONN', gnd='GND', data='DATA')
RAILS24 = ['VBUS', '24V_CONN']
PTC_MIN, PTC_MAX = 3.8, 30.0
GROUPS = {'H1': 'DATA shorted to 0 V', 'N': 'Normal operation: power-up, supply sag, click'}

# PY32F002B pins: 1 BUZZER_P (PA5), 2 BUZZER_N (PA6), 13 TX_INV, 14 TX_OFF, 15 LED. Not listed: inputs (Hi-Z).
MCU = {'1': '0', '2': '0', '13': '0', '14': '0', '15': '0'}

# 5 V loads (mA), from the hardware reference (section 6) and the datasheets
#   STCC4: sleep 0.001, idle 0.055, measuring peak 3.7 / 4.2 (datasheet Table 3)
#   CY8CMBR3116: 0.2 (EMC off) / 0.6 (EMC on) average, ~1.2 active touch, ~1.5 worst (hardware reference)
#   PY32F002B: 1.1 run (datasheet 24 MHz), 1.4 worst (hardware reference); the shared MCU model has 2.5 k = 2 mA
STCC4_MA = {'sleep': 0.001, 'idle': 0.055, 'typ': 3.7, 'max': 4.2}
LOAD_TYP = dict(stcc4='typ', touch_ma=0.6, mcu_rload=5.0 / 1.1e-3)
LOAD_MAX = dict(stcc4='max', touch_ma=1.5, mcu_rload=5.0 / 1.4e-3)
BASE = dict(corner='typ', tvs='TYP', ptc=6.0, mcu=MCU, stcc4='max', touch_ma=1.5, mcu_rload=5.0 / 1.4e-3, piezo=12e-9)
LOAD_ON = dict(mcu=dict(MCU), stcc4='max', touch_ma=1.5)          # CO2 measurement and active touch
LOAD_OFF = dict(mcu=dict(MCU), stcc4='sleep', touch_ma=0.2)       # sensors asleep, touch controller idle
ICS = {'VBUS': 24, '24V_CONN': 24, 'DATA': 23.6}

ELECTRODES = ['CS%d' % i for i in range(16)]
CP_ELECTRODE = 15e-12

def tx_cfg(tx):
    return {'mcu': {'13': ('(%s) ? 5 : 0' % tx) if isinstance(tx, str) else ('5' if tx else '0')}}

def pullup(n24, ndata, ref0=None):
    return pullup20mA(n24, ndata)

# ------------------------------------------------------------------ board-specific IC models
def clamps(ref, pins, vdd, vss, cap=5e-12):
    L = []
    for num_, n in pins:
        nn = net(n)
        L.append('%s %s %s DCLAMP' % (ename('D', '%s_P%sH' % (ref, num_)), nn, net(vdd)))
        L.append('%s %s %s DCLAMP' % (ename('D', '%s_P%sL' % (ref, num_)), net(vss), nn))
        L.append('%s %s %s %g' % (ename('C', '%s_P%s' % (ref, num_)), nn, net(vss), cap))
    return L

def load(ref, vdd, vss, ma):
    # supply current: negligible below 1.5 V (power-on reset), full from 2.5 V
    return ['%s %s %s I=%g*min(1, max(0, (V(%s,%s)-1.5)/1.0))' % (ename('B', ref + 'ld'), net(vdd), net(vss), ma * 1e-3, net(vdd), net(vss))]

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
    L = ['* ---- wall-panel ICs (dev_wall.py)']
    # U2 CY8CMBR3116: VDD pin 7, VSS pins 8/25, VCC pin 6 (1.8 V core regulator output), CMOD pin 5
    p = comps['U2']['pins']
    io = [(k, p[k]) for k in sorted(p, key=int) if k not in ('5', '6', '7', '8', '25')]
    L += clamps('U2', io, p['7'], p['8'])
    L += ['BU2reg U2reg 0 V=min(1.8, max(0, V(%s)-0.2))' % net(p['7']), 'RU2reg U2reg %s 10' % net(p['6'])]
    L += clamps('U2', [('5', p['5'])], p['6'], p['8'])
    L += load('U2', p['7'], p['8'], cfg.get('touch_ma', 0.6))
    CLAMPED['U2'] = [k for k, _ in io] + ['5']
    # U1 GXHT30C: VDD 5, VSS 8 (pins 2 ADDR and 7 R tied to 0 V on the board); SDA 1, SCL 4, ALERT 3, nRESET 6
    p = comps['U1']['pins']
    io = [(k, p[k]) for k in ('1', '3', '4', '6')]
    L += clamps('U1', io, p['5'], p['8'])
    L += load('U1', p['5'], p['8'], 0.8 if cfg.get('sht') == 'meas' else 0.0002)
    CLAMPED['U1'] = [k for k, _ in io]
    # U3 STCC4: VDD 7, VDDIO 6 (both 5 V), VSS 4, ADDR 3 (0 V); SCL 1, SDA 5, SDA_C 2, SCL_C 8 (floating pads, 10 k pull-ups inside)
    p = comps['U3']['pins']
    io = [(k, p[k]) for k in ('1', '5', '2', '8')]
    L += clamps('U3', io, p['7'], p['4'])
    L += ['RU3pc %s %s 10k' % (net(p['2']), net(p['7'])), 'RU3pd %s %s 10k' % (net(p['8']), net(p['7']))]
    L += load('U3', p['7'], p['4'], STCC4_MA[cfg.get('stcc4', 'max')])
    CLAMPED['U3'] = [k for k, _ in io]
    # piezo transducer and front-PCB electrodes
    b = comps['BUZZER1']['pins']
    L += ['CBZ1 %s %s %g' % (net(b['1']), net(b['2']), cfg.get('piezo', 12e-9)), 'RBZ1 %s %s 1Meg' % (net(b['1']), net(b['2']))]
    L += ['CEL_%s %s 0 %g' % (e, net(e), CP_ELECTRODE) for e in ELECTRODES]
    # The shared PY32 model drives its outputs from ideal sources referenced to VSS; draw the sourced current
    # from the 5 V rail as well, so the LED, transmitter gate and piezo charge load the supply as on the board.
    pm = comps['U8']['pins']; vdd = net(pm['9'])
    for num_ in sorted(cfg.get('mcu', {}), key=int):
        L.append('BU8_vdd%s %s 0 I=(V(%s)>3.0) ? max(0, V(nU8_d%s, %s)/40) : 0' % (num_, vdd, vdd, num_, net(pm[num_])))
    if 'U11' in comps:
        # U11 SRV05-4 (hongjiacheng, C7420376): steering diodes from every I/O to VCC (pin 5) and from GND (pin 2),
        # zener across VCC-GND (V_BR 6 V min); estimated from its datasheet: 1 pF per line, V_C 15 V max at 4 A (8/20 us)
        p11 = comps['U11']['pins']
        for n in ('1', '3', '4', '6'):
            L += ['DU11_P%sH %s %s DESDSTEER' % (n, net(p11[n]), net(p11['5'])), 'DU11_P%sL %s %s DESDSTEER' % (n, net(p11['2']), net(p11[n]))]
        L += ['DU11Z %s %s DESDZ' % (net(p11['2']), net(p11['5'])),
              '.model DESDSTEER D(IS=1e-12 N=1.1 RS=1.0 CJO=0.5p)', '.model DESDZ D(IS=1e-12 N=1.2 RS=1.5 BV=6.8 IBV=1m CJO=20p)']
        CLAMPED['U11'] = ['1', '3', '4', '6']
    if cfg.get('led_on'):
        L.append('RLEDload %s 0 7.5k' % vdd)     # LED4 on: about 0.66 mA from the 5 V rail (pin 15 kept static for convergence)
    if cfg.get('i2c'):
        L.append('RI2Cload %s 0 4.7k' % vdd)     # both I2C lines low half of the time: about 1.06 mA from the pull-ups
    return L

def loads(T, cfg):
    return []

def bench(T, cfg):
    return common.bench(sys.modules[__name__], T, cfg)

# ------------------------------------------------------------------ ratings of the board-specific ICs
# DC limit: judged on the clamp current averaged over 10 us. ESD limit: the peak averaged over 100 ns against the
# peak current of the part's human-body-model rating (V_HBM / 1500 ohm), an equivalent-pulse estimate.
IC_LIMITS = {
    'U1': dict(part='GXHT30C', vdd_max=6.0, i_dc=0.100, hbm=4000,
               src='SHT3x-DIS datasheet (the GXHT30C is a pin-compatible copy): VDD -0.5...6 V, input current on any pin +/-100 mA, ESD HBM 4 kV'),
    'U2': dict(part='CY8CMBR3116', vdd_max=6.0, i_dc=0.025, hbm=2200,
               src='CY8CMBR3xxx datasheet 001-85330 Rev *G: VDD -0.5...6 V, 25 mA per GPIO, latch-up +/-140 mA, ESD HBM 2.2 kV'),
    'U11': dict(part='SRV05-4', vdd_max=None, i_dc=None, hbm=None, iec_kv=30,
                src='hongjiacheng SRV05-4 datasheet (LCSC C7420376): V_RWM 5 V, V_C 15 V max at 4 A (8/20 us), ESD +/-30 kV contact and air (IEC 61000-4-2)'),
    'U3': dict(part='STCC4-D-R3', vdd_max=5.8, i_dc=0.100, hbm=2000,
               src='STCC4 datasheet (June 2025): VDD -0.3...5.8 V, pins -0.3...VDD+0.3 V, latch-up +/-100 mA (JESD78 test level, no continuous pin rating), ESD HBM 2 kV'),
}

def clamp_current(d, ref, nums):
    t = d['time']
    worst_peak, worst_dc, pin_peak, pin_dc = 0.0, 0.0, None, None
    for n in nums:
        for side in 'HL':
            key = 'i(@%s[id])' % ename('D', '%s_P%s%s' % (ref, n, side)).lower()
            if key not in d:
                continue
            i = np.clip(d[key], 0, None)
            if len(t) > 3 and t[-1] - t[0] > 200e-9:
                tg = np.arange(t[0], t[-1], 5e-9)
                ig = np.interp(tg, t, i)
                pk = float(np.convolve(ig, np.ones(20) / 20, mode='valid').max())
                if t[-1] - t[0] > 20e-6:
                    tg2 = np.arange(t[0], t[-1], 100e-9)
                    ig2 = np.interp(tg2, t, i)
                    dc = float(np.convolve(ig2, np.ones(100) / 100, mode='valid').max())
                else:
                    dc = None    # ESD-length run: judged by the ESD-scale peak only
            else:
                pk = dc = float(i.max())
            if pk > worst_peak:
                worst_peak, pin_peak = pk, '%s pin %s' % ('to VDD' if side == 'H' else 'from VSS', n)
            if dc is not None and dc > worst_dc:
                worst_dc, pin_dc = dc, '%s pin %s' % ('to VDD' if side == 'H' else 'from VSS', n)
    return worst_peak, pin_peak, worst_dc, pin_dc

def ic_measure(d, T):
    out = {}; win = T.get('window')
    if win:
        m = (d['time'] >= win[0]) & (d['time'] <= win[1])
        d = {k: v[m] for k, v in d.items()}
    vdd = V(d, '5V')
    for ref, lim in IC_LIMITS.items():
        if ref not in CLAMPED:
            continue
        if lim.get('iec_kv'):
            pk, ppk, dc, pdc = clamp_current(d, ref, CLAMPED[ref])
            out['%s steering diode current, peak (100 ns average)' % ref] = pk
            continue
        out['%s VDD max' % ref] = float(vdd.max())
        pk, ppk, dc, pdc = clamp_current(d, ref, CLAMPED.get(ref, []))
        out['%s pin clamp current, ESD-scale peak (100 ns average)' % ref] = pk
        if d['time'][-1] - d['time'][0] > 20e-6:
            out['%s pin clamp current, 10 us average' % ref] = dc
    return out

def ic_limits():
    L = {}
    for ref, lim in IC_LIMITS.items():
        if lim.get('iec_kv'):
            L['%s steering diode current, peak (100 ns average)' % ref] = (ref, lim['part'], 3.75 * lim['iec_kv'], 'A',
                'limit = IEC 61000-4-2 contact-discharge peak at its %g kV rating (3.75 A/kV); %s' % (lim['iec_kv'], lim['src']))
            continue
        L['%s VDD max' % ref] = (ref, lim['part'], lim['vdd_max'], 'V', lim['src'])
        L['%s pin clamp current, ESD-scale peak (100 ns average)' % ref] = (
            ref, lim['part'], lim['hbm'] / 1500.0, 'A',
            'limit = peak current of its %g V human-body-model rating (estimate); %s' % (lim['hbm'], lim['src']))
        L['%s pin clamp current, 10 us average' % ref] = (ref, lim['part'], lim['i_dc'], 'A', lim['src'])
    return L

# ------------------------------------------------------------------ signals and plots
SIG = {
    'V(VBUS)': lambda d: V(d, 'VBUS'),
    'V(LDO in)': lambda d: V(d, 'N_U7_3'),
    'V(5V)': lambda d: V(d, '5V'),
    'I(D9)': lambda d: cur(d, 'i(@d.xd9.d1[id])'),
    'I(F2)': lambda d: cur(d, 'i(v.xf2.vs)'),
    'V(DATA)': lambda d: V(d, 'DATA'),
    'Vds(Q7)': lambda d: V(d, 'N_R12_1'),
    'I(Q7)': lambda d: cur(d, 'i(@mq7[id])'),
    'V(24V terminal)': lambda d: V(d, '24V_CONN'),
    'V(CS0 electrode)': lambda d: V(d, 'CS0'),
    'V(U2 pin 16)': lambda d: V(d, 'N_U2_16'),
    'V(CS5 electrode)': lambda d: V(d, 'CS5'),
    'V(I2C_SDA)': lambda d: V(d, 'I2C_SDA'),
    'V(piezo)': lambda d: vdiff(d, 'N_R61_2', 'BUZZER_N'),
    'I(PA5 pin)': lambda d: cur(d, 'i(@bu8_s1[i])'),
    'I(PA6 pin)': lambda d: cur(d, 'i(@bu8_s2[i])'),
}
PLOTS = {
    'S1': [('Bus input', ['V(24V terminal)', 'V(VBUS)'], 'V'), ('TVS D9', ['I(D9)'], 'A')],
    'S2': [('DATA', ['V(DATA)', 'Vds(Q7)'], 'V'), ('Transmit FET', ['I(Q7)'], 'A')],
    'E1': [('Pins', ['V(DATA)', 'Vds(Q7)', 'V(5V)'], 'V')],
    'M2': [('Transmit FET', ['I(Q7)'], 'A'), ('Drain', ['Vds(Q7)'], 'V')],
    'P1': [('Input', ['V(24V terminal)', 'V(VBUS)', 'V(LDO in)', 'V(5V)'], 'V'), ('TVS D9 / fuse F2', ['I(D9)', 'I(F2)'], 'A')],
}

# ------------------------------------------------------------------ 5 V rail measurements
def rail_ramp(d, T):
    """5 V rise: 10-90 % time (0.5 -> 4.5 V) and the steepest slope over 50 us."""
    t = d['time']; v = V(d, '5V')
    try:
        i1 = int(np.argmax(v >= 0.5)); i2 = int(np.argmax(v >= 4.5))
        rise = (t[i2] - t[i1]) * 1e3 if v.max() >= 4.5 and i2 > i1 else float('nan')
    except ValueError:
        rise = float('nan')
    tg = np.arange(t[0], t[-1], 10e-6)
    vg = np.interp(tg, t, v)
    sl = (vg[5:] - vg[:-5]) / 50e-6 / 1e3 if len(vg) > 6 else np.array([0.0])
    return {'5 V rise time 0.5 -> 4.5 V (ms)': rise, '5 V steepest rise (V/ms, 50 us window)': float(sl.max())}

RAMP_LIMITS = {
    '5 V rise time 0.5 -> 4.5 V (ms)': ('5V rail', 'CY8CMBR3116', 4.0, 'ms',
                                       'limit: the touch controller needs a power-up ramp of at least 1 V/ms (datasheet Table 9), i.e. 4 V in 4 ms or less'),
    '5 V steepest rise (V/ms, 50 us window)': ('5V rail', 'GXHT30C', 20.0, 'V/ms',
                                              'limit: 20 V/ms supply slew rate for the SHT3x family sensor (hardware reference section 3.2); CY8CMBR3116 allows up to 67 V/ms'),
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

# ------------------------------------------------------------------ test benches for the custom tests
def bus_pwl(pwl, name='SUPR'):
    """Bus supply following a PWL waveform (bus controller output), 1 m of cable, 20 mA DATA pull-up."""
    return ([f'V{name} sup24 {SUPPLY_RETURN} PWL({pwl})'] +
            cable3('sup24', SUPPLY_RETURN, 'datac', TERM['v24'], TERM['gnd'], TERM['data'], 1.0) + pullup20mA('sup24', 'datac'))

def custom_bench(T):
    return bus_pwl(T['pwl'])

def sag_measure(d, T):
    t = d['time']; vb = vdiff(d, 'sup24', SUPPLY_RETURN); v5 = V(d, '5V')
    m = t > T['sag_from']
    below = m & (v5 < 4.9)
    vdrop = float(vb[below][0]) if below.any() else float(vb[m].min())
    at20 = float(np.interp(20.0, vb[m][::-1], v5[m][::-1])) if vb[m].min() < 20 < vb[m].max() else float('nan')
    b45 = m & (v5 < 4.5)
    v45 = float(vb[b45][0]) if b45.any() else float(vb[m].min())
    return {'Lowest bus voltage with 5 V regulated (>= 4.9 V)': vdrop, '5 V at a 20 V bus': at20,
            'Lowest bus voltage with 5 V >= 4.5 V': v45}

SAG_LIMITS = {
    'Lowest bus voltage with 5 V regulated (>= 4.9 V)': ('5V rail', 'LR8352A-T50', 20.0, 'V',
        'target: the hardware reference states regulation down to a 20 V bus with the sensors staggered and LED4 off'),
}

def ripple_measure(d, T):
    t = d['time']; v5 = V(d, '5V')
    a, b = T['ripple_win']; m = (t >= a) & (t <= b)
    i1 = np.abs(cur(d, 'i(@bu8_s1[i])')); i2 = np.abs(cur(d, 'i(@bu8_s2[i])'))
    return {'5 V ripple (peak to peak)': float(v5[m].max() - v5[m].min()),
            'PY32 buzzer pin current peak': float(max(i1.max(), i2.max())) * 1e3}

RIPPLE_LIMITS = {
    '5 V ripple (peak to peak)': ('5V rail', 'STCC4-D-R3', 0.030, 'V',
        'limit: 30 mV peak to peak supply ripple for the CO2 sensor (datasheet Table 3, specified unloaded; measured here with the board loaded)'),
    'PY32 buzzer pin current peak': ('U8', 'PY32F002BF15P6TR', 20.0, 'mA',
        'limit: 20 mA output current per I/O (PY32F002B datasheet Table 5-2, absolute maximum)'),
}

# ------------------------------------------------------------------ tests
def wall_tests():
    t = []; S = SIG
    # ---- N1: power-up from the bus controller's soft start (TPS26600: 2.5 V/ms), sensors and touch active
    t.append(dict(id='N1_power_up_2.5Vms', kind='custom', group='N', unpowered=True, cfg=dict(LOAD_MAX, stcc4='idle', mcu=dict(MCU)),
                  pwl='0 0 %g 0 %g 24' % (T0, T0 + 24 / 2.5e3),
                  desc='Power-up from 0 V with the bus controller soft start (2.5 V/ms to 24 V); touch controller scanning (1.5 mA), MCU 1.4 mA, CO2 sensor idle',
                  tstop=T0 + 20e-3, tstep=200e-9, maxstep=20e-6, window=W(0, 19.9e-3), t0=T0, signals=S,
                  measure=rail_ramp, limits=RAMP_LIMITS,
                  accept={('5V rail', '5 V rise time 0.5 -> 4.5 V (ms)'): (
                      'the firmware resets the touch controller through XRES (U2 pin 24, from PA0) once the 5 V rail is up',
                      ('5V rail', '5 V steepest rise (V/ms, 50 us window)'))},
                  plot=[('Supply', ['V(VBUS)', 'V(LDO in)', 'V(5V)'], 'V')], xlim=(T0 - 0.5e-3, T0 + 15e-3)))
    # ---- N2: slow bus sag 24 -> 10 V (supply limit), three load cases
    for name, cfg, extra in (('typ', LOAD_TYP, 'typical load (CO2 measurement 3.7 mA, touch 0.6 mA, MCU 1.1 mA)'),
                             ('max', LOAD_MAX, 'worst-case staggered load (CO2 4.2 mA, touch 1.5 mA, MCU 1.4 mA)'),
                             ('fwerr', dict(LOAD_MAX, mcu=dict(MCU), led_on=True, i2c=True, sht='meas'),
                              'firmware error: worst-case load plus LED4 on, I2C traffic and a humidity measurement during the CO2 measurement')):
        t.append(dict(id='N2_supply_sag_%s' % name, kind='custom', group='N', cfg=dict(cfg, mcu=cfg.get('mcu', dict(MCU))),
                      pwl='0 24 %g 24 %g 10' % (5e-3, 5e-3 + 0.28), sag_from=5e-3,
                      i2c_load=(name == 'fwerr'),
                      desc='Bus voltage falling slowly from 24 V to 10 V (0.05 V/ms), %s' % extra,
                      tstop=0.29, tstep=2e-6, maxstep=100e-6, window=(5e-3, 0.29), t0=0.0, signals=S,
                      measure=sag_measure, limits=(SAG_LIMITS if name != 'fwerr' else {}),
                      plot=[('Supply', ['V(VBUS)', 'V(LDO in)', 'V(5V)'], 'V')] if name == 'max' else None))
    # ---- N2: dip to 12 V for 20 ms (heavy load elsewhere on a long cable) and a full drop-out with soft-start recovery
    t.append(dict(id='N2_dip_12V_20ms', kind='custom', group='N', cfg=dict(LOAD_MAX, mcu=dict(MCU)),
                  pwl='0 24 %g 24 %g 12 %g 12 %g 24' % (T0, T0 + 10e-6, T0 + 20e-3, T0 + 20.01e-3),
                  desc='Bus dip from 24 V to 12 V for 20 ms, worst-case 5 V load',
                  measure=lambda d, T: {'5 V minimum during the dip': float(V(d, '5V').min())},
                  tstop=T0 + 40e-3, tstep=500e-9, maxstep=20e-6, window=W(-1e-3, 39e-3), t0=T0, signals=S,
                  plot=[('Supply', ['V(VBUS)', 'V(LDO in)', 'V(5V)'], 'V')], xlim=(T0 - 2e-3, T0 + 35e-3)))
    t.append(dict(id='N2_dropout_restart', kind='custom', group='N', cfg=dict(LOAD_MAX, mcu=dict(MCU)),
                  pwl='0 24 %g 24 %g 0 %g 0 %g 24' % (T0, T0 + 10e-6, T0 + 4e-3, T0 + 4e-3 + 24 / 2.5e3),
                  desc='Bus drop-out for 4 ms, then the controller soft start (2.5 V/ms) back to 24 V, worst-case 5 V load',
                  tstop=T0 + 30e-3, tstep=500e-9, maxstep=20e-6, window=W(3.9e-3, 29.9e-3), t0=T0, signals=S,
                  measure=lambda d, T: {k: v for k, v in rail_ramp(d, T).items() if 'steepest' in k},
                  limits={k: v for k, v in RAMP_LIMITS.items() if 'steepest' in k}))
    # ---- N3: piezo click and tone at 20 V during a CO2 measurement (worst case for the 5 V rail)
    click = {'1': '(time>%g && time<%g) ? 5 : 0' % (T0, T0 + 500e-6), '2': '(time>=%g && time<%g) ? 5 : 0' % (T0 + 500e-6, T0 + 1000e-6)}
    tone_p = '(time>%g && time<%g && sin(2*pi*4000*(time-%g))>0) ? 5 : 0' % (T0, T0 + 2.5e-3, T0)
    tone_n = '(time>%g && time<%g && sin(2*pi*4000*(time-%g))<0) ? 5 : 0' % (T0, T0 + 2.5e-3, T0)
    # Firmware rule: the buzzer stays silent during a CO2 measurement. The runs follow the rule (CO2 sensor idle,
    # touch and MCU at their worst case); two more runs break it at 20 V to document why the rule exists.
    for (name, drive, desc), vb, during in [(x, vb, False) for vb in (24, 20) for x in (
            ('click', click, 'one click: PA5 high for 500 us, then PA6 high for 500 us, then both low'),
            ('tone_4kHz', {'1': tone_p, '2': tone_n}, '4 kHz tone for 2.5 ms (10 cycles), bridged drive'))] + [
            (('click', click, 'one click'), 20, True), (('tone_4kHz', {'1': tone_p, '2': tone_n}, '4 kHz tone for 2.5 ms'), 20, True)]:
        cfg = dict(LOAD_MAX, mcu=dict(MCU, **drive), piezo=15.6e-9)
        if not during:
            cfg['stcc4'] = 'idle'
        t.append(dict(id='N3_buzzer_%s_%dV%s' % (name, vb, '_during_CO2' if during else ''), kind='custom', group='N', cfg=cfg,
                      pwl='0 %d' % vb, ripple_win=(T0 - 50e-6, T0 + 3e-3), ics={'VBUS': vb, '24V_CONN': vb, 'DATA': vb - 0.4},
                      desc=('Piezo %s at a %d V bus DURING a CO2 measurement (breaks the firmware rule), piezo at +30 %% (15.6 nF)' if during else
                            'Piezo %s at a %d V bus, CO2 sensor idle (firmware rule), touch and MCU at worst case, piezo at +30 %% (15.6 nF)') % (desc, vb),
                      expect={('5V rail', '5 V ripple (peak to peak)'): 'this run breaks the firmware rule on purpose: no buzzer during a CO2 measurement'} if during else None,
                      tstop=T0 + 3e-3, tstep=50e-9, maxstep=2e-6, window=W(-50e-6, 2.9e-3), t0=T0, signals=S,
                      measure=ripple_measure, limits=RIPPLE_LIMITS,
                      plot=[('5 V rail', ['V(5V)'], 'V'), ('Piezo and pin currents', ['I(PA5 pin)', 'I(PA6 pin)'], 'A')] if (name == 'click' and vb == 24) else None,
                      xlim=(T0 - 50e-6, T0 + 1.2e-3)))
    # ---- E1 additions: discharges that reach the touch electrodes and the sensor area
    for node, nm, where in (('CS0', 'CS0', 'the top outer-left electrode (CS0) at the faceplate seam'),
                            ('CS15', 'CS15', 'the outer-right electrode CS15 at the faceplate seam')):
        for kv in (8, -8):
            t.append(dict(id='E1_seam_%s_%+dkV' % (nm, kv), kind='normal', group='E1', cfg=dict(LOAD_ON, tvs='PES'),
                          event=lambda T, node=node, kv=kv: esd(node, 'GND', kv, T0),
                          desc='Air discharge %+d kV at the faceplate seam reaching %s; contact-discharge waveform as a pessimistic stand-in' % (kv, where),
                          tstop=T0 + 3e-6, tstep=0.05e-9, maxstep=2e-9, window=W(-0.1e-6, 2.9e-6), t0=T0, signals=S,
                          plot=[('Electrode and touch controller pin', ['V(CS0 electrode)', 'V(U2 pin 16)', 'V(5V)'], 'V')] if (kv == 8 and nm == 'CS0') else None,
                          xlim=(T0 - 5e-9, T0 + 300e-9)))
    t.append(dict(id='E1_seam_CS0_+15kV', kind='normal', group='E1', cfg=dict(LOAD_ON, tvs='PES'),
                  event=lambda T: esd('CS0', 'GND', 15, T0),
                  desc='Air discharge +15 kV (IEC 61000-4-2 level 4) at the faceplate seam reaching electrode CS0; contact-discharge waveform',
                  tstop=T0 + 3e-6, tstep=0.05e-9, maxstep=2e-9, window=W(-0.1e-6, 2.9e-6), t0=T0, signals=S))
    for kv in (15, -15):
        t.append(dict(id='E1_faceplate_centre_%+dkV' % kv, kind='normal', group='E1', cfg=dict(LOAD_ON, tvs='PES'),
                      event=lambda T, kv=kv: esd('FACE', 'GND', kv, T0) + ['CFACE FACE %s 3p' % net('CS5'), 'RFACE FACE 0 1T'],
                      desc='Air discharge %+d kV onto the middle of the faceplate, coupled to electrode CS5 through 3 pF (2 mm acrylic and 1 mm board over a full electrode)' % kv,
                      tstop=T0 + 3e-6, tstep=0.05e-9, maxstep=2e-9, window=W(-0.1e-6, 2.9e-6), t0=T0, signals=S))
    for node, nm in (('I2C_SDA', 'SDA'), ('5V', '5V')):
        for kv in (8, -8):
            t.append(dict(id='E1_sensor_port_%s_%+dkV' % (nm, kv), kind='normal', group='E1', cfg=dict(LOAD_ON, tvs='PES'),
                          event=lambda T, node=node, kv=kv: esd(node, 'GND', kv, T0),
                          desc='Discharge %+d kV through the sensor air port onto %s at the sensors; contact-discharge waveform' % (kv, node),
                          tstop=T0 + 3e-6, tstep=0.05e-9, maxstep=2e-9, window=W(-0.1e-6, 2.9e-6), t0=T0, signals=S,
                          plot=[('Sensor area', ['V(I2C_SDA)', 'V(5V)'], 'V')] if (kv == 8 and nm == 'SDA') else None,
                          xlim=(T0 - 5e-9, T0 + 300e-9)))
    # ---- H1: DATA shorted to 0 V (idle and transmitting)
    for tx in (False, True):
        cfg = common.txmerge(dict(LOAD_ON), tx_cfg(tx))
        t.append(dict(id='H1_data_to_0V_%s' % ('tx' if tx else 'idle'), kind='normal', group='H1', cfg=cfg,
                      event=lambda T: short(TERM['data'], 'GND', T0, name='DZ', r=0.05, l=1e-6),
                      desc='DATA shorted to 0 V at the terminal (1 uH), transmitter %s' % ('on' if tx else 'off'),
                      tstop=T0 + 300e-6, tstep=5e-9, maxstep=0.5e-6, window=W(-1e-6, 290e-6), t0=T0, signals=S))
    return t

def _common():
    tests = common.common_tests(sys.modules[__name__], SIG, PLOTS)
    for T in tests:
        if T['id'].startswith('P1'):
            T['_ramp'] = True
    return tests

_T = wall_tests() + _common()
TESTS = []
for _t in _T:
    if _t.get('_ramp'):
        # hot plug: the 10 us...ms rise of the 5 V rail; the touch controller's minimum ramp is covered by the XRES reset
        _t = with_ic(_t, lambda d, T: {k: v for k, v in rail_ramp(d, T).items() if 'steepest' in k},
                     {k: v for k, v in RAMP_LIMITS.items() if 'steepest' in k})
    elif 'measure' in _t:
        _t = with_ic(_t, _t['measure'], _t.get('limits'))
    else:
        _t = with_ic(_t)
    TESTS.append(_t)
