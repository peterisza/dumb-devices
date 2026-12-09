"""Dumb Devices simulation harness.

build(): KiCad schematic (via tools/kisch.py) -> flat ngspice netlist, using the
          part models in models.lib / efuse_at8236.lib.
run():    write the test bench, run ngspice in batch mode, read the binary raw file.
check():  compare peak stresses with lib/ratings.py.
"""
import os, re, sys, math, subprocess, struct, json, hashlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, HERE)
import kisch
from ratings import PARTS, PIN_LIMITS, cap_rating

NGSPICE = os.environ.get('NGSPICE', '/opt/ngspice/bin/ngspice')
LIBS = [os.path.join(HERE, 'models.lib'), os.path.join(HERE, 'efuse_at8236.lib')]

# ----------------------------------------------------------------- values
SUFFIX = {'f': 1e-15, 'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'µ': 1e-6, 'm': 1e-3,
          'k': 1e3, 'K': 1e3, 'M': 1e6, 'G': 1e9}

def num(text):
    t = text.strip().split()[0]
    t = t.replace('Ω', '').replace('ohm', '')
    m = re.match(r'^([0-9]*\.?[0-9]+)([fpnuµmkKMG]?)([0-9]*)[A-Za-z]*$', t)
    if not m:
        raise ValueError('cannot parse value %r' % text)
    base, suf, frac = m.groups()
    v = float(base)
    if frac:  # 4k7 style
        v = float(base + '.' + frac)
    return v * SUFFIX.get(suf, 1.0)

def net(n):
    if n in ('GND',):
        return '0'
    s = re.sub(r'[^A-Za-z0-9_]', '_', n)
    if s[0].isdigit():
        s = 'n' + s
    return s

def ename(prefix, ref):
    return prefix + re.sub(r'[^A-Za-z0-9_]', '_', ref)

# ----------------------------------------------------------------- builder
FET_MODELS = {'AONR62818': 'AONR62818', 'AON7264E': 'AON7264E', 'HL2310A': 'HL2310A'}
BJT_MODELS = {'MMBT3904-C20526': 'MMBT3904', 'MMBT5401': 'MMBT5401', 'BCP53-16': 'BCP53'}
DIODE_MODELS = {'DSK110': 'DSK110', '1N4148WS': 'D1N4148', '1N4148WS T4': 'D1N4148',
                'SS14': 'SS14', 'SS54': 'SS54_CLASS', 'SS56': 'SS56', 'SS56MAX': 'SS56MAX', 'SM4007PL': 'SM4007', 'BZT52C9V1S': 'BZT9V1'}
TVS = {'5.0SMDJ28CA': 'SMDJ28', 'SMAJ26CA': 'SMAJ26', 'SMAJ33CA': 'SMAJ33', 'SMBJ26CA': 'SMBJ26', 'SMBJ28CA': 'SMBJ28'}
LEDS = ('KT-0603R', 'KT-0603W', '0805G', 'FC-2012HRK-620D')
SKIP_PREFIX = ('J', 'H', 'Y', 'USB', 'CN')

def pins_by_name(c):
    d = {}
    for num_, nm in c['pinnames'].items():
        d.setdefault(nm, []).append(c['pins'][num_])
    return d

def cap_eff(c, nets):
    """Effective capacitance and series parasitics (MLCC DC-bias derating)."""
    v = c['value']
    if 'LKMD0901H101MF' in v:
        return 100e-6, 0.08, 15e-9, 'electrolytic 100 uF 50 V, ESR 0.08 ohm (estimate)'
    if 'ERS1HM331' in v:
        return 330e-6, 0.08, 15e-9, 'electrolytic 330 uF 50 V, ESR 0.08 ohm (estimate)'
    cval = num(v.replace('GRM21BR61H106KE43L', '').strip() or '10u') if 'GRM' not in v else 10e-6
    high = any(re.search(p, n) for n in nets for p in ('24V', 'VBUS', 'VPP', 'N_U7_3', 'N_C12_1', 'N_C4_1', 'N_C8_1'))
    fp = c['props'].get('Footprint', '')
    note = ''
    if cval >= 0.9e-6 and high:
        if cval >= 9e-6:
            f = 0.35; note = '10 uF 50 V at 24 V counted as 3.5 uF (DC bias)'
        elif '0603' in fp:
            f = 0.35; note = '1 uF 0603 at 24 V counted as 0.35 uF (DC bias)'
        else:
            f = 0.5; note = '1 uF at 24 V counted as 0.5 uF (DC bias)'
        cval *= f
    elif cval >= 9e-6 and any('3.3V' in n or '3V3' in n for n in nets):
        cval *= 0.75; note = '10 uF on 3.3 V counted as 7.5 uF (DC bias)'
    elif cval >= 9e-6:
        cval *= 0.6; note = '10 uF on 5 V counted as 6 uF (DC bias)'
    elif cval >= 0.09e-6 and high:
        cval *= 0.8
    return cval, 0.005, 1e-9 if cval > 0.5e-6 else 0, note

def build(comps, cfg):
    """Return (lines, meta). cfg keys:
    corner: 'typ'|'low'|'high' for FETs;  tvs: 'TYP'|'PES';  tvs_ref: {ref: corner} per-part override;  ptc: ohms
    mcu: {pin_number: spice_voltage_expression}  (driven pins; others are inputs)
    mcu_ref: refdes of the PY32; reset_node: optional node that releases all pins (NRST model)
    efuse: dict of TPS26600 params;  skip: set of refs to leave out
    capacitor_models: {ref: capacitance subcircuit}; preserve the series ESR and ESL
    iso_out: {ref: expr} for CA-IS3721 VO1 outputs; fet_override: {ref: model}
    """
    L = []; meta = dict(parts={}, notes=[])
    corner = cfg.get('corner', 'typ').upper()
    tvsc = cfg.get('tvs', 'TYP')
    skip = set(cfg.get('skip', ()))
    capacitor_models = cfg.get('capacitor_models', {})
    for ref, c in sorted(comps.items()):
        if ref in skip or not c['pins'] or ref.startswith(SKIP_PREFIX):
            continue
        if ref in cfg.get('value_override', {}):
            c = dict(c, value=cfg['value_override'][ref])
        v = c['value']; p = c['pins']; byn = pins_by_name(c)
        if ref.startswith('R'):
            r = num(v)
            L.append('%s %s %s %g' % (ename('R', ref), net(p['1']), net(p['2']), max(r, 1e-4)))
            meta['parts'][ref] = dict(kind='res', value=v, nets=[p['1'], p['2']])
        elif ref.startswith('C'):
            cv, esr, esl, note = cap_eff(c, [p['1'], p['2']])
            a, b = net(p['1']), net(p['2'])
            mid = 'c_' + ref
            if esl:
                L.append('%s %s %s_m %g' % (ename('R', 'C' + ref), a, mid, esr))
                L.append('%s %s_m %s_n %g' % (ename('L', 'C' + ref), mid, mid, esl))
                a = mid + '_n'
            model = capacitor_models.get(ref)
            if model:
                L.append('%s %s %s %s' % (ename('X', ref), a, b, model))
                note = 'Murata GRM21BR61H106KE43 typical DC-bias curve, 25 degC'
            else:
                L.append('%s %s %s %g' % (ename('C', ref), a, b, cv))
            meta['parts'][ref] = dict(kind='cap', value=v, nets=[p['1'], p['2']], rating=cap_rating(v), note=note)
        elif ref.startswith('D') or ref.startswith('LED'):
            if v in TVS:
                L.append('%s %s %s %s_%s' % (ename('X', ref), net(p['2']), net(p['1']), TVS[v], cfg.get('tvs_ref', {}).get(ref, tvsc)))
                meta['parts'][ref] = dict(kind='tvs', value=v, nets=[p['2'], p['1']])
            elif v in DIODE_MODELS or ref.startswith('LED') or v in LEDS:
                model = DIODE_MODELS.get(v, 'LEDR')
                k = byn.get('K', [p.get('1')])[0]; a = byn.get('A', [p.get('2')])[0]
                if ref.startswith('LED') or v in LEDS:
                    # EasyEDA LED symbols: pin 1 = anode
                    a, k = p['1'], p['2']; model = 'LEDR'
                L.append('%s %s %s %s' % (ename('D', ref), net(a), net(k), model))
                meta['parts'][ref] = dict(kind='diode', value=v, nets=[a, k])
            else:
                meta['notes'].append('%s %s not modelled (USB-side or unknown)' % (ref, v))
        elif ref.startswith('Q'):
            if v in FET_MODELS or v == 'HL2309':
                d, g, s = byn['D'][0], byn['G'][0], byn['S'][0]
                if v == 'HL2309':
                    model = 'HL2309'
                else:
                    model = cfg.get('fet_override', {}).get(ref, FET_MODELS[v] + '_' + corner)
                ls = cfg.get('src_l', {}).get(ref)
                sd = s
                if ls:      # source-path inductance (layout), so Vgs is seen at the die
                    sd = 'LS' + ref
                    L.append('Lsrc%s %s %s %g' % (ref, net(sd), net(s), ls))
                L.append('%s %s %s %s %s' % (ename('M', ref), net(d), net(g), net(sd), model))
                meta['parts'][ref] = dict(kind='fet', value=v, d=d, g=g, s=sd)
            elif v in BJT_MODELS:
                b, cc, e = byn['B'][0], byn['C'][0], byn['E'][0]
                L.append('%s %s %s %s %s' % (ename('Q', ref), net(cc), net(b), net(e), BJT_MODELS[v]))
                meta['parts'][ref] = dict(kind='bjt', value=v, c=cc, b=b, e=e)
        elif ref.startswith('F'):
            if v in PARTS and PARTS[v]['kind'] == 'fuse':
                L.append('%s %s %s FUSEX params: r=%g i2t=%g' % (ename('X', ref), net(p['1']), net(p['2']), PARTS[v]['r'], PARTS[v]['i2t_melt']))
                meta['parts'][ref] = dict(kind='fuse', value=v, nets=[p['1'], p['2']])
            # irrigation board fuse clips are handled by the device script
        elif ref.startswith('U'):
            if v == '0603L005/48AR':
                L.append('%s %s %s %g' % (ename('R', ref), net(p['1']), net(p['2']), cfg.get('ptc', 6.0)))
                meta['parts'][ref] = dict(kind='ptc', value=v, nets=[p['1'], p['2']], r=cfg.get('ptc', 6.0))
            elif v == 'TPS26600PWPR':
                ef = dict(ilim=2.14, ifast=4.0, tft='250n')
                ef.update(cfg.get('efuse', {}))
                imon = byn['IMON'][0]
                L.append('%s %s %s %s %s %s %s TPS26600 params: %s' % (
                    ename('X', ref), net(byn['IN'][0]), net(byn['OUT'][0]), net(byn['~{SHDN}'][0]),
                    net(byn['~{FLT}'][0]), net(byn['GND'][0]), net(imon),
                    ' '.join('%s=%s' % kv for kv in ef.items())))
                # RTN copper island: at GND potential while the input is positive
                for rt in set(byn.get('RTN', []) + byn.get('EP', [])):
                    L.append('%s %s %s 1' % (ename('R', ref + 'RTN'), net(rt), net(byn['GND'][0])))
                meta['parts'][ref] = dict(kind='efuse', value=v, inn=byn['IN'][0], out=byn['OUT'][0], gnd=byn['GND'][0])
                xs = ename('X', ref).lower()
                st = cfg.get('efuse_state', dict(uv=1, sh=1, g=60))
                L.append('.ic ' + ' '.join('v(%s.%s)=%g' % (xs, k, st.get(k, 0)) for k in ('uv', 'sh', 'g', 'ft', 'lt', 'cb', 'cl', 'rv')))
            elif v in ('JTD75U33S', 'MST5633BTE'):
                # drawn with the LR8352A-T50 symbol (pin 1 GND, 2 VOUT, 3 VIN); simulated as drawn
                # The legacy PI loop is an amplitude screen for MST5633BTE, not a fit to its asymmetric timing.
                ld = dict(tau=10e-6)
                if v == 'MST5633BTE':
                    # Milestone pp. 4, 6: typical 0.7 V dropout at 100 mA, 250 mA current limit,
                    # and about 80 mA into a short at 5 V input.
                    ld.update(rdo=7, ilim=0.25, ish=0.08)
                ld.update(cfg.get('ldo', {}))
                L.append('%s %s %s %s JTD75U33 params: %s' % (ename('X', ref), net(byn['VIN'][0]), net(byn['VOUT'][0]), net(byn['GND'][0]),
                         ' '.join('%s=%g' % kv for kv in ld.items())))
                meta['parts'][ref] = dict(kind='ldo', value=v, vin=byn['VIN'][0], gnd=byn['GND'][0])
            elif v == 'LR8352A-T50':
                L.append('%s %s %s %s LR8352A' % (ename('X', ref), net(byn['VIN'][0]), net(byn['VOUT'][0]), net(byn['GND'][0])))
                meta['parts'][ref] = dict(kind='ldo', value=v, vin=byn['VIN'][0], gnd=byn['GND'][0])
            elif v in ('PY32F002BF15P6TR', 'PY32F003F18P6TR'):
                L += mcu_lines(ref, c, cfg)
                meta['parts'][ref] = dict(kind='mcu', value=v, vdd=p['9'], vss=p['7'], pins=p)
            elif v == 'LM393DR2G':
                L.append('%s %s %s %s %s %s LM393H' % (ename('X', ref + 'A'), net(p['3']), net(p['2']), net(p['1']), net(p['8']), net(p['4'])))
                L.append('%s %s %s %s %s %s LM393H' % (ename('X', ref + 'B'), net(p['5']), net(p['6']), net(p['7']), net(p['8']), net(p['4'])))
                meta['parts'][ref] = dict(kind='lm393', value=v, pins=p)
            elif v == 'CA-IS3721CLS':
                vddb, gndb = p['8'], p['5']
                vi2, vo1 = p['6'], p['7']
                L.append('%s %s %s DCLAMP' % (ename('D', ref + 'H'), net(vi2), net(vddb)))
                L.append('%s %s %s DCLAMP' % (ename('D', ref + 'L'), net(gndb), net(vi2)))
                L.append('%s %s %s 3p' % (ename('C', ref + 'I'), net(vi2), net(gndb)))
                L.append('%s %s %s 1.7k' % (ename('R', ref + 'Q'), net(vddb), net(gndb)))
                expr = cfg.get('iso_out', {}).get(ref, '0')
                L.append('%s %s_vo %s V=%s' % (ename('B', ref + 'O'), ename('n', ref), net(gndb), expr))
                L.append('%s %s_vo %s 50' % (ename('R', ref + 'O'), ename('n', ref), net(vo1)))
                meta['parts'][ref] = dict(kind='iso', value=v, vi=vi2, vdd=vddb, gnd=gndb)
            elif v == 'AT8236':
                L.append('%s %s %s %s %s %s %s %s %s AT8236' % (ename('X', ref), net(byn['VBB'][0]), net(byn['GND'][0]),
                         net(byn['IN1'][0]), net(byn['IN2'][0]), net(byn['VREF'][0]), net(byn['OUT1'][0]), net(byn['OUT2'][0]), net(byn['LSS'][0])))
                L.append('.ic ' + ' '.join('v(%s.%s)=0' % (ename('X', ref).lower(), k) for k in ('ch', 'oct', 'oc')))
                meta['parts'][ref] = dict(kind='at8236', value=v, vm=byn['VBB'][0], gnd=byn['GND'][0], lss=byn['LSS'][0],
                                          out1=byn['OUT1'][0], out2=byn['OUT2'][0])
            elif v == 'GAQY212GSX':
                # pin 1 LED anode, 2 LED cathode, 3/4 output (AC/DC)
                L.append('%s %s %s %s %s GAQY212GSX params: Ron=%g' % (ename('X', ref), net(p['1']), net(p['2']), net(p['3']), net(p['4']), cfg.get('tlp_ron', 0.18)))
                meta['parts'][ref] = dict(kind='photorelay', value=v, a=p['1'], k=p['2'], d1=p['3'], d2=p['4'])
            elif v == 'TLP175A':
                L.append('%s %s %s %s %s TLP175A params: Ron=%g' % (ename('X', ref), net(p['1']), net(p['3']), net(p['4']), net(p['6']), cfg.get('tlp_ron', 25)))
                meta['parts'][ref] = dict(kind='photorelay', value=v, a=p['1'], k=p['3'], d1=p['4'], d2=p['6'])
            else:
                meta['notes'].append('%s %s not modelled' % (ref, v))
    # 1 Gohm from every board net to 0 V: keeps unused pins (IMON, NC) defined
    nets = set()
    for x in L:
        if x.startswith('*') or x.startswith('.'):
            continue
        tok = x.split()
        if 'params:' in tok:
            tok = tok[:tok.index('params:')]
        for n in tok[1:]:
            if '=' in n or n[:1].isdigit() or n.startswith(('V(', 'I(')):
                continue
            nets.add(n)
    for n in sorted(nets - set(capacitor_models.values())):
        if n != '0' and re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', n) and not re.match(r'^(SMDJ|SMAJ|SMBJ|AON|HL2|D1N|DSK|SS14|SM40|SS54|SS56|LEDR|BZT|MMBT|BCP|TPS|HT71|LM39|AT82|TLP|GAQY|LR83|JTD7|DCLAMP)', n):
            L.append('Rfl_%s %s 0 1G' % (n, n))
    return L, meta

def mcu_lines(ref, c, cfg):
    """PY32F002B: clamp diodes on every I/O; driven pins act only while the MCU runs
    (VDD > 3 V and, if given, the reset node high)."""
    p = c['pins']; vdd, vss = net(p['9']), net(p['7'])
    drive = cfg.get('mcu', {})
    run_cond = '(V(%s,%s)>%g)' % (vdd, vss, cfg.get('mcu_vrun', 3.0))
    if cfg.get('reset_node'):
        run_cond += '&&(V(%s,%s)>1.5)' % (net(cfg['reset_node']), vss)
    L = ['* %s PY32F0xx: clamp diodes on every I/O, driven pins through 40 ohm while running' % ref,
         '%s %s %s %g' % (ename('R', ref + 'load'), vdd, vss, cfg.get('mcu_rload', 2.5e3))]
    for num_, n in sorted(p.items(), key=lambda kv: int(kv[0])):
        if num_ in ('7', '9'):
            continue
        nn = net(n)
        L.append('%s %s %s DCLAMP' % (ename('D', '%s_P%sH' % (ref, num_)), nn, vdd))
        L.append('%s %s %s DCLAMP' % (ename('D', '%s_P%sL' % (ref, num_)), vss, nn))
        L.append('%s %s %s 5p' % (ename('C', '%s_P%s' % (ref, num_)), nn, vss))
        if num_ not in drive:
            continue
        expr = str(drive[num_])
        if expr.startswith('OD:'):
            L.append('%s %s %s I=((%s) && %s) ? V(%s,%s)/40 : 0' % (ename('B', '%s_O%s' % (ref, num_)), nn, vss, expr[3:], run_cond, nn, vss))
        else:
            node = '%s_d%s' % (ename('n', ref), num_)
            # a push-pull output cannot drive above its own VDD
            L.append('%s %s %s V=min(%s, V(%s,%s))' % (ename('B', '%s_P%s' % (ref, num_)), node, vss, expr, vdd, vss))
            L.append('%s %s %s I=%s ? V(%s,%s)/40 : 0' % (ename('B', '%s_S%s' % (ref, num_)), node, nn, run_cond, node, nn))
    return L

# ----------------------------------------------------------------- runner
def read_raw(path):
    with open(path, 'rb') as f:
        data = f.read()
    i = data.index(b'Binary:\n')
    head = data[:i].decode('latin-1').splitlines()
    nv = int([h for h in head if h.startswith('No. Variables')][0].split(':')[1])
    npnt = int([h for h in head if h.startswith('No. Points')][0].split(':')[1])
    k = head.index('Variables:')
    names = [head[k + 1 + j].split('\t')[2] if '\t' in head[k + 1 + j] else head[k + 1 + j].split()[1] for j in range(nv)]
    arr = np.frombuffer(data[i + 8:i + 8 + 8 * nv * npnt], dtype='<f8').reshape(npnt, nv)
    return {n.lower(): arr[:, j] for j, n in enumerate(names)}

def run(name, lines, tstop, tstep, workdir, maxstep=None, extra_ctrl='', saves=None, tstart=0, uic=False, opts=None):
    os.makedirs(workdir, exist_ok=True)
    cir = os.path.join(workdir, name + '.cir'); raw = os.path.join(workdir, name + '.raw')
    out = ['* ' + name]
    out += ['.include %s' % l for l in LIBS]
    out += lines
    # ngspice includes junction charging in diode terminal current. Save the
    # capacitive component separately without changing the pin loading.
    clamps = [line.split()[0] for line in lines
              if re.match(r'^D\w+_P\d+[HL]\s', line, re.I)]
    if clamps:
        out.append('.save all ' + ' '.join('@%s[capcur]' % name for name in clamps))
    o = dict(reltol='1e-3', method='gear'); o.update(opts or {})
    out.append('.options savecurrents reltol=%s abstol=1e-9 vntol=1e-5 method=%s itl4=60 chgtol=1e-15' % (o['reltol'], o['method']))
    out.append('.tran %g %g %g %g%s' % (tstep, tstop, tstart, maxstep or tstep, ' uic' if uic else ''))
    out.append('.control')
    out.append('set filetype=binary')
    out.append('run')
    out.append('write %s %s' % (raw, ' '.join(saves) if saves else 'all'))
    out.append(extra_ctrl)
    out.append('.endc')
    out.append('.end')
    open(cir, 'w').write('\n'.join(out) + '\n')
    r = subprocess.run([NGSPICE, '-b', cir], capture_output=True, text=True, timeout=int(os.environ.get('DD_TIMEOUT', '1800')))
    log = r.stdout + r.stderr
    open(os.path.join(workdir, name + '.log'), 'w').write(log)
    if not os.path.exists(raw) or 'run simulation(s) aborted' in log or 'Timestep too small' in log:
        raise RuntimeError('ngspice failed for %s:\n%s' % (name, log[-3000:]))
    d = read_raw(raw)
    os.remove(raw)  # raw files are large; summaries and CSV extracts are kept
    return d

# ----------------------------------------------------------------- analysis helpers
def V(d, n):
    n = net(n)
    if n == '0':
        return np.zeros_like(d['time'])
    return d['v(%s)' % n.lower()]

def vdiff(d, a, b):
    return V(d, a) - V(d, b)

def cur(d, key):
    key = key.lower()
    for k in (key, key.replace('#branch', '')):
        if k in d:
            return d[k]
    raise KeyError(key + ' not in ' + ', '.join(sorted(x for x in d if x.startswith('@') or x.startswith('i('))[:50]))

def integ(t, y):
    return float(np.trapezoid(y, t))

def pulse_width_eff(t, p):
    """0.69 * E / Ppk: 50 % width of an equivalent exponential pulse."""
    pk = float(np.max(p))
    if pk <= 0:
        return 0.0, 0.0, 0.0
    e = integ(t, np.clip(p, 0, None))
    return pk, e, 0.69 * e / pk

def tvs_allowed(ppk_1000, width):
    """Peak-power rating scaled from 10/1000 us with the usual sqrt(t) law."""
    if width <= 0:
        return float('inf')
    return ppk_1000 * math.sqrt(1000e-6 / max(width, 1e-6))
