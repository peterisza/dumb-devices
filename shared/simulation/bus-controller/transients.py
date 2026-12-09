"""Run actual isolated bus-controller channels against legacy bench waveforms."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import date
import argparse
import csv
import itertools
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np

from circuit import MODEL_FILES, channel, dd, schematic
import bench
import checks

T0 = 100e-6


@dataclass(frozen=True)
class Case:
    id: str
    group: str
    line: int
    condition: str
    voltage: float = 24.0
    stimulus: float = 0.0
    tx: str = '0'
    tvs: str = 'PES'
    ptc: float = 6.0
    fet: str = 'typ'
    target: str = ''
    peer: int = 0
    shared_return: bool = False
    cap: float = 1.3


def cases(count):
    for i in range(1, count + 1):
        def make(label, group, desc, **kw):
            return Case(f'L{i}_{label}', group, i, desc, **kw)
        for p, tx, (tvs, v) in itertools.product((500, -500), ('0', '1'), (('TYP', 24), ('PES', 26))):
            state = 'tx' if tx == '1' else 'idle'
            yield make(f'S1_{p:+d}V_{state}_{tvs.lower()}', 'S1',
                       f'{p:+d} V power surge, 2 Ω, {v} V bus, {state}, {tvs} TVS',
                       voltage=v, stimulus=p, tx=tx, tvs=tvs)
        for p, tx, resistance in itertools.product((1000, -1000), ('0', '1'), (6.0, 30.0)):
            state = 'tx' if tx == '1' else 'idle'
            suffix = '' if resistance == 6 else f'_ptc{resistance:g}ohm'
            yield make(f'S2_{p:+d}V_{state}{suffix}', 'S2',
                       f'{p:+d} V DATA surge, 42 Ω, {state}, {resistance:g} Ω PTC',
                       stimulus=p, tx=tx, ptc=resistance)
        for target, v in itertools.product(('data', 'input'), (4, -4, 8, -8)):
            yield make(f'E1_{target}_{v:+d}kV', 'E1', f'{v:+d} kV contact ESD on {target}', stimulus=v, target=target)
        yield make('H1_DATA_to_0V', 'H1', 'DATA hard short to local 0 V, transmitter idle', target='ground')
        yield make('H2_DATA_to_24V', 'H2', 'DATA hard short to live 24 V, transmitter idle', target='supply')
        yield make('M1_reverse', 'M1', '26 V supply polarity reversed', voltage=26)
        for resistance, corner in itertools.product((3.8, 30.0), ('typ', 'low', 'high')):
            yield make(f'M2_DATA_to_24V_{resistance:g}ohm_{corner}', 'M2',
                       f'DATA to live 24 V while driving low, 50 µs release assumption, {resistance:g} Ω PTC, {corner} FET',
                       ptc=resistance, fet=corner, tx='time<150u', target='supply')
        yield make('M3_24V_DATA_swap', 'M3', '26 V wiring with +24 V and DATA swapped', voltage=26)
        yield make('M4_0V_DATA_swap', 'M4', '26 V wiring with 0 V and DATA swapped', voltage=26)
        yield make('P1_hotplug_26V', 'P1', 'Cold unit connected to live 26 V supply, 1 m cable, 0 V contact first', voltage=26)
        yield make('P1_hotplug_26V_low_cap', 'P1', '26 V hot plug, 0.8 µF effective protected-rail capacitor', voltage=26, cap=0.8)
    for a, b in itertools.combinations(range(1, count + 1), 2):
        for shared in (False, True):
            term = 'shared_0V' if shared else 'floating'
            yield Case(f'L{a}L{b}_H3_DATA_short_{term}', 'H3', a,
                       f'DATA{a} to DATA{b}, line {b} drives low, {term}', peer=b, shared_return=shared)


def gnd(port):
    return 'GND' if port == '0' else port


def supply_fixture(c, voltage, *, swapped=None, power_surge=False, plug=False):
    n = c.nodes
    source = f'sup{c.number}'
    ret = f'ret{c.number}'
    sense = f'datac{c.number}'
    grounds = gnd(n['ground'])
    supply_in, board_ret, board_data = n['input'], grounds, n['data']
    if swapped == 'power_data':
        supply_in, board_data = board_data, supply_in
    elif swapped == 'return_data':
        board_ret, board_data = board_data, board_ret
    lines = bench.supply(source, ret, v=voltage, name=f'SUP{c.number}')
    if plug:
        lines += bench.cable3(None, ret, None, None, board_ret, None, 1, name=f'CAB{c.number}')
        lines += [f'Rplug {source} plug_m 0.012', 'Lplug plug_m plug_s 0.33u',
                  f'Splug plug_s {supply_in} plug_ctl 0 SWPL',
                  'Vplugctl plug_ctl 0 PWL(0 0 100u 0 100.1u 1)',
                  '.model SWPL SW(Ron=5m Roff=1G Vt=0.5 Vh=-0.2)']
        lines += [f'Rnodes {board_data} {n["ground"]} 5.7k', f'Cnodes {board_data} {n["ground"]} 3.1n']
    else:
        if power_surge:
            lines += bench.cable3(None, ret, sense, None, board_ret, board_data, 1,
                                  name=f'CAB{c.number}')
            lines += bench.decouple(source, supply_in, name=f'DEC{c.number}')
        else:
            lines += bench.cable3(source, ret, sense, supply_in, board_ret, board_data, 1, name=f'CAB{c.number}')
        lines += [f'Rnodes{c.number} {sense} {ret} 5.7k', f'Cnodes{c.number} {sense} {ret} 3n']
    return lines, source


def switched_short(first, second, t0, resistance, inductance, off='1G'):
    lines = bench.short(first, second, t0, r=resistance, l=inductance)
    return [line.replace(f'{t0 + 1e-9:g} 1', f'{t0 + 100e-9:g} 1')
            .replace('Roff=1G Vt=0.5 Vh=0.1', f'Roff={off} Vt=0.5 Vh=-0.2') for line in lines]


def driven_channel(source, line, tx, *, reference_ground=True, **kwargs):
    if tx == '0':
        return channel(source, line, reference_ground=reference_ground, **kwargs)
    local_return = '0' if reference_ground else f'c{line}_ground'
    control = f'drive{line}'
    model = channel(source, line, reference_ground=reference_ground,
                    tx=f'V({control},{local_return})', **kwargs)
    release = ' 150u 1 150.1u 0' if tx == 'time<150u' else ''
    model.lines.append(f'V{control} {control} {local_return} PWL(0 0 50u 0 50.1u 1{release})')
    return model


def assemble(source, case):
    """Return the complete fixture, channel models, and observation window."""
    c1 = driven_channel(source, case.line, case.tx, tvs=case.tvs, ptc=case.ptc,
                 corner=case.fet, rail_cap=case.cap)
    n = c1.nodes
    channels = [c1]
    lines = list(c1.lines)
    electric = case.group
    t0, duration, max_step = T0, 0.5e-3, 0.5e-6
    if electric == 'E1':
        t0, duration, max_step = 2e-6, 3e-6, 0.5e-9
    elif electric == 'S2':
        max_step = 5e-9
    elif electric in ('H1', 'H2', 'P1'):
        duration, max_step = 3e-3, 2e-6
    elif electric in ('M1', 'M3', 'M4'):
        t0, duration, max_step = 0, 1e-3, 2e-6
    wiring = {'M3': 'power_data', 'M4': 'return_data'}.get(electric)
    external, source_positive = supply_fixture(c1, -case.voltage if electric == 'M1' else case.voltage,
                                               swapped=wiring, power_surge=electric == 'S1', plug=electric == 'P1')
    lines.extend(external)
    if electric in ('S1', 'S2'):
        port, impedance = ('input', '2ohm') if electric == 'S1' else ('data', '42ohm')
        lines += bench.surge(n[port], gnd(n['ground']), case.stimulus, t0, coupling=impedance)
    elif electric == 'E1':
        lines += bench.esd(n[case.target], gnd(n['ground']), case.stimulus, t0)
    elif electric in ('H1', 'H2', 'M2'):
        fault = gnd(n['ground']) if case.target == 'ground' else source_positive
        lines += switched_short(n['data'], fault, t0, 0.01 if electric == 'H1' else 0.05,
                                10e-9 if electric == 'H1' else 1e-6)
    elif electric == 'H3':
        c2 = driven_channel(source, case.peer, '1', reference_ground=False)
        channels.append(c2)
        lines += c2.lines
        lines += supply_fixture(c2, case.voltage)[0]
        lines.append(f'Vretprobe {c2.nodes["ground"]} peer_hook 0')
        if case.shared_return:
            lines.append(f'Rreturn peer_hook {n["ground"]} 25m')
        else:
            # Numeric reference only for the second floating supply. A DATA-only
            # short has no intentional second conductor and no DC return path.
            lines += [f'Rreference peer_hook {n["ground"]} 1G',
                      f'Cstray peer_hook {n["ground"]} 20p',
                      f'Sprecharge peer_hook {n["ground"]} PRE_CTL 0 SWPRE',
                      'VPRECTL PRE_CTL 0 PWL(0 1 75u 1 80u 0)',
                      '.model SWPRE SW(Ron=10m Roff=1T Vt=0.5 Vh=-0.2)']
        lines.append(f'Vcross {n["data"]} cross_probe 0')
        lines += switched_short('cross_probe', c2.nodes['data'], t0, .01, 10e-9, off='1T')
    return lines, channels, t0, duration, max_step


def voltage(trace, a, b):
    return dd.vdiff(trace, gnd(a), gnd(b))


def limits(trace, model):
    # The legacy comparator checker measures inputs against global node 0. For a
    # genuinely floating channel, use local-ground differential values instead.
    checked = dict(model.meta, parts={ref: part for ref, part in model.meta['parts'].items()
                                       if part['kind'] not in ('lm393', 'es2jw_supply')})
    rows = checks.stress(trace, checked)
    ref = model.parts['input_diode']
    input_diode = model.meta['parts'][ref]
    if input_diode['kind'] == 'es2jw_supply':
        reverse = voltage(trace, input_diode['k'], input_diode['a'])
        rows.append(checks.row(ref, input_diode['value'], 'Reverse V max', max(0, reverse.max()), 600, 'V',
                               note='600 V published blocking rating; analytical diode model'))
        forward = np.maximum(0, trace[input_diode['current']])
        rows.append(checks.row(ref, input_diode['value'], 'Forward I peak', forward.max(), None, 'A',
                               note='50 A rated for an 8.3 ms half-sine. Short-pulse limit unspecified.'))
        rows.append(checks.row(ref, input_diode['value'], 'Forward I2t in window',
                               np.trapezoid(forward ** 2, trace['time']), None, 'A²s',
                               note='Descriptive only. No scaling of the 8.3 ms rating.'))
    suffix = model.parts['comparator']
    p = model.meta['parts'][suffix]['pins']
    for number, half, diode in (('3', 'a', 'dsp'), ('2', 'a', 'dsn'), ('5', 'b', 'dsp'), ('6', 'b', 'dsn')):
        v = voltage(trace, p[number], p['4'])
        injection = dd.cur(trace, f'i(@d.x{suffix.lower()}{half}.{diode}[id])')
        rows.append(checks.row(suffix, 'LM393DR2G', f'Input {number} peak', v.max(), 36, 'V'))
        rows.append(checks.row(suffix, 'LM393DR2G', f'Input {number} below 0 V',
                               max(0, -v.min()), .3, 'V',
                               note=f'Minimum {v.min():.3g} V to local return, onsemi absolute limit −0.3 V. '
                                    'Input clamp uses a generic diode model.'))
        rows.append(checks.row(suffix, 'LM393DR2G', f'Input {number} negative clamp current',
                               max(0, injection.max()), None, 'A',
                               note='Estimated generic clamp current. Fitted onsemi part has no specified '
                                    'negative input-current exception.'))
    for ref, key, lo, hi in ((suffix, 'rail5', -.3, 36), (model.parts['isolator'], 'rail5', -.5, 6)):
        v = voltage(trace, model.nodes[key], model.nodes['ground'])
        rows.append(checks.row(ref, model.meta['parts'][ref]['value'], 'Supply max', v.max(), hi, 'V'))
        rows.append(checks.row(ref, model.meta['parts'][ref]['value'], 'Supply below 0 V', max(0, -v.min()), -lo, 'V'))
    for row in rows:
        if row['ref'] == model.parts['fuse'] and row['quantity'] == 'I2t in window':
            row['limit'] = 2.332
            row['ratio'] = row['value'] / row['limit']
            row['verdict'] = 'FAIL' if row['ratio'] > 1 else 'PASS'
        if row['ref'] == model.parts['ptc'] and row['quantity'] == '|V| max':
            row['note'] = 'LUTE 48 V Vmax is paired with 40 A Imax. No separate short-pulse limit is specified.'
    return [dict(row, line=model.number) for row in rows]


def data_input_waveforms(trace, model):
    comparator = model.meta['parts'][model.parts['comparator']]['pins']
    ptc_a, ptc_b = model.meta['parts'][model.parts['ptc']]['nets']
    return {
        'cmp_input': voltage(trace, comparator['3'], comparator['4']),
        'cmp_reference': voltage(trace, comparator['2'], comparator['4']),
        'ptc': voltage(trace, ptc_a, ptc_b),
    }


def compact_waveform(path, trace, channels, *, include_data_inputs=False):
    t = trace['time']
    idx = np.unique(np.linspace(0, len(t) - 1, min(len(t), 1200)).astype(int))
    values = {'time_s': t[idx]}
    for channel_model in channels:
        n = channel_model.nodes
        for key in ('input', 'fused', 'rail24', 'vin5', 'rail5', 'data', 'fet_d', 'fet_g', 'rx', 'tx'):
            values[f'L{channel_model.number}_{key}_V'] = voltage(trace, n[key], n['ground'])[idx]
        if include_data_inputs:
            for key, waveform in data_input_waveforms(trace, channel_model).items():
                values[f'L{channel_model.number}_{key}_V'] = waveform[idx]
    if len(channels) == 2:
        values['DATA_short_A'] = dd.cur(trace, 'i(vcross)')[idx]
        values['peer_return_A'] = dd.cur(trace, 'i(vretprobe)')[idx]
        values['peer_return_shift_V'] = voltage(trace, channels[1].nodes['ground'], channels[0].nodes['ground'])[idx]
    with path.open('w') as stream:
        stream.write(','.join(values) + '\n')
        np.savetxt(stream, np.column_stack(tuple(values.values())), delimiter=',', fmt='%.8g')


def run(source, case, work):
    lines, channels, t0, duration, max_step = assemble(source, case)
    stop = t0 + duration
    # Stop-time and finite-data assertions prevent a partial trace being rated.
    tstart = max(0, t0 - (0.25e-6 if case.group == 'E1' else 4e-6))
    info = asdict(case)
    info.update(trigger_s=t0, duration_s=duration, max_step_s=max_step)
    try:
        d = dd.run(case.id, lines, stop, max_step / 5, str(work), maxstep=max_step,
                   tstart=tstart, extra_ctrl='quit')
        t = d['time']
        if len(t) < 10 or t[-1] < stop * (1 - 1e-7) or not all(np.isfinite(v).all() for v in d.values()):
            raise ValueError(f'Trace incomplete or non-finite, {len(t)} points to {t[-1]:.6g} s for expected {stop:.6g} s')
        compact_waveform(work / (case.id + '.csv'), d, channels, include_data_inputs=case.group == 'S2')
        if case.group == 'H3':
            cross = dd.cur(d, 'i(vcross)')
            return_current = dd.cur(d, 'i(vretprobe)')
            common_voltage = voltage(d, channels[1].nodes['ground'], channels[0].nodes['ground'])
            fault = t >= t0
            residual = float(np.abs(cross[fault] - return_current[fault]).max())
            info.update(short_peak_A=float(np.abs(cross[fault]).max()), short_settled_A=float(cross[-1]),
                        return_settled_A=float(return_current[-1]), peer_return_shift_V=float(common_voltage[-1]),
                        kcl_residual_A=residual)
            if residual > 10e-6:
                raise ValueError(f'DATA and return current differ by up to {residual:.4g} A after fault')
        if case.group == 'P1':
            n = channels[0].nodes
            rail = voltage(d, n['rail5'], n['ground'])
            if rail[np.searchsorted(t, t0)-1] > .1 or not 4.75 < rail[-1] < 5.25:
                raise ValueError('Hot plug did not start cold and recover a valid 5 V rail')
        if t0 > 0 and case.group != 'P1':
            at = np.searchsorted(t, t0) - 1
            for c in channels:
                n = c.nodes
                rail = voltage(d, n['rail5'], n['ground'])[at]
                data = voltage(d, n['data'], n['ground'])[at]
                driven = c.number == case.peer or case.tx != '0'
                data_valid = data < 2 if driven else data > 12
                if case.group == 'S2':
                    inputs = data_input_waveforms(d, c)
                    pin = inputs['cmp_input'][at]
                    reference = inputs['cmp_reference'][at]
                    gate = voltage(d, n['fet_g'], n['ground'])[at]
                    rx = voltage(d, n['rx'], n['ground'])[at]
                    # The 30 Ω corner raises asserted DATA above 2 V, but the
                    # divider and receiver must still register a valid low.
                    data_valid = (gate > 4.5 and pin < reference and rx < .4 if driven
                                  else data > 12 and gate < .1 and pin > reference and rx > 4.5)
                    info.update(pre_rail5_V=float(rail), pre_data_V=float(data), pre_fet_gate_V=float(gate),
                                pre_cmp_input_V=float(pin), pre_cmp_reference_V=float(reference), pre_rx_V=float(rx))
                if not 4.75 < rail < 5.25 or not data_valid:
                    raise ValueError(f'Invalid pre-event L{c.number} operating point: rail {rail:.4g} V, DATA {data:.4g} V, TX {driven}')
        rows = [r for c in channels for r in limits(d, c)]
        if case.group == 'H1':
            c = channels[0]
            ref = c.parts['pullup']
            q = c.meta['parts'][ref]
            vce = voltage(d, q['c'], q['e'])
            ic = dd.cur(d, f'i(@q{ref.lower()}[ic])')
            power = float(np.mean((vce * ic)[t >= stop - 100e-6]))
            rows.append(dict(checks.row(ref, q['value'], 'End-of-short collector dissipation', power, 1.0, 'W',
                                        note='Last 100 µs mean; legacy 1 W static estimate, not measured thermal rating'),
                             line=c.number))
        incomplete = [r for r in rows if r['quantity'] == 'not evaluated']
        if incomplete:
            raise ValueError(f'Missing stress checks: {[r["note"] for r in incomplete]}')
        failures = [r for r in rows if r['verdict'] == 'FAIL']
        severe = sorted(failures, key=lambda x: x['ratio'] or 0, reverse=True)
        limited = [r for r in rows if r['ratio'] is not None]
        worst = max(limited, key=lambda x: x['ratio'])
        review = []
        if any(r['part'] == 'ES2JW' and r['quantity'] == 'Forward I peak' and r['value'] > 2 for r in rows):
            review.append('ES2JW transient forward current exceeds 2 A. The 8.3 ms half-sine rating does not qualify this pulse.')
        if case.group == 'M1' and channels[0].meta['parts'][channels[0].parts['input_diode']]['kind'] == 'es2jw_supply':
            review.append('Reverse-polarity results use the nominal diode model. Reverse leakage over temperature is unqualified.')
        explanation = [f'{r["ref"]} {r["quantity"]}: {r["value"]:.4g} > {r["limit"]:g} {r["unit"]}' for r in severe[:3]]
        info.update(verdict='FAIL' if failures else 'REVIEW' if review else 'PASS',
                    count=len(t), checks=len(rows), fails=len(failures),
                    worst_ref=worst['ref'], worst_quantity=worst['quantity'], worst_value=worst['value'],
                    worst_limit=worst['limit'], worst_unit=worst['unit'], max_ratio=worst['ratio'],
                    explanation='. '.join([*explanation, *review]))
    except (ValueError, KeyError, RuntimeError, subprocess.TimeoutExpired) as err:
        rows = []
        info.update(verdict='INVALID', count=0, checks=0, fails=0, explanation=str(err).splitlines()[0])
    return info, rows


def write_csv(path, rows):
    if not rows:
        return
    names = list(dict.fromkeys(k for row in rows for k in row))
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=names, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def evidence(source, results, metrics, out, work):
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / 'results.csv', results)
    all_checks = [dict(case=name, **row) for name, rows in metrics.items() for row in rows]
    (out / 'bench').mkdir(exist_ok=True)
    write_csv(out / 'bench/checks.csv', all_checks)
    worst = checks.worst(metrics)
    worst.sort(key=lambda r: r['ratio'] or 0, reverse=True)
    write_csv(out / 'worst_case.csv', worst)
    totals = {status: sum(x['verdict'] == status for x in results) for status in ('PASS', 'FAIL', 'REVIEW', 'INVALID')}
    out.joinpath('runs.json').write_text(json.dumps({
        'generated': date.today().isoformat(), 'simulator': subprocess.check_output([dd.NGSPICE, '--version'], text=True).splitlines()[1].strip('* '),
        'connectivity': source.connectivity, 'counts': totals, 'runs': results,
    }, indent=2, allow_nan=False) + '\n')
    for folder in ('netlist', 'waveforms', 'models'):
        (out / folder).mkdir(exist_ok=True)
    for model in MODEL_FILES:
        shutil.copyfile(model, out / 'models' / model.name)
    for result in results:
        for suffix, folder in (('.cir', 'netlist'), ('.log', 'netlist'), ('.csv', 'waveforms')):
            path = work / (result['id'] + suffix)
            if not path.is_file():
                continue
            content = path.read_text()
            for model in MODEL_FILES:
                content = content.replace(str(model), f'../models/{model.name}')
            (out / folder / path.name).write_text(content.replace(str(work) + '/', ''))
    print(source.project.name, totals, 'checks', len(all_checks), flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('project', help='2ch-bus-controller / 4ch-bus-controller or a project path')
    cli.add_argument('--xml', type=Path, help='Use an already exported native KiCad XML file')
    cli.add_argument('--work', type=Path, help='Retain intermediate simulation decks in this directory')
    cli.add_argument('--out', type=Path, help='Evidence path (default: simulation/ in the project)')
    cli.add_argument('--jobs', type=int, default=4)
    cli.add_argument('--prefix', action='append', help='Only run cases with a matching ID prefix')
    args = cli.parse_args()
    os.environ.setdefault('DD_TIMEOUT', '45')
    dd.LIBS = [str(p) for p in MODEL_FILES]
    dd.NGSPICE = shutil.which(os.getenv('NGSPICE', 'ngspice')) or os.getenv('NGSPICE', 'ngspice')
    source = schematic(args.project, args.xml)
    line_count = sum(n.startswith('24V_IN_') for n in source.net_classes)
    select = [case for case in cases(line_count) if not args.prefix or any(case.id.startswith(p) for p in args.prefix)]
    results, rows = [], {}
    with tempfile.TemporaryDirectory() as temporary:
        work = (args.work or Path(temporary)).resolve()
        work.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(args.jobs) as executor:
            for i, (result, details) in enumerate(executor.map(lambda c: run(source, c, work), select), 1):
                rows[result['id']] = details
                results.append(result)
                print(f'{i}/{len(select)} {result["id"]} {result["verdict"]}', flush=True)
        evidence(source, results, rows, args.out or source.project / 'simulation', work)


if __name__ == '__main__':
    main()
