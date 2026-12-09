"""Short-pulse thermal estimate for the TLP175A output MOSFETs.

The datasheet gives only a 300 mA / 100 ms pulse rating. Scaling that rating to a
pulse of a few microseconds with the usual sqrt(t) law is not conservative here: at
100 ms the heat has spread through the whole package, while a microsecond pulse
heats only a thin layer of the MOSFET die under its active area. This model treats
each MOSFET as a disc-shaped heat source on a semi-infinite silicon body
(Carslaw and Jaeger, temperature at the centre of a uniformly heated disc):

    Z(t) = 2 q sqrt(a t) / k * (1/sqrt(pi) - ierfc(r / (2 sqrt(a t)))),   q = 1 / (pi r^2)

and superposes the power waveform (Duhamel). It ignores the die attach and lead
frame, which only matter after tens of microseconds, so for the pulses checked
here it gives an upper estimate for a given active area.

Inputs that are estimates (stated in every result):
  * active area per MOSFET: not published. The two series MOSFETs share
    RON = 25 ohm typ, 12.5 ohm each; with a specific on-resistance of about
    2...4 mOhm cm2 (60 V DMOS at photovoltaic gate drive) that is 0.016...0.032 mm2.
    The check uses 0.03 mm2, the kinder end; README gives the sensitivity.
  * silicon k = 100 W/(m K) (about 150 at 25 degC, lower when hot), rho*c = 1.63 MJ/(m3 K).
  * power split equally between the two MOSFETs (both fully on).
  * start temperature 50 degC (highest specified ambient), limit Tj = 125 degC (datasheet).
"""
import math
import numpy as np

K_SI = 100.0
RHO_C_SI = 1.63e6
AREA_MM2 = 0.03
T_START = 50.0
TJ_MAX = 125.0

def ierfc(x):
    return math.exp(-x * x) / math.sqrt(math.pi) - x * math.erfc(x)

def z_disc(tau, radius, k=K_SI, rho_c=RHO_C_SI):
    """Centre temperature rise per watt, tau seconds after a 1 W step."""
    if tau <= 0:
        return 0.0
    s = math.sqrt(k / rho_c * tau)
    q = 1.0 / (math.pi * radius * radius)
    return 2.0 * q * s / k * (1.0 / math.sqrt(math.pi) - ierfc(radius / (2.0 * s)))

def peak_rise(t, p, area_mm2=AREA_MM2, k=K_SI, n=2000):
    """Peak temperature rise of one MOSFET for the power waveform p(t) in that MOSFET."""
    radius = math.sqrt(area_mm2 * 1e-6 / math.pi)
    tt = np.linspace(t[0], t[-1], n)
    pp = np.interp(tt, t, p)
    dp = np.diff(np.concatenate([[0.0], pp]))
    steps = np.nonzero(np.abs(dp) > 1e-12)[0]
    best = 0.0
    for m in range(0, n, 4):
        j = steps[steps <= m]
        if len(j):
            best = max(best, float(sum(dp[i] * z_disc(tt[m] - tt[i], radius, k) for i in j)))
    return best

def relay_tj(t, i_out, ron, area_mm2=AREA_MM2, k=K_SI, t_start=T_START):
    """Peak junction temperature of the hotter output MOSFET (current i_out, total RON)."""
    p_each = np.asarray(i_out) ** 2 * ron / 2.0
    return t_start + peak_rise(np.asarray(t), p_each, area_mm2, k)
