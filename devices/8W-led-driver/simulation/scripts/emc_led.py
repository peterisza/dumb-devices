"""Bus-port conducted emission of the LED drivers' PWM (same bench as 4ch-contact-input/simulation/scripts/emc.py).

Usage (from the repository root): python3 devices/<device>/simulation/scripts/emc_led.py devices/<device>
Bench: 24 V supply -> two 50 uH / 50 ohm V-AMNs -> bus terminals; DATA idle with the controller pull-up; lamp on
3 m of cable as in the device's own tests; PWM 1.25 kHz from the MCU pin (the device's TIM1 break logic stays
active). 20 PWM periods are simulated and the last one is analysed with the CISPR band B receiver emulation.
"""
import os, sys, json, copy
import numpy as np
DEVDIR = os.path.abspath(sys.argv[1]); PKG = os.path.join(DEVDIR, 'simulation'); HERE = os.path.join(PKG, 'scripts')
sys.path.insert(0, HERE)
os.environ['DD_SCH'] = os.path.dirname(DEVDIR)
import dd, runner, receiver
from dd import net
from bench import pullup20mA, load_cable
dd.LIBS = [os.path.join(PKG, 'models', 'models.lib'), os.path.join(PKG, 'models', 'efuse_at8236.lib')]
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt

FPWM = 1.25e3; PER = 1 / FPWM; NPER = 20

def lim_current(f):
    qp = np.where(f < 0.5e6, 40 - 10 * np.log10(f / 0.15e6) / np.log10(0.5 / 0.15), 30.0); return qp, qp - 10
def lim_mains(f):
    qp = np.where(f < 0.5e6, 66 - 10 * np.log10(f / 0.15e6) / np.log10(0.5 / 0.15), np.where(f < 5e6, 56.0, 60.0)); return qp, qp - 10

def amn(eut, sup, tag):
    """CISPR 16-1-2 50 ohm / 50 uH + 5 ohm V-AMN: supply -> 250 uH -> S; S -> 8 uF + 5 ohm -> reference;
    S -> 50 uH -> EUT; EUT -> 0.1 uF -> 50 ohm receiver -> reference."""
    return ['Lfeed%s %s amn%s_s 250u' % (tag, sup, tag), 'Camns%s amn%s_s amn%s_x 8u' % (tag, tag, tag),
            'Ramns%s amn%s_x pe 5' % (tag, tag), 'Lamn%s amn%s_s %s 50u' % (tag, tag, net(eut)),
            'Camn%s %s amn%s_c 0.1u' % (tag, net(eut), tag), 'Rmeas%s amn%s_c pe 50' % (tag, tag)]

if os.path.basename(DEVDIR) == '8W-led-driver':
    import dev_8w as dev
    LEDP = dev.LEDP
    CASES = [('pwm50_0.5A', 'one channel, 50 % duty, 0.5 A (48 ohm lamp, design point)', {'16': 'V(pwm1)'}, [(LEDP, 'OUT', 48)], 0.5),
             ('pwm50_0.33A', 'one channel, 50 % duty, 0.33 A (72 ohm lamp, 8 W)', {'16': 'V(pwm1)'}, [(LEDP, 'OUT', 72)], 0.5)]
else:
    import dev_18w as dev
    LEDP = dev.LEDP
    CASES = [('ch1_pwm50_0.75A', 'channel 1 only, 50 % duty, 0.75 A (32 ohm lamp, full 18 W)', {'16': 'V(pwm1)'}, [(LEDP, 'OUT1', 32)], 0.5),
             ('complementary_2x0.75A', 'both channels 50 % duty in antiphase, 0.75 A each (tunable white)',
              {'16': 'V(pwm1)', '13': 'V(pwm2)'}, [(LEDP, 'OUT1', 32), (LEDP, 'OUT2', 32)], 0.5)]

def run_case(name, pins, lamps, duty):
    comps, src = runner.load_device(dev.DEV)
    cfg = copy.deepcopy(dev.BASE)
    brk = dev.BRK
    cfg['mcu'] = dict(cfg['mcu'], **{k: '(%s && %s > 2.5) ? 5 : 0' % (brk, v) for k, v in pins.items()})
    lines, meta = dd.build(comps, cfg)
    T = {}
    L = ['Vsup sp sn 24', 'Rsupdc sn pe 10Meg'] + amn('24V_CONN', 'sp', 'P') + amn('GND', 'sn', 'N') + ['Rpe pe 0 10Meg']
    L += pullup20mA('24V_CONN', 'DATA') + dev.extras(T, cfg)
    ton = duty * PER
    L += ['Vpwm1 pwm1 0 PULSE(0 5 %g 10n 10n %g %g)' % (0.2e-3, ton, PER),
          'Vpwm2 pwm2 0 PULSE(0 5 %g 10n 10n %g %g)' % (0.2e-3 + ton, ton, PER)]
    for i, (p, n, r) in enumerate(lamps):
        L += load_cable(p, 'lp%d' % i, 3.0, name='LCP%d' % i) + load_cable(n, 'ln%d' % i, 3.0, name='LCN%d' % i)
        L += ['Rlamp%d lp%d ln%d %g' % (i, i, i, r)]
    allines = lines + L + [runner.dd_ic(dict(dev.ICS))]
    return dd.run(name, allines, 0.2e-3 + NPER * PER, 20e-9, os.path.join(PKG, '_emc', name), maxstep=0.25e-6)

def analyse(d):
    t = d['time']; t0 = 0.2e-3 + (NPER - 1) * PER
    dt = 10e-9; N = int(round(PER / dt)); tu = t0 + np.arange(N) * dt
    sig = {'V AMN 24 V line': np.interp(tu, t, dd.cur(d, 'i(@rmeasp[i])')) * 50,
           'I bus 24 V wire': np.interp(tu, t, dd.cur(d, 'i(lamnp)'))}
    freqs = np.geomspace(150e3, 30e6, 70)
    res = {'freqs': freqs.tolist()}
    for k, x in sig.items():
        # remove the slow drift across the analysed period (the AMN's 250 uH / 8 uF and the board's bulk
        # capacitors settle over many ms); otherwise the wrap-around step of the periodic analysis leaks into the band
        x = x - (x[0] + (x[-1] - x[0]) * np.arange(len(x)) / len(x)); x = x - x.mean()
        r = receiver.readings(x, dt, freqs)
        res[k] = dict(pk=receiver.db(r[:, 0]).tolist(), qp=receiver.db(r[:, 1]).tolist(), av=receiver.db(r[:, 2]).tolist())
    wf = {k: v[::20].tolist() for k, v in sig.items()}; wf['t'] = (tu[::20] - t0).tolist()
    # lamp current for the record
    return res, wf

if __name__ == '__main__':
    out = os.path.join(PKG, 'emc'); os.makedirs(out, exist_ok=True)
    rows = []
    D = {}
    for name, desc, pins, lamps, duty in CASES:
        d = run_case(name, pins, lamps, duty)
        res, wf = analyse(d)
        D[name] = (desc, res, wf)
        json.dump(dict(desc=desc, res=res, wf=wf), open(os.path.join(out, name + '.json'), 'w'))
        f = np.array(res['freqs'])
        for k, limf in (('V AMN 24 V line', lim_mains), ('I bus 24 V wire', lim_current)):
            lq, la = limf(f); qp = np.array(res[k]['qp']); av = np.array(res[k]['av'])
            i = np.argmin(lq - qp); j = np.argmin(la - av)
            rows.append((k, name, lq[i] - qp[i], f[i], qp[i], la[j] - av[j], f[j]))
            print('%-18s %-24s QP margin %6.1f dB @ %.2f MHz (QP %.1f)  AV margin %6.1f dB @ %.2f MHz' % (k, name, lq[i] - qp[i], f[i] / 1e6, qp[i], la[j] - av[j], f[j] / 1e6))
    with open(os.path.join(out, 'summary.csv'), 'w') as fh:
        fh.write('signal,case,worst_qp_margin_db,at_mhz,qp_dbu,worst_av_margin_db,at_mhz\n')
        for r in rows:
            fh.write('%s,%s,%.1f,%.3f,%.1f,%.1f,%.3f\n' % (r[0], r[1], r[2], r[3] / 1e6, r[4], r[5], r[6] / 1e6))
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
    cols = ('tab:red', 'tab:blue')
    for ax, (k, title, limf) in zip(axes, (('V AMN 24 V line', 'Bus 24 V line, 50 uH / 50 ohm AMN (dBuV)', lim_mains),
                                         ('I bus 24 V wire', 'Bus current, 24 V wire (dBuA)', lim_current))):
        f = np.array(next(iter(D.values()))[1]['freqs']); lq, la = limf(f)
        ax.semilogx(f / 1e6, lq, 'k-', lw=1.5, label='QP limit'); ax.semilogx(f / 1e6, la, 'k--', lw=1, label='AV limit')
        for (name, (desc, res, wf)), c in zip(D.items(), cols):
            ax.semilogx(f / 1e6, res[k]['qp'], '-', color=c, lw=1.2, label=name + ' QP')
            ax.semilogx(f / 1e6, res[k]['av'], ':', color=c, lw=1, label=name + ' AV')
        ax.set_title(title, fontsize=9, loc='left'); ax.set_ylim(-40, 100); ax.grid(alpha=0.3, which='both'); ax.set_xlabel('MHz')
        ax.legend(fontsize=7)
    fig.suptitle('PWM 1.25 kHz, lamp on 3 m of cable: CISPR band B receiver emulation (QP solid, AV dotted)', fontsize=9)
    fig.tight_layout(); fig.savefig(os.path.join(out, 'spectra.png'), dpi=100)
    fig, ax = plt.subplots(1, 1, figsize=(9, 3.2))
    for (name, (desc, res, wf)), c in zip(D.items(), cols):
        ax.plot(np.array(wf['t']) * 1e3, np.array(wf['I bus 24 V wire']) * 1e3, color=c, lw=1, label=desc)
    ax.set_title('Bus current, 24 V wire (mA), last PWM period', fontsize=9, loc='left'); ax.set_xlabel('ms'); ax.grid(alpha=0.3); ax.legend(fontsize=7)
    fig.tight_layout(); fig.savefig(os.path.join(out, 'waveforms.png'), dpi=100)
