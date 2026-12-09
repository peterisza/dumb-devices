#!/usr/bin/env python3
"""Screen loop stability, command settling and DC field faults with ngspice."""

import argparse
import csv
from itertools import product
import math
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
REVC_MODELS = HERE.parent / "models" / "models.lib"
VENDOR_MODEL = HERE / "datasheets" / "TI-lmx58ba_lm2904ba.lib"
DSK110 = next(line for line in REVC_MODELS.read_text().splitlines() if line.startswith(".model DSK110 "))
GAIN = 3.1
R_SENSE = 22e3
C_COMP = 10e-9
R_COMP = 3.3e3


# Deterministic stress-screening model, not a manufacturer macromodel. Gm/C is
# 1.2 MHz, dominant slew is 0.5 V/us, and the 1.5 MHz second pole gives about
# 56 degrees unity-gain phase margin before the external circuit is added.
# Output clamps, resistance and current limiting are explicit approximations.
OPAMP = """
.subckt LM358BA_SCREEN plus minus raw supply
Ibp 0 plus 10n
Ibn 0 minus 10n
Bicc supply 0 I=600u*min(1,max(0,V(supply)/2))
Cip plus 0 3p
Cin minus 0 3p
Cdiff plus minus 0.1p
Dinp 0 plus DINPUT
Dinn 0 minus DINPUT
Bgm 0 int I=18u*tanh(15.08*(V(plus)-V(minus)+0.264m))
Cdominant int 0 36p
Rdominant int 0 516Meg
Dintlo 0 int DINPUT
Diinthi int supply DINPUT
Bbuf nbuf 0 V=V(int)
Rpole nbuf pole 1k
Cpole pole 0 106p
Btarget drive 0 V=min(max(V(pole),0.005),max(V(supply)-1.5,0))
Bsource supply raw I=min(30m,max(0,(V(drive)-V(raw))/30))*min(1,max(0,V(supply)/2))
Bsink raw 0 I=min(20m,max(0,(V(raw)-V(drive))/30))*min(1,max(0,V(supply)/2))
Dlo 0 raw DINPUT
Dhi raw supply DINPUT
.ends
.model DINPUT D(IS=4p N=1 RS=14 CJO=1p)
.model DLOWLEAK D(IS=3p N=1.65 RS=1.2 BV=75 IBV=100u CJO=2p TT=1u)
.model DSERIES D(IS=2.52n N=1.752 RS=0.568 BV=75 IBV=100u CJO=4p M=0.333 VJ=0.75 TT=4n)
"""


def feedback(frequency, load, terminal_c, diode_r, raw_r, r_comp, input_c):
    """Return V(input-) / V(internal driver) for the linear feedback network."""
    s = 2j * math.pi * frequency
    driver = 1 / raw_r
    series = 1 / (3000 + diode_r)
    target = 1 / load + s * terminal_c
    gain_r = 1 / 21000
    sense = 1 / R_SENSE
    comp = s * C_COMP / (1 + s * C_COMP * r_comp)
    # Eliminate OUTPUT and then the divider tap. The remaining matrix is
    # diagonal raw and input admittances plus their mutual admittance.
    out = series + target + gain_r
    raw = driver + series + comp + s * 5e-12 - series**2 / out
    tap = gain_r + sense + 1 / 10000 + s * 2e-12 - gain_r**2 / out
    mutual_raw_tap = -series * gain_r / out
    raw -= mutual_raw_tap**2 / tap
    negative = comp + sense + s * input_c - sense**2 / tap
    mutual = -comp + mutual_raw_tap * sense / tap
    return -mutual * driver / (negative * raw - mutual**2)


def crossings(settings, gbw, pole):
    def value(frequency):
        return feedback(frequency, *settings) * 140000 / (
            (1 + 1j * frequency * 140000 / gbw) * (1 + 1j * frequency / pole)
        )

    previous_f = 1
    previous_m = abs(value(previous_f))
    for index in range(1, 421):
        frequency = 10 ** (index / 60)
        current_m = abs(value(frequency))
        if (previous_m < 1 <= current_m) or (current_m < 1 <= previous_m):
            low, high = previous_f, frequency
            for _ in range(15):
                mid = math.sqrt(low * high)
                if (abs(value(mid)) >= 1) == (previous_m >= 1):
                    low = mid
                else:
                    high = mid
            unity = math.sqrt(low * high)
            point = value(unity)
            phase = math.degrees(math.atan2(point.imag, point.real))
            if phase > 0:
                # The amplifier contributes up to 180 degrees of lag. A wrap
                # at a unity crossing signals additional feedback-network lag.
                phase -= 360
            yield unity, 180 + phase, current_m < 1
        previous_f, previous_m = frequency, current_m


def stability():
    cases = product(
        (10000, 100000, 1e9), (100e-9, 300e-9, 1.1e-6, 4.8e-6),
        (40, 1000, 10000), (30, 150, 300), (0, R_COMP, 10e3), (3e-12, 12e-12),
        ((0.8e6, 1.5e6), (1.2e6, 1.5e6), (1.6e6, 1e6)),
    )
    for load, terminal_c, diode_r, raw_r, r_comp, input_c, (gbw, pole) in cases:
        settings = (load, terminal_c, diode_r, raw_r, r_comp, input_c)
        points = list(crossings(settings, gbw, pole))
        yield dict(
            load_ohm=load, terminal_c_nf=terminal_c * 1e9, diode_r_ohm=diode_r,
            opamp_r_ohm=raw_r, comp_r_ohm=r_comp, input_c_pf=input_c * 1e12,
            gain_bandwidth_mhz=gbw / 1e6, second_pole_mhz=pole / 1e6, crossings=len(points),
            min_phase_margin_deg=min((phase for _, phase, down in points if down), default=""),
        )


def circuit(temp, supply, drive, receiver_c, cable_m, comp_r, field_network=None, vendor=False):
    # The 5/3.3 V stages are represented by a 6 mA rail demand here. The drive
    # voltage is defined externally for loop tests. Zero field voltage forces
    # zero commanded PWM to emulate the unpowered state.
    sections = []
    end = "term"
    if cable_m:
        for index in range(4):
            next_end = f"line{index}"
            sections += [
                f"Rline{index} {end} rl{index} {0.04827 * cable_m / 4:g}",
                f"Lline{index} rl{index} {next_end} {0.7e-6 * cable_m / 4:g}",
                f"Cline{index} {next_end} 0 {100e-12 * cable_m / 4:g}",
            ]
            end = next_end
    cable = "\n".join(sections)
    if field_network is None:
        field_network = f"Vfield field 0 {supply}"
    if vendor:
        amp = (
            f'.include "{VENDOR_MODEL}"\n'
            "Xop plus minus vana 0 opo LMX58BA_LM2904BA"
        )
    else:
        amp = "Xop plus minus opo vana LM358BA_SCREEN"
    return f"""3.3 V isolated output stage
{DSK110}
{OPAMP}
.temp {temp}
.options reltol=0.0005 abstol=1e-12 itl4=100
{field_network}
Drev field post DSK110
Rfeed post vana 100
Crail vana 0 5u
Crail_bypass vana 0 100n
Baux vana 0 I=6m*min(1,max(0,V(vana)/5))
Vdrive cmd 0 {drive}
Bcommand pwm 0 V=V(cmd)*min(1,max(0,(V(vana)-4)/3))
Rfilter1 pwm f1 10k
Cfilter1 f1 0 220n
Rfilter2 f1 plus 10k
Cfilter2 plus 0 220n
{amp}
Doplo 0 opo DSK110
Dophi opo vana DSK110
Rcomp opo cp {max(comp_r, .001):g}
Ccomp cp minus {C_COMP:g}
Dseries opo dser DSERIES
Vchain dser sr 0
Rout1 sr rm 1.5k
Rout2 rm term 1.5k
Rf term tap 21k
Rg tap 0 10k
Rsense tap minus 22k
Vtapclamp 0 tc 0
Dsense tc tap DLOWLEAK
Cterminal term 0 100n
{cable}
Rload {end} 0 10k
Cload {end} 0 {max(receiver_c, 1e-15):g}
"""


def run(deck, folder, request, ltspice=None):
    path = folder / "test.cir"
    if ltspice:
        if request.startswith(".control"):
            request = ".op"
        log = path.with_suffix(".log")
        log.unlink(missing_ok=True)
        path.write_text(deck + request + "\n.end\n")
        process = subprocess.run([ltspice, "-b", str(path)], capture_output=True, timeout=90)
        if not log.exists():
            raise RuntimeError(f"LTspice batch failed with code {process.returncode}")
        encoded = log.read_bytes()
        encoding = "utf-16" if encoded.startswith((b"\xff\xfe", b"\xfe\xff")) else (
            "utf-16-le" if b"\x00" in encoded[:100] else "utf-8"
        )
        result = encoded.decode(encoding, errors="replace")
        if process.returncode or re.search(r"fatal error|timestep too small|singular matrix.*abort", result, re.I):
            raise RuntimeError(result[-4000:])
        return result
    path.write_text(deck + request + "\n.end\n")
    process = subprocess.run(
        ["ngspice", "-n", "-b", str(path)],
        capture_output=True, text=True, timeout=90,
    )
    if process.returncode or re.search(r"aborted|timestep too small|no such vector", process.stdout + process.stderr, re.I):
        raise RuntimeError(process.stdout[-3000:] + process.stderr[-3000:])
    return process.stdout


def operating_points(folder, ltspice):
    modes = [
        ("5_v", 5 / GAIN, None), ("10_v", 10 / GAIN, None),
        ("zero", 0, None), ("ground_short", 10 / GAIN, 0),
        ("positive_miswire_zero", 0, 28.8), ("negative_miswire_full", 10 / GAIN, -28.8),
    ]
    if ltspice:
        # Cross-check ordinary operating points. The vendor model does not
        # qualify behavior with unpowered rails or pins beyond their ratings.
        modes = modes[:2]
    temperatures = (25,) if ltspice else (-40, 25, 85)
    for temp, supply, (mode, command, forced) in product(temperatures, (19.2, 28.8), modes):
        yield operating_point(folder, temp, supply, mode, command, forced, ltspice)
    if ltspice:
        return
    for temp, forced in product((-40, 25, 85), (-28.8, 28.8)):
        yield operating_point(folder, temp, 0, "unpowered_miswire", 0, forced, ltspice)
    yield operating_point(folder, 25, -28.8, "reverse_supply", 0, None, ltspice)


def operating_point(folder, temp, supply, mode, command, forced, ltspice):
    deck = circuit(temp, supply, command, 0, 0, R_COMP, vendor=bool(ltspice))
    if ltspice:
        output = command * GAIN
        branch = output * (1 / 10000 + 1 / 31000)
        seeded = output + 3000 * branch
        deck += (
            ".options itl1=1000 gmin=1e-10\n"
            f".nodeset V(plus)={command:g} V(minus)={command:g} V(tap)={command:g} "
            f"V(term)={output:g} V(opo)={seeded + .61:g} V(dser)={seeded:g} "
            f"V(sr)={seeded:g} V(rm)={output + 1500 * branch:g} V(vana)={supply-.7:g}\n"
        )
    if forced is not None:
        deck += f"Vfault term 0 {forced:g}\n"
    result = run(deck, folder, """.control
op
print v(term) v(vana) v(opo) v(minus) i(vchain) i(vtapclamp) i(vfield)
quit
.endc""", ltspice)
    values = parse(result)
    return dict(
        temp_c=temp, input_v=supply, mode=mode, command_v=command * GAIN,
        forced_v=forced, output_v=values["v(term)"], rail_v=values["v(vana)"],
        raw_output_v=values["v(opo)"], negative_pin_v=values["v(minus)"],
        chain_current_ma=values["i(vchain)"] * 1000, clamp_current_ma=values["i(vtapclamp)"] * 1000,
        feed_power_w=100 * values["i(vfield)"]**2,
        power_per_output_resistor_w=1500 * values["i(vchain)"]**2,
    )


def parse(result):
    values = {}
    for form in (
        r"^([\w()]+)\s*=\s*([-+eE\d.]+)",
        r"^([vi]\([\w]+\))\s+([-+eE\d.]+)",
        r"^([\w]+):[^\n]*?=\s*([-+eE\d.]+)",
        r"^(rise_99|fall_1):[^\n]*?\sAT\s+([-+eE\d.]+)",
    ):
        values.update((name.lower(), float(value)) for name, value in re.findall(form, result, re.M | re.I))
    return values


def step_response(folder):
    cases = product((0, R_COMP), (0, 200e-9, 1e-6, 4.7e-6), (0, 30))
    for comp_r, receiver_c, cable_m in cases:
        deck = circuit(
            25, 19.2, f"PWL(0 0 1m 0 1.001m {10 / GAIN:.10g} 70m {10 / GAIN:.10g} 70.001m 0)",
            receiver_c, cable_m, comp_r,
        )
        result = run(deck, folder, """.tran 2u 280m 0 5u
.meas tran max_output MAX v(term) FROM=1m TO=70m
.meas tran least_output MIN v(term) FROM=70m TO=280m
.meas tran high_avg AVG v(term) FROM=60m TO=69m
.meas tran high_pp PP v(term) FROM=60m TO=69m
.meas tran rise_99 WHEN v(term)=9.9 RISE=1 TD=1m
.meas tran fall_1 WHEN v(term)=0.1 FALL=1 TD=70m""")
        val = parse(result)
        yield dict(
            comp_r_ohm=comp_r, receiver_c_nf=receiver_c * 1e9, cable_m=cable_m,
            peak_v=val["max_output"], min_v=val["least_output"],
            high_avg_v=val["high_avg"], high_pp_mv=1000 * val["high_pp"],
            rise_to_9_9_v_ms=1000 * (val["rise_99"] - .001) if "rise_99" in val else "",
            fall_to_0_1_v_ms=1000 * (val["fall_1"] - .07) if "fall_1" in val else "",
        )


def vendor_steps(folder, ltspice):
    low, high = 5 / GAIN, 10 / GAIN
    for capacitance, cable_m in ((200e-9, 0), (1e-6, 30), (4.7e-6, 30)):
        deck = circuit(
            25, 19.2,
            f"PWL(0 {low} 1m {low} 1.001m {high} 45m {high} 45.001m {low})",
            capacitance, cable_m, R_COMP, vendor=True,
        )
        deck += """.options itl1=1000 gmin=1e-10 method=gear reltol=0.002
.nodeset V(plus)=1.613 V(minus)=1.613 V(tap)=1.613 V(term)=5 V(opo)=7.55 V(dser)=6.98 V(sr)=6.98 V(rm)=5.99 V(vana)=18.25
"""
        val = parse(run(deck, folder, """.tran 5u 85m 0 5u
.meas tran high_peak MAX v(term) FROM=1m TO=45m
.meas tran final_high AVG v(term) FROM=42m TO=45m
.meas tran final_low AVG v(term) FROM=82m TO=85m
.meas tran rise_99 WHEN v(term)=9.9 RISE=1 TD=1m
.meas tran fall_1 WHEN v(term)=5.1 FALL=1 TD=45m""", ltspice))
        yield dict(
            receiver_c_nf=capacitance * 1e9, cable_m=cable_m,
            peak_v=val["high_peak"], final_high_v=val["final_high"], final_low_v=val["final_low"],
            rise_to_9_9_v_ms=1000 * (val["rise_99"] - .001) if "rise_99" in val else "",
            fall_to_5_1_v_ms=1000 * (val["fall_1"] - .045) if "fall_1" in val else "",
        )


def field_hotplug(folder):
    for supply, length, command in product((19.2, 28.8), (1, 30), (0, 10)):
        network = f"""Vsource source 0 PWL(0 0 1m 0 1.0001m {supply})
Rline_in source src_l {0.05 + 0.02414 * length}
Lline_in src_l field {0.65e-6 * length}
Cport field 0 100n
Bfield_clamp field 0 I=(max(0,V(field)-36.8)+min(0,V(field)+36.8))/0.11262
"""
        deck = circuit(25, supply, command / GAIN, 200e-9, 0, R_COMP, network)
        val = parse(run(deck, folder, """.tran 1u 65m 0 1u
.meas tran vmax MAX v(field) FROM=1m TO=65m
.meas tran rail_max MAX v(vana) FROM=1m TO=65m
.meas tran out_max MAX v(term) FROM=1m TO=65m
.meas tran out_end AVG v(term) FROM=60m TO=65m"""))
        yield dict(
            field_voltage_v=supply, supply_cable_m=length, command_v=command,
            field_peak_v=val["vmax"], rail_peak_v=val["rail_max"],
            output_peak_v=val["out_max"], output_end_v=val["out_end"],
        )


def fault_release(folder):
    cases = product((19.2, 28.8), (-28.8, 0, 28.8), (0, 10))
    for supply, fault, command in cases:
        deck = circuit(25, supply, command / GAIN, 200e-9, 0, R_COMP)
        deck += f"""Vfault vr 0 {fault}
Vevent state 0 PWL(0 0 4.999m 0 5m 1 19.999m 1 20m 0)
Sfault vr term state 0 CONNECT
.model CONNECT SW(Ron=0.1 Roff=1G Vt=0.5 Vh=0.1)
"""
        val = parse(run(deck, folder, """.tran 0.5u 75m 0 1u
.meas tran post_min MIN v(term) FROM=20m TO=75m
.meas tran post_max MAX v(term) FROM=20m TO=75m
.meas tran post_5 FIND v(term) AT=25m
.meas tran post_20 FIND v(term) AT=40m
.meas tran post_end AVG v(term) FROM=70m TO=75m"""))
        yield dict(
            input_v=supply, imposed_fault_v=fault, command_v=command,
            released_min_v=val["post_min"], released_max_v=val["post_max"],
            after_5ms_v=val["post_5"], after_20ms_v=val["post_20"], last_mean_v=val["post_end"],
        )


def write_rows(path, rows):
    rows = list(rows)
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(f"{path.name}: {len(rows)} cases", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ltspice", type=Path, help="LTspice executable for the original TI macromodel")
    parser.add_argument("--out", type=Path, default=HERE)
    checks = ("ac", "dc", "step", "power", "release")
    parser.add_argument("--checks", nargs="+", choices=checks, default=checks)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if "ac" in args.checks and not args.ltspice:
        write_rows(args.out / "loop-stability.csv", stability())
    with TemporaryDirectory(prefix="iso-loop-") as directory:
        detail = Path(directory)
        if args.ltspice:
            if "dc" in args.checks:
                write_rows(args.out / "loop-dc-ti.csv", operating_points(detail, args.ltspice))
            if "step" in args.checks:
                write_rows(args.out / "loop-step-ti.csv", vendor_steps(detail, args.ltspice))
            return
        if "dc" in args.checks:
            write_rows(args.out / "loop-dc-screen.csv", operating_points(detail, None))
        if "step" in args.checks:
            write_rows(args.out / "loop-step-screen.csv", step_response(detail))
        if "power" in args.checks:
            write_rows(args.out / "loop-power-screen.csv", field_hotplug(detail))
        if "release" in args.checks:
            write_rows(args.out / "loop-release-screen.csv", fault_release(detail))


if __name__ == "__main__":
    main()
