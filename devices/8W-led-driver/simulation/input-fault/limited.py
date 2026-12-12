"""8 W F3, C19 short, 4 A source sensitivity. Run with Python 3.9+ and ngspice 47."""
import csv
import re
from check import HERE, NET, START, check_board, run, stress

MELT = 0.0276
COLUMNS = ("bus_V", "supply_cap_uF", "supply_peak_A", "F2_peak_A", "F3_peak_A",
           "F3_peak_us", "C10_C11_discharge_at_peak_A", "F2_at_peak_A",
           "F3_at_nominal_melt_A", "nominal_melt_us", "F2_I2t_A2s")


def case(volts, cap, step=10, reltol=1e-4):
    raw = (NET / "S1_bus_surge_+500V_loadon_pes.cir").read_text()
    if check_board(raw) != 8 or "CC19 _24V 0 3.5e-07" not in raw:
        raise ValueError("Check F3 and C19")
    # Keep the lamp on, its cable and DATA pull-up. Remove generator and supply.
    deck = raw.split("* bus supply ")[0] + "\nLdpu " + raw.split("\nLdpu ")[1].split(".save")[0]
    deck, count = re.subn(r"(?m)^XF([23]) (\S+) (\S+) FUSEX params: r=(\S+) .*",
                          r"VF\1 \2 sense\1 0\nRF\1 sense\1 \3 \4", deck)
    if count != 2 or "VSUP " in deck or "Rlamp " not in deck:
        raise ValueError("Review fault fixture")
    # The source branch alone is capped. Csup is downstream of that control.
    reservoir = "Csup port ec 1000u\nResr ec 0 30m" if cap else ""
    end = 140 if cap else 1500
    deck += f"""
Vsrc src 0 {volts}
Blimit src port I=min(4,V(src,port)/0.01)
{reservoir}
Rwire port feed 24m
Lwire feed n24V_CONN 650n
Vctl ctl 0 PWL(0 0 100u 0 100.5u 1)
Bfault _24V 0 I=V(_24V)*(1p+1000*V(ctl)^4)
.nodeset v(port)={volts} v(n24V_CONN)={volts} v(VBUS)={volts} v(_24V)={volts}
.options method=gear reltol={reltol} itl4=80 chgtol=1e-15
.tran {step}n {end}u 0 {step}n
"""
    rows = run(deck, "i(vf3) i(vf2) i(vsrc) i(lcc10) i(lcc11) v(vbus)", end * 1e-6)
    if not .98*volts < next(x[6] for x in rows if x[0] >= START) < 1.01*volts:
        raise ValueError("Review pre-fault bias")
    _, _, us = stress(rows, 1, MELT)
    if us is None:
        raise ValueError("Nominal melt integral not reached")
    stop = START + us * 1e-6
    k = next(i for i, x in enumerate(rows) if x[0] >= stop)
    a, b = rows[k-1:k+1]
    last = tuple(x + (y-x)*(stop-a[0])/(b[0]-a[0]) for x,y in zip(a,b))
    cut = [x for x in rows[:k] if x[0] >= START] + [last]
    peak = max(cut, key=lambda x: abs(x[1]))
    f2, i2t, _ = stress(rows[:k] + [last], 2, 8.2)
    src = max(-x[3] for x in cut)
    if src > 4.001 or i2t >= 8.2:
        raise ValueError("Review current limit or fuse order")
    return (volts, cap, round(src, 3), round(f2, 3), round(peak[1], 3),
            round((peak[0]-START)*1e6, 4), round(-peak[4]-peak[5], 3),
            round(peak[2], 3), round(last[1], 3), round(us, 3), round(i2t, 6))


if __name__ == "__main__":
    results = [case(v, c) for v in (24, 26) for c in (0, 1000)]
    with (HERE / "limited.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerows(results)
