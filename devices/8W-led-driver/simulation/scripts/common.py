"""Harmonised test list shared by every bus device.

Test groups (identical IDs on every device):
  S1  bus power surge, +/-500 V, 2 ohm, line to line (24 V - 0 V)
  S2  DATA surge, +/-1 kV, 42 ohm, DATA to 0 V, transmitter idle / on
  S3  output-port surge, +/-500 V, 42 ohm (device-specific ports)
  E1  ESD contact +/-4 kV and +/-8 kV into each terminal, return 0 V
  H   output hard shorts and output miswiring (device-specific)
  M1  reverse bus polarity (-26 V) plugged in
  M2  DATA shorted to +24 V while transmitting (firmware releases after 50 us)
  M3  24 V and DATA wires swapped
  M4  DATA and 0 V wires swapped
  P1  hot plug onto a live 26 V bus through 1 m of cable
"""
from bench import SUPPLY_RETURN, supply, cable3, pullup20mA, surge, decouple, esd, short
from dd import net

T0 = 100e-6

def W(a, b):
    return (T0 + a, T0 + b)

def bench(dev, T, cfg):
    k = T['kind']; tm = dev.TERM; L = []
    vbus = T.get('vbus', 24.0)
    L += dev.extras(T, cfg)
    v24, gnd, data = tm['v24'], tm['gnd'], tm['data']
    if k in ('normal', 'dsurge'):
        # SPICE zero is at the board. The remote supply return meets it
        # through the cable conductor, so both power wires carry loop current.
        L += supply('sup24', SUPPLY_RETURN, v=vbus)
        remote_data = 'datac' if k == 'normal' else None
        L += cable3('sup24', SUPPLY_RETURN, remote_data, v24, gnd,
                    data if remote_data else None, T.get('cable', 1.0))
        if k == 'normal':
            L += dev.pullup('sup24', remote_data)
        else:
            L += ['Ldd datad %s 1.5m' % net(data)] + dev.pullup('sup24', 'datad')
            L += surge(data, gnd, T['voc'], T0, coupling='42ohm')
    elif k == 'surge':
        # The line-to-line power-surge bench has a common return at the CDN.
        L += supply('sup24', gnd, v=vbus)
        L += decouple('sup24', v24)
        L += surge(v24, gnd, T['voc'], T0)
        L += ['Ldpu dpu %s 1.5m' % net(data)] + dev.pullup(v24, 'dpu')
    elif k == 'plug':
        # The live end is referenced to its own return until the three wires mate.
        vs = T.get('vsup', 26.0)
        L += supply('sup24', SUPPLY_RETURN, v=vs)
        L += dev.pullup('sup24', 'supdata')
        L += [f'Rsd supdata {SUPPLY_RETURN} 100k', f'Csd supdata {SUPPLY_RETURN} 1n',
              f'Rplugref {SUPPLY_RETURN} {net(gnd)} 1G']
        for i, (src, node) in enumerate((('sup24', v24), ('supdata', data), (SUPPLY_RETURN, gnd))):
            L += ['R_cw%d %s cw%d_m 0.012' % (i, src, i), 'L_cw%d cw%d_m cw%d_s 0.33u' % (i, i, i),
                  'S_pl%d cw%d_s %s plctl 0 SWPL' % (i, i, net(node))]
        L += ['Vplctl plctl 0 PWL(0 0 %g 0 %g 1)' % (T0, T0 + 1e-9), '.model SWPL SW(Ron=5m Roff=1G Vt=0.5 Vh=0.1)']
    elif k == 'miswire':
        # Map the physical cable conductors to the actual terminal connections.
        vs = T.get('vsup', 26.0); w = T['wiring']
        if w == 'reverse':
            L += supply('supn', SUPPLY_RETURN, v=-vs)
            L += cable3('supn', SUPPLY_RETURN, 'datac', v24, gnd, data, 1.0)
            L += dev.pullup(SUPPLY_RETURN, 'datac')
        elif w == 'v24_data':
            L += supply('sup24', SUPPLY_RETURN, v=vs)
            L += cable3('sup24', SUPPLY_RETURN, 'datac', data, gnd, v24, 1.0)
            L += dev.pullup('sup24', 'datac')
        elif w == 'data_0v':
            L += supply('sup24', SUPPLY_RETURN, v=vs)
            L += cable3('sup24', SUPPLY_RETURN, 'datac', v24, data, gnd, 1.0)
            L += dev.pullup('sup24', 'datac')
    if T.get('loads', True):
        L += dev.loads(T, cfg)
    if 'event' in T:
        L += T['event'](T)
    return L

def common_tests(dev, sig, plots):
    tm = dev.TERM; tests = []
    on, off = dev.LOAD_ON, dev.LOAD_OFF
    # S1 bus surge
    for pol in (+1, -1):
        for lname, lcfg in (('loadon', on), ('loadoff', off)):
            for corner, vb in (('TYP', 24.0), ('PES', 26.0)):
                tests.append(dict(id='S1_bus_surge_%s500V_%s_%s' % ('+' if pol > 0 else '-', lname, corner.lower()),
                                  kind='surge', voc=500 * pol, vbus=vb, cfg=dict(lcfg, tvs=corner),
                                  group='S1',
                                  desc='Bus surge %+d V / 2 ohm line to line, outputs %s, TVS %s, bus %g V' % (500 * pol, 'on' if lname == 'loadon' else 'off', corner, vb),
                                  tstop=T0 + 600e-6, tstep=5e-9, maxstep=0.5e-6, window=W(-1e-6, 590e-6), t0=T0, signals=sig,
                                  plot=plots.get('S1') if (lname == 'loadon' and corner == 'PES') else None, xlim=(T0 - 5e-6, T0 + 200e-6)))
    # S1 uses both measured TVS sample fits at each bus voltage. Retain the
    # original long-pulse curve cases as a separate comparison group.
    measured = []
    for case in tests:
        case['group'] = 'S1ref'
        for temp in (25, 85):
            vb = int(case['vbus'])
            name = case['id'].rsplit('_', 1)[0].replace('S1_bus_surge_', 'S1_hjc_')
            measured.append(dict(case, id=f'{name}_{vb}V_{temp}C', group='S1',
                                 cfg=dict(case['cfg'], hjc_temp=temp), maxstep=50e-9,
                                 desc=case['desc'].split(', TVS')[0] + f', {vb} V, D1 fit at {temp} °C',
                                 plot=plots.get('S1') if case['plot'] and temp == 25 else None))
        case['plot'] = None
    tests = measured + tests
    # S2 DATA surge
    for pol in (+1, -1):
        for tx in (False, True):
            cfg = txmerge(dict(on, tvs='PES'), dev.tx_cfg(tx))
            tests.append(dict(id='S2_data_surge_%s1kV_%s' % ('+' if pol > 0 else '-', 'tx' if tx else 'idle'), kind='dsurge',
                              voc=1000 * pol, cfg=cfg, group='S2',
                              desc='DATA surge %+d V / 42 ohm to 0 V, transmitter %s, TVS PES' % (1000 * pol, 'on' if tx else 'off'),
                              tstop=T0 + 300e-6, tstep=5e-9, maxstep=0.5e-6, window=W(-1e-6, 290e-6), t0=T0, signals=sig,
                              plot=plots.get('S2') if (pol > 0 and not tx) else None, xlim=(T0 - 2e-6, T0 + 100e-6)))
    # E1 ESD on the bus terminals (device adds its outputs)
    for node, nm in ((tm['data'], 'DATA'), (tm['v24'], '24V')):
        for kv in (8, -8, 4, -4):
            tests.append(esd_test(dev, node, nm, kv, sig, plots.get('E1') if (kv == 8 and nm == 'DATA') else None))
    # M1 reverse polarity: 0 V wire to the 24 V terminal and +26 V to the 0 V terminal
    tests.append(miswire_test(dev, 'M1_reverse_polarity', 'reverse',
                              'Reverse polarity: bus 0 V on the 24 V terminal, bus +26 V on the 0 V terminal', sig))
    # M2 DATA to +24 V while transmitting
    for ptc in (dev.PTC_MIN, dev.PTC_MAX):
        cfg = txmerge(dict(on, ptc=ptc), dev.tx_cfg('time<%g' % (T0 + 50e-6)))
        tests.append(dict(id='M2_data_to_24V_tx_ptc%g' % ptc, kind='normal', cfg=cfg, group='M2',
                          event=lambda T: short(dev.TERM['data'], 'sup24', T0, name='DS', r=0.05, l=1e-6),
                          desc='DATA shorted to +24 V (1 uH), transmitter on, firmware releases after 50 us, PTC %g ohm' % ptc,
                          tstop=T0 + 300e-6, tstep=5e-9, maxstep=0.5e-6, window=W(-1e-6, 290e-6), t0=T0, signals=sig,
                          plot=plots.get('M2') if ptc == dev.PTC_MIN else None, xlim=(T0 - 2e-6, T0 + 80e-6)))
    tests.append(miswire_test(dev, 'M3_24V_DATA_swapped', 'v24_data', '24 V and DATA wires swapped (26 V supply)', sig))
    tests.append(miswire_test(dev, 'M4_DATA_0V_swapped', 'data_0v', 'DATA and 0 V wires swapped (26 V supply)', sig))
    tests.append(plug_test(dev, 'P1_hot_plug_26V', None,
                           'Hot plug onto a live 26 V bus through 1 m of cable, TVS PES', sig, plots.get('P1'), tstop=3e-3,
                           cfg=dict(tvs='PES')))
    return tests

def txmerge(cfg, upd):
    out = dict(cfg)
    for k, v in upd.items():
        out[k] = dict(out.get(k, {}), **v)
    return out

def esd_test(dev, node, nm, kv, sig, plot, cfg=None):
    c = dict(dev.LOAD_ON); c['tvs'] = 'PES'
    if cfg:
        c.update(cfg)
    return dict(id='E1_esd_%s_%+dkV' % (nm, kv), kind='normal', cfg=c, group='E1',
                event=lambda T, node=node, kv=kv: esd(node, 'GND', kv, T0),
                desc='ESD %+d kV contact into %s, return 0 V, outputs on' % (kv, nm),
                tstop=T0 + 3e-6, tstep=0.05e-9, maxstep=2e-9, window=W(-0.1e-6, 2.9e-6), t0=T0, signals=sig,
                plot=plot, xlim=(T0 - 5e-9, T0 + 300e-9))

def miswire_test(dev, tid, wiring, desc, sig):
    c = dict(dev.LOAD_OFF)
    c['efuse_state'] = dict(uv=0, sh=0, g=0)
    return dict(id=tid, kind='miswire', wiring=wiring, unpowered=True, cfg=c, group=tid.split('_')[0],
                desc=desc + ' (steady state, 1 ms)', tstop=1e-3, tstep=10e-9, maxstep=5e-6, window=(0.0, 1e-3), t0=0.0,
                signals=sig, plot=None)

def plug_test(dev, tid, wiring, desc, sig, plot, tstop=3e-3, cfg=None):
    c = dict(dev.LOAD_OFF)
    if cfg:
        c.update(cfg)
    c['efuse_state'] = dict(uv=0, sh=0, g=0)
    return dict(id=tid, kind='plug', wiring=wiring, unpowered=True, cfg=c, group=tid.split('_')[0],
                desc=desc, tstop=T0 + tstop, tstep=10e-9, maxstep=2e-6, window=W(-1e-6, tstop - 2e-6), t0=T0,
                signals=sig, plot=plot, xlim=(T0 - 2e-6, T0 + 60e-6))
