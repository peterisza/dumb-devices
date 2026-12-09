#!/usr/bin/env python3
"""Screen differential surge, ESD and single EFT pulses with ngspice.

The shared bench generator approximates the IEC waveforms. The circuit uses
behavioral active parts and estimated parasitics. Results are screening data,
with no CMTI, common-mode, upset, device damage or compliance model.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import dataclass
import importlib.util
from itertools import product
from math import exp, log, sqrt
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import ModuleType


HERE = Path(__file__).resolve().parent
SIM = HERE.parent


def load_bench():
    # bench.py needs only dd.net. The already-safe node names here need only
    # the GND alias, so avoid importing the unrelated NumPy-dependent builder.
    module_spec = importlib.util.spec_from_file_location("bench", SIM / "scripts/bench.py")
    bench = importlib.util.module_from_spec(module_spec)
    dd = ModuleType("dd")
    dd.net = lambda name: "0" if name == "GND" else name
    sys.modules["dd"] = dd
    try:
        module_spec.loader.exec_module(bench)
    finally:
        del sys.modules["dd"]
    return bench


BENCH = load_bench()


@dataclass(frozen=True)
class Corner:
    name: str
    fuse_ohm: float
    analog_uf: float
    output_nf: float
    tvs_loop_nh: float
    cap_loop_nh: float
    supply_tvs_nf: float
    output_tvs_nf: float
    tvs_slope_factor: float
    load_ohm: float


CORNERS = (
    Corner("tight", 0.1, 10, 100, 1, 0.4, 4, 0.8, 1, 100_000),
    Corner("nominal", 0.3, 5, 65, 4, 1.5, 2, 0.4, 1, 10_000),
    Corner("loose", 0.5, 5, 30, 12, 6, 0.8, 0.2, 1, 10_000),
    Corner("high_current", 0.1, 5, 30, 12, 6, 0.8, 0.2, 1.25, 100_000),
)

# Top package/breakdown corners at 25 C. Fit the static avalanche slope to
# (V_BR(max), I_test) and (V_CL(max), I_PP). The extrapolations above rated
# 10/1000-us current and the capacitances are sensitivity models.
SUPPLY_TVS = (36.8, 48.4, 103.3)
OUTPUT_TVS = (36.8, 48.4, 12.4)


def tvs(prefix, port, inductance, capacitance, data, slope_factor, bidirectional=True):
    knee, clamp, peak = data
    slope = (clamp - knee) / (peak - 0.001) * slope_factor
    diode = f"{prefix}_body"
    reverse = (
        f"smooth_knee(-V({diode})-{knee})/{slope}"
        if bidirectional else f"smooth_knee(-V({diode})-0.65)/0.07"
    )
    return [
        f"L{prefix} {port} {prefix}_lead {inductance}n",
        f"R{prefix} {prefix}_lead {diode} 0.01",
        f"C{prefix} {diode} 0 {capacitance}n",
        f"B{prefix} {diode} {prefix}_sense I="
        f"smooth_knee(V({diode})-{knee})/{slope}-{reverse}+V({diode})/1G",
        f"V{prefix} {prefix}_sense 0 0",
        f"BP{prefix} {prefix}_power 0 V=V({diode})*I(V{prefix})",
    ]


def cap(prefix, port, uf, esl, esr):
    return [
        f"L{prefix} {port} {prefix}_lead {esl}n",
        f"R{prefix} {prefix}_lead {prefix}_body {esr}",
        f"C{prefix} {prefix}_body 0 {uf}u",
    ]


def build(kind, port, amplitude, supply_v, command, corner, local_cap_uf, comp_ohm, filter_first,
          rail_clamp=0.0, rail_clamp_nh=0.35, rail_bypass_nh=0.6, post_filter_ohm=0.0,
          reverse_clamp_nh=0.0, mid_cap_nf=0.0, port_cap_nh=0.0):
    if kind == "surge":
        start, stop, step = 10e-6, 3e-3, 0.20e-6
        impedance = "2ohm" if port == "p24" else "42ohm"
        generator = BENCH.surge(port, "GND", amplitude, start, impedance)
    elif kind == "esd":
        start, stop, step = 2e-9, 400e-9, 0.040e-9
        # Analytical short-circuit current of bench.esd's 172 pF / 90 nH /
        # 248 ohm gun network. This avoids an ideal-switch convergence failure
        # at the ESD edge. The current-source approximation omits load-voltage
        # modulation of the several-kV generator, so use only for port clamps.
        gun_r, gun_l, gun_c = 248, 90e-9, 172e-12
        discriminant = sqrt(gun_r ** 2 - 4 * gun_l / gun_c)
        slow = (gun_r - discriminant) / (2 * gun_l)
        fast = (gun_r + discriminant) / (2 * gun_l)
        time = f"max(0,time-{start})"
        peak_scale = amplitude * 1000 / discriminant
        generator = [
            f"BESD 0 {port} I={peak_scale}*(exp(-{slow}*{time})-exp(-{fast}*{time}))",
        ]
    else:
        # ~5 ns 10–90%, ~50 ns FWHM into high impedance. This idealized
        # differential connector pulse omits the IEC CDN, clamp and burst train.
        start, stop, step = 10e-9, 600e-9, 0.1e-9
        rise, fall = 3.35e-9, 55e-9
        peak_time = log(fall / rise) / (1 / rise - 1 / fall)
        normalization = exp(-peak_time / fall) - exp(-peak_time / rise)
        time = f"max(0,time-{start})"
        peak_scale = amplitude / normalization
        bias = supply_v if port == "p24" else (command if supply_v else 0)
        generator = [
            f"BEFT 0 {port} I=({peak_scale}*(exp(-{time}/{fall})-exp(-{time}/{rise}))"
            f"-(V({port})-{bias})*(1-exp(-{time}/0.1n)))/50",
        ]

    lines = [
        "3.3 V isolated analog output differential transient screening",
        ".options method=gear reltol=0.0007 abstol=1n chgtol=1e-14 trtol=15 cshunt=0.1p",
        ".func smooth_knee(x) {x > 0.05 ? x : (x < -0.05 ? 0 : (x+0.05)^2/0.20)}",
        f'.include "{SIM / "models/models.lib"}"',
        ".model BAS116_SCREEN D(IS=2p N=1.5 RS=3 CJO=2p BV=85 IBV=1u)",
        ".model LM_INPUT_SCREEN D(IS=5e-14 N=1.1 RS=35)",
        *generator,
    ]
    if supply_v:
        lines += [f"VFIELD field 0 {supply_v}", *BENCH.decouple("field", "p24")]
    else:
        lines += ["Rfield p24 0 10Meg"]

    if filter_first:
        # A local 100 nF at the blocking-diode anode slows its reverse stress.
        first_resistor = 100 - post_filter_ohm
        dsk_cathode = "rail_join" if post_filter_ohm else "va"
        front_end = [
            f"Rrail p24_tvs raw {first_resistor}", "Vdsk raw dsk_in 0",
            f"Drev dsk_in {dsk_cathode} DSK110",
            *cap("prediode", "raw", 0.1, 0.6, 0.05),
        ]
        rail_drop = "p24_tvs,raw"
        if post_filter_ohm:
            front_end += [
                f"Rpost rail_join va {post_filter_ohm}",
                f"Bpostrail post_rail_p 0 V=V(rail_join,va)^2/{post_filter_ohm}",
                "Bpostrailv post_rail_v 0 V=V(rail_join,va)",
            ]
            if mid_cap_nf:
                front_end += cap("midbypass", "rail_join", mid_cap_nf / 1000, 0.5, 0.06)
    else:
        front_end = ["Vdsk p24_tvs dsk_in 0", "Drev dsk_in raw DSK110", "Rrail raw va 100"]
        dsk_cathode, rail_drop = "raw", "raw,va"
        first_resistor = 100

    lines += [
        "Cp24port p24 0 3p",
        "Coutport output 0 3p",
        "Vfuse p24 fuse_in 0",
        f"Rfuse fuse_in p24_clamp {corner.fuse_ohm}",
        "Lfuse p24_clamp p24_tvs 1n",
        *tvs("power", "p24_tvs", corner.tvs_loop_nh, corner.supply_tvs_nf,
             SUPPLY_TVS, corner.tvs_slope_factor),
        *front_end,
        *cap("bulk", "va", corner.analog_uf, 2, 0.05),
        *cap("vabypass", "va", 0.1, rail_bypass_nh, 0.035),
        "Xreg va v5 0 LR8352A",
        *cap("v5bypass", "v5", 1, 0.6, 0.04),
        # 3.3 V reference and the isolator: a conservative 6 mA bias when
        # powered, 10 mA source limit, 0.3 V dropout, no reverse-sink model.
        "Bref v5 iso3v3 I=max(0,min(10m,(min(3.3,V(v5)-0.3)-V(iso3v3))*5))",
        "Bisolator iso3v3 0 I=6m*max(0,min(1,V(iso3v3)/2.8))",
        "Rrefleak iso3v3 0 1Meg",
        *cap("v33bypass", "iso3v3", 1, 0.6, 0.05),
        *cap("isobypass", "iso3v3", 0.1, 0.6, 0.035),
        "Bop_current va 0 I=600u*max(0,min(1,V(va)/3))",
        f"Vpwm_fraction pwm_fraction 0 {command / 10 * (10 / 3.1) / 3.3:.9g}",
        "Bpwm pwm 0 V=V(iso3v3)*V(pwm_fraction)",
        "Rfilter pwm inp 10k",
        "Cfilter inp 0 1u",
        # Generic biased, slew-limited 1.2 MHz driver for establishing the
        # initial state. Device-internal output damage and recovery are unknown.
        "Bgm va aol I=max(0,min(50m,(V(inp,inn))*0.075))",
        "Bgmsink aol 0 I=max(0,min(50m,(-V(inp,inn))*0.075))",
        "Caol aol 0 10n",
        "Raol aol 0 933k",
        "Dhi aol va LM_INPUT_SCREEN",
        "Dlo 0 aol LM_INPUT_SCREEN",
        "Bdriver va opraw I=max(0,min(20m,(min(V(va)-1.4,V(aol))-V(opraw))/60))",
        "Bsink opraw 0 I=max(0,min(10m,(V(opraw)-max(5m,min(V(va)-1.4,V(aol))))/60))",
        "Craw opraw 0 5p",
        "Dforward opraw drive D1N4148",
        "Rdrive1 drive rmid 1500",
        "Rdrive2 rmid output 1500",
        "Vrawclamp 0 rawclamp 0",
        "Doutclamp rawclamp opraw DSK110",
        f"Rcomp opraw comp {comp_ohm or 0.001}",
        "Ccomp comp inn 10n",
        "Rtop output tap 21k",
        "Rbot tap 0 10k",
        "Rlim tap inn 22k",
        "Dtap 0 tap BAS116_SCREEN",
        "Vpin 0 inn_clamp 0",
        "Dinn inn_clamp inn LM_INPUT_SCREEN",
        "Dinp 0 inp LM_INPUT_SCREEN",
        "Cinn inn 0 2p",
        "Cinp inp 0 2p",
        f"Rload output 0 {corner.load_ohm}",
        *tvs("output", "output", corner.tvs_loop_nh, corner.output_tvs_nf,
             OUTPUT_TVS, corner.tvs_slope_factor),
        *cap("outputcap", "output", corner.output_nf / 1000, corner.cap_loop_nh, 0.05),
        "Bpd1 drive1_p 0 V=V(drive,rmid)^2/1500",
        "Bpd2 drive2_p 0 V=V(rmid,output)^2/1500",
        f"Bprail rail_r_p 0 V=V({rail_drop})^2/{first_resistor}",
        f"Brailv rail_r_v 0 V=V({rail_drop})",
        "Bfuse_i2 fuse_i2 0 V=I(Vfuse)^2",
        f"Bdskv dsk_v 0 V=V(dsk_in,{dsk_cathode})",
        "Bopdiff opdiff_v 0 V=V(opraw,va)",
        "Bdrivev drive_diode_v 0 V=V(opraw,drive)",
    ]
    if local_cap_uf:
        # Optional capacitor at the first port clamp, before the blocking
        # diode. Include voltage/ESL verification in any physical design.
        lines += cap("firstbypass", "p24_tvs", local_cap_uf, port_cap_nh or corner.cap_loop_nh, 0.04)
    if rail_clamp:
        # Secondary SMBJ28A/30A-class junction, with the published Ipp slope
        # and a local return. Use only a 28 V standoff within its DC window.
        lines += tvs(
            "secondary", "va", rail_clamp_nh, 0.8, (rail_clamp, rail_clamp + 10.1, 12.4),
            corner.tvs_slope_factor, bidirectional=False,
        )
    if reverse_clamp_nh:
        lines += [
            f"Lnegclamp negclamp va {reverse_clamp_nh}n",
            "Dnegclamp 0 negclamp DSK110",
        ]

    measures = {
        "p24_pin_v": "v(p24)", "p24_clamp_v": "v(p24_tvs)",
        "rail_v": "v(va)", "rail_bulk_v": "v(bulk_body)", "rail_r_v": "v(rail_r_v)",
        "v5_v": "v(v5)", "iso3v3_v": "v(iso3v3)",
        "dsk_v": "v(dsk_v)", "dsk_a": "i(Vdsk)", "out_v": "v(output)",
        "out_cap_v": "v(outputcap_body)", "opraw_v": "v(opraw)",
        "opdiff_v": "v(opdiff_v)", "tap_v": "v(tap)", "inn_v": "v(inn)",
        "inp_v": "v(inp)", "input_clamp_a": "i(Vpin)", "raw_clamp_a": "i(Vrawclamp)",
        "drive_diode_v": "v(drive_diode_v)", "power_tvs_a": "i(Vpower)",
        "output_tvs_a": "i(Voutput)", "fuse_a": "i(Vfuse)",
    }
    energies = {
        "power_tvs": "v(power_power)", "output_tvs": "v(output_power)",
        "drive_r1": "v(drive1_p)", "drive_r2": "v(drive2_p)", "rail_r": "v(rail_r_p)",
        "fuse_i2t": "v(fuse_i2)",
    }
    if rail_clamp:
        measures["secondary_tvs_a"] = "i(Vsecondary)"
        energies["secondary_tvs"] = "v(secondary_power)"
    if post_filter_ohm:
        measures["post_rail_v"] = "v(post_rail_v)"
        energies["post_rail_r"] = "v(post_rail_p)"
    for label, probe in measures.items():
        for operation in ("min", "max"):
            lines.append(f".meas tran {label}_{operation} {operation} {probe} from={start} to={stop}")
    for label, probe in energies.items():
        lines.append(f".meas tran {label}_integral integ {probe} from={start} to={stop}")
        lines.append(f".meas tran {label}_peak max {probe} from={start} to={stop}")
    lines += [
        f".meas tran pre_output_v find v(output) at={start / 2}",
        f".meas tran end_output_v find v(output) at={stop}",
        f".tran {step} {stop} 0 {step}",
        ".end",
    ]
    return "\n".join(lines) + "\n", 2 * len(measures) + 2 * len(energies) + 2


def run(test):
    (kind, port, amplitude, supply_v, command, corner, local_cap_uf, comp_ohm,
     filter_first, rail_clamp, rail_clamp_nh, rail_bypass_nh, post_filter_ohm,
     reverse_clamp_nh, mid_cap_nf, port_cap_nh) = test
    contents, expected = build(*test)
    with TemporaryDirectory(prefix="iso010-immunity-") as directory:
        deck = Path(directory) / "screen.cir"
        deck.write_text(contents)
        simulation = subprocess.run(
            ["ngspice", "-b", str(deck)], capture_output=True, text=True, timeout=30
        )
    readings = {
        name: float(value)
        for name, value in re.findall(
            r"^([a-z][a-z0-9_]+)[ \t]*=[ \t]+([-+0-9.eE]+)\b", simulation.stdout, re.M
        )
    }
    if simulation.returncode or len(readings) != expected:
        message = "\n".join((simulation.stderr, simulation.stdout))
        raise RuntimeError(f"{test!r}: expected {expected} results, got {len(readings)}\n{message}")
    result = {
        "generator": kind, "port": port, "amplitude": amplitude,
        "amplitude_unit": "kV" if kind == "esd" else "V",
        "supply_v": supply_v, "command_v": command, "corner": corner.name,
        "fuse_ohm": corner.fuse_ohm, "analog_cap_effective_uf": corner.analog_uf,
        "out_cap_effective_nf": corner.output_nf,
        "tvs_loop_nh": corner.tvs_loop_nh, "cap_loop_nh": corner.cap_loop_nh,
        "supply_tvs_cap_nf": corner.supply_tvs_nf, "output_tvs_cap_nf": corner.output_tvs_nf,
        "tvs_slope_factor": corner.tvs_slope_factor, "load_ohm": corner.load_ohm,
        "port_cap_effective_uf": local_cap_uf,
        "comp_series_ohm": comp_ohm,
        "filter_first": filter_first,
        "rail_clamp_knee_v": rail_clamp,
        "rail_clamp_loop_nh": rail_clamp_nh,
        "rail_bypass_loop_nh": rail_bypass_nh,
        "post_filter_ohm": post_filter_ohm,
        "reverse_clamp_loop_nh": reverse_clamp_nh,
        "mid_cap_nf": mid_cap_nf,
        "port_cap_loop_nh": port_cap_nh or corner.cap_loop_nh,
    }
    result.update(readings)
    return result


def summarize():
    common = ("rail_v_min", "rail_v_max", "rail_bulk_v_max", "v5_v_min", "v5_v_max")
    supply = (
        "p24_pin_v_min", "p24_pin_v_max", "dsk_v_min", "rail_r_v_min", "rail_r_v_max",
        "power_tvs_a_min", "power_tvs_a_max", "power_tvs_peak", "power_tvs_integral",
        "fuse_i2t_integral", "rail_r_integral",
    )
    output = (
        "out_v_min", "out_v_max", "out_cap_v_min", "out_cap_v_max", "inn_v_min",
        "input_clamp_a_max", "opraw_v_min", "drive_diode_v_min",
        "output_tvs_a_min", "output_tvs_a_max", "output_tvs_peak", "output_tvs_integral",
        "drive_r1_integral", "drive_r2_integral",
    )
    destination = HERE / "immunity-summary.csv"
    with destination.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow((
            "source_csv", "supply_v_group", "case_count", "metric", "value",
            "supply_v", "amplitude", "amplitude_unit", "command_v", "corner",
        ))
        for path in sorted(HERE.glob("immunity-*.csv")):
            if path == destination:
                continue
            with path.open(newline="") as source:
                rows = list(csv.DictReader(source))
            for label, group in (
                ("0–28.8", [row for row in rows if float(row["supply_v"]) <= 28.8]),
                ("30", [row for row in rows if float(row["supply_v"]) == 30]),
            ):
                if not group:
                    continue
                metrics = common + (supply if group[0]["port"] == "p24" else output)
                for metric in metrics:
                    select = min if metric.endswith("_min") else max
                    worst = select(group, key=lambda row: float(row[metric]))
                    writer.writerow((
                        path.name, label, len(group), metric, worst[metric],
                        worst["supply_v"], worst["amplitude"], worst["amplitude_unit"],
                        worst["command_v"], worst["corner"],
                    ))
    print(destination.name, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summarize", action="store_true", help="Summarize existing case CSVs")
    parser.add_argument("--quick", action="store_true", help="Run the representative adverse corner")
    parser.add_argument("--jobs", default=6, type=int)
    parser.add_argument("--port-cap-uf", default=0.0, type=float, help="Optional input-port capacitor")
    parser.add_argument("--comp-ohm", default=0.0, type=float, help="Compensation capacitor series resistance")
    parser.add_argument("--filter-first", action="store_true", help="Move 100 ohms ahead of the diode, with an anode bypass")
    parser.add_argument("--rail-clamp", default=0.0, type=float, help="Secondary unidirectional TVS knee")
    parser.add_argument("--rail-clamp-nh", default=0.35, type=float, help="Secondary TVS loop inductance")
    parser.add_argument("--rail-bypass-nh", default=0.6, type=float, help="Local 100 nF rail bypass loop inductance")
    parser.add_argument("--post-filter-ohm", default=0.0, type=float, help="Move this share of the 100 ohms after the diode")
    parser.add_argument("--reverse-clamp-nh", default=0.0, type=float, help="Fit a reversed Schottky clamp with this loop inductance")
    parser.add_argument("--mid-cap-nf", default=0.0, type=float, help="Capacitance at diode cathode before the final resistor")
    parser.add_argument("--port-cap-nh", default=0.0, type=float, help="Override the input-port capacitor loop inductance")
    parser.add_argument("--only", choices=("esd", "surge", "eft"), help="Select one waveform family")
    parser.add_argument("--port", choices=("p24", "output"), help="Select one connector pin")
    args = parser.parse_args()
    if args.summarize:
        summarize()
        return
    if args.post_filter_ohm and (not args.filter_first or not 0 < args.post_filter_ohm < 100):
        parser.error("--post-filter-ohm requires --filter-first and a value between 0 and 100")
    if args.mid_cap_nf and not args.post_filter_ohm:
        parser.error("--mid-cap-nf requires --post-filter-ohm")
    corners = CORNERS[-1:] if args.quick else CORNERS
    voltages = (0, 28.8, 30) if args.quick else (0, 19.2, 28.8, 30)
    commands = (10,) if args.quick else (0, 10)
    for kind, port, amplitudes in (
        ("surge", "p24", (-500, 500)),
        ("surge", "output", (-1000, -500, 500, 1000)),
        ("esd", "p24", (-8, -4, 4, 8)),
        ("esd", "output", (-8, -4, 4, 8)),
        ("eft", "p24", (-1000, 1000)),
        ("eft", "output", (-500, 500)),
    ):
        if args.only and args.only != kind:
            continue
        if args.port and args.port != port:
            continue
        tests = product(
            (kind,), (port,), amplitudes, voltages, commands, corners,
            (args.port_cap_uf,), (args.comp_ohm,), (args.filter_first,),
            (args.rail_clamp,), (args.rail_clamp_nh,), (args.rail_bypass_nh,),
            (args.post_filter_ohm,),
            (args.reverse_clamp_nh,),
            (args.mid_cap_nf,),
            (args.port_cap_nh,),
        )
        suffix = "-quick" if args.quick else ""
        if args.port_cap_uf:
            suffix += f"-portcap-{args.port_cap_uf:g}u"
        if args.port_cap_nh:
            suffix += f"-{args.port_cap_nh:g}n"
        if args.comp_ohm:
            suffix += f"-comp-{args.comp_ohm:g}"
        if args.filter_first:
            suffix += "-filter-first"
        if args.rail_clamp:
            suffix += f"-rail-clamp-{args.rail_clamp:g}v-{args.rail_clamp_nh:g}n"
        if args.rail_bypass_nh != 0.6:
            suffix += f"-rail-bypass-{args.rail_bypass_nh:g}n"
        if args.post_filter_ohm:
            suffix += f"-post-{args.post_filter_ohm:g}r"
        if args.reverse_clamp_nh:
            suffix += f"-reverse-clamp-{args.reverse_clamp_nh:g}n"
        if args.mid_cap_nf:
            suffix += f"-mid-cap-{args.mid_cap_nf:g}n"
        destination = HERE / f"immunity-{kind}-{port}{suffix}.csv"
        with ThreadPoolExecutor(max_workers=args.jobs) as executor:
            rows = list(executor.map(run, tests))
        with destination.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
        print(f"{destination.name}: {len(rows)} cases", flush=True)


if __name__ == "__main__":
    main()
