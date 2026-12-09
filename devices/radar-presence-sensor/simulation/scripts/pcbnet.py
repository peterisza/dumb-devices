"""Pad-to-net map from a KiCad 8/9 .kicad_pcb (for checking the schematic against the PCB when no IPC export is current)."""
import re, collections

def load(path):
    s = open(path).read()
    starts = [m.start() for m in re.finditer(r'\n\t\(footprint ', s)] + [len(s)]
    out = {}
    for a, b in zip(starts[:-1], starts[1:]):
        blk = s[a:b]
        ref = re.search(r'\(property "Reference" "([^"]+)"', blk)
        if not ref:
            continue
        pads = {}
        pstarts = [m.start() for m in re.finditer(r'\n\t\t\(pad "', blk)] + [len(blk)]
        for pa, pb in zip(pstarts[:-1], pstarts[1:]):
            pblk = blk[pa:pb]
            num = re.match(r'\n\t\t\(pad "([^"]*)"', pblk).group(1)
            net = re.search(r'\(net (?:\d+ )?"([^"]*)"\)', pblk)
            if num and net and net.group(1):
                pads.setdefault(num, net.group(1))
        out[ref.group(1)] = pads
    return out

def compare(sch, pcb):
    def groups(m):
        g = collections.defaultdict(set)
        for ref, pins in m.items():
            for p, n in pins.items():
                if n:
                    g[n].add((ref, p))
        return {frozenset(v) for v in g.values()}
    s = {r: c['pins'] for r, c in sch.items()}
    p = {r: pins for r, pins in pcb.items() if r in s}
    gs, gp = groups(s), groups(p)
    return sorted(set(s) - set(pcb)), sorted(set(pcb) - set(s)), [sorted(g) for g in gs - gp], [sorted(g) for g in gp - gs]
