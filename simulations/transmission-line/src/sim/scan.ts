import { encode8N1, SWEEP, type DetectUart, type SchmittKind } from "./detect";
import { EDGE_SPAN, pullUpLimit } from "./edge";
import { SLEW_CORNER_VTH, TAP_DRAW_MAX, TAP_DRAW_MIN, sweepSegmentCount } from "./params";
import type { SimRequest } from "./types";

export const SCAN_START_M = 1000;
export const SCAN_SHRINK = 0.95;
export const SCAN_MIN_M = 10;
export const SCAN_KEEP = 5;
/** Tweaks of kept scenarios at the start of a pass. */
export const SCAN_TWEAKS = 10;
/** Fully random scenarios in each pass. */
export const SCAN_RANDOM = 5;
/** Scenarios whose drawn parameters sit only at an end of their range. */
export const SCAN_EXTREME = 10;
/** UART mid is the Scope value shifted by this fraction, at most. */
export const SCAN_MID_SHIFT = 0.03;
/** Pearson correlation at or above this counts as the same footprint. */
export const SCAN_SIMILAR = 0.85;
/**
 * Minimum root-mean-square separation of the scan parameters, each scaled to
 * its range. A different frame does not count.
 */
export const SCAN_MIN_DISTANCE = 0.18;

export interface ScanSpan {
  pullDown: boolean;
  nearSupply: boolean;
}

export interface ScanScenario {
  bytes: number[];
  /** This scenario's transmitter. Independent of the Scope transmitter setting. */
  controllerTx: boolean;
  /** Transmitter ground rise, 0…2 V. Equals c when the controller transmits. */
  t: number;
  /** Receiver ground rise, 0…2 V. Equals c when the controller receives. */
  r: number;
  /** Controller ground rise, 0…2 V. Fixed at 0 V when the controller is near the supply. */
  c: number;
  /** RF allowance, −0.6…+0.6 V. */
  rf: number;
  /** t − r + rf. Derived, never tweaked on its own. */
  vLow: number;
  /** −(c + r). Derived, never tweaked on its own. */
  vSupplyOff: number;
  /** Transmitter threshold at 25 °C, drawn from 0.9 to 2 V. */
  vth: number;
  /** Device temperature, °C. */
  tNode: number;
  /** Device logic supply, V. */
  vcc: number;
  /** Tolerance of the transmitter timing parts. */
  rcTol: number;
  /** Feedback-capacitance spread. */
  crssK: number;
  /** Input-capacitance spread. Dead times only. */
  cgsK: number;
  /** PTC resistance, Ω. The top of the range is an aged part. */
  rPtc: number;
  /** Controller temperature, °C. Scales the Scope pull-up current. */
  tController: number;
  /** Tolerance of the slope-cap parts. */
  capTol: number;
  /** Pull-up transistor gain. */
  beta: number;
  tapCount: number;
  /** Scope pull-up current at 25 °C. Temperature scales it; the scan does not draw another current. */
  iLimit: number;
  iPullDown: number;
  /** Fraction of the scope clock-error setting, from −1 to +1. */
  clock: number;
  /** Added to the Scope UART mid: mid × (1 + midShift), from −3% to +3%. */
  midShift: number;
  phase: number;
}

export interface ScanHit {
  scenario: ScanScenario;
  margins: number[];
  /** Smallest per-bit margin. */
  margin: number;
}

export interface ScanUartSettings {
  clockError: number;
  uartMid: number;
  hysteresis: boolean;
  schmitt: SchmittKind;
  /** Custom falling and rising DATA thresholds. Used when schmitt is "custom". */
  vil: number;
  vih: number;
  py32: boolean;
}

function pick<T>(rng: () => number, items: readonly T[]): T {
  return items[Math.floor(rng() * items.length)]!;
}

function dataBits(bytes: number[]): number[] {
  const out: number[] = [];
  for (const byte of bytes) {
    for (let b = 7; b >= 0; b--) out.push((byte >> b) & 1);
  }
  return out;
}

function randomBytes(rng: () => number, n: number): number[] {
  const out: number[] = [];
  for (let i = 0; i < n; i++) out.push(Math.floor(rng() * 256));
  return out;
}

const VTH_MIN = EDGE_SPAN.vth25[0];
const VTH_MAX = EDGE_SPAN.vth25[1];
const PTC_MIN = EDGE_SPAN.rPtc[0];
const PTC_MAX = EDGE_SPAN.rPtc[1];
const SOLID_FRAMES = [0x00, 0xff, 0x55, 0xaa] as const;
const RISE_LO = 0;
const RISE_HI = 2;
const RF_LO = -0.6;
const RF_HI = 0.6;

function fromUnit(t: number, lo: number, hi: number): number {
  return lo + t * (hi - lo);
}

function clamp(v: number, lo: number, hi: number): number {
  return Math.min(hi, Math.max(lo, v));
}

/** Tie the controller's rise to whoever is transmitting in this scenario, then recompute both offsets. */
function applyGround(req: SimRequest, s: Pick<ScanScenario, "controllerTx" | "t" | "r" | "c" | "rf" | "vLow" | "vSupplyOff">): void {
  s.t = clamp(s.t, RISE_LO, RISE_HI);
  s.r = clamp(s.r, RISE_LO, RISE_HI);
  s.c = req.ctlNearSupply ? 0 : clamp(s.c, RISE_LO, RISE_HI);
  s.rf = clamp(s.rf, RF_LO, RF_HI);
  if (s.controllerTx) s.t = s.c;
  else s.r = s.c;
  s.vLow = s.t - s.r + s.rf;
  s.vSupplyOff = -(s.c + s.r);
}

function endPoint(rng: () => number, lo: number, hi: number): number {
  return rng() < 0.5 ? lo : hi;
}

function drawGround(req: SimRequest, rng: () => number, extreme: boolean): Pick<ScanScenario, "controllerTx" | "t" | "r" | "c" | "rf" | "vLow" | "vSupplyOff"> {
  const pick = (lo: number, hi: number) => (extreme ? endPoint(rng, lo, hi) : fromUnit(rng(), lo, hi));
  const s = {
    controllerTx: rng() < 0.5,
    t: pick(RISE_LO, RISE_HI),
    r: pick(RISE_LO, RISE_HI),
    c: req.ctlNearSupply ? 0 : pick(RISE_LO, RISE_HI),
    rf: pick(RF_LO, RF_HI),
    vLow: 0,
    vSupplyOff: 0,
  };
  applyGround(req, s);
  return s;
}

/** Sometimes a short step inside [lo, hi], sometimes one of the two ends. */
function tweakSpan(rng: () => number, v: number, lo: number, hi: number): number {
  if (!(hi > lo)) return lo;
  if (rng() < 0.4) return rng() < 0.5 ? lo : hi;
  const step = (hi - lo) * (0.04 + rng() * 0.12);
  return clamp(v + (rng() < 0.5 ? -step : step), lo, hi);
}

function tweakInt(rng: () => number, v: number, lo: number, hi: number): number {
  if (rng() < 0.4) return rng() < 0.5 ? lo : hi;
  const step = 1 + Math.floor(rng() * 3);
  return clamp(v + (rng() < 0.5 ? -step : step), lo, hi);
}

function groundOps(near: boolean, controllerTx: boolean): string[] {
  const ops = ["rf", "tx"];
  if (controllerTx) {
    if (!near) ops.push("tc");
    ops.push("r");
  } else {
    ops.push("t");
    if (!near) ops.push("rc");
  }
  return ops;
}

function tweakFrame(bytes: number[], rng: () => number): number[] {
  const next = bytes.slice();
  if (next.length === 0) return next;
  if (rng() < 0.4) {
    if (rng() < 0.5) {
      const solid = pick(rng, SOLID_FRAMES);
      return next.map(() => solid);
    }
    return randomBytes(rng, next.length);
  }
  if (rng() < 0.5) {
    const i = Math.floor(rng() * next.length);
    const flips = 1 + Math.floor(rng() * 3);
    let mask = 0;
    for (let k = 0; k < flips; k++) mask |= 1 << Math.floor(rng() * 8);
    next[i] = (next[i]! ^ mask) & 0xff;
    return next;
  }
  const edits = 1 + Math.floor(rng() * 3);
  for (let k = 0; k < edits; k++) next[Math.floor(rng() * next.length)] = Math.floor(rng() * 256);
  return next;
}

/** One draw inside the parameter ranges, or only at their ends, plus a 64-byte frame. */
export function randomScenario(req: SimRequest, rng: () => number, extreme = false): ScanScenario {
  const ground = drawGround(req, rng, extreme);
  const pick = (lo: number, hi: number) => (extreme ? endPoint(rng, lo, hi) : fromUnit(rng(), lo, hi));
  return {
    bytes: randomBytes(rng, SWEEP.frameBytes),
    ...ground,
    vth: pick(VTH_MIN, VTH_MAX),
    tNode: pick(EDGE_SPAN.tNode[0], EDGE_SPAN.tNode[1]),
    vcc: pick(EDGE_SPAN.vcc[0], EDGE_SPAN.vcc[1]),
    rcTol: pick(EDGE_SPAN.rcTol[0], EDGE_SPAN.rcTol[1]),
    crssK: pick(EDGE_SPAN.crssK[0], EDGE_SPAN.crssK[1]),
    cgsK: pick(EDGE_SPAN.cgsK[0], EDGE_SPAN.cgsK[1]),
    rPtc: pick(PTC_MIN, PTC_MAX),
    tController: pick(EDGE_SPAN.tController[0], EDGE_SPAN.tController[1]),
    capTol: pick(EDGE_SPAN.capTol[0], EDGE_SPAN.capTol[1]),
    beta: pick(EDGE_SPAN.beta[0], EDGE_SPAN.beta[1]),
    tapCount: extreme ? endPoint(rng, TAP_DRAW_MIN, TAP_DRAW_MAX) : TAP_DRAW_MIN + Math.floor(rng() * (TAP_DRAW_MAX - TAP_DRAW_MIN + 1)),
    iLimit: req.edge.iLimit25,
    iPullDown: req.circuit.iPullDown,
    clock: extreme ? endPoint(rng, -1, 1) : rng() * 2 - 1,
    midShift: extreme ? endPoint(rng, -SCAN_MID_SHIFT, SCAN_MID_SHIFT) : fromUnit(rng(), -SCAN_MID_SHIFT, SCAN_MID_SHIFT),
    phase: extreme ? endPoint(rng, 0, 1) : rng(),
  };
}

/** Ten tweaks of the kept scenarios, five fully random scenarios, then ten endpoint scenarios. */
export function scanPass(req: SimRequest, parents: ScanScenario[], rng: () => number): ScanScenario[] {
  const batch: ScanScenario[] = [];
  for (let i = 0; i < SCAN_TWEAKS && parents.length > 0; i++) {
    batch.push(mutateScenario(req, parents[i % parents.length]!, rng));
  }
  for (let i = 0; i < SCAN_RANDOM; i++) batch.push(randomScenario(req, rng, false));
  for (let i = 0; i < SCAN_EXTREME; i++) batch.push(randomScenario(req, rng, true));
  return batch;
}

/** Change the frame or one or two drawn parameters, a little or out to an end. */
export function mutateScenario(req: SimRequest, parent: ScanScenario, rng: () => number): ScanScenario {
  const next: ScanScenario = { ...parent, bytes: parent.bytes.slice() };
  const ops = [
    "frame", "taps", "clock", "phase", "mid",
    "vth", "tnode", "vcc", "rctol", "crss", "cgs", "rptc", "tctl", "captol", "beta",
    ...groundOps(req.ctlNearSupply, next.controllerTx),
  ];
  const nOps = rng() < 0.5 ? 1 : 2;
  const chosen = new Set<string>();
  while (chosen.size < nOps) chosen.add(pick(rng, ops));
  for (const op of chosen) {
    if (op === "frame") next.bytes = tweakFrame(next.bytes, rng);
    else if (op === "tx") next.controllerTx = !next.controllerTx;
    else if (op === "t") next.t = tweakSpan(rng, next.t, RISE_LO, RISE_HI);
    else if (op === "r") next.r = tweakSpan(rng, next.r, RISE_LO, RISE_HI);
    else if (op === "tc" || op === "rc") {
      const rise = tweakSpan(rng, next.c, RISE_LO, RISE_HI);
      next.c = rise;
      if (op === "tc") next.t = rise;
      else next.r = rise;
    } else if (op === "rf") next.rf = tweakSpan(rng, next.rf, RF_LO, RF_HI);
    else if (op === "vth") next.vth = tweakSpan(rng, next.vth, VTH_MIN, VTH_MAX);
    else if (op === "tnode") next.tNode = tweakSpan(rng, next.tNode, EDGE_SPAN.tNode[0], EDGE_SPAN.tNode[1]);
    else if (op === "vcc") next.vcc = tweakSpan(rng, next.vcc, EDGE_SPAN.vcc[0], EDGE_SPAN.vcc[1]);
    else if (op === "rctol") next.rcTol = tweakSpan(rng, next.rcTol, EDGE_SPAN.rcTol[0], EDGE_SPAN.rcTol[1]);
    else if (op === "crss") next.crssK = tweakSpan(rng, next.crssK, EDGE_SPAN.crssK[0], EDGE_SPAN.crssK[1]);
    else if (op === "cgs") next.cgsK = tweakSpan(rng, next.cgsK, EDGE_SPAN.cgsK[0], EDGE_SPAN.cgsK[1]);
    else if (op === "rptc") next.rPtc = tweakSpan(rng, next.rPtc, PTC_MIN, PTC_MAX);
    else if (op === "tctl") next.tController = tweakSpan(rng, next.tController, EDGE_SPAN.tController[0], EDGE_SPAN.tController[1]);
    else if (op === "captol") next.capTol = tweakSpan(rng, next.capTol, EDGE_SPAN.capTol[0], EDGE_SPAN.capTol[1]);
    else if (op === "beta") next.beta = tweakSpan(rng, next.beta, EDGE_SPAN.beta[0], EDGE_SPAN.beta[1]);
    else if (op === "taps") next.tapCount = tweakInt(rng, next.tapCount, TAP_DRAW_MIN, TAP_DRAW_MAX);
    else if (op === "clock") next.clock = tweakSpan(rng, next.clock, -1, 1);
    else if (op === "mid") next.midShift = tweakSpan(rng, next.midShift, -SCAN_MID_SHIFT, SCAN_MID_SHIFT);
    else if (op === "phase") next.phase = tweakSpan(rng, next.phase, 0, 1) % 1;
  }
  applyGround(req, next);
  return next;
}

export function scenarioRequest(base: SimRequest, scenario: ScanScenario, length: number): SimRequest {
  const meters = Math.max(SCAN_MIN_M, length);
  scenario.vLow = scenario.t - scenario.r + scenario.rf;
  return {
    ...base,
    bits: encode8N1(dataBits(scenario.bytes)),
    pinVth: true,
    pinRptc: true,
    pinTapCount: true,
    pinIpu: true,
    pinIpd: true,
    transmitter: scenario.controllerTx ? "controller" : "device",
    vLow: scenario.vLow,
    vSupplyOff: scenario.vSupplyOff,
    tapCount: scenario.tapCount,
    startDischarged: false,
    skipSpatial: true,
    fullTrace: true,
    idleBits: Math.max(base.idleBits, 2),
    tailBits: Math.max(base.tailBits, 3),
    controllerPos: 0,
    devicePos: meters,
    segments: sweepSegmentCount(meters, base.mode),
    dtMax: base.mode === "simple" ? SWEEP.dtMax : undefined,
    cable: { ...base.cable, length: meters },
    edge: {
      ...base.edge,
      vth25: scenario.vth,
      tNode: scenario.tNode,
      vcc: scenario.vcc,
      rcTol: scenario.rcTol,
      crssK: scenario.crssK,
      cgsK: scenario.cgsK,
      tController: scenario.tController,
      capTol: scenario.capTol,
      beta: scenario.beta,
      iLimit25: scenario.iLimit,
    },
    circuit: {
      ...base.circuit,
      vth: scenario.vth,
      vDrive: scenario.vcc,
      rPtc: scenario.rPtc,
      iLimit: scenario.iLimit,
      iPullDown: scenario.iPullDown,
    },
  };
}

export function scenarioUart(base: SimRequest, scenario: ScanScenario, settings: ScanUartSettings): DetectUart {
  return {
    baudNom: base.baud,
    clockError: scenario.clock * settings.clockError,
    oversample: 16,
    midV: settings.uartMid * (1 + scenario.midShift),
    hysteresis: settings.hysteresis,
    schmitt: settings.schmitt,
    vil: settings.vil,
    vih: settings.vih,
    py32: settings.py32,
    phase: scenario.phase,
  };
}

function quantile(sorted: number[], p: number): number {
  if (sorted.length === 0) return NaN;
  if (sorted.length === 1) return sorted[0]!;
  const x = p * (sorted.length - 1);
  const i = Math.floor(x);
  const lo = sorted[i]!;
  const hi = sorted[Math.min(sorted.length - 1, i + 1)]!;
  return lo + (hi - lo) * (x - i);
}

/** Min, 10th percentile, and median. Missing bits stay empty so they are not compared. */
function levelPercentiles(xs: number[]): number[] {
  if (xs.length === 0) return [NaN, NaN, NaN];
  const sorted = [...xs].sort((a, b) => a - b);
  return [sorted[0]!, quantile(sorted, 0.1), quantile(sorted, 0.5)];
}

/**
 * Margins that mean the same thing on every payload: each start bit, each stop
 * bit, then percentiles of the data bits that were sent as 0 and as 1.
 */
export function comparableFootprint(margins: number[], bytes: number[]): number[] {
  const wire = encode8N1(dataBits(bytes));
  const nBytes = Math.min(bytes.length, Math.floor(Math.min(margins.length, wire.length) / 10));
  const starts: number[] = [];
  const stops: number[] = [];
  const lows: number[] = [];
  const highs: number[] = [];
  for (let i = 0; i < nBytes; i++) {
    const base = i * 10;
    starts.push(margins[base]!);
    stops.push(margins[base + 9]!);
    for (let k = 1; k <= 8; k++) {
      const slot = wire[base + k] ? highs : lows;
      slot.push(margins[base + k]!);
    }
  }
  return [...starts, ...stops, ...levelPercentiles(lows), ...levelPercentiles(highs)];
}

/** Correlation of two footprints. Flat vectors match only each other. Missing entries are skipped. */
export function footprintSimilarity(a: number[], b: number[]): number {
  const idx: number[] = [];
  const n = Math.min(a.length, b.length);
  for (let i = 0; i < n; i++) {
    if (Number.isFinite(a[i]) && Number.isFinite(b[i])) idx.push(i);
  }
  if (idx.length === 0) return 1;
  let meanA = 0;
  let meanB = 0;
  for (const i of idx) {
    meanA += a[i]!;
    meanB += b[i]!;
  }
  meanA /= idx.length;
  meanB /= idx.length;
  let num = 0;
  let da = 0;
  let db = 0;
  for (const i of idx) {
    const xa = a[i]! - meanA;
    const xb = b[i]! - meanB;
    num += xa * xb;
    da += xa * xa;
    db += xb * xb;
  }
  if (da < 1e-12 && db < 1e-12) return 1;
  if (da < 1e-12 || db < 1e-12) return 0;
  return num / Math.sqrt(da * db);
}

function axis(a: number, b: number, lo: number, hi: number): number {
  const span = hi - lo;
  if (!(Math.abs(span) > 1e-12)) return 0;
  return (a - b) / span;
}

/** How far apart two setups are. 0 is the same parameters; the frame is ignored. */
export function scenarioDistance(a: ScanScenario, b: ScanScenario, span: ScanSpan): number {
  const phase = Math.abs(a.phase - b.phase) % 1;
  const parts = [
    axis(a.tapCount, b.tapCount, TAP_DRAW_MIN, TAP_DRAW_MAX),
    axis(a.clock, b.clock, -1, 1),
    axis(a.midShift, b.midShift, -SCAN_MID_SHIFT, SCAN_MID_SHIFT),
    Math.min(phase, 1 - phase) / 0.5,
    axis(a.rf, b.rf, RF_LO, RF_HI),
    axis(a.t, b.t, RISE_LO, RISE_HI),
    axis(a.r, b.r, RISE_LO, RISE_HI),
    a.controllerTx === b.controllerTx ? 0 : 1,
    axis(a.vth, b.vth, VTH_MIN, VTH_MAX),
    axis(a.tNode, b.tNode, EDGE_SPAN.tNode[0], EDGE_SPAN.tNode[1]),
    axis(a.vcc, b.vcc, EDGE_SPAN.vcc[0], EDGE_SPAN.vcc[1]),
    axis(a.rcTol, b.rcTol, EDGE_SPAN.rcTol[0], EDGE_SPAN.rcTol[1]),
    axis(a.crssK, b.crssK, EDGE_SPAN.crssK[0], EDGE_SPAN.crssK[1]),
    axis(a.cgsK, b.cgsK, EDGE_SPAN.cgsK[0], EDGE_SPAN.cgsK[1]),
    axis(a.rPtc, b.rPtc, PTC_MIN, PTC_MAX),
    axis(a.tController, b.tController, EDGE_SPAN.tController[0], EDGE_SPAN.tController[1]),
    axis(a.capTol, b.capTol, EDGE_SPAN.capTol[0], EDGE_SPAN.capTol[1]),
    axis(a.beta, b.beta, EDGE_SPAN.beta[0], EDGE_SPAN.beta[1]),
  ];
  if (!span.nearSupply) parts.push(axis(a.c, b.c, RISE_LO, RISE_HI));
  if (span.pullDown) parts.push(axis(a.iPullDown, b.iPullDown, 0.055, 0.085));
  let sum = 0;
  for (const part of parts) sum += part * part;
  return Math.sqrt(sum / parts.length);
}

/** Worst margin first, then the next worst that is a different setup and a different footprint. */
export function selectDiverse(items: ScanHit[], count: number, similar = SCAN_SIMILAR, span?: ScanSpan): ScanHit[] {
  const sorted = [...items].sort((a, b) => a.margin - b.margin);
  const picked: ScanHit[] = [];
  for (const item of sorted) {
    if (picked.length >= count) break;
    const foot = comparableFootprint(item.margins, item.scenario.bytes);
    const close = picked.some((p) => {
      if (span && scenarioDistance(p.scenario, item.scenario, span) < SCAN_MIN_DISTANCE) return true;
      return footprintSimilarity(comparableFootprint(p.margins, p.scenario.bytes), foot) >= similar;
    });
    if (!close) picked.push(item);
  }
  return picked;
}

export function overallMargin(margins: number[]): number {
  let m = Infinity;
  for (const v of margins) m = Math.min(m, v);
  return m;
}

function hexByte(byte: number): string {
  return (byte & 0xff).toString(16).padStart(2, "0").toUpperCase();
}

export function frameLabel(bytes: number[]): string {
  if (bytes.length === 0) return "empty";
  const uniform = bytes.every((b) => b === bytes[0]);
  if (uniform) return `${bytes.length} × ${hexByte(bytes[0]!)}`;
  const head = bytes.slice(0, 8).map(hexByte).join(" ");
  return bytes.length > 8 ? `${head} …` : head;
}

function compact(v: number, digits: number): string {
  const text = v.toFixed(digits);
  return text.replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "");
}

export function scenarioLabel(pdMode: SimRequest["pdMode"], scenario: ScanScenario, clockPct: number): string {
  const pct = scenario.clock * clockPct;
  const clock = `clock ${pct < 0 ? "−" : "+"}${Math.abs(pct).toFixed(1)}%`;
  const corner = SLEW_CORNER_VTH.find((c) => Math.abs(c.vth - scenario.vth) < 0.05);
  const vth = corner ? `Vth ${scenario.vth.toFixed(2)} V ${corner.name}` : `Vth ${scenario.vth.toFixed(2)} V`;
  const scaled = pullUpLimit({
    vth25: scenario.vth,
    tNode: scenario.tNode,
    vcc: scenario.vcc,
    rcTol: scenario.rcTol,
    crssK: scenario.crssK,
    cgsK: scenario.cgsK,
    tController: scenario.tController,
    capTol: scenario.capTol,
    beta: scenario.beta,
    iLimit25: scenario.iLimit,
    keepAlive: false,
    iLeak25: 0.1e-6,
  }) * 1000;
  const head = pdMode === "limit"
    ? `pull-down ${compact(scenario.iPullDown * 1000, 1)} mA`
    : `${vth} · PTC ${compact(scenario.rPtc, 1)} Ω`;
  const mid = scenario.midShift * 100;
  const midText = `mid ${mid < 0 ? "−" : "+"}${Math.abs(mid).toFixed(1)}%`;
  const rf = `${scenario.rf < 0 ? "−" : "+"}${Math.abs(scenario.rf).toFixed(2)} V`;
  return (
    `${head} · ` +
    `Tdev ${compact(scenario.tNode, 0)} °C · VCC ${compact(scenario.vcc, 2)} V · ` +
    `RC ${compact(scenario.rcTol, 2)} · Crss ${compact(scenario.crssK, 2)} · Cgs ${compact(scenario.cgsK, 2)} · ` +
    `Tctl ${compact(scenario.tController, 0)} °C · cap ${compact(scenario.capTol, 2)} · β ${compact(scenario.beta, 0)} · ` +
    `t ${scenario.t.toFixed(2)} V · r ${scenario.r.toFixed(2)} V · c ${scenario.c.toFixed(2)} V · rf ${rf} · ` +
    `${scenario.controllerTx ? "controller TX" : "device TX"} · ` +
    `GND ${scenario.vLow.toFixed(2)} V · rail ${scenario.vSupplyOff.toFixed(2)} V · ` +
    `pull-up ${compact(scaled, 1)} mA · ` +
    `${scenario.tapCount} taps · ${clock} · ${midText} · phase ${scenario.phase.toFixed(2)} · ` +
    frameLabel(scenario.bytes)
  );
}
