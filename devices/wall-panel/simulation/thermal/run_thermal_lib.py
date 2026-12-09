"""Shared helpers for the variant runs (same definitions as run_thermal.py)."""
import numpy as np
from matplotlib.path import Path
import wallthermal as W

K_TOP = min(i for i in range(W.NZ) if W.zreg[i] == 'pcb')

def power(vbus=24.0, i5=1.72e-3):
    vin = vbus - 0.7 - 2000 * i5
    return {'U7': (vin - 5.0) * i5, 'R38': 1000 * i5 ** 2, 'R39': 1000 * i5 ** 2, 'D2': 0.7 * i5,
            'R10': (vbus - 0.4) ** 2 * 120e3 / 171e3 ** 2, 'R11': (vbus - 0.4) ** 2 * 51e3 / 171e3 ** 2,
            'U8': 5.0 * 1.1e-3, 'U2': 5.0 * 0.6e-3}

def part_cells(parts, ref):
    m = np.zeros((W.NXY, W.NXY), bool)
    pts = np.c_[W.X2.ravel(), W.Y2.ravel()]
    for poly in parts[ref]['pads']:
        m |= Path(poly).contains_points(pts, radius=0.3).reshape(W.NXY, W.NXY)
    if not m.any():
        x, y = parts[ref]['at']; m[int((x + 40) / 0.5), int((y + 40) / 0.5)] = True
    return m

def heat_vector(parts, idx, pw):
    q = np.zeros(int(idx.max()) + 1)
    for ref, p in pw.items():
        ii = idx[..., K_TOP][part_cells(parts, ref)]; ii = ii[ii >= 0]
        q[ii] += p / len(ii)
    return q
