import { isOrigUartMid, origUartMidV, SWEEP } from "./detect";
import { BUS_TAPS, tapParallelOhm } from "./params";

export interface SweepPoint {
  length: number;
  n: number;
  fails: number;
  rate: number;
  lo: number;
  hi: number;
  /** The most recent cell to turn red. */
  last?: boolean;
  /** Set when the sweep stops at the first failing frame. */
  verdict?: "pass" | "fail";
}

export interface LogisticFit {
  a: number;
  b: number;
  ok: boolean;
}

export function uartMidLabel(mid: number): string {
  return isOrigUartMid(mid) ? "150/39" : `${mid} V`;
}

export function clockErrLabel(errPct: number): string {
  const tenth = Math.abs(errPct * 10 - Math.round(errPct * 10)) < 1e-6;
  const text = tenth ? errPct.toFixed(1) : String(Math.round(errPct * 1000) / 1000);
  return `±${text}%`;
}

/** `steps` values from start to end, equally spaced. Both ends are included. */
export function linearSteps(start: number, end: number, steps: number): number[] {
  const n = Math.round(steps);
  if (!Number.isFinite(start) || !Number.isFinite(end) || n < 1) return [];
  if (n === 1) return [start];
  const spacing = Math.abs(end - start) / (n - 1);
  let decimals = 6;
  for (let d = 0; d <= 6; d++) {
    const scale = 10 ** d;
    if (Math.abs(spacing * scale - Math.round(spacing * scale)) < 1e-6) {
      decimals = d;
      break;
    }
  }
  const scale = 10 ** decimals;
  const round = (v: number) => Math.round(v * scale) / scale;
  const out: number[] = [];
  for (let i = 0; i < n; i++) {
    out.push(i === 0 ? start : i === n - 1 ? end : round(start + (end - start) * (i / (n - 1))));
  }
  return out;
}

/** Transmitter threshold at 25 °C, in volts. */
export function sweepPullDowns(start = SWEEP.pdStart, end = SWEEP.pdEnd, steps = SWEEP.pdSteps): number[] {
  return linearSteps(start, end, steps);
}

export function pullDownLabel(v: number): string {
  const rounded = Math.round(v * 1000) / 1000;
  const text = Number.isInteger(rounded) ? rounded.toFixed(0) : String(rounded);
  return `${text} V`;
}

/** Pull-up sweep columns are still milliamps at 25 °C. */
export function pullUpSweepLabel(ma: number): string {
  const rounded = Math.round(ma * 1000) / 1000;
  const text = Number.isInteger(rounded) ? rounded.toFixed(0) : String(rounded);
  return `${text} mA`;
}

/** Pull-up limiter currents, in mA. */
export function sweepPullUps(start = SWEEP.puStart, end = SWEEP.puEnd, steps = SWEEP.puSteps): number[] {
  return linearSteps(start, end, steps);
}

/** FET source voltages, in volts. */
export function sweepGroundOffsets(start = SWEEP.volStart, end = SWEEP.volEnd, steps = SWEEP.volSteps): number[] {
  return linearSteps(start, end, steps);
}

export function groundOffsetLabel(v: number): string {
  const rounded = Math.round(v * 1000) / 1000;
  const text = Number.isInteger(rounded) ? rounded.toFixed(1) : String(rounded);
  return `${text} V`;
}

/** Supply-offset volts, with a sign, so +0.2 V is distinct from a ground of 0.2 V. */
export function signedVolts(v: number): string {
  const n = Math.round(v * 1e6) / 1e6;
  const mag = groundOffsetLabel(Math.abs(n));
  return `${n < 0 ? "-" : "+"}${mag}`;
}

export type { OffsetCorner, OffsetPair } from "./params";
export { offsetPairs } from "./params";

export function offsetPairLabel(gndV: number, supplyOff: number): string {
  return `G ${groundOffsetLabel(gndV)} · rail ${signedVolts(supplyOff)}`;
}

/** RMS noise levels, in mV. */
export function sweepNoiseLevels(start = SWEEP.noiseStart, end = SWEEP.noiseEnd, steps = SWEEP.noiseSteps): number[] {
  return linearSteps(start, end, steps);
}

export function noiseLabel(mv: number): string {
  const rounded = Math.round(mv * 1000) / 1000;
  const text = Number.isInteger(rounded) ? rounded.toFixed(0) : String(rounded);
  return `${text} mV`;
}

/**
 * Whole bus-tap counts, spaced linearly. Both ends are included.
 * Counts that round to the same integer are kept once, in the requested order.
 */
export function sweepTapCounts(start = SWEEP.tapStart, end = SWEEP.tapEnd, steps = SWEEP.tapSteps): number[] {
  const raw = linearSteps(start, end, steps);
  if (raw.length === 0 || raw.some((v) => v < 0)) return [];
  const out: number[] = [];
  for (let i = 0; i < raw.length; i++) {
    const n = Math.round(i === 0 ? start : i === raw.length - 1 ? end : raw[i]!);
    if (n < 0) return [];
    if (out.length === 0 || n !== out[out.length - 1]) out.push(n);
  }
  return out;
}

/** Tap count, with the parallel load. The first tap is 171 kΩ; the rest are `rPull`. */
export function tapCountLabel(count: number, rPull = BUS_TAPS.rPull): string {
  const n = Math.round(count);
  if (n <= 0 || !(rPull > 0)) return "0";
  const k = Math.round((tapParallelOhm(n, rPull) / 1000) * 100) / 100;
  const text = Number.isInteger(k) ? k.toFixed(0) : String(k);
  return `${n} · ${text} kΩ`;
}

/** PTC resistances for the quick pull-down, in ohms. */
export function sweepPtcResistances(start = SWEEP.ptcStart, end = SWEEP.ptcEnd, steps = SWEEP.ptcSteps): number[] {
  return linearSteps(start, end, steps);
}

export function ptcLabel(ohm: number): string {
  const rounded = Math.round(ohm * 1000) / 1000;
  const text = Number.isInteger(rounded) ? rounded.toFixed(0) : String(rounded);
  return `${text} Ω`;
}

/** Series resistances for the current-limit pull-down, in ohms. */
export function sweepSeriesResistances(start = SWEEP.serStart, end = SWEEP.serEnd, steps = SWEEP.serSteps): number[] {
  return linearSteps(start, end, steps);
}

export interface SlewCase {
  corner: "fast" | "typical" | "slow";
  name: string;
  vth: number;
  rPtc: number;
}

/** Fast / Typical / Slow, each at an R_PTC in the given range. */
export function sweepSlewCases(start = SWEEP.slewPtcStart, end = SWEEP.slewPtcEnd, steps = SWEEP.slewPtcSteps): SlewCase[] {
  const corners: { corner: SlewCase["corner"]; name: string; vth: number }[] = [
    { corner: "fast", name: "Fast", vth: 0.9 },
    { corner: "typical", name: "Typical", vth: 1.5 },
    { corner: "slow", name: "Slow", vth: 2.0 },
  ];
  const out: SlewCase[] = [];
  for (const c of corners) {
    for (const rPtc of linearSteps(start, end, steps)) out.push({ ...c, rPtc });
  }
  return out;
}

export function slewCaseLabel(c: SlewCase): string {
  return `${c.name} ${c.rPtc} Ω`;
}

/** Clock-error magnitudes in percent, inclusive. */
export function sweepClockErrors(start = SWEEP.errStart, end = SWEEP.errEnd, steps = SWEEP.errSteps): number[] {
  return linearSteps(start, end, steps);
}

export function sweepUartMids(start = SWEEP.midStart, end = SWEEP.midEnd, steps = SWEEP.midSteps): number[] {
  const orig = origUartMidV();
  const lo = Math.min(start, end);
  const hi = Math.max(start, end);
  let replaced = false;
  const out: number[] = [];
  for (const v of linearSteps(start, end, steps)) {
    if (Math.abs(v - orig) < 0.5) {
      replaced = true;
      continue;
    }
    out.push(v);
  }
  if ((replaced || (orig >= lo - 1e-9 && orig <= hi + 1e-9)) && !out.some((v) => isOrigUartMid(v))) out.push(orig);
  return out;
}

/** Start and end, with `steps` lengths on a quadratic curve. Both ends are included. */
export function sweepLengths(start = SWEEP.lenStart, end = SWEEP.lenEnd, steps = SWEEP.lenSteps): number[] {
  const n = Math.round(steps);
  if (!Number.isFinite(start) || !Number.isFinite(end) || start < 0 || end < 0 || n < 1) return [];
  const lo = Math.min(start, end);
  const hi = Math.max(start, end);
  if (n === 1 || lo === hi) return [lo];
  const out: number[] = [];
  for (let i = 0; i < n; i++) {
    const t = i / (n - 1);
    const raw = lo + (hi - lo) * t * t;
    let value = i === 0 ? lo : i === n - 1 ? hi : Math.round(raw);
    if (out.length > 0 && value <= out[out.length - 1]!) value = Math.round(raw * 10) / 10;
    if (out.length === 0 || value > out[out.length - 1]!) out.push(value);
  }
  if (out[out.length - 1] !== hi) out.push(hi);
  return out;
}

/** Wilson score interval for a binomial rate, 95%. */
export function wilson(fails: number, n: number, z = 1.96): { lo: number; hi: number } {
  if (n <= 0) return { lo: 0, hi: 1 };
  const p = fails / n;
  const z2 = z * z;
  const den = 1 + z2 / n;
  const center = (p + z2 / (2 * n)) / den;
  const half = (z * Math.sqrt((p * (1 - p) + z2 / (4 * n)) / n)) / den;
  return { lo: Math.max(0, center - half), hi: Math.min(1, center + half) };
}

export interface FrontierCell {
  row: number;
  col: number;
}

/** `grid` looks across and down. `column` stays inside one column, up and down only. */
export type FrontierAxis = "grid" | "column";

function redNeighbor(red: boolean[][], row: number, col: number, axis: FrontierAxis): boolean {
  const rows = red.length;
  const cols = red[0]?.length ?? 0;
  const steps = axis === "column" ? [[-1, 0], [1, 0]] : [[-1, 0], [1, 0], [0, -1], [0, 1]];
  for (const [dr, dc] of steps) {
    const r = row + dr!;
    const c = col + dc!;
    if (r < 0 || c < 0 || r >= rows || c >= cols) continue;
    if (red[r]![c]) return true;
  }
  return false;
}

/**
 * The opening scan of the first pass runs every green cell. Every later scan
 * runs green cells on the frontier. On the grid that is the table edge or an
 * orthogonal red neighbor. Inside a column it is the top or bottom of that
 * column, or the green cell directly above or below a red cell there.
 */
export function cellsForScan(
  red: boolean[][],
  pass: number,
  scan: number,
  axis: FrontierAxis = "grid",
): FrontierCell[] {
  return nextFrontier(red, pass === 0 && scan === 0 ? 0 : 1, axis);
}

/**
 * Round 0 runs every cell. Later rounds run the green frontier for `axis`.
 */
export function nextFrontier(red: boolean[][], round: number, axis: FrontierAxis = "grid"): FrontierCell[] {
  const rows = red.length;
  const cols = red[0]?.length ?? 0;
  const out: FrontierCell[] = [];
  for (let row = 0; row < rows; row++) {
    for (let col = 0; col < cols; col++) {
      if (red[row]![col]) continue;
      const edge = axis === "column"
        ? row === 0 || row === rows - 1
        : row === 0 || col === 0 || row === rows - 1 || col === cols - 1;
      if (round === 0 || edge || redNeighbor(red, row, col, axis)) out.push({ row, col });
    }
  }
  return out;
}

export function makePoint(length: number, fails: number, n: number): SweepPoint {
  const { lo, hi } = wilson(fails, n);
  return { length, n, fails, rate: n > 0 ? fails / n : 0, lo, hi };
}

/** Pass/fail cell. `tried` is how many frames ran before the cell was decided. */
export function makeVerdict(length: number, verdict: "pass" | "fail", tried: number): SweepPoint {
  const fails = verdict === "fail" ? 1 : 0;
  return { length, n: tried, fails, rate: fails, lo: fails, hi: fails, verdict };
}

function sigmoid(z: number): number {
  if (z > 20) return 1;
  if (z < -20) return 0;
  return 1 / (1 + Math.exp(-z));
}

/** Binomial logistic: P(fail | L) = 1 / (1 + exp(-(a + b L))), L in metres. */
export function fitLogistic(points: SweepPoint[]): LogisticFit {
  const usable = points.filter((p) => p.n > 0);
  if (usable.length < 2) return { a: 0, b: 0, ok: false };
  const rates = usable.map((p) => p.rate);
  const span = Math.max(...rates) - Math.min(...rates);
  if (span < 1e-9) {
    const p = Math.min(1 - 1e-6, Math.max(1e-6, rates[0]!));
    return { a: Math.log(p / (1 - p)), b: 0, ok: true };
  }

  let a = 0;
  let bKm = 0;
  for (let iter = 0; iter < 25; iter++) {
    let ha = 0;
    let hb = 0;
    let hab = 0;
    let ga = 0;
    let gb = 0;
    for (const p of usable) {
      const x = p.length / 1000;
      const mu = sigmoid(a + bKm * x);
      const w = Math.max(1e-12, p.n * mu * (1 - mu));
      const z = p.fails - p.n * mu;
      ga += z;
      gb += z * x;
      ha += w;
      hab += w * x;
      hb += w * x * x;
    }
    const det = ha * hb - hab * hab;
    if (Math.abs(det) < 1e-18) break;
    let da = (hb * ga - hab * gb) / det;
    let db = (ha * gb - hab * ga) / det;
    const step = Math.max(Math.abs(da), Math.abs(db));
    if (step > 5) {
      const s = 5 / step;
      da *= s;
      db *= s;
    }
    a += da;
    bKm += db;
    if (Math.abs(da) + Math.abs(db) < 1e-10) break;
  }
  if (!Number.isFinite(a) || !Number.isFinite(bKm)) return { a: 0, b: 0, ok: false };
  return { a, b: bKm / 1000, ok: true };
}

export function logisticAt(fit: LogisticFit, length: number): number {
  if (!fit.ok) return NaN;
  return sigmoid(fit.a + fit.b * length);
}
