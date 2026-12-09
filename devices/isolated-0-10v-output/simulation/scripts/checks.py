"""Stress extraction and limit checks for one simulation run.

stress(d, meta) -> list of rows:
  dict(ref, part, quantity, value, limit, unit, ratio, verdict, note)
verdict: PASS (<= limit), FAIL (> limit), INFO (no rating / informational),
         EXC (known, accepted exception: MCU pin injection current).
"""
import math
import numpy as np
from dd import V, vdiff, net, cur, integ, pulse_width_eff, tvs_allowed, ename
from ratings import PARTS, PIN_LIMITS

# Thermal impedance of the MOSFET die, Zth(t) = K * sqrt(t) [K/W] for single pulses
# below about 1 ms. Fitted to each part's safe-operating-area chart as recorded in
# the project notes (10 us lines); estimates, flagged in every report.
ZTH_K = {'AONR62818': 25.0, 'AON7264E': 92.0, 'HL2310A': 134.0, 'HL2309': 395.0}
TCASE = 60.0   # assumed case / board temperature inside a closed box, degC
TJMAX = 150.0
MCU_INJECTION_NORMAL = 0.3e-3
MCU_INJECTION_TRANSIENT = 3e-3

def row(ref, part, q, val, lim, unit, note='', kind='abs', exc=False):
    if lim is None or (isinstance(lim, float) and math.isnan(lim)):
        verdict, ratio = 'INFO', None
    else:
        ratio = abs(val) / abs(lim) if lim else None
        verdict = 'PASS' if abs(val) <= abs(lim) * (1 + 1e-9) else 'FAIL'
    if exc:
        verdict = 'EXC'
    return dict(ref=ref, part=part, quantity=q, value=float(val), limit=lim, unit=unit,
                ratio=ratio, verdict=verdict, note=note)

def tj_rise(t, p, k):
    """Peak junction rise for an arbitrary power pulse with Zth = k*sqrt(t)."""
    if np.max(p) <= 0:
        return 0.0
    tt = np.linspace(t[0], t[-1], 1500)
    pp = np.interp(tt, t, np.clip(p, 0, None))
    dp = np.diff(np.concatenate([[0.0], pp]))
    best = 0.0
    idx = np.unique(np.linspace(0, len(tt) - 1, 300).astype(int))
    for n in idx:
        dt = tt[n] - tt[:n + 1]
        best = max(best, float(np.sum(dp[:n + 1] * k * np.sqrt(np.clip(dt, 0, None)))))
    return best

def pin_injection(d, ref, part, mask, mode, limit):
    peak = 0.0
    location = ''
    for pin, net_name in part['pins'].items():
        if pin in ('7', '9'):
            continue
        for side, direction in (('H', 'to VDD'), ('L', 'from VSS')):
            key = 'i(@%s[id])' % ename('D', '%s_P%s%s' % (ref, pin, side)).lower()
            if key not in d:
                continue
            current = float(d[key][mask].max())
            if current > peak:
                peak = current
                location = '%s pin %s (%s). ' % (direction, pin, net_name)
    result = row(ref, part['value'], 'Pin injection current max (%s)' % mode, peak, limit, 'A',
                 note=location + 'Project screening limit %g mA' % (limit * 1e3))
    if result['verdict'] == 'PASS' and peak > 1e-6:
        result['verdict'] = 'EXC'
    return result

def stress(d, meta, window=None, skip=(), expect=None, accept=None, injection_event=None):
    full_trace = d
    t = d['time']
    if window:
        m = (t >= window[0]) & (t <= window[1])
        d = {k: v[m] for k, v in d.items()}
        t = d['time']
    rows = []
    for ref, p in meta['parts'].items():
        if ref in skip:
            continue
        kind = p['kind']; val = p['value']; rt = PARTS.get(val, {})
        try:
            if kind == 'fet':
                vds = vdiff(d, p['d'], p['s']); vgs = vdiff(d, p['g'], p['s'])
                i = cur(d, 'i(@%s[id])' % ename('M', ref).lower())
                pw = vds * i
                r_vds = row(ref, val, 'Vds max', vds.max(), rt.get('vds_max'), 'V')
                if r_vds['verdict'] == 'FAIL' and rt.get('vspike') and vds.max() <= rt['vspike']:
                    t_over = integ(t, (vds > rt['vds_max']).astype(float))
                    if t_over <= rt['vspike_t']:
                        r_vds['verdict'] = 'PASS'
                        r_vds['note'] = 'above %g V for %.2g us: inside the %g V / %g us VDS spike rating' % (rt['vds_max'], t_over * 1e6, rt['vspike'], rt['vspike_t'] * 1e6)
                if r_vds['verdict'] == 'FAIL' and rt.get('eas'):
                    ea = integ(t, np.where(vds > rt['vds_max'], np.clip(vds * i, 0, None), 0.0))
                    r_vds['note'] = 'avalanche energy %.3g mJ vs EAS %.3g mJ' % (ea * 1e3, rt['eas'] * 1e3)
                    if ea < rt['eas']:
                        r_vds['verdict'] = 'AVALANCHE'
                rows.append(r_vds)
                r_vgs = row(ref, val, 'Vgs max / min', max(vgs.max(), -vgs.min()), rt.get('vgs_max'), 'V',
                            note='%+.1f / %+.1f V' % (vgs.max(), vgs.min()))
                rows.append(r_vgs)
                ipk_raw = float(np.abs(i).max())
                # IDM is a microsecond-scale rating: judge the peak averaged over 100 ns, so that
                # nanosecond capacitive spikes at a voltage step are not counted as drain current
                if len(t) > 2 and t[-1] - t[0] > 200e-9:
                    tg = np.arange(t[0], t[-1], 5e-9)
                    ig = np.abs(np.interp(tg, t, i))
                    ipk = float(np.convolve(ig, np.ones(20) / 20, mode='valid').max())
                else:
                    ipk = ipk_raw
                if rt.get('idm') and ipk > 0:
                    tw = max(integ(t, i * i) / ipk ** 2, 1e-12)
                    sc = min(3.0, max(1.0, math.sqrt(10e-6 / tw)))
                    rows.append(row(ref, val, 'Id peak', ipk, rt['idm'] * sc, 'A',
                                    note='100 ns average (instantaneous %.3g A); IDM %g A (10 us) scaled by equal I2t to %.3g us width (max 3x)' % (ipk_raw, rt['idm'], tw * 1e6)))
                else:
                    rows.append(row(ref, val, 'Id peak', ipk, rt.get('idm'), 'A'))
                k = ZTH_K.get(val)
                if k:
                    dtj = tj_rise(t, pw, k)
                    rows.append(row(ref, val, 'Tj rise (Zth est.)', dtj, TJMAX - TCASE, 'K',
                                    note='E = %.3g mJ, Ppk = %.0f W; case %g degC assumed' % (integ(t, np.clip(pw, 0, None)) * 1e3, pw.max(), TCASE)))
            elif kind == 'bjt':
                vce = vdiff(d, p['c'], p['e']); ic = cur(d, 'i(@%s[ic])' % ename('Q', ref).lower())
                rows.append(row(ref, val, '|Vce| max', np.abs(vce).max(), rt.get('vce_max'), 'V'))
                rows.append(row(ref, val, '|Ic| peak', np.abs(ic).max(), rt.get('ic_max'), 'A'))
                if rt.get('pd') and t[-1] - t[0] > 5e-3:
                    pav = integ(t, vce * ic) / (t[-1] - t[0])
                    rows.append(row(ref, val, 'Power (window average)', pav, rt['pd'] * 0.72, 'W',
                                    note='Pd %g W at 25 degC derated to 60 degC ambient (x0.72)' % rt['pd']))
            elif kind == 'diode':
                a, k_ = p['nets']
                vr = vdiff(d, k_, a); i = cur(d, 'i(@%s[id])' % ename('D', ref).lower())
                if rt.get('vrrm'):
                    rows.append(row(ref, val, 'Reverse V max', vr.max(), rt.get('vrrm'), 'V'))
                ipk = float(i.max())
                if rt.get('ifsm') and ipk > 0.1:
                    i2t = integ(t, np.clip(i, 0, None) ** 2)
                    tw = max(i2t / ipk ** 2, 1e-9)          # equivalent rectangular width
                    k = 0.5 if rt['t_ifsm'] > 1e-4 else 1.0   # 8.3 ms half-sine vs rectangular rating
                    allowed = rt['ifsm'] * min(10.0, max(1.0, math.sqrt(k * rt['t_ifsm'] / tw)))
                    rows.append(row(ref, val, 'Forward I peak (pulse-scaled)', ipk, allowed, 'A',
                                    note='IFSM %g A at %g ms scaled by equal I2t to %.2f us width (max 10x)' % (rt['ifsm'], rt['t_ifsm'] * 1e3, tw * 1e6)))
                else:
                    rows.append(row(ref, val, 'Forward I peak', ipk, None, 'A'))
            elif kind == 'tvs':
                a, k_ = p['nets']
                xd = ename('X', ref).lower()
                i1 = cur(d, 'i(@d.%s.d1[id])' % xd)
                v = vdiff(d, a, k_)
                pw = np.abs(v * i1)
                pk, e, w = pulse_width_eff(t, pw)
                allowed = tvs_allowed(rt['ppk_1000us'], w) if w > 0 else None
                rows.append(row(ref, val, 'Clamp |V| max', np.abs(v).max(), None, 'V'))
                rows.append(row(ref, val, 'I peak', np.abs(i1).max(), None, 'A'))
                if pk > 1:
                    rows.append(row(ref, val, 'Peak power (sqrt-t rating)', pk, allowed, 'W',
                                    note='E = %.3g mJ, eq. width %.1f us' % (e * 1e3, w * 1e6)))
            elif kind == 'cap':
                a, b = p['nets']; v = np.abs(vdiff(d, a, b))
                rows.append(row(ref, val, '|V| max', v.max(), p.get('rating'), 'V', note=p.get('note', '')))
            elif kind == 'fuse':
                i = cur(d, 'i(v.%s.vs)' % ename('X', ref).lower())
                i2t = integ(t, i * i)
                opened = ('v(%s.m)' % ename('X', ref).lower()) in d and d['v(%s.m)' % ename('X', ref).lower()].max() > 1.0
                rows.append(row(ref, val, 'I2t in window', i2t, rt['i2t_melt'], 'A2s',
                                note='limit = nominal melting I2t' + ('; fuse OPENED in the simulation' if opened else '')))
                rows.append(row(ref, val, '|I| peak', np.abs(i).max(), None, 'A'))
            elif kind == 'ptc':
                a, b = p['nets']; v = np.abs(vdiff(d, a, b))
                rows.append(row(ref, val, '|V| max', v.max(), rt.get('vmax'), 'V', note='Vmax applies in the tripped state'))
                rows.append(row(ref, val, '|I| peak', v.max() / max(p.get('r', 6.0), 1e-3), None, 'A',
                                note='PTC taken as %g ohm (not tripping in this window)' % p.get('r', 6.0)))
            elif kind == 'efuse':
                lim = PIN_LIMITS['TPS26600PWPR']
                vin = vdiff(d, p['inn'], p['gnd']); vio = vdiff(d, p['inn'], p['out']); vo = vdiff(d, p['out'], p['gnd'])
                rows.append(row(ref, val, 'IN-GND max', vin.max(), lim['in_gnd'][1], 'V'))
                rows.append(row(ref, val, 'IN-GND below 0 V', max(0.0, -vin.min()), -lim['in_gnd'][0], 'V', note='min %.1f V' % vin.min()))
                r_rev = row(ref, val, 'IN-OUT reverse', max(0.0, -vio.min()), -lim['in_out'][0], 'V', note='min %.1f V' % vio.min())
                if r_rev['verdict'] == 'FAIL':
                    over = (t[vio < -60].max() - t[vio < -60].min()) if (vio < -60).any() else 0.0
                    if -vio.min() <= 70:
                        r_rev['verdict'] = 'MARGINAL'
                        r_rev['note'] += '; beyond the -60 V rating for %.1f us; inside -70 V (10 ms, 25 degC only)' % (over * 1e6)
                rows.append(r_rev)
                rows.append(row(ref, val, 'IN-OUT max', vio.max(), lim['in_out'][1], 'V'))
                rows.append(row(ref, val, 'OUT-GND below 0 V', max(0.0, -vo.min()), 0.3, 'V', note='min %.2f V (abs max -0.3 V)' % vo.min()))
                ip = cur(d, 'i(v.%s.vs)' % ename('X', ref).lower())
                rows.append(row(ref, val, 'Current peak', np.abs(ip).max(), None, 'A'))
            elif kind == 'ldo':
                v = vdiff(d, p['vin'], p['gnd'])
                vlo, vhi = PIN_LIMITS[val]['vin']
                rows.append(row(ref, val, 'VIN max', v.max(), vhi, 'V'))
                rows.append(row(ref, val, 'VIN below 0 V', max(0.0, -v.min()), -vlo, 'V', note='min %.2f V' % v.min()))
            elif kind == 'mcu':
                vdd = vdiff(d, p['vdd'], p['vss'])
                rows.append(row(ref, val, 'VDD max', vdd.max(), 6.0, 'V'))
                if injection_event is None:
                    rows.append(pin_injection(d, ref, p, slice(None), 'normal', MCU_INJECTION_NORMAL))
                else:
                    times = full_trace['time']
                    event = (times >= injection_event[0]) & (times <= injection_event[1])
                    for mask, mode, limit in ((event, 'transient', MCU_INJECTION_TRANSIENT),
                                              (~event, 'normal', MCU_INJECTION_NORMAL)):
                        if mask.any():
                            rows.append(pin_injection(full_trace, ref, p, mask, mode, limit))
            elif kind == 'lm393':
                pins = p['pins']
                for pn, half, dn in (('3', 'A', 'dsp'), ('2', 'A', 'dsn'), ('5', 'B', 'dsp'), ('6', 'B', 'dsn')):
                    v = V(d, pins[pn])
                    key = 'i(@d.%s.%s[id])' % (ename('X', ref + half).lower(), dn)
                    ineg = float(d[key].max()) if key in d else 0.0
                    rows.append(row(ref, val, 'Input pin %s current below -0.3 V' % pn, max(0.0, ineg), 0.05, 'A',
                                    note='min %.2f V; abs max allows 50 mA input current below -0.3 V (LM393 family)' % v.min()))
                    rows.append(row(ref, val, 'Input pin %s max' % pn, v.max(), 36, 'V'))
            elif kind == 'iso':
                v = vdiff(d, p['vi'], p['gnd']); vdd = vdiff(d, p['vdd'], p['gnd'])
                rows.append(row(ref, val, 'VI2 above VDDB', max(0.0, float((v - vdd).max())), 0.5, 'V'))
                rows.append(row(ref, val, 'VI2 below 0 V', max(0.0, -v.min()), 0.5, 'V', note='min %.2f V' % v.min()))
            elif kind == 'iso2':
                lim = PIN_LIMITS['CA-IS3721CLS']
                for side, (vdd_n, gnd_n, vi_n, vo_n) in zip('AB', p['sides']):
                    vdd = vdiff(d, vdd_n, gnd_n); vi = vdiff(d, vi_n, gnd_n)
                    rows.append(row(ref, val, 'VDD%s max' % side, vdd.max(), lim['vdd'][1], 'V'))
                    rows.append(row(ref, val, 'VI%s above VDD%s' % ('1' if side == 'A' else '2', side), max(0.0, float((vi - vdd).max())), 0.5, 'V'))
                    rows.append(row(ref, val, 'VI%s below 0 V' % ('1' if side == 'A' else '2'), max(0.0, -vi.min()), 0.5, 'V', note='min %.2f V' % vi.min()))
            elif kind == 'shunt':
                lim = PIN_LIMITS['CJ431']
                vka = vdiff(d, p['k'], p['a'])
                ik = cur(d, 'i(@b.%s.bk[i])' % ename('X', ref).lower())
                rows.append(row(ref, val, 'VKA max', vka.max(), lim['vka'][1], 'V'))
                rows.append(row(ref, val, 'IKA max', np.abs(ik).max(), lim['ika'], 'A'))
            elif kind == 'opamp':
                lim = PIN_LIMITS['LM2904DR2G']; pins = p['pins']
                vcc = vdiff(d, pins['8'], pins['4'])
                rows.append(row(ref, val, 'VCC max', vcc.max(), lim['vcc'][1], 'V'))
                for pn, half, dn in (('3', 'A', 'dsp'), ('2', 'A', 'dsn')):
                    v = vdiff(d, pins[pn], pins['4'])
                    key = 'i(@d.%s.%s[id])' % (ename('X', ref + half).lower(), dn)
                    ineg = float(d[key].max()) if key in d else 0.0
                    rows.append(row(ref, val, 'Input pin %s max' % pn, v.max(), lim['inp'][1], 'V'))
                    rows.append(row(ref, val, 'Input pin %s current below -0.3 V' % pn, max(0.0, ineg), lim['iin'], 'A',
                                    note='min %.2f V' % v.min()))
                xa = ename('X', ref + 'A').lower()
                isrc = d.get('i(@b.%s.bsrc[i])' % xa); isnk = d.get('i(@b.%s.bsnk[i])' % xa)
                if isrc is not None:
                    rows.append(row(ref, val, 'Output A source current peak', np.abs(isrc).max(), None, 'A', note='internal limit 30 mA (model)'))
                    rows.append(row(ref, val, 'Output A sink current peak', np.abs(isnk).max(), None, 'A', note='internal limit 20 mA (model)'))
                for dn in ('dol', 'dov'):
                    key = 'i(@d.%s.%s[id])' % (xa, dn)
                    if key in d:
                        rows.append(row(ref, val, 'Output A pin diode %s current peak' % ('to 0 V' if dn == 'dol' else 'to VCC'), float(d[key].max()), 0.01, 'A',
                                        note='ESD/substrate structure; 10 mA screening limit (est.)'))
            elif kind == 'at8236':
                lim = PIN_LIMITS['AT8236']
                vm = vdiff(d, p['vm'], p['gnd']); ls = vdiff(d, p['lss'], p['gnd'])
                rows.append(row(ref, val, 'VM max', vm.max(), lim['vm'][1], 'V'))
                rows.append(row(ref, val, 'ISEN max', ls.max(), lim['isen'][1], 'V'))
                rows.append(row(ref, val, 'ISEN below 0 V', max(0.0, -ls.min()), 0.3, 'V', note='min %.2f V' % ls.min()))
                xs = ename('X', ref).lower()
                ipk = max(np.abs(d.get('i(v.%s.vh1)' % xs, [0])).max(), np.abs(d.get('i(v.%s.vh2)' % xs, [0])).max(),
                          np.abs(d.get('i(v.%s.vls1)' % xs, [0])).max(), np.abs(d.get('i(v.%s.vls2)' % xs, [0])).max())
                rows.append(row(ref, val, 'Output current peak', ipk, lim['iout_peak'], 'A'))
            elif kind == 'photorelay':
                vo = vdiff(d, p['d1'], p['d2'])
                rows.append(row(ref, val, '|V| output max', np.abs(vo).max(), rt['voff'], 'V'))
                xs = ename('X', ref).lower()
                key = 'i(@b.%s.bout[i])' % xs
                if key in d:
                    io = np.abs(d[key])
                    rows.append(row(ref, val, 'Output current peak', io.max(), rt['ionp'], 'A', note=rt.get('ionp_note', '')))
        except KeyError as e:
            rows.append(row(ref, val, 'not evaluated', 0, None, '', note='missing vector: %s' % str(e)[:80]))
    for r in rows:
        why = (expect or {}).get((r['ref'], r['quantity']))
        if why and r['verdict'] == 'FAIL':
            r['verdict'] = 'EXPECTED'; r['note'] = (r['note'] + '; ' if r['note'] else '') + why
    apply_accept(rows, accept)
    return rows

def apply_accept(rows, accept):
    """Accepted exceptions that hold only while another row (cond) passes; the cond row must exist."""
    for r in rows:
        a = (accept or {}).get((r['ref'], r['quantity']))
        if a and r['verdict'] == 'FAIL':
            why, cond = a
            cr = [x for x in rows if (x['ref'], x['quantity']) == cond]
            if cr and all(x['verdict'] in ('PASS', 'INFO') for x in cr):
                r['verdict'] = 'EXC'; r['note'] = (r['note'] + '; ' if r['note'] else '') + why
    return rows

def worst(rows_by_run):
    """Combine rows from many runs: keep the highest ratio per (ref, quantity)."""
    best = {}
    for run, rows in rows_by_run.items():
        for r in rows:
            key = (r['ref'], r['quantity'])
            score = r['ratio'] if r['ratio'] is not None else abs(r['value']) * 1e-12
            if key not in best or score > best[key][0]:
                best[key] = (score, dict(r, run=run))
    return [v[1] for v in best.values()]
