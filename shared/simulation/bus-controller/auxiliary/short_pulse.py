#!/usr/bin/env python3
"""Compare fitted-input TVS clamp models under the archived ±500 V surge."""
import argparse
import csv
import itertools
import json
from pathlib import Path

import numpy as np

from deck import ROOT, model_sources, simulate, simulator_version
from circuit import channel, schematic
from transients import driven_channel
from bench import decouple, supply, surge


FIRE = 100e-6
STOP = FIRE + 600e-6
VBR = 34.4
SHORT_RD = (45.4 - VBR) / 110.1 * (36.6 / 100.9)
FUSE_NOMINAL_I2T = 2.332
CAP_RATING = 50.0
MODELS = {'long_nominal': ('TYP', None), 'long_high': ('PES', None),
          'short_analog_estimate': ('PES', 'SMDJ28_SHORT_EST')}


def probe_at(lines, instance, endpoint, probe):
    position, = [i for i,line in enumerate(lines) if line.startswith(instance + ' ')]
    tokens = lines[position].split()
    port = tokens.index(endpoint, 1, 3)
    bridged = probe + '_node'
    tokens[port] = bridged
    lines[position] = ' '.join(tokens)
    lines.append(f'{probe} {endpoint} {bridged} 0')


def run_case(source, number, condition, out):
    voltage, polarity, active, model_name = condition
    state = 'tx_asserted' if active else 'idle'
    sign = 'pos' if polarity > 0 else 'neg'
    tag = f'{voltage}V-{sign}500V-{state}-{model_name}'
    tvs_corner, input_override = MODELS[model_name]
    c = driven_channel(source, number, '1' if active else '0',
                       tvs=tvs_corner, supply_tvs=input_override)
    assert c.nodes['ground'] == '0'
    lines = list(c.lines)
    if input_override:
        # Match the archived short-pulse comparison: sum of linear conduction and a 4 nF junction estimate.
        lines += [f'.subckt {input_override} a k',
                  f'Best a k I=(max(V(a,k)-{VBR:g},0)+min(V(a,k)+{VBR:g},0))/{SHORT_RD:.10g}',
                  'Cest a k 4n', f'.ends {input_override}']
    input_node, fused = c.nodes['input'], c.nodes['fused']
    probe_at(lines, 'X' + c.parts['fuse'], input_node, 'Vfuse_probe')
    probe_at(lines, 'X' + c.parts['supply_tvs'], fused, 'Vtvs_probe')
    # The controller supplies DATA rise itself via its fitted current-source and slope limiter.
    lines += supply('source24', 'GND', v=voltage) + decouple('source24', input_node)
    lines += surge(input_node, 'GND', 500 * polarity, FIRE)
    lines.extend([f'Ldataload {c.nodes["data"]} receiver_bus 1.5m',
                  'Rreceiver_bus receiver_bus 0 5.7k', 'Creceiver_bus receiver_bus 0 3n'])
    fields = ('input', 'fused', 'rail24', 'vin5', 'rail5', 'data')
    probes = [f'v({c.nodes[key]})' for key in fields] + ['i(vfuse_probe)', 'i(vtvs_probe)']
    d = simulate(f'Bus supply surge {tag}', lines, [*probes, 'v(sg_c)'], STOP, 5e-9, 0.5e-6,
                 out / 'netlist' / f'{tag}.cir')
    bias = int(np.searchsorted(d['time'], FIRE)) - 1
    rail = d[f'v({c.nodes["rail5"]})'][bias]
    data = d[f'v({c.nodes["data"]})'][bias]
    if not 4.75 < rail < 5.25 or not (data < 2 if active else data > 12):
        raise ValueError(f'{tag}: invalid pre-surge bias on line {number}: rail {rail:.4g} V, DATA {data:.4g} V')
    charge_setting, = [line.partition('=')[2] for line in lines if line.lower().startswith('.ic v(sg_c)=')]
    charged = d['v(sg_c)'][bias]
    if not np.isclose(charged, float(charge_setting), rtol=.01):
        raise ValueError(f'{tag}: expected surge-capacitor precharge {charge_setting} V, observed {charged:.4g} V')
    window = (d['time'] >= FIRE - 1e-6) & (d['time'] <= FIRE + 590e-6)
    time = d['time'][window]
    values = {key: d[probe.lower()][window] for key, probe in zip((*fields, 'fuse_a', 'tvs_a'), probes)}
    cap_peak = float(np.max(np.abs(values['rail24'])))
    fuse_i2t = float(np.trapezoid(values['fuse_a'] ** 2, time))
    result = {'case': tag, 'supply_v': voltage, 'surge_v': 500 * polarity, 'transmitter': state,
              'tvs_model': model_name, 'reservoir_peak_v': round(cap_peak, 4),
              'reservoir_50v_check': 'within rating' if cap_peak <= CAP_RATING else 'exceeds rating',
              'ldo_input_abs_peak_v': round(float(np.max(np.abs(values['vin5']))), 4),
              'fused_node_abs_peak_v': round(float(np.max(np.abs(values['fused']))), 4),
              'fuse_peak_current_a': round(float(np.max(np.abs(values['fuse_a']))), 4),
              'fuse_i2t_a2s': round(fuse_i2t, 6),
              'fuse_nominal_melting_pct': round(100 * fuse_i2t / FUSE_NOMINAL_I2T, 3),
              'tvs_peak_terminal_current_a': round(float(np.max(np.abs(values['tvs_a']))), 4)}
    grid = np.arange(FIRE - 1e-6, FIRE + 590e-6, 0.5e-6)
    trace = np.column_stack(((grid - FIRE) * 1e6, *(np.interp(grid, time, v) for v in values.values())))
    return result, trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board', choices=('2ch-bus-controller', '4ch-bus-controller'))
    parser.add_argument('--line', type=int, default=1)
    parser.add_argument('--xml', type=Path, help='Use an already exported KiCad XML netlist')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    folder = args.out or ROOT / 'devices' / args.board / 'simulation/surge-sensitivity'
    folder.mkdir(parents=True, exist_ok=True)
    source = schematic(args.board, xml_path=args.xml)
    c = channel(source, number=args.line, reference_ground=True)
    actual_fuse = source.components[c.parts['fuse']]['props']
    actual_tvs = source.components[c.parts['supply_tvs']]['props']
    assert actual_fuse.get('LCSC Part') == 'C354897' and actual_tvs.get('LCSC Part') == 'C42371727'
    meta = {'board': args.board, 'line': args.line, 'simulator': simulator_version(),
            'connectivity': source.connectivity, 'model_sources_sha256': model_sources(), 'parts': c.parts,
            'short_model': {'breakdown_v': VBR, 'incremental_resistance_ohm': SHORT_RD, 'capacitance_nf': 4.0},
            'fuse_reference': {'lcsc': 'C354897', 'nominal_melting_i2t_a2s': FUSE_NOMINAL_I2T, 'nominal_cold_resistance_ohm': 0.025}}
    rows = []
    worst = {}
    for condition in itertools.product((24, 26), (1, -1), (False, True), MODELS):
        result, trace = run_case(source, args.line, condition, folder)
        rows.append(result)
        model = result['tvs_model']
        if model not in worst or result['reservoir_peak_v'] > worst[model][0]['reservoir_peak_v']:
            worst[model] = (result, trace)
    for model, (row, trace) in worst.items():
        np.savetxt(folder / f'{model}-worst-reservoir.csv', trace, fmt='%.8g', delimiter=',', comments='',
                   header='time_from_surge_us,input_v,fused_v,reservoir_v,ldo_input_v,5v_rail_v,data_v,fuse_a,tvs_a')
        print(args.board, model, row['reservoir_peak_v'], 'V worst capacitor,',
              max(r['fuse_i2t_a2s'] for r in rows if r['tvs_model'] == model), 'A²s worst fuse',
              flush=True)
    meta['worst_reservoir_cases'] = {name: row['case'] for name,(row,_) in worst.items()}
    (folder / 'measurement.json').write_text(json.dumps(meta, indent=2) + '\n')
    with (folder / 'results.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader(); writer.writerows(rows)


if __name__ == '__main__':
    main()
