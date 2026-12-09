"""Build one isolated ROCKS controller bus line from native schematic XML."""
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
LEGACY = ROOT / 'archive/test-bus-controller/simulation'
sys.path.insert(0, str(LEGACY / 'scripts'))
import dd
import kisch

MODEL_FILES = (LEGACY / 'models/models.lib', LEGACY / 'models/efuse_at8236.lib',
               Path(__file__).with_name('comparator.lib'), Path(__file__).with_name('es2jw.lib'),
               Path(__file__).with_name('ldo.lib'))


@dataclass
class Schematic:
    project: Path
    components: dict
    net_classes: dict
    connectivity: dict


@dataclass
class Channel:
    number: int
    lines: list
    nodes: dict
    parts: dict
    meta: dict


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def kicad_cli():
    command = os.getenv('KICAD_CLI') or shutil.which('kicad-cli')
    if command:
        return command
    mac = Path('/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')
    if mac.is_file():
        return str(mac)
    raise FileNotFoundError('Install kicad-cli or set KICAD_CLI.')


def schematic(name, xml_path=None):
    project = Path(name)
    if project.suffix == '.kicad_sch':
        project = project.parent
    elif not project.is_absolute() and project.parent == Path('.'):
        project = ROOT / 'devices' / project
    project = project.resolve()
    sch = project / f'{project.name}.kicad_sch'
    ipc = project / 'production/netlist.ipc'
    if xml_path is None:
        with tempfile.TemporaryDirectory() as work:
            export = Path(work) / 'source.xml'
            subprocess.run([kicad_cli(), 'sch', 'export', 'netlist', '--format', 'kicadxml',
                            '-o', str(export), str(sch)], check=True)
            return schematic(project, export)
    source = ET.parse(xml_path).getroot()
    library = {(part.get('lib'), part.get('part')):
               {pin.get('num'): pin.get('name') for pin in part.findall('pins/pin')}
               for part in source.findall('libparts/libpart')}
    components = {}
    for comp in source.findall('components/comp'):
        lib = comp.find('libsource')
        ref = comp.get('ref')
        components[ref] = {
            'value': comp.findtext('value'),
            'props': {field.get('name'): field.text or '' for field in comp.findall('fields/field')},
            'pins': {}, 'pinnames': library[lib.get('lib'), lib.get('part')],
        }
    classes = {}
    for net in source.findall('nets/net'):
        signal = net.get('name')
        classes[signal] = tuple(net.get('class', '').split(','))
        for pin in net.findall('node'):
            components[pin.get('ref')]['pins'][pin.get('pin')] = signal
    differences, sch_only, pcb_only = kisch.check_ipc(components, ipc)
    schematic_pads = {(ref, pin) for ref, c in components.items() for pin in c['pins']}
    pcb_pads = set(kisch.ipc_nets(ipc))
    if differences or schematic_pads != pcb_pads:
        raise ValueError(f'{sch}: {len(differences)} differing net groups, '
                         f'{sch_only} only in schematic, {pcb_only} only in IPC')
    return Schematic(project, components, classes, {
        'schematic_sha256': digest(sch), 'ipc_sha256': digest(ipc),
        'components': len(components), 'nets': len(classes), 'pins': len(schematic_pads),
        'differing_groups': 0, 'schematic_only_pins': 0, 'pcb_only_pins': 0,
    })


def _one(components, *, value=None, net=None, pin=None, prefix=None):
    matches = [ref for ref, comp in components.items()
               if (value is None or comp['value'] == value)
               and (prefix is None or ref.startswith(prefix))
               and (net is None or comp['pins'].get(pin) == net)]
    if len(matches) != 1:
        raise ValueError(f'Expected one part for {value=}, {net=}, {pin=}, {prefix=}: {matches}')
    return matches[0]


def _line_components(source, number):
    domain = f'Isolated Channel {number}'
    all_parts = source.components
    selected = {ref: comp for ref, comp in all_parts.items() if not ref.startswith('CN')
                and any(domain in source.net_classes[n] for n in comp['pins'].values())}
    for ref, comp in selected.items():
        if comp['value'] == 'CA-IS3721CLS':
            continue
        foreign = set(n for n in comp['pins'].values() if domain not in source.net_classes[n])
        if foreign:
            raise ValueError(f'Line {number}: {ref} unexpectedly connects to {sorted(foreign)}')
    return selected


def channel(source, number=1, reference_ground=True, tx='0', tvs='PES',
            ptc=6.0, corner='typ', supply_tvs=None, rail_cap=1.3):
    """Return a subcircuit deck and its named fixture ports.

    ``tx`` is a dimensionless 0/1 expression. A normalized 0–1 V drive can
    use ``V(drive, <local ground>)``. ``supply_tvs`` overrides the input TVS
    subcircuit name for independently specified sensitivity fixtures.
    """
    selected = _line_components(source, number)
    raw = {'input': f'24V_IN_{number}', 'ground': f'GND_{number}',
           'data': f'DATA{number}', 'rail24': f'+24V_{number}', 'rail5': f'+5V_{number}'}
    parts = {
        'fuse': _one(selected, prefix='F', net=raw['input'], pin='1'),
        'input_diode': _one(selected, prefix='D', net=raw['rail24'], pin='1'),
        'data_tvs': _one(selected, value='SMBJ28CA', net=raw['data'], pin='2'),
        'ptc': _one(selected, value='0603L005/48AR'),
        'ldo': _one(selected, value='LR8352A-T50'),
        'comparator': _one(selected, value='LM393DR2G'),
        'isolator': _one(selected, value='CA-IS3721CLS'),
        'fet': _one(selected, value='HL2310A'),
        'pullup': _one(selected, value='BCP53-16'),
        'limit_transistor': _one(selected, value='MMBT5401'),
    }
    raw['fused'] = selected[parts['fuse']]['pins']['2']
    raw['vin5'] = selected[parts['ldo']]['pins']['3']
    raw['fet_d'] = selected[parts['fet']]['pins']['3']
    raw['fet_g'] = selected[parts['fet']]['pins']['1']
    input_ref = parts['input_diode']
    input_part = selected[input_ref]
    if input_part['value'] not in ('DSK110', 'ES2JW') or input_part['pins']['2'] != raw['fused']:
        raise ValueError(f'Line {number}: {input_ref} is not the expected fused-supply rectifier')
    if input_part['value'] == 'ES2JW':
        lcsc = input_part['props'].get('LCSC Part') or input_part['props'].get('LCSC')
        if lcsc != 'C18199156':
            raise ValueError(f'Line {number}: {input_ref} has unsupported ES2JW ordering code {lcsc!r}')
    parts['data_sink_diode'] = _one(selected, value='DSK110', net=raw['fet_d'], pin='1')
    data_diode_anode = selected[parts['data_sink_diode']]['pins']['2']
    if set(selected[parts['ptc']]['pins'].values()) != {raw['data'], data_diode_anode}:
        raise ValueError(f'Line {number}: DATA PTC and sink diode are not in series')
    iso_pins = selected[parts['isolator']]['pins']
    raw['rx'], raw['tx'] = iso_pins['6'], iso_pins['7']
    parts['supply_tvs'] = _one(selected, value='5.0SMDJ28CA', net=raw['fused'], pin='1')
    connector = _one(source.components, net=raw['input'], pin=str(1 + 3 * ((number - 1) % 2)), prefix='CN')
    pins = source.components[connector]['pins']
    supply_pin = 1 + 3 * ((number - 1) % 2)
    if [pins[str(p)] for p in range(supply_pin, supply_pin + 3)] != [raw[k] for k in ('input', 'ground', 'data')]:
        raise ValueError(f'Unexpected terminal pinout for {connector} line {number}')
    parts['connector'] = f'{connector}.{supply_pin}/{supply_pin + 1}/{supply_pin + 2}'

    aliases = {signal: f'c{number}_{key}' for key, signal in raw.items()}
    if reference_ground:
        aliases[raw['ground']] = 'GND'

    def source_node(signal):
        if signal in aliases:
            return aliases[signal]
        return f'c{number}_' + re.sub(r'[^A-Za-z0-9_]', '_', signal).lower()

    nets = {n: source_node(n) for comp in selected.values() for n in comp['pins'].values()}
    if len(set(nets.values())) != len(nets):
        raise ValueError(f'Line {number} has ambiguous SPICE-normalized net names.')
    definitions = {}
    for ref, part in selected.items():
        defs = dict(part, pins={p: nets[n] for p, n in part['pins'].items()})
        definitions[ref] = defs
    nodes = {key: dd.net(nets[signal]) for key, signal in raw.items()}
    skip = [parts['isolator']]
    if input_part['value'] == 'ES2JW':
        skip.append(input_ref)
    lines, meta = dd.build(definitions, dict(tvs=tvs, corner=corner, ptc=ptc, skip=skip))
    if input_part['value'] == 'ES2JW':
        monitor = f'V{input_ref}sense'
        anode = f'c{number}_supply_diode_anode'
        lines.extend([
            f'{monitor} {nodes["fused"]} {anode} 0',
            f'{dd.ename("D", input_ref)} {anode} {nodes["rail24"]} ES2JW_EST',
        ])
        meta['parts'][input_ref] = dict(kind='es2jw_supply', value=input_part['value'],
                                       a=anode, k=nodes['rail24'], current=f'i({monitor.lower()})')
    if set(meta['parts']) != set(selected) - {parts['isolator']}:
        raise ValueError(f'Line {number} includes unmodeled parts: {set(selected) - set(meta["parts"])}')
    # The legacy helper puts 1 GΩ bleeds to global 0. Keep them local to their
    # own channel so a cross-line test cannot conduct through model auxiliaries.
    lines = [line.replace(' LM393H', ' LINE_LM393').replace(' LR8352A', ' LINE_LR8352A')
             for line in lines if not line.startswith('Rfl_')]
    local = nodes['ground']
    for signal in sorted({definitions[r]['pins'][p] for r in definitions if r != parts['isolator']
                           for p in definitions[r]['pins']}):
        node = dd.net(signal)
        if node != local:
            lines.append(f'Rleak{number}_{node} {node} {local} 1G')
    # Use the actual capacitor ratings; preserve the legacy bias assumptions.
    # The LDO input typically operates around 20 V behind two parallel 2 kΩ feed paths.
    for ref, part in definitions.items():
        if not ref.startswith('C'):
            continue
        param = meta['parts'][ref]
        if part['value'] == '10uF 50V':
            schematic_nets = selected[ref]['pins'].values()
            if raw['rail24'] in schematic_nets:
                effective = rail_cap
            elif raw['vin5'] in schematic_nets:
                effective = 1.6
            else:
                effective = 6.0
            key = f'C{ref} '
            lines = [line.rsplit(' ', 1)[0] + f' {effective}u' if line.startswith(key) else line for line in lines]
            param['note'] = f'{effective:g} µF effective capacitance assumption, 5 mΩ and 1 nH'
        else:
            rating_by_lcsc = {'C14663': 50, 'C1664': 50, 'C1588': 50, 'C1620': 50, 'C9196': 2000}
            lcsc = part['props'].get('LCSC Part') or part['props'].get('LCSC')
            if lcsc in rating_by_lcsc:
                param['rating'] = rating_by_lcsc[lcsc]
    if supply_tvs:
        key = f'X{parts["supply_tvs"]} '
        lines = [line.rsplit(' ', 1)[0] + ' ' + supply_tvs if line.startswith(key) else line for line in lines]
    fuse_key = f'X{parts["fuse"]} '
    lines = [line.replace('i2t=2.33', 'i2t=2.332') if line.startswith(fuse_key) else line for line in lines]

    ref = parts['isolator']
    vdd, rx, tx_out = (nodes[k] for k in ('rail5', 'rx', 'tx'))
    lines.extend([
        f'D{ref}H {rx} {vdd} DCLAMP', f'D{ref}L {local} {rx} DCLAMP',
        f'C{ref}I {rx} {local} 3p', f'R{ref}Q {vdd} {local} 1.7k',
        f'B{ref}O {tx_out} {local} I=V({vdd},{local}) > 2.25 ? '
        f'(V({tx_out},{local})-min(1,max(0,({tx})))*V({vdd},{local}))/50 : 0',
    ])
    meta['parts'][ref] = dict(kind='iso', value='CA-IS3721CLS', vi=rx, vdd=vdd, gnd='GND' if local == '0' else local)
    return Channel(number, lines, nodes, parts, meta)
