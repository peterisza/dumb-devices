"""Device models and the valve-controller netlist builder.

Sources for parameters (see report): TPS2660 datasheet SLVSDG2G (Electrical
Characteristics), AO3400A datasheet (AOS Rev 3.1), project notes for the TVS
fits, the CWG generator fit and cable parameters.
"""
import numpy as np
from engine import Circuit, NL, Diode, SymClamp, Mosfet, Sim

VT = 0.025852


# ---------------------------------------------------------------------------
# TPS26600 behavioural model
# ---------------------------------------------------------------------------
class EFuse(NL):
    """IN -> OUT eFuse with states OFF / SS (soft start) / ON / LIM (current limit).

    Timing values that the datasheet excerpt did not give are marked ASSUMED.
    """

    def __init__(self, vin, vout, ron=0.15, iol=2.13, enabled_at=0.0,
                 t_ft=250e-9,          # fast-trip delay (project notes; ASSUMED from earlier datasheet read)
                 t_lim=5e-6,           # current-limit loop engages after this (ASSUMED)
                 t_cb=4e-3,            # circuit-breaker timer (project notes)
                 t_retry=0.512,        # auto-retry (project notes)
                 t_rec=0.93e-3,        # fast-trip recovery 250 us + 14.5 us/nF * 47 nF (TI E2E, notes)
                 t_rev=1.5e-6,         # reverse comparator off time (project notes; ASSUMED)
                 t_ovp=6e-6,           # OVP off time (project notes; ASSUMED)
                 ss_rate=2460.0,       # V/s soft-start slope: 4.7 uA / 47 nF * 24.6
                 ovp_r=32.6, ovp_f=30.3, uvlo_r=14.9, uvlo_f=13.8,
                 start_state="ON", enabled=True,
                 t_uvlo=10e-6):        # UVLO filter delay (ASSUMED, pessimistic: lets the fast trip act first)
        super().__init__([vin, vout])
        self.enabled = enabled
        self.t_uvlo = t_uvlo
        self.rev_block = False
        self.ron, self.iol = ron, iol
        self.ift = 1.87 * iol + 0.015
        self.icb = iol * 2.21 / 2.23
        self.t_ft, self.t_lim, self.t_cb, self.t_retry = t_ft, t_lim, t_cb, t_retry
        self.t_rec, self.t_rev, self.t_ovp = t_rec, t_rev, t_ovp
        self.ss_rate = ss_rate
        self.ovp_r, self.ovp_f, self.uvlo_r, self.uvlo_f = ovp_r, ovp_f, uvlo_r, uvlo_f
        self.state = start_state
        self.vramp = 0.0
        self.timers = dict(ft=0.0, lim=0.0, cb=0.0, rev=0.0, ovp=0.0, off_until=-1.0)
        self.log = []
        self.i_now = 0.0

    # current through the element for given terminal voltages
    def ifun(self, vin, vout):
        v = vin - vout
        if self.state == "OFF":
            return v * 1e-8
        if self.state == "ON":
            return v / self.ron
        if self.state == "LIM":
            # regulated current source, cannot exceed what Ron allows
            x = v / (self.ron * self.iol)
            return self.iol * x / (1 + abs(x) ** 8) ** (1 / 8) if v > 0 else v / self.ron
        if self.state == "SS":
            target = min(self.vramp, vin)
            u = (target - vout)  # volts of 'headroom'
            g = 1.0
            ii = g * u
            # smooth clamp to [0, iol]
            ii = 0.02 * np.log1p(np.exp(min(ii / 0.02, 60))) if ii < 1.2 else ii
            ii = ii / (1 + (ii / self.iol) ** 8) ** (1 / 8)
            return ii + v * 1e-8
        raise ValueError(self.state)

    def currents(self, v, ctx):
        i = self.ifun(v[0], v[1])
        return [i, -i]

    def init_state(self, x):
        self.vramp = x[self.t[1]]

    def go(self, state, t, why):
        if state != self.state:
            self.log.append((t, self.state, state, why))
            self.state = state

    def accept(self, x, t, dt):
        vin, vout = x[self.t[0]], x[self.t[1]]
        i = self.ifun(vin, vout)
        self.i_now = i
        T = self.timers
        # UVLO / OVP (act from any state)
        if vin > self.ovp_r:
            T["ovp"] += dt
            if T["ovp"] >= self.t_ovp and self.state != "OFF":
                self.go("OFF", t, "OVP")
                T["off_until"] = np.inf
                self.ovp_latched = True
        else:
            T["ovp"] = 0.0
        if getattr(self, "ovp_latched", False) and vin < self.ovp_f:
            self.ovp_latched = False
            T["off_until"] = t + 0.25e-3   # ASSUMED restart delay after OVP clears
        if vin < self.uvlo_f and (self.state != "OFF" or self.rev_block):
            T["uv"] = T.get("uv", 0.0) + dt
            if T["uv"] >= self.t_uvlo:
                if self.state == "OFF":          # UVLO while reverse-blocked: restart only via UVLO delay + soft start
                    self.rev_block = False
                    self.log.append((t, "OFF", "OFF", "UVLO (during reverse block)"))
                else:
                    self.go("OFF", t, "UVLO")
                T["off_until"] = t + 0.25e-3     # UVLO turn-on delay 250 us nominal (datasheet), then soft start
                T["uv"] = 0.0
        else:
            T["uv"] = 0.0
        if self.state == "OFF":
            if self.rev_block:
                if vin - vout > 0.096 and vin > self.uvlo_r and not getattr(self, "ovp_latched", False):
                    self.rev_block = False
                    self.go("ON", t, "forward again")
                return
            if (self.enabled and t >= T["off_until"] and vin > self.uvlo_r
                    and not getattr(self, "ovp_latched", False)):
                self.vramp = vout
                self.go("SS", t, "restart")
            return
        # fast trip (any conducting state)
        if i > self.ift:
            T["ft"] += dt
            if T["ft"] >= self.t_ft:
                self.go("OFF", t, "FAST-TRIP")
                T["ft"] = 0.0
                T["off_until"] = t + self.t_rec
                return
        else:
            T["ft"] = 0.0
        # reverse current comparator
        if vin - vout < -0.010:
            T["rev"] += dt
            if T["rev"] >= self.t_rev:
                self.go("OFF", t, "REVERSE")
                T["rev"] = 0.0
                T["off_until"] = t  # re-enables when forward again (handled below)
                self.rev_block = True
                return
        else:
            T["rev"] = 0.0
        if self.state == "ON":
            if i > self.iol:
                T["lim"] += dt
                if T["lim"] >= self.t_lim:
                    self.go("LIM", t, "current limit")
            else:
                T["lim"] = 0.0
        if self.state == "LIM":
            T["cb"] += dt
            if (vin - vout) < self.ron * self.iol * 0.9:   # load dropped below the limit
                self.go("ON", t, "limit released")
                T["cb"] = 0.0
            elif T["cb"] >= self.t_cb:
                self.go("OFF", t, "CIRCUIT-BREAKER")
                T["off_until"] = t + self.t_retry
                T["cb"] = 0.0
        if self.state == "SS":
            # start-up into an overload: current limited, breaker timer runs (TI E2E: restart like start-up)
            if i >= self.icb * 0.98:
                T["cb"] += dt
                if T["cb"] >= self.t_cb:
                    self.go("OFF", t, "CIRCUIT-BREAKER (start-up)")
                    T["off_until"] = t + self.t_retry
                    T["cb"] = 0.0
                    return
            else:
                T["cb"] = 0.0
            self.vramp += self.ss_rate * dt
            if vout > vin - 0.2 and self.vramp >= vin:
                self.go("ON", t, "soft start done")


class EFuseRevAware(EFuse):
    pass


class TSwitch(NL):
    """Switch that closes at t_on (fault injection)."""

    def __init__(self, a, b, r_on, t_on, r_off=1e9):
        super().__init__([a, b])
        self.gon, self.goff, self.t_on = 1 / r_on, 1 / r_off, t_on

    def currents(self, v, ctx):
        g = self.gon if ctx.t >= self.t_on else self.goff
        i = g * (v[0] - v[1])
        return [i, -i]


class LDO(NL):
    """HT7150-like linear regulator: VIN -> VOUT, 5.0 V, ~0.25 V dropout."""

    def __init__(self, vin, vout, vset=5.0, vdo=0.25, g=2.0, iq=3e-6):
        super().__init__([vin, vout])
        self.vset, self.vdo, self.g, self.iq = vset, vdo, g, iq

    def currents(self, v, ctx):
        vin, vout = v
        tgt = min(self.vset, vin - self.vdo)
        u = self.g * (tgt - vout)
        ii = 0.002 * np.log1p(np.exp(min(u / 0.002, 60))) if u < 0.05 else u  # source only
        return [ii + self.iq, -ii]


# ---------------------------------------------------------------------------
# helpers to add composite parts
# ---------------------------------------------------------------------------
def add_tvs_bi(c, a, b, vbr, rd, name):
    mid = f"{name}_m"
    core = c.add(SymClamp(c.n(a), c.n(mid), vbr, Is=1e-3, n=1.5))
    r = c.R(mid, b, rd)
    return core, r


def add_diode(c, a, k, name, Is, n, rs, bv=None):
    mid = f"{name}_m"
    d = c.add(Diode(c.n(a), c.n(mid), Is=Is, n=n, bv=bv))
    r = c.R(mid, k, rs)
    return d, r


# AO3400A: Rds(4.5 V) 19 mOhm typ / 32 mOhm max at 25 C, x1.43-1.56 at 125 C.
# Linear-region beta fitted to Rds at Vgs = 4.78 V (gate divider 4.7k/100k from 5 V).
# Saturation coefficient ksat ASSUMED (no transfer curve read): 3 A/V^2 -> ~40 A at Vgs 4.78 V.
AO3400A = {
    "typ": dict(vth=1.05, beta=1 / (0.019 * (4.78 - 1.05)), ksat=3.0),
    "hot_max": dict(vth=0.65, beta=1 / (0.032 * 1.5 * (4.78 - 0.65)), ksat=2.0),
    "cold_lowgain": dict(vth=1.45, beta=1 / (0.032 * (4.78 - 1.45)), ksat=2.0),
}

# YJL05N06AL (Yangjie, 60 V, SOT-23, LCSC C919586; values from the project notes / datasheet):
# Vth 1.0-2.5 V, Rds 39/49 mOhm typ/max at 4.5 V, IDM 25 A, transfer ~57 A at Vgs 5 V.
YJL = {
    "typ": dict(vth=1.7, beta=1 / (0.039 * (4.5 - 1.7)), ksat=57 / (5 - 1.7) ** 2),
    "hot_max": dict(vth=1.0, beta=1 / (0.049 * 1.5 * (4.5 - 1.0)), ksat=0.6 * 57 / (5 - 1.7) ** 2),
    "cold_hivth": dict(vth=2.5, beta=1 / (0.049 * (4.5 - 2.5)), ksat=57 / (5 - 1.7) ** 2),
}
# AONR62818 (AOS, 80 V, DFN3.3x3.3, LCSC C18221400, in LED driver rev 1). Datasheet: Vth 1.3/1.8/2.3 V,
# Rds(on) 7.5/9.5 mOhm at 4.5 V, x1.7 at 125 C, IDM 175 A (single pulse, Tj max), IAS 42 A, EAS 88 mJ,
# Ciss 2420 pF, Crss 15 pF, Coss 280 pF. Saturation current at Vgs 5 V not readable from the PDF text:
# ksat chosen so Isat(5 V) ~ 150-200 A (velocity-saturated, well below square-law extrapolation of gfs).
AONR = {
    "aonr_typ": dict(vth=1.8, beta=1 / (0.0075 * (4.5 - 1.8)), ksat=20.0, cgs=2400e-12, cgd=15e-12, coss=280e-12),
    "aonr_hot": dict(vth=1.3, beta=1 / (0.0095 * 1.7 * (4.5 - 1.3)), ksat=12.0, cgs=2400e-12, cgd=15e-12, coss=280e-12),
    "aonr_cold": dict(vth=2.3, beta=1 / (0.0095 * (4.5 - 2.3)), ksat=20.0, cgs=2400e-12, cgd=15e-12, coss=280e-12),
    "aonr_stiff": dict(vth=1.3, beta=1 / (0.0075 * (4.5 - 1.3)), ksat=60.0, cgs=2400e-12, cgd=15e-12, coss=280e-12),
}
# AON7264E (AOS, 60 V, DFN3x3, LCSC C431191): Vth 1.4/1.8/2.4 V, Rds 10.3/13.3 mOhm at 4.5 V, x1.63 at 125 C,
# IDM 80 A (single pulse, Tj max), IAS 17 A, EAS 43 mJ, VSPIKE 72 V/10 us, Ciss 1100 p, Crss 28 p, Coss 300 p, gfs 52 S.
AON7 = {
    "a7_typ": dict(vth=1.8, beta=1 / (0.0103 * (4.5 - 1.8)), ksat=15.0, cgs=1100e-12, cgd=28e-12, coss=300e-12),
    "a7_hot": dict(vth=1.4, beta=1 / (0.0133 * 1.63 * (4.5 - 1.4)), ksat=9.0, cgs=1100e-12, cgd=28e-12, coss=300e-12),
    "a7_stiff": dict(vth=1.4, beta=1 / (0.0103 * (4.5 - 1.4)), ksat=40.0, cgs=1100e-12, cgd=28e-12, coss=300e-12),
}
FETS = {**{"ao_" + k: v for k, v in AO3400A.items()}, **YJL, **AONR, **AON7}

# TVS fits (project notes): 5.0SMDJ28CA typical Rd 0.065 / pessimistic 0.104 Ohm at VBR 32 V
TVS28 = {"typ": (32.0, 0.065), "pess": (32.0, 0.104)}
# SMAJ26CA: VBR 28.9-31.9 V, Vc 42.1 V at 9.5 A (10/1000 us) -> Rd ~1.07 Ohm with VBR max
TVS26 = {"typ": (30.4, 0.8), "pess": (31.9, 1.07)}


def build(opt):
    """opt keys:
      vbus        bus supply voltage
      cable_m     bus cable length (1.5 mm2: 24 mOhm/m loop, 0.65 uH/m)
      surge       None or dict(u=+-500, kind='2ohm')
      tvs         'typ'/'pess'
      tvs_efuse   True -> SMAJ26CA across the eFuse
      loads_on    number of cold actuators energised besides channel 1 (each 80 Ohm)
      ch1         'off' | 'on' (channel 1 gate state)
      fault       None | ('term', t) | ('far', t) | ('partial', ohm, t)
      fet         AO3400A corner
      efuse       dict of EFuse kwargs
      cout_eff    effective rail capacitance (F)
    """
    c = Circuit()
    vbus = opt.get("vbus", 24.0)
    L_m = opt.get("cable_m", 1.0)
    # --- supply side -------------------------------------------------------
    if opt.get("surge"):
        u = opt["surge"]["u"]
        # bus supply through the CDN decoupling choke
        c.V("sup", "0", vbus)
        c.R("sup", "sup2", 0.2)
        c.L("sup2", "conn", 1.5e-3)
        # CWG generator (fit from project notes): Cc || Rs1 -> Rs2 -> Lr -> G, Rm shunt
        cc = c.C("gc", "0", 5.93e-6, v0=u)
        c.R("gc", "0", 20.2)
        c.R("gc", "g1", 0.814)
        c.L("g1", "g", 10.9e-6)
        c.R("g", "0", 26.2)
        c.C("g", "conn", 18e-6)   # line-to-line coupling capacitor
        c._cc = cc
    else:
        c.V("sup", "0", opt.get("vsup_fun", vbus))
        c.R("sup", "cab", 0.024 * L_m + 1e-4)
        c.L("cab", "conn", 0.65e-6 * L_m + 5e-9)
    # --- input: fuse, TVS, C_IN --------------------------------------------
    fuse_L = c.L("conn", "f1", 5e-9)           # fuse + trace inductance, branch current = fuse current
    c.R("f1", "vb", 0.018)                     # 1206T 3.5 A cold resistance 18 mOhm
    c._fuse = fuse_L
    vbr, rd = TVS28[opt.get("tvs", "typ")]
    c._d1 = add_tvs_bi(c, "vb", "0", vbr, rd, "D1")
    c.C("vb", "cin_m", opt.get("cin_eff", 0.5e-6))
    c.R("cin_m", "0", 0.01)
    # --- eFuse --------------------------------------------------------------
    ef = c.add(EFuse(c.n("vb"), c.n("out"), **opt.get("efuse", {})))
    c._ef = ef
    if opt.get("tvs_efuse", True):
        vbr2, rd2 = TVS26[opt.get("tvs26", "typ")]
        c._d2 = add_tvs_bi(c, "vb", "out", vbr2, rd2, "D2")
    c.C("out", "cout_m", opt.get("cout_eff", 0.5e-6))   # 1 uF 50 V X7R 0805 at 24 V
    if opt.get("cout_esl"):
        c.R("cout_m", "cout_l", opt.get("cout_esr", 0.01))
        c.L("cout_l", "0", opt["cout_esl"])
    else:
        c.R("cout_m", "0", opt.get("cout_esr", 0.01))
    if opt.get("term_caps"):   # C23/C24 100 nF 50 V 0603 at the actuator terminal blocks (~70 nF each at 24 V)
        c.C("out", "tc_m", opt["term_caps"])
        c.R("tc_m", "tc_l", 0.01)
        c.L("tc_l", "0", 0.6e-9)
    if opt.get("rail_clamp", True):   # DSK110 Schottky, anode GND, cathode rail
        if opt.get("rail_diode_l"):
            c.L("drc_a", "0", opt["rail_diode_l"])
            c._drc = add_diode(c, "drc_a", "out", "DRC", **opt.get("rail_diode", dict(Is=1e-6, n=1.3, rs=0.08)))
        else:
            c._drc = add_diode(c, "0", "out", "DRC", **opt.get("rail_diode", dict(Is=1e-6, n=1.3, rs=0.08)))
    # --- other channels lumped ----------------------------------------------
    n_on = opt.get("loads_on", 0)
    if n_on:
        c.R("out", "0", 80.0 / n_on)
    # --- channel 1 in detail ------------------------------------------------
    fet = FETS[opt.get("fet", "typ")]
    # rail -> 5 m cable (loop 0.12 Ohm, 3.5 uH) -> actuator 80 Ohm -> drain
    c.R("out", "c1", 0.12)
    c.L("c1", "far", 3.5e-6)
    c.R("far", "drn", opt.get("r_act", 80.0))
    flt = opt.get("fault")   # None | ('term', t) | ('far', t) | ('partial', ohm, t)
    if flt:
        if flt[0] == "term":       # actuator terminals shorted at the board
            c.L("out", "ts", 20e-9)
            c.add(TSwitch(c.n("ts"), c.n("drn"), 0.005, flt[1]))
        elif flt[0] == "far":      # short at the actuator end of the cable
            c.add(TSwitch(c.n("far"), c.n("drn"), 0.005, flt[1]))
        elif flt[0] == "partial":
            c.R("far", "pf", flt[1])
            c.add(TSwitch(c.n("pf"), c.n("drn"), 0.005, flt[2]))
        elif flt[0] == "bus":      # OUTn wired to the bus +24 V at the terminal block (bypasses F1 and the eFuse)
            c.L("conn", "bx", 50e-9)
            c.add(TSwitch(c.n("bx"), c.n("drn"), 0.005, flt[1]))
    rsh = opt.get("src_shunt", 0.0)
    if rsh:
        # common source shunt (all channel sources -> shunt -> GND), 2 nH of shunt/trace inductance
        c.R("src", "src_l", rsh)
        c.L("src_l", "0", opt.get("shunt_l", 2e-9))
        srcn = "src"
    else:
        srcn = "0"
    m = c.add(Mosfet(c.n("drn"), c.n("gate"), c.n(srcn) if srcn != "0" else 0, fet["vth"], fet["beta"], fet["ksat"]))
    c._fet = m
    add_diode(c, srcn, "drn", "BD", Is=1e-12, n=1.0, rs=0.05)       # body diode
    if opt.get("dfw", True):
        c._dfw = add_diode(c, "drn", "out", "DFW", Is=3e-9, n=1.75, rs=0.6)  # BAV70 half, freewheel
    c.C("drn", srcn, opt.get("coss", fet.get("coss", 80e-12)))
    c.C("gate", srcn, opt.get("cgs", fet.get("cgs", 950e-12)))
    if opt.get("cg_ext", 0.0):
        c.C("gate", "0", opt["cg_ext"])      # gate capacitor to GND (holds the gate against source jumps)
    c.C("gate", "drn", opt.get("cgd", fet.get("cgd", 70e-12)))
    gate_v = opt.get("gate_fun", 5.0 if opt.get("ch1", "on") == "on" else 0.0)
    c.V("gsrc", "0", gate_v)
    c.R("gsrc", "gate", opt.get("rg", 4.7e3))
    c.R("gate", "0", 100e3)
    if opt.get("gate_clamp", False):  # 1N4148WS gate -> 5 V rail
        c.V("v5", "0", 5.0)
        add_diode(c, "gate", "v5", "DGC", Is=2.5e-9, n=1.75, rs=0.6)
    # --- MCU supply from the eFuse input side -------------------------------
    add_diode(c, "vb", "dm", "DM", Is=2.5e-9, n=1.75, rs=0.6)   # 1N4148WS
    c.R("dm", "vldo", 2000.0)
    c.C("vldo", "0", opt.get("cldo_eff", 3e-6))   # 10 uF 50 V X5R 0805 at 24 V
    c.add(LDO(c.n("vldo"), c.n("vdd")))
    c.C("vdd", "0", 5e-6)
    c.I("vdd", "0", opt.get("i_mcu", 5e-3))
    return c


def probes(c, s):
    n = c.nodes
    d1core, d1r = c._d1
    p = {
        "conn": s.v("conn"), "vb": s.v("vb"), "out": s.v("out"), "drn": s.v("drn"),
        "vdd": s.v("vdd"), "vldo": s.v("vldo"), "gate": s.v("gate"),
        "i_fuse": s.i(c._fuse),
        "i_d1": (lambda x, s, a=n["D1_m"], r=d1r: (x[a] - 0.0) / (1 / r.g)),
        "i_ef": (lambda x, s, e=c._ef: e.ifun(x[e.t[0]], x[e.t[1]])),
        "i_fet": (lambda x, s, m=c._fet: m.ids(x[m.t[1]] - x[m.t[2]], x[m.t[0]] - x[m.t[2]])),
    }
    if "src" in n:
        p["src"] = s.v("src")
    if hasattr(c, "_dfw"):
        p["i_dfw"] = (lambda x, s, a=n["DFW_m"], b=n["out"], r=c._dfw[1]: (x[a] - x[b]) * r.g)
    if hasattr(c, "_drc"):
        p["i_drc"] = (lambda x, s, a=n["DRC_m"], b=n["out"], r=c._drc[1]: (x[a] - x[b]) * r.g)
    if hasattr(c, "_d2"):
        d2core, d2r = c._d2
        p["i_d2"] = (lambda x, s, a=n["D2_m"], b=n["out"], r=d2r: (x[a] - x[b]) * r.g)
    return p
