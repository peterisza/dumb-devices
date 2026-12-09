import type { EdgeParams, SimRequest } from "./types";

/** Controller adds this to the bus. */
export const CTL_CAP_F = 1.2e-9;
/** Transmitter drain, while it is following DATA. */
export const TX_CAP_F = 0.6e-9;
/** Pull-up compliance resistance in the static law. */
export const PU_OHM = 533;
const DIODE_R = 4.7;
const BOND_R = 0.09;
/** 220 kΩ keep-alive from the device's local rail to the drain. */
export const KEEP_ALIVE_OHM = 220_000;
/** Idle time constant at rcTol = 1 and crssK = 1. */
const KEEP_ALIVE_TAU0 = 136e-6;

const CURVE_V = [0.5, 1, 1.5, 2, 3, 4, 5, 8, 12, 16, 20, 24];
const FALL_NOM = [0.501, 0.54, 0.642, 0.759, 0.854, 0.896, 0.921, 0.957, 0.979, 0.987, 0.996, 1.002];
const RELEASE_NOM = [1.715, 1.847, 2.187, 2.587, 2.919, 3.065, 3.149, 3.272, 3.339, 3.351, 3.338, 3.29];

export interface EdgeFactors {
  fallFactor: number;
  releaseFactor: number;
  /** Seconds. */
  fallDead: number;
  /** Seconds. */
  releaseDead: number;
  /** Zero-current diode voltage, V. */
  knee: number;
  vth: number;
}

export interface TxState {
  vd: number;
  commanded: boolean;
  phase: "idle" | "fallWait" | "fall" | "relWait" | "release";
  tLeft: number;
  /** Controller voltage at the release edge. The fast slope cap lasts 1.75 V above this. */
  vRiseBase: number;
  /** Previous pull-up current, A. */
  iPrev: number;
}

export type DeviceStack = "fast" | "typical" | "slow";

export function defaultEdge(): EdgeParams {
  return {
    vth25: 1.5,
    tNode: 25,
    vcc: 5,
    rcTol: 1,
    crssK: 1,
    cgsK: 1,
    tController: 25,
    capTol: 1,
    beta: 160,
    iLimit25: 0.0192,
    keepAlive: true,
    iLeak25: 0.1e-6,
  };
}

/** Section 7 device corners. Fast and slow are the falling-edge stacks. */
export function deviceStack(kind: DeviceStack): Pick<EdgeParams, "vth25" | "tNode" | "vcc" | "rcTol" | "crssK" | "cgsK"> {
  if (kind === "fast") return { vth25: 0.9, tNode: 85, vcc: 5.2, rcTol: 0.94, crssK: 0.6, cgsK: 0.75 };
  if (kind === "slow") return { vth25: 2, tNode: -40, vcc: 4.8, rcTol: 1.06, crssK: 1.5, cgsK: 1.45 };
  return { vth25: 1.5, tNode: 25, vcc: 5, rcTol: 1, crssK: 1, cgsK: 1 };
}

/** Full range of each independently drawn edge parameter. PTC max includes an aged part. */
export const EDGE_SPAN = {
  vth25: [0.9, 2],
  tNode: [-40, 85],
  vcc: [4.8, 5.2],
  rcTol: [0.94, 1.06],
  crssK: [0.6, 1.5],
  cgsK: [0.75, 1.45],
  rPtc: [3.8, 50],
  tController: [0, 70],
  capTol: [0.94, 1.06],
  beta: [100, 250],
} as const;

export type EdgeDrawKey = keyof typeof EDGE_SPAN;

/** Minimum, arithmetic middle, and maximum. Sweeps draw one of these three. */
export function edgeCorners(key: EdgeDrawKey): readonly [number, number, number] {
  const [lo, hi] = EDGE_SPAN[key];
  return [lo, (lo + hi) / 2, hi];
}

function pickCorner(rng: () => number, key: EdgeDrawKey): number {
  const corners = edgeCorners(key);
  return corners[Math.floor(rng() * corners.length)]!;
}

/**
 * Each capture in a sweep draws min, mid, or max independently.
 * Keys in `skip` stay as the request already has them (the sweep column).
 */
export function applyEdgeDraw(req: SimRequest, rng: () => number, skip: readonly EdgeDrawKey[] = []): void {
  const held = new Set(skip);
  const edge: EdgeParams = { ...req.edge };
  const circuit = { ...req.circuit };
  const take = (key: EdgeDrawKey) => !held.has(key);
  if (take("vth25")) {
    edge.vth25 = pickCorner(rng, "vth25");
    circuit.vth = edge.vth25;
  }
  if (take("tNode")) edge.tNode = pickCorner(rng, "tNode");
  if (take("vcc")) {
    edge.vcc = pickCorner(rng, "vcc");
    circuit.vDrive = edge.vcc;
  }
  if (take("rcTol")) edge.rcTol = pickCorner(rng, "rcTol");
  if (take("crssK")) edge.crssK = pickCorner(rng, "crssK");
  if (take("cgsK")) edge.cgsK = pickCorner(rng, "cgsK");
  if (take("rPtc")) circuit.rPtc = pickCorner(rng, "rPtc");
  if (take("tController")) edge.tController = pickCorner(rng, "tController");
  if (take("capTol")) edge.capTol = pickCorner(rng, "capTol");
  if (take("beta")) edge.beta = pickCorner(rng, "beta");
  req.edge = edge;
  req.circuit = circuit;
}

export function controllerStack(kind: DeviceStack): Pick<EdgeParams, "tController" | "capTol" | "beta"> & { vSupply: number } {
  if (kind === "fast") return { vSupply: 26, tController: 70, capTol: 0.94, beta: 250 };
  if (kind === "slow") return { vSupply: 22, tController: 0, capTol: 1.06, beta: 100 };
  return { vSupply: 24, tController: 25, capTol: 1, beta: 160 };
}

function holdTable(xs: readonly number[], ys: readonly number[], x: number): number {
  if (x <= xs[0]!) return ys[0]!;
  const last = xs.length - 1;
  if (x >= xs[last]!) return ys[last]!;
  let i = 1;
  while (xs[i]! < x) i++;
  const t = (x - xs[i - 1]!) / (xs[i]! - xs[i - 1]!);
  return ys[i - 1]! + t * (ys[i]! - ys[i - 1]!);
}

/** Maximum falling slope, V/µs, versus drain voltage above the source. */
export function fallNom(vDrain: number): number {
  return holdTable(CURVE_V, FALL_NOM, Math.max(0, vDrain));
}

/** Maximum release slope, V/µs, versus drain voltage above the source. */
export function releaseNom(vDrain: number): number {
  return holdTable(CURVE_V, RELEASE_NOM, Math.max(0, vDrain));
}

export function capNom(vData: number): number {
  return 1.055 - 0.0016 * vData;
}

export function edgeFactors(edge: EdgeParams): EdgeFactors {
  const vth = edge.vth25 - 0.004 * (edge.tNode - 25);
  const vcc = Math.max(1, edge.vcc);
  const vpl = Math.min(vcc - 0.05, Math.max(0.05, vth + 0.06));
  const cfac = 1 / (0.913 + 0.087 * edge.crssK);
  const rc = Math.max(0.2, edge.rcTol);
  const fallFactor = ((vcc - vpl) / 3.44 / rc) * cfac;
  const releaseFactor = (vpl / 1.56 / rc) * cfac;
  const fallDead =
    (7.3 * Math.log(vcc / (vcc - vpl)) - 0.26) *
    (0.627 + 0.373 * edge.cgsK) *
    (0.96 + 0.04 * edge.crssK) *
    (0.35 + 0.65 * rc) *
    1e-6;
  const releaseDead =
    (1.325 * Math.log(vcc / vpl) + 0.03) *
    (0.747 + 0.253 * edge.cgsK) *
    (0.585 + 0.415 * edge.crssK) *
    (0.58 + 0.42 * rc) *
    1e-6;
  const knee = 0.34 - 0.00136 * (edge.tNode - 25) - 0.09;
  return { fallFactor, releaseFactor, fallDead: Math.max(0, fallDead), releaseDead: Math.max(0, releaseDead), knee, vth };
}

/** I_limit at this controller temperature, A. */
export function pullUpLimit(edge: EdgeParams): number {
  return Math.max(0, edge.iLimit25 * (1 - 0.003 * (edge.tController - 25)));
}

/**
 * Static pull-up current at a known DATA voltage.
 * `falling` adds the extra 1 mA delivered during a falling edge.
 */
export function staticPullUp(v: number, vSupply: number, iLimit: number, falling: boolean): number {
  const ohm = (vSupply - 0.25 - v) / PU_OHM;
  let i = Math.min(Math.max(0, iLimit), Math.max(0, ohm));
  if (falling) i += 0.001;
  return i;
}

/** Slope-cap terms. s0 is V/s at zero current; perAmp is how many V/s each amp removes. */
export function capTerms(v: number, vSupply: number, edge: EdgeParams): { s0: number; perAmp: number } {
  const capTol = Math.max(0.2, edge.capTol);
  const beta = Math.max(1, edge.beta);
  const capFactor = (vSupply - 1.2) / 22.8 / capTol;
  const perMa = 0.0015 + 1 / beta;
  return {
    s0: capFactor * capNom(v) * 1e6,
    perAmp: perMa * 1000 * 1e6,
  };
}

/**
 * Pull-up current that meets S = s0 − perAmp·I, given the controller voltage
 * solved at 0 and at iStatic. The cap never raises the current.
 */
export function currentForCap(
  vAt0: number,
  vAtStatic: number,
  iStatic: number,
  vOld: number,
  dt: number,
  s0: number,
  perAmp: number,
): number {
  if (!(iStatic > 0) || !(dt > 0)) return Math.max(0, iStatic);
  const natural = (vAtStatic - vOld) / dt;
  if (natural <= s0 - perAmp * iStatic + 1) return iStatic;
  const sens = (vAtStatic - vAt0) / iStatic;
  const denom = sens / dt + perAmp;
  if (!(Math.abs(denom) > 1e-9)) return iStatic;
  let i = (s0 - (vAt0 - vOld) / dt) / denom;
  if (!Number.isFinite(i)) return iStatic;
  if (i < 0) i = 0;
  if (i > iStatic) i = iStatic;
  return i;
}

export function seriesR(rPtc: number): number {
  return Math.max(0.05, DIODE_R + Math.max(0, rPtc) + BOND_R);
}

/** Keep-alive time constant. 136 µs at the typical RC and Crss corners. */
export function keepAliveTau(edge: EdgeParams): number {
  const rc = Math.max(0.2, edge.rcTol);
  const crss = Math.max(0, edge.crssK);
  return KEEP_ALIVE_TAU0 * (0.37 + 0.63 * rc) * (0.96 + 0.04 * crss);
}

/** Diode leakage at the device temperature. */
export function keepAliveLeak(edge: EdgeParams): number {
  const i25 = Math.max(0, edge.iLeak25);
  return i25 * Math.exp((edge.tNode - 25) / 13.4);
}

/** Drain voltage the keep-alive resistor aims at. */
export function keepAliveTarget(vLocal: number, edge: EdgeParams): number {
  return vLocal - KEEP_ALIVE_OHM * keepAliveLeak(edge);
}

export function createTx(vBus: number, knee: number, keepAlive: boolean, vTarget: number): TxState {
  const tracked = vBus - knee;
  return {
    vd: keepAlive ? Math.max(tracked, vTarget) : tracked,
    commanded: false,
    phase: "idle",
    tLeft: 0,
    vRiseBase: vBus,
    iPrev: 0,
  };
}

function fallRate(vd: number, vSource: number, f: EdgeFactors): number {
  return Math.max(0, f.fallFactor * fallNom(vd - vSource) * 1e6);
}

function releaseRate(vd: number, vSource: number, f: EdgeFactors): number {
  return Math.max(0, f.releaseFactor * releaseNom(vd - vSource) * 1e6);
}

function advanceFall(state: TxState, dt: number, vSource: number, f: EdgeFactors): void {
  let left = Math.max(0, dt);
  while (left > 1e-15 && state.vd > vSource) {
    const rate = Math.max(1, fallRate(state.vd, vSource, f));
    const slice = Math.min(left, 20e-9, Math.max(1e-12, (state.vd - vSource) / rate));
    state.vd -= rate * slice;
    left -= slice;
  }
  if (state.vd < vSource) state.vd = vSource;
}

/** Diode from DATA to the drain. Current leaves the bus node. Off when DATA is below the knee. */
function diodeStamp(vBus: number, vd: number, knee: number, r: number): { id: number; gds: number } {
  const vOpen = vd + knee;
  if (!(vBus > vOpen)) return { id: 0, gds: 0 };
  const g = 1 / r;
  return { id: g * (vBus - vOpen), gds: g };
}

export interface TxStep {
  id: number;
  gds: number;
  /** Extra bus capacitance while the drain follows DATA. */
  cFollow: number;
  /** True while the drain is slewing down, so the pull-up adds 1 mA. */
  falling: boolean;
}

/**
 * Advance the transmitter and return the diode stamp for this step.
 * `sCap` is the controller slope cap in V/s. During release the drain
 * rises no faster than the slower of that cap and the release curve.
 */
export function stepTransmitter(
  state: TxState,
  commanded: boolean,
  vBus: number,
  dt: number,
  f: EdgeFactors,
  vSource: number,
  rPtc: number,
  sCap: number,
  keepAlive: boolean,
  vTarget: number,
  tau: number,
): TxStep {
  const was = state.commanded;
  if (commanded && !was) {
    state.phase = "fallWait";
    state.tLeft = f.fallDead;
  } else if (!commanded && was) {
    if (state.phase === "fallWait") {
      state.phase = "idle";
      state.tLeft = 0;
    } else {
      state.phase = "relWait";
      state.tLeft = f.releaseDead;
    }
  }
  state.commanded = commanded;

  if (state.phase === "fallWait") {
    state.tLeft -= dt;
    if (state.tLeft <= 0) {
      const over = -state.tLeft;
      state.phase = "fall";
      advanceFall(state, over, vSource, f);
    }
  } else if (state.phase === "fall") {
    advanceFall(state, dt, vSource, f);
  } else if (state.phase === "relWait") {
    state.tLeft -= dt;
    if (state.tLeft <= 0) state.phase = "release";
  }

  if (state.phase === "release") {
    const gap = vBus - f.knee - state.vd;
    const release = releaseRate(state.vd, vSource, f);
    // The first 1.75 V uses 2.05 V/µs in every device corner. A slower release curve
    // must not hold that kick down; after it, the slower of the two limits applies.
    const kick = sCap >= 2e6;
    const s = kick ? sCap : Math.min(release, Number.isFinite(sCap) ? Math.max(0, sCap) : release);
    if (gap <= 0.05) {
      state.vd = vBus - f.knee;
      state.phase = "idle";
    } else {
      state.vd += Math.min(gap, s * dt);
    }
  }

  if (state.phase === "idle") {
    const floor = vBus - f.knee;
    if (keepAlive && tau > 0) {
      const step = Math.min(1, dt / tau);
      state.vd += (vTarget - state.vd) * step;
      if (state.vd < floor) state.vd = floor;
    } else {
      state.vd = floor;
    }
  }

  const r = seriesR(rPtc);
  const clamping = state.phase === "fall" || state.phase === "relWait" || state.phase === "release";
  const stamp = clamping ? diodeStamp(vBus, state.vd, f.knee, r) : { id: 0, gds: 0 };
  const falling = state.phase === "fall" && state.vd > vSource + 0.02;
  const cFollow = state.phase === "idle" || state.phase === "release" || state.phase === "relWait" ? TX_CAP_F : 0;
  return { id: stamp.id, gds: stamp.gds, cFollow, falling };
}
