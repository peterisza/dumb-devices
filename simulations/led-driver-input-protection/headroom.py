"""Run from here with Python, NumPy and ngspice, after generating device netlists."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile

import numpy as np

from compare import BOARDS, DEVICES, HERE, write


def run(source, body, command, vectors):
    with tempfile.TemporaryDirectory() as tmp:
        trace = Path(tmp) / "trace"
        deck = Path(tmp) / "run.cir"
        deck.write_text(body + f"""
.control
set wr_singlescale
set numdgt=12
{command}
wrdata {trace} {vectors}
quit
.endc
.end
""")
        result = subprocess.run([os.getenv("NGSPICE", "ngspice"), "-b", str(deck)],
                                cwd=source.parent, capture_output=True, text=True)
        if result.returncode or "aborted" in result.stderr or not trace.exists():
            raise RuntimeError(str(source) + (result.stdout + result.stderr)[-900:])
        data = np.loadtxt(trace, ndmin=2)
        assert np.isfinite(data).all()
        return data


def idle():
    source = HERE / "reference/netlist/H1_DATA1_to_0V.cir"
    controller = source.read_text().split("* ---- test bench")[0]
    for supply in (24, 26, 27, 28):
        for n in (0, 1, 10, 30):
            body = controller + f"Vbus N_CN1_1 0 {supply}\nVlogic logic 0 5\n"
            # Identical receiver inputs in parallel, with independent upper clamps.
            for j in range(n):
                body += (f"Rtop{j} DATA1 rx{j} 120k\nRbot{j} rx{j} 0 51k\n"
                         f"Dhi{j} rx{j} logic DCLAMP\n")
            _, raw, rail, emitter, collector, line = run(
                source, body, "op", "v(N_F1_2) v(_24V) v(N_R16_1) v(N_R52_1) v(DATA1)")[0]
            assert supply > raw > rail > emitter > collector > line > 15
            yield dict(supply_V=supply, nodes=n, D7_V=round(raw-rail, 4),
                       R16_V=round(rail-emitter, 4), Q3_V=round(emitter-collector, 4),
                       bank_V=round(collector-line, 4), DATA_V=round(line, 4))


def surge(job):
    watts, source, supply, label, bv, resistance = job
    fault = source.name.startswith("M2")
    data = fault or source.name.startswith("S2")
    node, ref = ("DATA", "D4") if data else ("OUT", "D5")
    body = source.read_text().split(".control")[0]
    tx = fault or source.stem.endswith("_tx")
    # Firmware releases open-drain TX_OFF while driving TX_INV high. Leave
    # the GPIO clamp diodes and capacitance present in the released state.
    if tx:
        condition = "(time>=150u)" if fault else "(0)"
        body, count = re.subn(r"(?m)^(BU8_S\d+ \S+ TX_OFF I=)(.*?)( \? .*)$",
                             rf"\1{condition}&&(\2)\3", body)
        assert count == 1
        body = re.sub(r"v\(DATA\)=\S+", "v(DATA)=0.5", body)
    if fault:
        body = body.replace("XD4 DATA 0 SMAJ26_TYP", "XD4 DATA 0 SMAJ26_PES")
    if data:
        body, count = re.subn(r"(?m)^(RU9 \S+ \S+ )\S+$", r"\g<1>" + str(resistance), body)
        assert count == 1
    assert f"X{ref} {node} 0 SMAJ26_PES" in body
    # The present fixture includes cable impedance in both conductors.
    body, count = re.subn(r"(?m)^(VSUP SUP_s (?:0|supret) |CSUP .* IC=)24$",
                          rf"\g<1>{supply}", body)
    if count != 2:
        raise ValueError(f"{source}: check the supply source and reservoir")
    body = re.sub(r"v\((VBUS|_24V|N_F1_2|n24V_CONN)\)=24(?=\s)", rf"v(\1)={supply}", body)
    body = body.replace("v(DATA)=23.6", f"v(DATA)={supply-0.4}")
    body = re.sub(r"(?m)^\.save .*\n", "", body).replace("savecurrents ", "")
    # Keep the project's 2 x 0.535 ohm series resistance fixed. Only shift
    # the breakdown knee. About 0.70 V is contributed by the forward diode at 1 mA.
    model = (source.parents[1] / "models/models.lib").read_text()
    match = re.search(r"(?ms)^\.subckt SMAJ26_PES a k\n.*?^\.ends", model)
    assert "RS=0.535 BV=31.3" in match[0]
    alt = match[0].replace("SMAJ26_PES", "ALT").replace("BV=31.3", f"BV={bv}")
    body = body.replace(f"X{ref} {node} 0 SMAJ26_PES", f"X{ref} {node} 0 ALT\n{alt}")
    fet = "v(out,gndpwr)"
    ptc = "v(n_d3_1,n_r10_1)" if watts == "8" else "v(data,n_d3_2)"
    if data:
        fet = "v(n_r10_1)" if watts == "8" else "v(n_q6_3)"
    drain, gate, source_pin = re.search(r"(?m)^MQ6 (\S+) (\S+) (\S+) ", body).groups()
    assert source_pin == "0"
    body = body.replace(f"MQ6 {drain} ", f"Vmonitor {drain} monitor 0\nMQ6 monitor ")
    for step in ("20n", "10n", "5n", "2n"):
        deck = re.sub(r"(?m)^(\.tran \S+ \S+ 0 )\S+", r"\g<1>" + step, body)
        try:
            trace = run(source, deck, "run", f"v({node}) {fet} {ptc} v(rx) v({gate}) i(vmonitor) v({drain})")
            break
        except RuntimeError as exc:
            if "Timestep too small" not in str(exc) or step == "2n":
                raise
    assert trace[-1, 0] >= .00039999
    pre = trace[trace[:, 0] < .0001][-1, 1]
    before = trace[trace[:, 0] < .0001][-1, 5]
    assert (before > 4 and pre < 1) if tx else before < 1, (job, before, pre)
    event = trace[trace[:, 0] >= .0001]
    v, vds, pptc, rx = np.max(abs(event[:, 1:5]), axis=0)
    integrate = getattr(np, "trapezoid", None) or np.trapz
    energy = integrate(np.maximum(event[:, 6]*event[:, 7], 0), event[:, 0])
    return dict(board_W=watts, case=source.stem, supply_V=supply, knee=label, PTC_ohm=resistance if data else "", max_step=step,
                pre_V=round(pre, 3), gate_pre_V=round(before, 3),
                Q6_peak_A=round(max(abs(event[:, 6])), 3) if data else "",
                Q6_positive_mJ=round(energy*1000, 4) if data else "",
                port_peak_V=round(v, 3), FET_VDS_V=round(vds, 3),
                PTC_V=round(pptc, 3) if data else "",
                PTC_A=round(pptc/resistance, 3) if data else "", RX_V=round(rx, 3) if data else "")


def jobs():
    for watts, folder in BOARDS.items():
        base = DEVICES / folder / "simulation/netlist"
        for group in (["S2", "S3"] if watts == "8" else ["S2"]):
            cases = sorted(base.glob(group + "_*.cir"))
            assert len(cases) == 4
            for source in cases:
                for supply in (24, 26, 28):
                    for label, bv in (("project26", 31.3), ("shift28", 33.9),
                                      ("upper26", 32.5), ("upper28", 35.1)):
                        sweep = group == "S2" and supply == 26 and label.startswith("upper")
                        for r in ((3.8, 6, 30) if sweep else (6,)):
                            yield watts, source, supply, label, bv, r
        faults = sorted(base.glob("M2_data_to_24V_tx_ptc*.cir"))
        assert len(faults) == 2
        for source in faults:
            for supply in (24, 26, 27, 28):
                for label, bv in (("upper26", 32.5), ("upper28", 35.1)):
                    yield watts, source, supply, label, bv, float(source.stem.split("ptc")[-1])


def negative_bus():
    # Reuse the driver's independent OUT-minus-IN sensitivity measurement.
    sys.path.insert(0, str(DEVICES / BOARDS["18"] / "simulation/scripts"))
    from compare_clamp import measure
    with (HERE / "negative-bus.csv").open("w") as dest, redirect_stdout(dest):
        print("bus_V,load_ohm,TVS,override_ohm,initial_OUT_V,IN_V,OUT_V,"
              "peak_OUT_minus_IN_V,peak_TVS_A,allowed_negative_clamp_V,peak_TVS_kW")
        for v in (24, 26, 27, 28):
            measure(v, False, "typ")
            measure(v, False, "pes")
            measure(v, False, "pes", .040)


if __name__ == "__main__":
    negative_bus()
    write(HERE / "idle.csv", idle())
    with ThreadPoolExecutor(4) as pool:
        write(HERE / "headroom.csv", pool.map(surge, jobs()))
