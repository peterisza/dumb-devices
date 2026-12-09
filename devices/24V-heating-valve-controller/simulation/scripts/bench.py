"""Test-bench building blocks shared by every device.

Approximate waveforms before coupling. Run this file to check the surge source.
  surge (IEC 61000-4-5 combination wave, fitted network): open circuit 1.20/50.1 us,
        short circuit 8.0/20.1 us, effective impedance 2.00 ohm
  ESD (IEC 61000-4-2 contact, simplified): 3.9 A/kV peak, 0.7 ns rise,
        2.0 A/kV at 30 ns, 1.0 A/kV at 60 ns into 2 ohm
"""
from dd import net

SUPPLY_RETURN = 'supret'

def supply(node_p, node_n, v=24.0, name='SUP', esr=0.03, cap=1e-3, ilim=6.0, t_on=0):
    """Bus power supply: ideal source, current limit (SMPS-like), output capacitor."""
    p, n = net(node_p), net(node_n)
    L = ['* bus supply %g V, %g A limit, %g uF' % (v, ilim, cap * 1e6),
         'V%s %s_s %s %g' % (name, name, n, v),
         'B%sL %s_s %s_c I=min(%g, max(-%g, V(%s_s,%s_c)/0.01))' % (name, name, name, ilim, ilim, name, name),
         'R%sB %s_s %s_c 1k' % (name, name, name),
         'C%s %s_c %s_e %g IC=%g' % (name, name, name, cap, v),
         'R%sE %s_e %s %g' % (name, name, n, esr),
         'R%sO %s_c %s 1m' % (name, name, p)]
    return L

def cable3(a_24, a_0, a_d, b_24, b_0, b_d, length, name='CAB', area=1.5, split_data_cap=False):
    """3-wire bus cable, one lumped section. 1.5 mm2: 12.1 mOhm/m per wire,
    0.65 uH/m loop (split over the two power wires), 100 pF/m DATA to return."""
    r = 0.0181 / area * length
    l = 0.65e-6 * length / 2
    c = 100e-12 * length
    L = ['* cable %g m, %g mm2' % (length, area)]
    for tag, x, y in (('P', a_24, b_24), ('N', a_0, b_0), ('D', a_d, b_d)):
        if x is None:
            continue
        if net(x).lower() == net(y).lower():
            raise ValueError(f'{name} conductor {tag} has the same node at both ends: {net(x)}')
        L += ['R%s%s %s %s_%s%s %g' % (name, tag, net(x), name, tag, 'm', r),
              'L%s%s %s_%s%s %s %g' % (name, tag, name, tag, 'm', net(y), l)]
    if a_d is not None and c > 0:
        if split_data_cap:
            c /= 2
            L.append('C%sDsrc %s %s %g' % (name, net(a_d), net(a_0), c))
        L.append('C%sD %s %s %g' % (name, net(b_d), net(b_0), c))
    return L

def pullup20mA(node_24, node_data, name='PU'):
    """Bus controller pull-up as seen by a node: 20 mA current source from the
    24 V wire, 515 ohm knee (project notes model)."""
    return ['B%s %s %s I=max(0, min(0.0192, (V(%s)-0.25-V(%s))/515))' % (name, net(node_24), net(node_data), net(node_24), net(node_data))]

GEN = dict(C=8e-6, R1=35, R2=0.696, L=8.1e-6, R3=23, Co=31e-9, Rrev=1.5, gain=1.24062)

def surge_source(voc, t0, name):
    """Bare combination generator, shared by grounded and floating couplers."""
    u0 = voc / GEN['gain']
    return ['C%s %s_c 0 %g' % (name, name, GEN['C']),
         '.ic v(%s_c)=%g' % (name, u0),
         # Keep the storage capacitor charged until the switch closes.
         'R%s1 %s_x 0 %g' % (name, name, GEN['R1']),
         # An ideal diode and series resistance damp capacitor reversal.
         # Reverse the diode with the generator polarity. It draws no current
         # during charging or the main discharge and limits the negative tail.
         f"B{name}rev {name}_x 0 I={'min' if voc > 0 else 'max'}(0,V({name}_x)/{GEN['Rrev']})",
         'S%s %s_c %s_x %s_ctl 0 SWSG' % (name, name, name, name),
         'V%sctl %s_ctl 0 PWL(0 0 %g 0 %g 1)' % (name, name, t0, t0 + 1e-9),
         'R%s2 %s_x %s_y %g' % (name, name, name, GEN['R2']),
         'L%s %s_y %s_o %g' % (name, name, name, GEN['L']),
         'R%s3 %s_o 0 %g' % (name, name, GEN['R3']),
         'C%so %s_o 0 %g' % (name, name, GEN['Co']),
         '.model SWSG SW(Ron=1m Roff=1G Vt=0.5 Vh=0.1)']

def surge(node_a, node_b, voc, t0, coupling='2ohm', name='SG'):
    """Combination-wave surge applied between node_a (+) and node_b at t0.
    coupling '2ohm': 18 uF line-line CDN; '42ohm': 40 ohm + 0.5 uF (signal lines)."""
    a, b = net(node_a), net(node_b)
    L = ['* surge %+g V %s at %g s' % (voc, coupling, t0)]
    L += surge_source(voc, t0, name)
    # generator return is node 0 of the generator; tie it to node_b through 0 ohm
    L.append('V%sret 0 %s_g 0' % (name, name))
    if coupling == '2ohm':
        L += ['C%sk %s_o %s 18u' % (name, name, a), 'R%sk %s_g %s 1m' % (name, name, b)]
    else:
        L += ['R%sk %s_o %s_k 40' % (name, name, name), 'C%sk %s_k %s 0.5u' % (name, name, a),
              'R%sr %s_g %s 1m' % (name, name, b)]
    return L

def decouple(node_sup, node_eut, name='DEC', l=1.5e-3, r=0.05):
    return ['L%s %s %s_m %g' % (name, net(node_sup), name, l), 'R%s %s_m %s %g' % (name, name, net(node_eut), r)]

def esd(node, ret, kv, t0, name='ESD'):
    """Contact discharge into node (return via ret)."""
    v = kv * 1000.0
    a, b = net(node), net(ret)
    return ['* ESD %+g kV contact into %s' % (kv, node),
            'C%s %s_c %s 172p' % (name, name, b),
            '.ic v(%s_c)=%g' % (name, v),
            'S%s %s_c %s_x %s_ctl 0 SWE' % (name, name, name, name),
            'V%sctl %s_ctl 0 PWL(0 0 %g 0 %g 1)' % (name, name, t0, t0 + 1e-11),
            'L%s %s_x %s_y 90n' % (name, name, name),
            'R%s %s_y %s 248' % (name, name, a),
            '.model SWE SW(Ron=1m Roff=1T Vt=0.5 Vh=0.1)']

def short(a, b, t0, name='SHT', r=0.01, l=10e-9, t1=None):
    """Hard short a-b closing at t0 (optionally opening at t1)."""
    pwl = 'PWL(0 0 %g 0 %g 1%s)' % (t0, t0 + 1e-9, '' if t1 is None else ' %g 1 %g 0' % (t1, t1 + 1e-9))
    return ['S%s %s %s_l %s_ctl 0 SWSH' % (name, net(a), name, name),
            'L%s %s_l %s_r %g' % (name, name, name, l),
            'R%s %s_r %s %g' % (name, name, net(b), r),
            'V%sctl %s_ctl 0 %s' % (name, name, pwl),
            '.model SWSH SW(Ron=1m Roff=1G Vt=0.5 Vh=0.1)']

def load_cable(a, b, length, area=0.75, name='LC'):
    """Two-wire load cable (lamp, actuator, valve): series R and L in one wire pair."""
    r = 2 * 0.0181 / area * length
    l = 0.7e-6 * length
    return ['R%s %s %s_m %g' % (name, net(a), name, r), 'L%s %s_m %s %g' % (name, name, net(b), l)]

def ic_line(ics):
    return '.ic ' + ' '.join('v(%s)=%g' % (net(k) if '.' not in k else k, v) for k, v in ics.items())


def check_surge():
    """Regression check at the bare output, before either coupling network."""
    import os
    from pathlib import Path
    import subprocess
    import tempfile
    import numpy as np

    with tempfile.TemporaryDirectory() as directory:
        for voltage in (500, -1000):
            for delay in (1e-6, 100e-6, 250e-6):
                peaks = []
                for short in (False, True):
                    lines = ['Combination generator calibration']
                    lines += surge_source(voltage, delay, 'SG')
                    if short:
                        lines.append('Vshort SG_o 0 0')
                    probe = 'i(Vshort)' if short else 'v(SG_o)'
                    lines += [f'.tran 10n {delay + 100e-6} {delay} 10n',
                              '.control', 'run', f'wrdata trace {probe}', '.endc', '.end']
                    Path(directory, 'test.cir').write_text('\n'.join(lines) + '\n')
                    trace = Path(directory, 'trace')
                    trace.unlink(missing_ok=True)
                    proc = subprocess.run([os.environ.get('NGSPICE', 'ngspice'), '-b', 'test.cir'],
                                          cwd=directory, capture_output=True, text=True)
                    if proc.returncode or not trace.exists():
                        raise RuntimeError(proc.stdout + proc.stderr)
                    t, signal = np.loadtxt(trace).T
                    peak = (signal * np.sign(voltage)).max()
                    target = abs(voltage) / (2 if short else 1)
                    if t[-1] < delay + 99e-6 or abs(peak / target - 1) > 0.02:
                        raise AssertionError(f'{voltage} V at {delay:g} s, {probe} peak {peak:g}, expected {target:g}')
                    normalized = signal * np.sign(voltage) / peak
                    half = t[normalized >= 0.5]
                    duration = np.ptp(half) * (1.18 if short else 1) * 1e6
                    low = 0.1 if short else 0.3
                    rise = t[normalized >= 0.9][0] - t[normalized >= low][0]
                    front = rise * (1.25 if short else 1.67) * 1e6
                    # IEC 61000-4-5:2014 Table 2 and Figures 2–3, bare source.
                    front_ok = 6.4 <= front <= 9.6 if short else 0.84 <= front <= 1.56
                    width_ok = 16 <= duration <= 24 if short else 40 <= duration <= 60
                    if not front_ok or not width_ok or normalized.min() < -0.30:
                        raise AssertionError((probe, front, duration, normalized.min()))
                    if delay == 100e-6 and voltage == 500:
                        print(f'{probe} front {front:.2f} us, duration {duration:.2f} us, undershoot {normalized.min():.1%}')
                    peaks.append(peak)
                print(f'{voltage:+d} V at {delay * 1e6:g} us, |Voc| {peaks[0]:.2f} V, '
                      f'|Isc| {peaks[1]:.2f} A, {peaks[0] / peaks[1]:.3f} ohm')


if __name__ == '__main__':
    check_surge()
