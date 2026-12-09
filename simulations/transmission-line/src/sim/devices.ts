import type { CircuitParams } from "./types";

export interface FetState {
  vgs: number;
}

export interface LimiterState {
  i: number;
}

export function createFetState(): FetState {
  return { vgs: 0 };
}

export function createLimiterState(): LimiterState {
  return { i: 0 };
}

/** High-side 20 mA source: tanh compliance knee, zero above the rail. limLambda is an optional Early slope; the feedback limiter uses 0. */
export function limiterTarget(v: number, p: CircuitParams): number {
  const head = p.vSupply - v;
  if (head <= 0) return 0;
  const drop = Math.max(0.25, p.limDropout);
  const early = 1 + p.limLambda * head;
  const x = (head - 0.5 * drop) / (0.28 * drop);
  const knee = 0.5 * (1 + Math.tanh(Math.max(-8, Math.min(8, x))));
  return p.iLimit * early * knee;
}

export function stepLimiter(state: LimiterState, v: number, dt: number, p: CircuitParams): number {
  const target = limiterTarget(v, p);
  const tau = Math.max(20e-9, p.limTau);
  state.i += (dt / (tau + dt)) * (target - state.i);
  if (state.i < 0) state.i = 0;
  return state.i;
}

/**
 * Pull-up path: Cout on the limiter pin, then `r` to DATA.
 * The limiter current is injected at the pin. Returns the bus-node stamp
 * after eliminating the pin. `r <= 0` puts Cout on the bus instead.
 */
export function pullUpIntoBus(
  vPin: number,
  iSrc: number,
  dt: number,
  r: number,
  cOut: number,
): { g: number; i: number } {
  const cdt = dt > 0 ? Math.max(0, cOut) / dt : 0;
  const res = Math.max(0, r);
  if (!(res > 0)) return { g: cdt, i: cdt * vPin + iSrc };
  const denom = 1 + res * cdt;
  return { g: cdt / denom, i: (cdt * vPin + iSrc) / denom };
}

/** Limiter-pin voltage after the bus step. With no series R the pin is the bus. */
export function pullUpPinAfter(
  vBus: number,
  vPin: number,
  iSrc: number,
  dt: number,
  r: number,
  cOut: number,
): number {
  const res = Math.max(0, r);
  if (!(res > 0)) return vBus;
  const cdt = dt > 0 ? Math.max(0, cOut) / dt : 0;
  const denom = cdt + 1 / res;
  const next = (vBus / res + cdt * vPin + iSrc) / denom;
  return Number.isFinite(next) ? next : vBus;
}

export function nmos(vgs: number, vds: number, p: CircuitParams): { id: number; gds: number } {
  const von = vgs - p.vth;
  if (von <= 0) return { id: 0, gds: 0 };
  const vgsOn = Math.max(p.vDrive - p.vth, 0.4);
  const k = 1 / (p.rOn * vgsOn);
  const absVds = Math.abs(vds);
  const sign = vds >= 0 ? 1 : -1;
  if (absVds < von) {
    const id = k * (von * vds - 0.5 * vds * absVds);
    const gds = k * (von - absVds);
    return { id, gds: Math.max(gds, 0) };
  }
  const idsat = 0.5 * k * von * von;
  return { id: sign * idsat * (1 + p.fetLambda * absVds), gds: idsat * p.fetLambda };
}

/**
 * Low-side NFET to vs, with a tanh current cap (default 55 mA).
 * Below the cap it is Rds(on); above it, a conductance-free current sink.
 * rSeries sits between DATA and the drain. Quick mode does not use this path.
 */
export function pullDownFet(
  vgs: number,
  vData: number,
  vs: number,
  p: CircuitParams,
): { id: number; gds: number } {
  const von = vgs - p.vth;
  if (von <= 0) return { id: 0, gds: 0 };
  const gChan = Math.max(nmos(vgs, 0, p).gds, 1e-12);
  const vds = vData - vs;
  const iLim = p.iPullDown;
  const rSer = Math.max(0, p.rSeries || 0);

  const channel = (u: number): { i: number; di: number } => {
    if (!(iLim > 0)) return { i: gChan * u, di: gChan };
    const x = Math.max(-8, Math.min(8, (gChan * u) / iLim));
    const t = Math.tanh(x);
    return { i: iLim * t, di: gChan * (1 - t * t) };
  };

  if (!(rSer > 0)) {
    const c = channel(vds);
    return { id: c.i, gds: c.di };
  }

  if (!(iLim > 0)) {
    const g = gChan / (1 + gChan * rSer);
    return { id: g * vds, gds: g };
  }

  // u + R·i(u) = vBus − vs. The tanh knee makes Newton overshoot, so bisect.
  let lo = vds - rSer * iLim;
  let hi = vds + rSer * iLim;
  let u = vds;
  for (let n = 0; n < 48; n++) {
    u = 0.5 * (lo + hi);
    const f = u + rSer * channel(u).i - vds;
    if (f > 0) hi = u;
    else lo = u;
  }
  u = 0.5 * (lo + hi);
  const c = channel(u);
  const gds = c.di / (1 + rSer * c.di);
  return { id: c.i, gds: Number.isFinite(gds) ? gds : 0 };
}

/** Gate through Rg into Cgs, with Miller Cgd from dVds/dt. */
export function stepGate(
  state: FetState,
  vcmd: number,
  vds: number,
  vdsPrev: number,
  dt: number,
  p: CircuitParams,
): void {
  const ciss = Math.max(1e-15, p.cgs + p.cgd);
  const rg = Math.max(1, p.rg);
  const dVdsDt = (vds - vdsPrev) / dt;
  const denom = ciss / dt + 1 / rg;
  state.vgs = (ciss / dt * state.vgs + vcmd / rg + p.cgd * dVdsDt) / denom;
  if (state.vgs < 0) state.vgs = 0;
  if (state.vgs > p.vDrive + 0.7) state.vgs = p.vDrive + 0.7;
}

function expC(x: number): number {
  return Math.exp(Math.max(-40, Math.min(40, x)));
}

/** NFET body diode, anode at 0 V. Linear I–V below the exp clamp so reverse bias can recover. */
export function bodyDiode(v: number, p: CircuitParams): { i: number; g: number } {
  const nvt = Math.max(0.02, p.nVt);
  const is = Math.max(1e-15, p.isD);
  const xlim = 40;
  const vKnee = -xlim * nvt;
  if (v < vKnee) {
    const e = Math.exp(xlim);
    const g = (is / nvt) * e;
    const iKnee = is * (e - 1);
    return { i: iKnee - g * (v - vKnee), g };
  }
  const e = expC(-v / nvt);
  return { i: is * (e - 1), g: (is / nvt) * e };
}

/** Companion RHS for a shunt: `i` into the node, `g = −di/dV`. FET uses −id + gds·V instead. */
export function shuntCompanion(d: { i: number; g: number }, v: number): number {
  return d.i + d.g * v;
}

/**
 * SMBJ26CA DATA–0 V, bidirectional.
 * Littelfuse: Vrwm=26 V, Vbr≈30.4 V @ 1 mA, Ir=1 µA @ 26 V, Vc=42.1 V @ 14.4 A.
 * nVt fitted so those two avalanche points match.
 */
export function tvsSmbj26ca(v: number, p: CircuitParams): { i: number; g: number } {
  const va = Math.abs(v);
  const sign = v >= 0 ? 1 : -1;
  const vrwm = p.tvsVrwm;
  const iLeak = p.tvsIr * (va / Math.max(vrwm, 0.1));
  const gLeak = p.tvsIr / Math.max(vrwm, 0.1);
  const e = expC((va - p.tvsVbr) / p.tvsNvt);
  const e0 = expC(-p.tvsVbr / p.tvsNvt);
  const iAv = p.tvsIbr * (e - e0);
  const gAv = (p.tvsIbr / p.tvsNvt) * e;
  return { i: -sign * (iLeak + iAv), g: gLeak + gAv };
}

export function tvsCap(v: number, p: CircuitParams): number {
  return p.tvsCj0 / (1 + Math.abs(v) / p.tvsVj) ** p.tvsM;
}

export function nodeProtection(
  v: number,
  p: CircuitParams,
  opts: { bodyDiode?: boolean; tvs?: boolean } = {},
): { i: number; g: number } {
  let i = 0;
  let g = 0;
  if (opts.bodyDiode) {
    const b = bodyDiode(v, p);
    i += b.i;
    g += b.g;
  }
  if (opts.tvs) {
    const t = tvsSmbj26ca(v, p);
    i += t.i;
    g += t.g;
  }
  return { i, g };
}

export function nodeExtraC(v: number, p: CircuitParams, opts: { tvs?: boolean } = {}): number {
  return cossOf(v, p) + (opts.tvs ? tvsCap(v, p) : 0);
}

/** Zero-bias Coss, falling as ~1/√(1+V/5) like a MOSFET drain. */
export function cossOf(v: number, p: CircuitParams): number {
  return p.coss / Math.sqrt(1 + Math.max(v, 0) / 5);
}

/**
 * D6 quick pull-down. The drain drives DATA through R_PTC with no current cap.
 * Turn-on is the time from the TX edge until the drain has fallen 0.3 V.
 * Turn-off is the time from release until the drain has risen 0.3 V; that whole
 * interval is a hold, then the FET opens. The 2.2 kΩ gate resistor changes only
 * the turn-off column. The ramp stops at the FET source. There the channel is
 * 0.1 Ω, so the bus sits at VOL + I_pullup × (R_PTC + 0.1 Ω).
 */
export const SLEW_RDS = 0.1;

/** Drain voltage (V) for the falling-slew table, low to high. */
const SLEW_V = [0.5, 1, 2, 3, 5, 7, 10, 12.5, 15, 17.5, 20];
const SLEW_DELAY_VTH = [0.9, 1.5, 2.0];

/**
 * D6 corners at Vth 0.9 / 1.5 / 2.0 V.
 * The 2.2 kΩ gate resistor changes only the turn-off column.
 */
const QUICK_FAST = [1.05, 1.15, 1.38, 1.62, 1.95, 2.15, 2.31, 2.39, 2.43, 2.42, 2.05];
const QUICK_TYPICAL = [0.82, 0.88, 1.05, 1.26, 1.59, 1.78, 1.94, 2.02, 2.06, 2.06, 1.74];
const QUICK_SLOW = [0.67, 0.7, 0.82, 0.99, 1.3, 1.49, 1.64, 1.71, 1.76, 1.76, 1.5];
const QUICK_DELAY_US = [1.1, 1.93, 2.75];
const QUICK_PLATEAU = [1.1, 1.68, 2.17];
const QUICK_OFF_US = [3.29, 2.12, 1.58];
const QUICK_OFF_22K_US = [3.26, 2.1, 1.56];

export interface RampOpts {
  /** D6 + 2.2 kΩ turn-off. */
  discharge22k?: boolean;
}

export type SlewPhase = "off" | "delay" | "slew" | "held" | "release";

export interface SlewState {
  phase: SlewPhase;
  tLeft: number;
  vDrain: number;
  commanded: boolean;
}

export function createSlewState(): SlewState {
  return { phase: "off", tLeft: 0, vDrain: 0, commanded: false };
}

function lerpTable(xs: readonly number[], ys: readonly number[], x: number): number {
  if (x <= xs[0]!) return ys[0]!;
  const last = xs.length - 1;
  if (x >= xs[last]!) return ys[last]!;
  let i = 1;
  while (xs[i]! < x) i++;
  const t = (x - xs[i - 1]!) / (xs[i]! - xs[i - 1]!);
  return ys[i - 1]! + t * (ys[i]! - ys[i - 1]!);
}

function extrapolateTable(xs: readonly number[], ys: readonly number[], x: number): number {
  if (x <= xs[0]!) {
    const slope = (ys[1]! - ys[0]!) / (xs[1]! - xs[0]!);
    return ys[0]! + slope * (x - xs[0]!);
  }
  const last = xs.length - 1;
  if (x >= xs[last]!) {
    const slope = (ys[last]! - ys[last - 1]!) / (xs[last]! - xs[last - 1]!);
    return ys[last]! + slope * (x - xs[last]!);
  }
  return lerpTable(xs, ys, x);
}

/** Published falling slew at this drain-to-source voltage, in V/µs, blended across corners. */
function blendSlew(vds: number, vth: number, fastT: readonly number[], typT: readonly number[], slowT: readonly number[]): number {
  const v = Math.max(0, vds);
  const fast = lerpTable(SLEW_V, fastT, v);
  const typical = lerpTable(SLEW_V, typT, v);
  const slow = lerpTable(SLEW_V, slowT, v);
  if (vth <= SLEW_DELAY_VTH[0]!) return fast;
  if (vth >= SLEW_DELAY_VTH[2]!) return slow;
  if (vth <= SLEW_DELAY_VTH[1]!) {
    const t = (vth - SLEW_DELAY_VTH[0]!) / (SLEW_DELAY_VTH[1]! - SLEW_DELAY_VTH[0]!);
    return fast + t * (typical - fast);
  }
  const t = (vth - SLEW_DELAY_VTH[1]!) / (SLEW_DELAY_VTH[2]! - SLEW_DELAY_VTH[1]!);
  return typical + t * (slow - typical);
}

function quickTableRate(vds: number, vth: number): number {
  return blendSlew(vds, vth, QUICK_FAST, QUICK_TYPICAL, QUICK_SLOW);
}

/** D6 gate plateau, blended across Vth 0.9 / 1.5 / 2.0 V. */
export function quickPlateau(p: CircuitParams): number {
  return Math.min(extrapolateTable(SLEW_DELAY_VTH, QUICK_PLATEAU, p.vth), Math.max(0.2, p.vDrive - 0.05));
}

function driveScale(p: CircuitParams, plateau: number): number {
  const nom = Math.max(0.05, 5 - Math.min(plateau, 4.95));
  const ig = Math.max(0, p.vDrive - plateau);
  return ig / nom;
}

function delayScale(p: CircuitParams, plateau: number): number {
  const vp = Math.min(plateau, 4.95);
  const nom = Math.log(5 / Math.max(0.05, 5 - vp));
  const head = Math.max(0.05, p.vDrive - vp);
  const actual = Math.log(Math.max(vp + head, p.vDrive) / head);
  return nom > 0 ? actual / nom : 1;
}

/** Time from the TX edge until the D6 drain has fallen 0.3 V, at the published 5 V drive. */
export function quickTurnOnDelay(p: CircuitParams): number {
  const us = Math.max(0.05, extrapolateTable(SLEW_DELAY_VTH, QUICK_DELAY_US, p.vth));
  return us * 1e-6 * delayScale(p, quickPlateau(p));
}

/** D6 direct, or D6 + 2.2 kΩ. Time from release until the drain has risen 0.3 V. */
export function quickTurnOffDelay(p: CircuitParams, discharge22k = false): number {
  const us = extrapolateTable(SLEW_DELAY_VTH, discharge22k ? QUICK_OFF_22K_US : QUICK_OFF_US, p.vth);
  return Math.max(1e-9, us) * 1e-6;
}

export function quickSlewRate(vDrain: number, p: CircuitParams): number {
  return quickTableRate(vDrain, p.vth) * 1e6 * driveScale(p, quickPlateau(p));
}

function advanceSlew(state: SlewState, dt: number, p: CircuitParams, vSource: number): void {
  let left = Math.max(0, dt);
  while (left > 1e-15 && state.phase === "slew") {
    const vds = Math.max(0, state.vDrain - vSource);
    const rate = Math.max(1, quickSlewRate(vds, p));
    const slice = Math.min(left, 0.25 / rate);
    state.vDrain -= rate * slice;
    left -= slice;
    if (state.vDrain <= vSource) {
      state.vDrain = vSource;
      state.phase = "held";
    }
  }
}

/** Resistor from the bus node to a stiff drain voltage. Current leaves the bus node. */
function resistorTo(vBus: number, vDrain: number, r: number): { id: number; gds: number } {
  const g = 1 / Math.max(0.05, r);
  return { id: g * (vBus - vDrain), gds: g };
}

/**
 * One step of the slew FET. Returns the same { id, gds } stamp as pullDownFet.
 * Call once per solver step, before the node update. The ramp advances first,
 * then this step's stamp uses the new drain voltage.
 */
export function stepSlewFet(
  state: SlewState,
  commanded: boolean,
  vBus: number,
  dt: number,
  p: CircuitParams,
  vSource = 0,
  opts: RampOpts = {},
): { id: number; gds: number } {
  const floor = vSource;
  const was = state.commanded;
  if (commanded && !was) {
    if (state.phase === "release" || state.phase === "held" || state.phase === "slew") {
      if (state.phase === "release") state.phase = state.vDrain <= floor ? "held" : "slew";
    } else {
      state.phase = "delay";
      const published = quickTurnOnDelay(p);
      const vds = Math.max(0, vBus - floor);
      const rate = Math.max(1, quickSlewRate(vds, p));
      state.tLeft = Math.max(0, published - 0.3 / rate);
    }
  } else if (!commanded && was && state.phase !== "off") {
    if (state.phase === "delay") {
      state.phase = "off";
    } else {
      state.phase = "release";
      state.tLeft = quickTurnOffDelay(p, opts.discharge22k);
    }
  }
  state.commanded = commanded;

  const rPtc = p.rPtc > 0 ? p.rPtc : 30;

  if (state.phase === "delay") {
    state.tLeft -= dt;
    if (state.tLeft > 0) return { id: 0, gds: 0 };
    const over = -state.tLeft;
    state.phase = "slew";
    state.vDrain = Math.max(floor, vBus);
    advanceSlew(state, over, p, floor);
  } else if (state.phase === "slew") {
    advanceSlew(state, dt, p, floor);
  } else if (state.phase === "release") {
    state.tLeft -= dt;
    if (state.tLeft <= 0) {
      state.phase = "off";
      state.vDrain = vBus;
      return { id: 0, gds: 0 };
    }
    return resistorTo(vBus, floor, rPtc + SLEW_RDS);
  } else if (state.phase === "off") {
    return { id: 0, gds: 0 };
  }

  if (state.phase === "held") {
    state.vDrain = floor;
    return resistorTo(vBus, floor, rPtc + SLEW_RDS);
  }
  return resistorTo(vBus, state.vDrain, rPtc);
}
