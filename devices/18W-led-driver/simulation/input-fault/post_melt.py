"""Sensitivity to assumed output fuse clearing. Python 3.9+, ngspice 47."""
import csv
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import math
import re
from check import HERE, NET, START, check_board, run, stress

RAW = (NET / "S1_hjc_+500V_loadon_24V_25C.cir").read_text()
SMALL = check_board(RAW) == 8
PART, UP, PIN, MELT, OHMS = (("3", "VBUS", "_24V", 0.0276, 0.106) if SMALL else
                              ("1", "_24V", "N_F1_2", 0.064, 0.057))
COLUMNS = ("bus_V", "prospective_A", "source_limit_A", "source_cap_uF", "loop_uH",
           "step_ns", "nominal_melt_us", "assumed_delay_us", "fade_us", "I_melt_A", "to_melt_I2t_A2s",
           "I_plus_1us_A", "I_plus_10us_A", "I_plus_50us_A", "I_plus_100us_A",
           "added_I2t_A2s", "F2_total_I2t_A2s", "VBUS_max_V", "rail_min_V",
           "rail_max_V", "output_fuse_abs_max_V", "rail_end_V")
DURATION = 100e-6


def deck(volts, available, inductance, cap, step, fade_start=None, fade_us=0.5):
    # Same on-state lamp, DATA and bus nodes as the original test. No surge source.
    text = RAW.split("* bus supply ")[0] + "\nLdpu " + RAW.split("\nLdpu ")[1].split(".save")[0]
    text, count = re.subn(r"(?m)^XF2 n24V_CONN VBUS FUSEX .*",
                          "VF2 n24V_CONN sense2 0\nRF2 sense2 VBUS 0.0625", text)
    if count != 1 or "XD1 VBUS 0 SMDJ28_HJC25" not in text or "VSUP " in text or "Rlamp " not in text:
        raise ValueError("Check bus fixture")
    # Prescribe a one-way decrease in conductance. No inference about arc physics.
    branch = f"Vout {UP} fs 0\n"
    # Keep the pre-event topology identical on all replays.
    if fade_start is None:
        fade_start = 1.0
    branch += (f"Vclosed closed 0 PWL(0 1 {fade_start:.14g} 1 {fade_start+fade_us*1e-6:.14g} 0)\n"
               f"Bpath fs {PIN} I=V(fs,{PIN})*(V(closed)/{OHMS}+1n)")
    text, count = re.subn(rf"(?m)^XF{PART} {UP} {PIN} FUSEX .*", branch, text)
    if count != 1 or "XF" + PART + " " in text:
        raise ValueError("Check output fuse")
    if available:
        supply = (f"Rset src sh {volts/available-0.01}\nRsh sh feed 10m\n" +
                  ("Lwire feed n24V_CONN 1u" if inductance else "Vwire feed n24V_CONN 0"))
    else:
        supply = ("Blimit src port I=min(4,V(src,port)/0.01)\n"
                  "Rwire port feed 24m\nLwire feed n24V_CONN 650n\n"
                  f".nodeset v(port)={volts} v(n24V_CONN)={volts} v(VBUS)={volts} v(_24V)={volts}")
        if cap:
            supply += "\nCsup port ec 1000u\nResr ec 0 30m"
    end = 1.1e-3 if not available and not cap and SMALL else 230e-6
    text += f"""
* Local parasitics on the otherwise ideal DATA current source / choke junction
Cdpu dpu 0 10p
Rdpu dpu 0 10Meg
Vsrc src 0 {volts}
{supply}
Vctl ctl 0 PWL(0 0 100u 0 100.5u 1)
Bfault {PIN} 0 I=V({PIN})*(1p+1000*V(ctl)^4)
.options method=gear reltol=1e-4 abstol=1e-10 itl4=150 chgtol=1e-15
.tran {step}n {end} 0 {step}n
"""
    data = run(text, f"i(vout) i(vf2) v(vbus) v({UP}) v({PIN}) i(vsrc)", end)
    if not available and max(-r[6] for r in data) > 4.001:
        raise ValueError("Source limit exceeded")
    if not 0.85*volts < next(x[5] for x in data if x[0] >= START) < 1.01*volts:
        raise ValueError("Review initial conditions")
    return data


def at(rows, t):
    for i, b in enumerate(rows):
        if b[0] >= t:
            a = rows[i-1]
            return tuple(x+(y-x)*(t-a[0])/(b[0]-a[0]) for x, y in zip(a, b))
    raise ValueError("Incomplete observation window")


def study(case):
    volts, available, inductance, cap, step = case
    print("Starting", case, flush=True)
    cold = deck(*case)
    _, _, us = stress(cold, 1, MELT)
    if us is None:
        raise ValueError(f"No melt estimate: {case}")
    t = START + us*1e-6
    result = []
    for delay, fade in [(None, None), (0, 0.5), (10, 0.5), (50, 0.5)]:
        data = cold if delay is None else deck(*case, t + delay*1e-6, fade)
        t1 = t+DURATION
        stop = at(data,t1)
        pre = [r for r in data if r[0] < t]
        after = [at(data,t)] + [r for r in data if t < r[0] < t1] + [stop]
        _, before, _ = stress(pre+after[:1], 1, MELT)
        _, added, _ = stress(after, 1, MELT)
        _, total, _ = stress(pre+after, 2, 8.20)
        if not math.isclose(before, MELT, rel_tol=0.002):
            raise ValueError((case, delay, before, MELT))
        if delay is not None and abs(stop[1]) > 1e-6:
            raise ValueError("Prescribed opening did not finish")
        result.append((volts, available or "", "" if available else 4, "" if available else cap,
                       inductance, step, us, "conducting" if delay is None else delay,
                       fade or "", after[0][1], before, *(at(after, t+n*1e-6)[1] for n in (1,10,50,100)),
                       added, total, max(r[3] for r in after), min(r[4] for r in after),
                       max(r[4] for r in after), max(abs(r[4]-r[5]) for r in after),stop[4]))
    print("Done",case,flush=True)
    return result


if __name__ == "__main__":
    cases = [(v,a,l,0,10) for v,a,l in product((20,24,26),(160,176),(0,1))]
    cases += [(24,0,0.65,c,10) for c in (0,1000)]
    cases += [(26,176,1,0,5),(24,0,0.65,1000,5)]
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = [r for group in pool.map(study,cases) for r in group]
    with (HERE/"post_melt.csv").open("w",newline="") as stream:
        writer = csv.writer(stream,lineterminator="\n")
        writer.writerow(COLUMNS)
        for row in rows:
            writer.writerow(round(value,8) if isinstance(value,float) else value for value in row)
