#!/usr/bin/env python3
"""Repeat the legacy DATA common-mode emission bench on a current controller."""
import argparse
import csv
import ctypes
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from deck import HERE, ROOT, model_sources, simulate, simulator_version
from circuit import channel, schematic

sys.path.insert(0, str(HERE.parents[1] / 'data-line-emission/scripts'))
import receiver


BIT = 100e-6
PATTERN = 2 * BIT
START = 0.3e-3
CYCLES = 14
STEP = 10e-9
CASES = ((10, 20), (100, 20), (10, 100))
PROBES = ('aep_probe', 'aeg_probe', 'aed_probe')
TRAFFIC = (
    ('continuous', 100, None, 1),
    ('60% hypothetical', 60, 20e-3 / 0.60, 5),
    ('20% framed', 20, 0.1, 5),
    ('2% framed', 2, 1.0, 10),
)


def compile_detector(directory):
    """Use the legacy receiver filter and the same detector recurrence in C."""
    library = Path(directory) / 'receiver.so'
    subprocess.run(['cc', '-shared', '-fPIC', '-O3', '-ffp-contract=off',
                    str(HERE / 'quasi_peak.c'), '-o', str(library)], check=True)
    detector = ctypes.CDLL(str(library)).quasi_peak
    detector.argtypes = [np.ctypeslib.ndpointer(np.float64, flags='C_CONTIGUOUS'),
                         ctypes.c_size_t, ctypes.c_size_t, ctypes.c_double, ctypes.c_double]
    detector.restype = ctypes.c_double

    def fast_quasi_peak(envelope, dt, periods=None):
        periods = periods or math.ceil(8 * receiver.TD / (len(envelope) * dt)) + 2
        charge, decay = (1 - np.exp(-dt / tau) for tau in (receiver.TC, receiver.TD))
        return detector(envelope, len(envelope), periods, charge, decay)

    reference = receiver.quasi_peak(np.array([0.0, 0.2, 1.0, 0.2]), 1e-4)
    assert math.isclose(fast_quasi_peak(np.array([0.0, 0.2, 1.0, 0.2]), 1e-4), reference, rel_tol=1e-12)
    receiver.quasi_peak = fast_quasi_peak
    pulse, sine = receiver.selftest()
    assert abs(pulse[1] - 66.0) <= 1.5 and np.allclose(sine, 66.02, atol=0.1)
    return {'pulse_qp_dbuv': float(pulse[1]), 'sine_qp_dbuv': float(sine[1])}


def cable(eut):
    """One metre of three-wire cable as four RLC sections, same as the legacy bench."""
    lines = []
    previous = eut
    for index in range(4):
        following = (tuple(f'cable_{wire}{index}' for wire in ('p', 'g', 'd'))
                     if index < 3 else PROBES)
        for wire, a, b in zip(('p', 'g', 'd'), previous, following):
            name = f'cable_{wire}{index}'
            lines.extend((f'R{name} {a} {name}_mid 3.025m',
                          f'L{name} {name}_mid {b} 82.5n', f'C{name} {b} pe 1.25p'))
        lines.append(f'Cwire{index} {following[2]} {following[1]} 25p')
        previous = following
    return lines


def waveform(circuit, case, target):
    metres, stray_pf = case
    pwr, gnd, data = (circuit.nodes[k] for k in ('input', 'ground', 'data'))
    assert gnd == '0', 'The probe circuit uses the legacy isolated 0 V coordinate.'
    lines = list(circuit.lines)
    lines.extend([
        'Vsup aep_s aeg 24', 'Rsup aep_s aep 0.05', 'Csup aep aeg 100u',
        'Rcm aeg pe 150', 'Rpe pe 0 100Meg', f'Cstray 0 pe {stray_pf}p',
        'Vprobe_p aep_probe aep 0', 'Vprobe_g aeg_probe aeg 0', 'Vprobe_d aed_probe aed 0',
        f'Cbus aed aeg {metres * 100}p', 'Rnodes aed aeg 5.7k',
        f'Vcmd command {gnd} PULSE(0 1 {START:g} 1n 1n {BIT:g} {PATTERN:g})',
    ])
    lines.extend(cable((pwr, gnd, data)))
    signals = [f'v({probe})' for probe in (*PROBES, 'pe', data)]
    signals.extend(f'i(vprobe_{wire})' for wire in ('p', 'g', 'd'))
    d = simulate(f'DATA common-mode, {metres} m bus, {stray_pf} pF EUT-to-plane', lines,
                 signals, START + CYCLES * PATTERN, STEP, 0.1e-6, target)
    begin = START + (CYCLES - 5) * PATTERN - 10e-6
    time = begin + np.arange(round(5 * PATTERN / STEP)) * STEP
    voltage = sum(d[f'v({probe})'] for probe in PROBES) / 3 - d['v(pe)']
    current = sum(d[f'i(vprobe_{wire})'] for wire in ('p', 'g', 'd'))
    return {name: np.interp(time, d['time'], value) for name, value in
            [('cm_v', voltage), ('cm_a', current), ('data_v', d[f'v({data.lower()})'])]}


def limits(freqs, quantity):
    base = 40.0 if quantity == 'cm_a' else 84.0
    qp = np.where(freqs < 500e3, base - 10 * np.log10(freqs / 150e3) / np.log10(500 / 150), base - 10)
    return qp, qp - 10


def framed(values, sample_interval, period):
    count = round(period / sample_interval)
    frame = round(20e-3 / sample_interval)
    burst = np.full(count, values[0]); burst[:frame] = np.resize(values, frame)
    return burst - burst.mean()


def analyse(signals):
    rows = []
    spectra = {}
    for quantity in ('cm_v', 'cm_a'):
        for label, load, period, decimation in TRAFFIC:
            dt = STEP * decimation
            sample = signals[quantity][::decimation]
            if period is None:
                sample = sample - sample.mean()
                freqs = np.geomspace(150e3, 30e6, 60)
            else:
                sample = framed(sample, dt, period)
                freqs = np.geomspace(150e3, 4e6, 30)
            env_points = 1 << math.ceil(math.log2(max(2048, len(sample) * dt * 80e3)))
            peak, qp, avg = receiver.db(receiver.readings(sample, dt, freqs, n_env=env_points)).T
            qp_limit, avg_limit = limits(freqs, quantity)
            iq = int(np.argmin(qp_limit - qp)); ia = int(np.argmin(avg_limit - avg))
            rows.append({'quantity': quantity, 'traffic': label, 'utilisation_percent': load,
                         'qp_margin_db': round(float(qp_limit[iq] - qp[iq]), 3), 'qp_frequency_hz': float(freqs[iq]),
                         'average_margin_db': round(float(avg_limit[ia] - avg[ia]), 3),
                         'average_frequency_hz': float(freqs[ia]), 'frequency_max_hz': float(freqs[-1])})
            spectra[quantity, label] = np.column_stack((freqs, peak, qp, avg, qp_limit, avg_limit))
    return rows, spectra


def data_edges(data):
    falling = np.where(np.diff(np.sign(data - 12)) < 0)[0]
    rising = np.where(np.diff(np.sign(data - 12)) > 0)[0]
    half_width = round(5e-6 / STEP)

    def slope(crossings):
        p = next(int(i) for i in crossings if half_width < i < len(data) - half_width)
        return round(float(abs(data[p + half_width] - data[p - half_width]) / 10), 3)

    return {'low_v': round(float(data.min()), 3), 'high_v': round(float(data.max()), 3),
            'fall_v_per_us': slope(falling), 'rise_v_per_us': slope(rising)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board', choices=('2ch-bus-controller', '4ch-bus-controller'))
    parser.add_argument('--line', type=int, default=1)
    parser.add_argument('--xml', type=Path, help='Use an already exported KiCad XML netlist')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    folder = args.out or ROOT / 'devices' / args.board / 'simulation/emissions'
    folder.mkdir(parents=True, exist_ok=True)
    source = schematic(args.board, xml_path=args.xml)
    fitted = channel(source, number=args.line, reference_ground=True, tx='V(command)', tvs='TYP', ptc=6.0)
    rows = []
    meta = {'board': args.board, 'line': args.line, 'simulator': simulator_version(),
            'connectivity': source.connectivity, 'model_sources_sha256': model_sources(),
            'parts': fitted.parts, 'cases': {}}
    with TemporaryDirectory(prefix='bus-receiver-') as lib:
        meta['receiver_calibration'] = compile_detector(lib)
        for metres, pf in CASES:
            case = f'bus{metres}m_stray{pf}p'
            wave = waveform(fitted, (metres, pf), folder / 'netlist' / f'{case}.cir')
            measurements, spectra = analyse(wave)
            edge = data_edges(wave['data_v'])
            meta['cases'][case] = edge
            rows.extend({'case': case, **result} for result in measurements)
            for (quantity, traffic), readings in spectra.items():
                name = f'{case}-{quantity}-{traffic.split()[0].replace("%", "pct")}.csv'
                path = folder / 'spectra' / name
                path.parent.mkdir(exist_ok=True)
                np.savetxt(path, readings, fmt='%.6g', delimiter=',', comments='',
                           header='frequency_hz,peak_db,quasi_peak_db,average_db,quasi_peak_limit_db,average_limit_db')
            trace = np.column_stack((np.arange(len(wave['data_v'])) * STEP, *wave.values()))[::50]
            np.savetxt(folder / f'{case}-wave.csv', trace, fmt='%.8g', delimiter=',', comments='',
                       header='relative_time_s,common_mode_v,common_mode_a,data_v')
            print(args.board, case, edge, flush=True)
    (folder / 'measurement.json').write_text(json.dumps(meta, indent=2) + '\n')
    with (folder / 'results.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader(); writer.writerows(rows)


if __name__ == '__main__':
    main()
