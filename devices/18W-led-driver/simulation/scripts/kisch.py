"""Minimal KiCad (v6-v10) single-sheet schematic netlister.

Reads a .kicad_sch, resolves wires, junction points, labels and power symbols,
and returns {refdes: {'value','lib_id','props','pins': {pin_number: net}}}.
Cross-checked against the PCB's IPC-D-356 netlist by check_ipc().
"""
import math, re, sys, collections

def tokenize(s):
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c in '()':
            yield c; i += 1
        elif c.isspace():
            i += 1
        elif c == '"':
            j = i + 1; buf = []
            while s[j] != '"':
                if s[j] == '\\':
                    buf.append(s[j+1]); j += 2
                else:
                    buf.append(s[j]); j += 1
            yield ('S', ''.join(buf)); i = j + 1
        else:
            j = i
            while j < n and not s[j].isspace() and s[j] not in '()':
                j += 1
            yield s[i:j]; i = j

def parse(s):
    stack = [[]]
    for t in tokenize(s):
        if t == '(':
            stack.append([])
        elif t == ')':
            x = stack.pop(); stack[-1].append(x)
        else:
            stack[-1].append(t[1] if isinstance(t, tuple) else t)
    return stack[0][0]

def kids(node, name):
    return [c for c in node[1:] if isinstance(c, list) and c and c[0] == name]

def kid(node, name):
    k = kids(node, name)
    return k[0] if k else None

def R(v): return round(float(v) * 1000)  # 1 µm grid integer coords

def load(path):
    tree = parse(open(path, encoding='utf-8').read())
    libs = {}
    for sym in kids(kid(tree, 'lib_symbols'), 'symbol'):
        name = sym[1]
        is_power = kid(sym, 'power') is not None
        pins = []  # (unit, number, x, y, name)
        def walk(node, unit):
            for c in node[1:]:
                if not isinstance(c, list): continue
                if c[0] == 'symbol':
                    m = re.search(r'_(\d+)_(\d+)$', c[1])
                    walk(c, int(m.group(1)) if m else unit)
                elif c[0] == 'pin':
                    at = kid(c, 'at'); num = kid(c, 'number')[1]
                    nm = kid(c, 'name')[1]
                    pins.append((unit, num, float(at[1]), float(at[2]), nm))
        walk(sym, 0)
        libs[name] = dict(power=is_power, pins=pins)
    comps = {}; points = []  # points: (x,y,kind,payload)
    segs = []
    for w in kids(tree, 'wire'):
        pts = kid(w, 'pts'); xy = kids(pts, 'xy')
        a = (R(xy[0][1]), R(xy[0][2])); b = (R(xy[1][1]), R(xy[1][2]))
        segs.append((a, b))
    for lbl in kids(tree, 'label') + kids(tree, 'global_label') + kids(tree, 'hierarchical_label'):
        at = kid(lbl, 'at'); points.append(((R(at[1]), R(at[2])), 'label', lbl[1]))
    for j in kids(tree, 'junction'):
        at = kid(j, 'at'); points.append(((R(at[1]), R(at[2])), 'junction', None))
    for s in kids(tree, 'symbol'):
        lib_id = kid(s, 'lib_id')[1]
        at = kid(s, 'at'); x0, y0, rot = float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0
        mir = kid(s, 'mirror'); mir = mir[1] if mir else None
        unit = int(kid(s, 'unit')[1]) if kid(s, 'unit') else 1
        props = {p[1]: p[2] for p in kids(s, 'property')}
        if kid(s, 'dnp') and kid(s, 'dnp')[1] == 'yes': props['DNP'] = 'yes'
        lib = libs[lib_id]
        ref = props.get('Reference', '?')
        for (u, num, px, py, nm) in lib['pins']:
            if u not in (0, unit): continue
            # library y is up; schematic y is down
            # library y is up, schematic y is down; KiCad rotates first, then mirrors
            # (verified: zero pin-group differences against all six IPC netlists)
            lx, ly = px, -py
            a = math.radians(-rot)
            rx = lx * math.cos(a) - ly * math.sin(a)
            ry = lx * math.sin(a) + ly * math.cos(a)
            if mir == 'x': ry = -ry
            if mir == 'y': rx = -rx
            p = (R(x0 + rx), R(y0 + ry))
            if lib_id == 'power:PWR_FLAG':
                # This pin tells ERC a supply is driven. It never names a net.
                points.append((p, 'junction', None))
            elif lib['power']:
                points.append((p, 'label', props.get('Value')))
            else:
                points.append((p, 'pin', (ref, num, nm)))
        if not lib['power'] and not ref.startswith('#'):
            c = comps.setdefault(ref, dict(value=props.get('Value'), lib_id=lib_id, props=props, pins={}, pinnames={}))
    # union-find over coordinates
    parent = {}
    def f(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    def u(a, b): parent[f(a)] = f(b)
    for a, b in segs: u(a, b)
    allpts = [p for p, _, _ in points] + [a for a, _ in segs] + [b for _, b in segs]
    def on_seg(p, a, b):
        (x, y), (x1, y1), (x2, y2) = p, a, b
        if (x - x1) * (y2 - y1) != (y - y1) * (x2 - x1): return False
        return min(x1, x2) <= x <= max(x1, x2) and min(y1, y2) <= y <= max(y1, y2)
    for p in set(allpts):
        for a, b in segs:
            if p != a and p != b and on_seg(p, a, b):
                u(p, a)
    # labels join by name
    byname = collections.defaultdict(list)
    for p, k, pay in points:
        f(p)
        if k == 'label': byname[pay].append(p)
    for nm, ps in byname.items():
        for p in ps[1:]: u(p, ps[0])
    rootname = {}
    for nm, ps in byname.items(): rootname.setdefault(f(ps[0]), nm)
    nets = {}
    for p, k, pay in points:
        if k != 'pin': continue
        ref, num, nm = pay
        r = f(p)
        net = rootname.get(r)
        if net is None:
            net = rootname.setdefault(r, 'N_%s_%s' % (ref, num))
        comps[ref]['pins'][num] = net
        comps[ref]['pinnames'][num] = nm
    return comps

def ipc_nets(path):
    pads = {}
    for line in open(path, encoding='latin-1'):
        if not line.startswith('327') and not line.startswith('317'):
            continue
        net = line[3:17].strip(); ref = line[20:26].strip(); pin = line[27:31].strip()
        if ref == 'VIA' or not pin: continue
        pads[(ref, pin)] = net
    return pads

def check_ipc(comps, ipc_path):
    """Compare pin groupings (net names may differ). Returns list of differences."""
    pads = ipc_nets(ipc_path)
    sch = {}
    for ref, c in comps.items():
        for num, net in c['pins'].items(): sch[(ref, num)] = net
    common = set(pads) & set(sch)
    # group by net on each side and compare partitions
    def groups(d):
        g = collections.defaultdict(set)
        for k in common: g[d[k]].add(k)
        return {frozenset(v) for v in g.values()}
    gs, gp = groups(sch), groups(pads)
    diffs = []
    for grp in gs - gp:
        diffs.append(('sch', sorted(grp)))
    for grp in gp - gs:
        diffs.append(('pcb', sorted(grp)))
    only_sch = sorted({k[0] for k in set(sch) - set(pads)})
    only_pcb = sorted({k[0] for k in set(pads) - set(sch)})
    return diffs, only_sch, only_pcb

if __name__ == '__main__':
    comps = load(sys.argv[1])
    for ref in sorted(comps, key=lambda r: (re.sub(r'\d', '', r), int(re.sub(r'\D', '', r) or 0))):
        c = comps[ref]
        print(ref, c['value'], c['lib_id'], ' '.join('%s=%s' % (k, v) for k, v in sorted(c['pins'].items())))
    if len(sys.argv) > 2:
        d, a, b = check_ipc(comps, sys.argv[2])
        print('\nIPC check: %d differing groups; only in schematic: %s; only on PCB: %s' % (len(d), a, b))
        for x in d: print(x)
