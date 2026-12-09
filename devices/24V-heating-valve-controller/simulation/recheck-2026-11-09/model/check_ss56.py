"""Pass/fail table for the SS56 runs against datasheet limits (common events strict, surge per TI SLVA833D)."""
import json, os, sys
PREFIX = sys.argv[1] if len(sys.argv) > 1 else "pcb9nov"

LIM = dict(fet_ipk=80.0, fet_vds=60.0, fet_vgs=20.0, ef_in_out_neg=-60.0, ef_in_out_neg_transient=-70.0, ef_in_out_pos=62.0,
           ss56_ifsm=120.0, ss56_vrrm=60.0, out_absmax=-0.3, dsk_ifsm=25.0)


def load(m):
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", f"{PREFIX}_{m}.json")
    return json.load(open(p)) if os.path.exists(p) else []


def rng(rs, k):
    v = [r[k] for r in rs if r.get(k) is not None]
    return (min(v), max(v)) if v else (None, None)


def show(title, rs, keys):
    print(f"\n== {title}: {len(rs)} runs, {sum('error' in r for r in rs)} errors")
    for k in keys:
        lo, hi = rng(rs, k)
        if lo is not None:
            print(f"   {k:28} {lo:10.3f} .. {hi:10.3f}")


sh = load("short")
for where in ("term", "far"):
    rs = [r for r in sh if r.get("where") == where]
    show(f"hard short at {where}", rs, ["fet_ipk", "fet_E_total_mJ", "fet_ppk_W", "fet_t_above_50W_us", "efuse_ipk", "drc_ipk",
                                        "out_min", "vb_min", "drn_max", "gate_max", "vdd_min", "src_max", "fuse_I2t_A2s"])
bus = load("bus")
show("OUTn wired to bus +24 V (ISR 2 us)", bus, ["fet_ipk", "fet_E_total_mJ", "fet_ppk_W", "fet_t_above_50W_us", "drc_ipk", "out_min", "drn_max", "gate_max"])
for cab in (1.0, 40.0):
    show(f"  ... bus cable {cab:.0f} m", [r for r in bus if r.get("cable") == cab], ["fet_E_total_mJ", "fet_ipk", "fet_t_above_50W_us"])
rail = load("rail")
for d in ("SS56_typ", "SS56_max", "DSK110"):
    for wire in ("dead", "30cm", "1m", "5m"):
        rs = [r for r in rail if r.get("diode") == d and r.get("wire") == wire]
        show(f"rail to 0 V, {d}, {wire}", rs, ["out_min", "t_out_below_m03_us", "t_out_below_m1_us", "d9_ipk", "d9_I2t", "efuse_ipk",
                                               "ef_in_out_max", "ef_in_out_min", "vb_max", "vdd_min", "fuse_I2t"])
sg = load("surge")
show("surge powered", [r for r in sg if not r.get("unpowered")], ["ef_min", "ef_max", "t_ef_below_m60_us", "out_max", "out_min", "vds_max",
                                                                  "d1_ipk", "d1_E_mJ", "d3_ipk", "vdd_min", "vldo_max", "gate_max"])
for vb in (24.0, 26.0):
    show(f"  ... bus {vb:.0f} V", [r for r in sg if r.get("vbus") == vb and not r.get("unpowered")], ["ef_min", "t_ef_below_m60_us", "out_max", "d3_ipk"])
show("surge unpowered", [r for r in sg if r.get("unpowered")], ["ef_min", "ef_max", "out_max", "out_min", "vds_max", "d3_ipk", "vldo_max"])
