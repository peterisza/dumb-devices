#!/usr/bin/env python3
"""Measure the exact TI macromodel's small-signal return ratio in LTspice."""

import argparse
import cmath
from concurrent.futures import ThreadPoolExecutor
import csv
from itertools import product
import math
from pathlib import Path
import re
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory

from loop import GAIN, R_COMP, circuit


HERE = Path(__file__).resolve().parent
LTSPICE = "/Applications/LTspice.app/Contents/MacOS/LTspice"


def read_raw(path, complex_data):
    contents = path.read_bytes()
    encoding = "utf-16le" if contents[1] == 0 else "ascii"
    header, data = contents.split("Binary:\n".encode(encoding), 1)
    header = header.decode(encoding)
    names = re.findall(r"^\s*\d+\s+(\S+)\s+\S+", header, re.M)
    flags = re.search(r"^Flags:\s+(.*)$", header, re.M).group(1).split()
    if complex_data != ("complex" in flags) or "fastaccess" in flags:
        raise ValueError(f"unsupported LTspice raw format in {path.name}")
    if complex_data:
        return [
            dict(zip(names, map(complex, values[::2], values[1::2])))
            for values in struct.iter_unpack(f"<{2 * len(names)}d", data)
        ]
    return dict(zip(names, struct.unpack(f"<d{len(names) - 1}f", data)))


def make_deck(command, load, receiver_c, cable, comp_r, voltage_drive, current_drive):
    deck = circuit(25, 24, command / GAIN, receiver_c, cable, comp_r, vendor=True)
    deck = re.sub(r"^((?:Ccomp cp|Rsense tap) )minus ", r"\1feedback ", deck, flags=re.M)
    deck = re.sub(r"^(Rload \S+ 0) 10k$", rf"\1 {load:g}", deck, flags=re.M)

    # Seed the vendor DC solver with the calculated terminal voltage and diode
    # current. AC linearization still uses the solved operating point.
    voltage_in = command / GAIN
    output_current = command * (1 / load + 1 / 31000)
    series_v = command + 3000 * output_current
    diode_v = 1.752 * 0.0257 * math.log1p(output_current / 2.52e-9)
    return deck + f"""
.nodeset V(plus)={voltage_in} V(minus)={voltage_in} V(feedback)={voltage_in}
+ V(junction)={voltage_in} V(tap)={voltage_in} V(term)={command}
+ V(opo)={series_v + diode_v} V(dser)={series_v} V(sr)={series_v}
+ V(rm)={command + 1500 * output_current} V(vana)=23.3
.options itl1=1000 gmin=1e-10
Vmeasure feedback junction 0
Vinject junction minus 0 AC {voltage_drive}
Iinject 0 junction 0 AC {current_drive}
.save V(feedback) V(minus) V(term) V(opo) I(Vmeasure) I(Vinject)
.ac dec 80 1 100Meg
.end
"""


def simulate(binary, path, deck):
    path.write_text(deck)
    subprocess.run([binary, "-b", str(path)], capture_output=True, check=True, timeout=8)
    return read_raw(path.with_suffix(".raw"), True), read_raw(path.with_suffix(".op.raw"), False)


def get_crossings(samples):
    previous_phase = cmath.phase(samples[0][1])
    unwrapped = previous_phase
    for (f1, t1, _), (f2, t2, tv2) in zip(samples, samples[1:]):
        raw_phase = cmath.phase(t2)
        delta = (raw_phase - previous_phase + math.pi) % (2 * math.pi) - math.pi
        if (abs(t1) >= 1) != (abs(t2) >= 1):
            fraction = math.log(abs(t1)) / math.log(abs(t1) / abs(t2))
            yield (f1 * (f2 / f1) ** fraction, 180 + math.degrees(unwrapped + delta * fraction),
                   abs(t1) > abs(t2), abs(tv2 - t2))
        unwrapped += delta
        previous_phase = raw_phase


def measure(binary, case):
    command, load, receiver_c, cable, comp_r = case
    result = dict(command_v=command, load_ohm=load, receiver_c_nf=receiver_c * 1e9,
                  cable_m=cable, comp_r_ohm=comp_r)
    try:
        with TemporaryDirectory(prefix="isolated-output-vendor-ac-") as temp_dir:
            folder = Path(temp_dir)
            volt, op_v = simulate(binary, folder / "voltage.cir", make_deck(*case, 1, 0))
            curr, op_i = simulate(binary, folder / "current.cir", make_deck(*case, 0, 1))

        if (abs(op_v["V(term)"] - command) > 0.02 or
                abs(op_v["V(term)"] - op_i["V(term)"]) > 0.001):
            raise ValueError(f"operating point differs from command: {op_v['V(term)']:.4g} V")

        # Middlebrook voltage and current injections. The probe orientation
        # makes Ti positive for an ordinary passive impedance ratio. Form the
        # combined expression before dividing by either small-signal response.
        samples = []
        for voltage, current in zip(volt, curr, strict=True):
            frequency = voltage["frequency"].real
            v_return, v_in = -voltage["V(feedback)"], voltage["V(minus)"]
            i_return, i_in = -current["I(Vmeasure)"], current["I(Vinject)"]
            loop = (v_return * i_return - v_in * i_in) / (
                v_return * i_in + i_return * v_in + 2 * v_in * i_in
            )
            samples.append((frequency, loop, v_return / v_in))

        points = list(get_crossings(samples))
        descending = [point for point in points if point[2]]
        result.update(status="ok", output_v=op_v["V(term)"], raw_output_v=op_v["V(opo)"],
                      crossings=len(points), direction_changes=len(points) - len(descending))
        if descending:
            frequency, margin, _, voltage_probe_delta = min(descending, key=lambda point: point[1])
            result.update(crossover_hz=round(frequency), phase_margin_deg=round(margin, 2),
                          voltage_probe_delta=round(voltage_probe_delta, 4))
    except (OSError, ValueError, ZeroDivisionError, struct.error, subprocess.SubprocessError) as error:
        result.update(status=type(error).__name__)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ltspice", default=LTSPICE, help="Path to the LTspice executable")
    parser.add_argument("--output", type=Path, default=HERE / "vendor-ac.csv")
    args = parser.parse_args()
    if not shutil.which(args.ltspice):
        parser.error(f"LTspice executable not found: {args.ltspice}")
    cases = product((0.1, 1, 5, 10), (10000, 100000), (0, 200e-9, 1e-6, 4.7e-6), (0, 30), (R_COMP,))
    with ThreadPoolExecutor(max_workers=4) as executor:
        rows = list(executor.map(lambda case: measure(args.ltspice, case), cases))
    fields = ["command_v", "load_ohm", "receiver_c_nf", "cable_m", "comp_r_ohm", "status",
              "output_v", "raw_output_v", "crossings", "direction_changes", "crossover_hz",
              "phase_margin_deg", "voltage_probe_delta"]
    with args.output.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Measured {sum(row['status'] == 'ok' for row in rows)}/{len(rows)} cases in {args.output}")


if __name__ == "__main__":
    main()
