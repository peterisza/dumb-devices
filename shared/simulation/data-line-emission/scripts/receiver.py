"""CISPR 16 band B receiver emulation (150 kHz - 30 MHz, 9 kHz RBW) for a periodic waveform.

Input: one period of a signal, uniformly sampled. Output per frequency: peak, quasi-peak and
average readings in dB(unit) as a CISPR receiver would indicate them (sine -> its rms value).
QP detector: charge 1 ms, discharge 160 ms, meter 160 ms (band B); the reading is the steady
periodic detector output averaged by the meter.
"""
import numpy as np

RBW = 9e3
TC, TD = 1e-3, 160e-3


def readings(x, dt, freqs, n_env=2048):
    N = len(x); T = N * dt
    X = np.fft.rfft(x)
    fk = np.fft.rfftfreq(N, dt)
    a = np.log(2) / (RBW / 2) ** 2        # amplitude 0.5 (-6 dB) at +/- 4.5 kHz
    out = []
    for f0 in freqs:
        sel = np.where(np.abs(fk - f0) < 4 * RBW)[0]
        H = np.exp(-a * (fk[sel] - f0) ** 2)
        Z = np.zeros(n_env, complex)
        k0 = int(round(f0 * T))
        idx = (sel - k0) % n_env
        np.add.at(Z, idx, X[sel] * H)
        env = np.abs(np.fft.ifft(Z)) * n_env * 2 / N      # analytic-signal envelope (amplitude)
        rms = env / np.sqrt(2)                               # sine amplitude A reads A/sqrt(2)
        pk = rms.max(); av = rms.mean()
        qp = quasi_peak(rms, T / n_env)
        out.append((pk, qp, av))
    return np.array(out)


def quasi_peak(e, dt, periods=None):
    T = len(e) * dt
    periods = periods or int(np.ceil(8 * TD / T)) + 2
    v = 0.0
    kc, kd = 1 - np.exp(-dt / TC), 1 - np.exp(-dt / TD)
    acc = []
    for p in range(periods):
        last = p == periods - 1
        vals = []
        for s in e:
            v = v + (s - v) * kc if s > v else v - v * kd
            if last:
                vals.append(v)
        if last:
            return float(np.mean(vals))


def db(x, ref=1e-6):
    return 20 * np.log10(np.maximum(x, 1e-30) / ref)


def selftest():
    """CISPR 16-1-1 band B pulse calibration: impulses of 0.316 uVs e.m.f. at 100 Hz must read
    66 dBuV QP (same as a 2 mV rms sine, also e.m.f.), within +/-1.5 dB."""
    dt = 50e-9; T = 10e-3; N = int(T / dt)
    x = np.zeros(N); x[0] = 0.316e-6 / dt
    r = readings(x, dt, [1e6])
    s = np.sin(2 * np.pi * 1e6 * np.arange(N) * dt) * 2e-3 * np.sqrt(2)
    r2 = readings(s, dt, [1e6])
    return db(r[0]), db(r2[0])


if __name__ == '__main__':
    p, s = selftest()
    print('pulse 0.316 uVs @100 Hz: pk %.1f qp %.1f av %.1f dBuV (QP should be 66 +/-1.5)' % tuple(p))
    print('sine 2 mV rms: pk %.1f qp %.1f av %.1f dBuV (all should be 66.0)' % tuple(s))
