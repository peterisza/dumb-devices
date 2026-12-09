import { bitAt } from "./params";
import type { SimRequest, SimResult } from "./types";

export const DETECT = {
  clockErrorPct: 1,
  noiseMv: 250,
  caseCount: 100,
  minBytes: 1,
  maxBytes: 63,
};

export const SWEEP = {
  lenStart: 1,
  lenEnd: 2000,
  lenSteps: 12,
  frameBytes: 64,
  dtMax: 80e-9,
  midStart: 1,
  midEnd: 12,
  midSteps: 12,
  errStart: 0,
  errEnd: 3,
  errSteps: 7,
  /** Transmitter Vth at 25 °C, volts. */
  pdStart: 0.9,
  pdEnd: 2,
  pdSteps: 5,
  /** Pull-up limiter current, in mA. */
  puStart: 10,
  puEnd: 40,
  puSteps: 7,
  /** Quick-mode PTC values in the slew sweep, in ohms. Three linear steps are 6, 28, and 50. */
  slewPtcStart: 3.8,
  slewPtcEnd: 50,
  slewPtcSteps: 3,
  /** FET source (ground offset), in volts. */
  volStart: 0,
  volEnd: 4,
  volSteps: 9,
  /** PTC between the quick-FET drain and DATA, in ohms. */
  ptcStart: 30,
  ptcEnd: 100,
  ptcSteps: 8,
  /** Pull-up transistor gain. */
  serStart: 100,
  serEnd: 250,
  serSteps: 4,
  /** RMS noise added to the simulated traces, in mV. Five steps are 0, 250, 500, 750, and 1000. */
  noiseStart: 0,
  noiseEnd: 1000,
  noiseSteps: 5,
  /** Bus-tap counts. Five steps are 0, 5, 10, 15, and 20. */
  tapStart: 0,
  tapEnd: 20,
  tapSteps: 5,
};

/** 5 V CMOS GPIO / UART pin (PY32F002B-class). Divider is scaled so pin VDD/2 maps to midV on DATA. */
export const SIMPLE = {
  rHi: 150_000,
  rLo: 39_000,
  vdd: 5,
  vilFrac: 0.3,
  vihFrac: 0.7,
  oversample: 16,
  /** DATA voltage at the centre of the Schmitt window (0.3–0.7 VDD at the pin). */
  midV: 8.5,
};

/** Worst-case Schmitt window, as a fraction of VCC. Nominal stays 0.3 / 0.7. Custom is a pair of DATA voltages. */
export type SchmittKind = "nominal" | "worst" | "custom";
const SCHMITT_WORST = { vil: 0.26, vih: 0.79 };

function schmittWindow(kind: SchmittKind = "nominal"): { vil: number; vih: number } {
  return kind === "worst" ? SCHMITT_WORST : { vil: SIMPLE.vilFrac, vih: SIMPLE.vihFrac };
}

/** Falling and rising DATA thresholds. Custom uses these volts; the other windows scale with the UART mid. */
export function resolveSchmitt(
  midV: number,
  hysteresis: boolean,
  schmitt: SchmittKind = "nominal",
  custom?: { vil?: number; vih?: number },
): { vil: number; vih: number } {
  const mid = Math.max(0.5, midV);
  if (!hysteresis) return { vil: mid, vih: mid };
  if (schmitt === "custom") {
    const nominal = schmittWindow("nominal");
    let vil = Number.isFinite(custom?.vil) ? custom!.vil! : mid * (nominal.vil / 0.5);
    let vih = Number.isFinite(custom?.vih) ? custom!.vih! : mid * (nominal.vih / 0.5);
    if (vil > vih) {
      const swap = vil;
      vil = vih;
      vih = swap;
    }
    return { vil, vih };
  }
  const fr = schmittWindow(schmitt);
  return { vil: mid * (fr.vil / 0.5), vih: mid * (fr.vih / 0.5) };
}

/** Physical 150 kΩ / 39 kΩ divider: pin VDD/2 on DATA (~12.12 V). */
export function origUartMidV(): number {
  return (SIMPLE.vdd * 0.5) * (SIMPLE.rHi + SIMPLE.rLo) / SIMPLE.rLo;
}

export function isOrigUartMid(midV: number): boolean {
  return Math.abs(midV - origUartMidV()) < 0.05;
}

export function uartDivider(midV = SIMPLE.midV): { rHi: number; rLo: number; gain: number } {
  const mid = Math.max(0.5, midV);
  const gain = (SIMPLE.vdd * 0.5) / mid;
  const rLo = SIMPLE.rLo;
  const rHi = rLo * (1 / Math.max(1e-6, gain) - 1);
  return { rHi, rLo, gain };
}

export function dividerGain(midV = SIMPLE.midV): number {
  return uartDivider(midV).gain;
}

/** DATA voltage that trips the pin low (falling, VIL). Without hysteresis this is the midpoint. */
export function gpioVilLine(
  midV = SIMPLE.midV,
  hysteresis = true,
  schmitt: SchmittKind = "nominal",
  custom?: { vil?: number; vih?: number },
): number {
  return resolveSchmitt(midV, hysteresis, schmitt, custom).vil;
}

/** DATA voltage that trips the pin high (rising, VIH). Without hysteresis this is the midpoint. */
export function gpioVihLine(
  midV = SIMPLE.midV,
  hysteresis = true,
  schmitt: SchmittKind = "nominal",
  custom?: { vil?: number; vih?: number },
): number {
  return resolveSchmitt(midV, hysteresis, schmitt, custom).vih;
}

export interface DetectCase {
  id: number;
  bits: number[];
}

/** One sweep pass. Patterned passes are 00, FF, 55, AA; later passes are a fresh random draw, except every tenth pass, which is a solid 00, AA, 55, or FF. */
export interface SweepFrame extends DetectCase {
  bytes: number[];
  text: string;
}

export interface DetectOutcome {
  pass: boolean;
  decoded: number[];
  expected: number[];
  fs: number;
  startIndex: number;
  phasePct: number;
  /** Signed fraction applied to the UART baud clock. */
  clockError: number;
  /** UART baud after clock error. */
  baudEff: number;
  reason: string;
}

export interface DetectUart {
  baudNom: number;
  /** Signed fraction applied to the UART baud generator only. */
  clockError: number;
  oversample: number;
  /** DATA voltage at the Schmitt midpoint (pin VDD/2). */
  midV: number;
  /** Schmitt window. False is a single threshold at midV. Omitted means on. */
  hysteresis?: boolean;
  /** Which Schmitt window, when hysteresis is on. Omitted is 0.3 / 0.7 × VCC. */
  schmitt?: SchmittKind;
  /** Custom falling threshold on DATA, V. Used when schmitt is "custom". */
  vil?: number;
  /** Custom rising threshold on DATA, V. Used when schmitt is "custom". */
  vih?: number;
  /**
   * PY32 16× receiver: random sample-clock phase, start-bit checks on
   * samples 3/5/7 and 8/9/10, data and stop from the majority of 8/9/10.
   * Off: one sample in the middle of each bit, locked to the falling edge.
   */
  py32?: boolean;
  /** Fraction of one 16× sample period, 0–1. Used when py32 is on. */
  phase?: number;
}

export interface DetectOverlay {
  gpioTimes: Float64Array;
  gpioLevel: Float32Array;
  uartTimes: Float64Array;
  uartLevel: Float32Array;
  uartBits: number[];
  uartBitT: number;
  uartMidV: number;
  uartVil: number;
  uartVih: number;
}

export function detectAlgoText(
  midV = SIMPLE.midV,
  hysteresis = true,
  py32 = true,
  schmitt: SchmittKind = "nominal",
  custom?: { vil?: number; vih?: number },
): string {
  const kind: SchmittKind = hysteresis && (schmitt === "worst" || schmitt === "custom") ? schmitt : "nominal";
  const fr = schmittWindow(kind === "custom" ? "nominal" : kind);
  const { vil, vih } = resolveSchmitt(midV, hysteresis, kind, custom);
  const div = uartDivider(midV);
  const window = !hysteresis
    ? `Schmitt hysteresis off: 1 at or above DATA ${midV.toFixed(1)} V, 0 below it. `
    : kind === "custom"
      ? `Schmitt custom: 0 when DATA falls through ${vil.toFixed(2)} V, 1 when it rises through ${vih.toFixed(2)} V. UART mid ${midV.toFixed(1)} V. `
      : `Schmitt${kind === "worst" ? " worst case" : ""}: 0 below ${fr.vil}×VDD (DATA ${vil.toFixed(1)} V), 1 above ${fr.vih}×VDD (DATA ${vih.toFixed(1)} V). Midpoint ${midV.toFixed(1)} V. `;
  const sampler = py32
    ? `PY32 UART samples RX 16× per bit on its own baud clock, with a random phase. ` +
      `Idle waits for 1, 1, 1, 0; that first 0 is sample 1 of the start bit. ` +
      `The start bit is kept only if samples 3/5/7 and samples 8/9/10 are each a majority low, otherwise it is dropped as a glitch. ` +
      `Each data bit and the stop bit are the majority of samples 8, 9 and 10. A split vote still uses the majority. `
    : `Mid-bit UART waits for a falling edge, checks the start bit in the middle, then ` +
      `samples each bit once in the middle of its own baud clock. `;
  return (
    `GPIO / UART — divider scaled so pin ${(SIMPLE.vdd * 0.5).toFixed(1)} V ` +
    `(VDD/2) is DATA ${midV.toFixed(1)} V: ${(div.rHi / 1000).toFixed(0)} kΩ / ${(div.rLo / 1000).toFixed(0)} kΩ ` +
    `into a ${SIMPLE.vdd.toFixed(0)} V CMOS pin (PY32F002B-class). ` +
    window +
    sampler +
    `Clock error is that baud generator at the full + or − amount — it does not re-lock on later edges. A 1 that has not charged past ` +
    `${vih.toFixed(0)} V by the sample point is read as 0. ` +
    `Frames are 8N1 (start 0, eight data LSB first, stop 1). Test payloads are ` +
    `${DETECT.minBytes}–${DETECT.maxBytes} bytes.`
  );
}

export function mulberry32(seed: number): () => number {
  let s = seed | 0;
  return () => {
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function bitsOfBytes(bytes: number[]): string {
  return bytes.map((b) => (b & 0xff).toString(2).padStart(8, "0")).join("");
}

function fillBytes(n: number, byte: number): number[] {
  return Array.from({ length: n }, () => byte & 0xff);
}

function randomBytes(rng: () => number, n: number): number[] {
  const out: number[] = [];
  for (let i = 0; i < n; i++) out.push(Math.floor(rng() * 256));
  return out;
}

/** MSB-first data bits → UART 8N1 wire bits (start 0, LSB first, stop 1). */
export function encode8N1(dataBits: number[]): number[] {
  const out: number[] = [];
  for (let i = 0; i + 8 <= dataBits.length; i += 8) {
    out.push(0);
    for (let b = 7; b >= 0; b--) out.push(dataBits[i + b] ? 1 : 0);
    out.push(1);
  }
  return out;
}

/** UART 8N1 wire bits → MSB-first data bits. */
export function decode8N1(wire: number[]): number[] {
  const out: number[] = [];
  for (let i = 0; i + 10 <= wire.length; i += 10) {
    for (let b = 0; b < 8; b++) out.push(wire[i + 1 + (7 - b)] ? 1 : 0);
  }
  return out;
}

export function generateDetectCases(count = DETECT.caseCount, maxBytes = DETECT.maxBytes): DetectCase[] {
  const seen = new Set<string>();
  const cases: DetectCase[] = [];
  const addBits = (text: string) => {
    if (cases.length >= count) return;
    if (!/^[01]+$/.test(text)) return;
    if (text.length % 8 !== 0) return;
    const n = text.length / 8;
    if (n < DETECT.minBytes || n > maxBytes) return;
    if (seen.has(text)) return;
    seen.add(text);
    cases.push({
      id: cases.length + 1,
      bits: text.split("").map((ch) => (ch === "0" ? 0 : 1)),
    });
  };
  const addBytes = (bytes: number[]) => addBits(bitsOfBytes(bytes));

  const rng = mulberry32(20260830);

  for (const b of [0x00, 0xff, 0x55, 0xaa, 0x0f, 0xf0, 0x01, 0x80, 0x7e, 0x81, 0x33, 0xcc]) {
    addBytes([b]);
  }

  const sizes = [1, 2, 4, 8, 16, 32, 63].filter((n) => n <= maxBytes);
  for (const n of sizes) {
    if (n > 1) {
      addBytes(fillBytes(n, 0x00));
      addBytes(fillBytes(n, 0xff));
      addBytes(fillBytes(n, 0x55));
      addBytes(fillBytes(n, 0xaa));
      const trail1 = fillBytes(n, 0x00);
      trail1[n - 1] = 0x01;
      addBytes(trail1);
      const lead1 = fillBytes(n, 0x00);
      lead1[0] = 0x80;
      addBytes(lead1);
    }
    addBytes(randomBytes(rng, n));
    addBytes(randomBytes(rng, n));
    addBytes(randomBytes(rng, n));
  }

  let guard = 0;
  while (cases.length < count && guard++ < 20_000) {
    const n = 1 + Math.floor(rng() * Math.max(1, maxBytes));
    addBytes(randomBytes(rng, n));
  }
  return cases.slice(0, count);
}

function payloadBits(bytes: number[]): number[] {
  return bitsOfBytes(bytes).split("").map((ch) => (ch === "1" ? 1 : 0));
}

const SWEEP_PASS_BYTES = [0x00, 0xff, 0x55, 0xaa];

function hexByte(byte: number): string {
  return (byte & 0xff).toString(16).padStart(2, "0").toUpperCase();
}

/**
 * Frame for one sweep pass. Passes 0–3 are 64 bytes of 00, FF, 55, and AA.
 * Passes 10, 20, 30, … are one of those four patterns, chosen at random.
 * Every other pass draws a new random 64-byte payload.
 */
export function sweepFrameForPass(pass: number, rng: () => number): SweepFrame {
  const n = SWEEP.frameBytes;
  const index = Math.max(0, Math.floor(pass));
  const shown = index + 1;
  const solid =
    index < SWEEP_PASS_BYTES.length
      ? SWEEP_PASS_BYTES[index]!
      : shown % 10 === 0
        ? SWEEP_PASS_BYTES[Math.floor(rng() * SWEEP_PASS_BYTES.length)]!
        : null;
  const bytes = solid == null ? randomBytes(rng, n) : fillBytes(n, solid);
  const uniform = bytes.every((b) => b === bytes[0]);
  const body = uniform ? `${n} × ${hexByte(bytes[0]!)}` : bytes.map(hexByte).join(" ");
  return { id: index + 1, bits: payloadBits(bytes), bytes, text: `Pass ${index + 1} · ${body}` };
}

export function pickUart(
  rng: () => number,
  baud: number,
  clockError: number,
  midV = SIMPLE.midV,
  hysteresis = true,
  py32 = true,
  schmitt: SchmittKind = "nominal",
  custom?: { vil: number; vih: number },
): DetectUart {
  const sign = rng() < 0.5 ? -1 : 1;
  const err = Math.max(-0.95, Math.min(0.95, sign * clockError));
  return {
    baudNom: baud,
    clockError: err,
    oversample: SIMPLE.oversample,
    midV,
    hysteresis,
    schmitt,
    vil: custom?.vil,
    vih: custom?.vih,
    py32,
    phase: rng(),
  };
}

export function uartRate(uart: DetectUart): number {
  return uart.baudNom * (1 + uart.clockError);
}

function gpioDigital(
  rx: Float32Array,
  midV = SIMPLE.midV,
  hysteresis = true,
  schmitt: SchmittKind = "nominal",
  custom?: { vil?: number; vih?: number },
): Uint8Array {
  const { vil, vih } = resolveSchmitt(midV, hysteresis, schmitt, custom);
  const out = new Uint8Array(rx.length);
  if (!hysteresis) {
    for (let i = 0; i < rx.length; i++) out[i] = rx[i]! >= vih ? 1 : 0;
    return out;
  }
  let s = rx[0]! >= vih ? 1 : 0;
  for (let i = 0; i < rx.length; i++) {
    const v = rx[i]!;
    if (s === 1 && v <= vil) s = 0;
    else if (s === 0 && v >= vih) s = 1;
    out[i] = s;
  }
  return out;
}

function gpioAt(dig: Uint8Array, dt: number, t: number): 0 | 1 {
  if (dig.length === 0) return 1;
  const i = Math.min(dig.length - 1, Math.max(0, Math.round(t / dt)));
  return dig[i] ? 1 : 0;
}

function gpioCorners(dig: Uint8Array, dt: number): { times: Float64Array; levels: Float32Array } {
  const t: number[] = [0];
  const v: number[] = [dig[0] ? 1 : 0];
  for (let i = 1; i < dig.length; i++) {
    if (dig[i] !== dig[i - 1]) {
      t.push((i - 1) * dt);
      v.push(dig[i - 1] ? 1 : 0);
      t.push(i * dt);
      v.push(dig[i] ? 1 : 0);
    }
  }
  t.push(Math.max(0, dig.length - 1) * dt);
  v.push(dig.length > 0 && dig[dig.length - 1] ? 1 : 0);
  return { times: Float64Array.from(t), levels: Float32Array.from(v) };
}

function uartOutcome(
  req: SimRequest,
  gotWire: number[],
  fs: number,
  startIndex: number,
  phasePct: number,
  clockError: number,
  baudEff: number,
): DetectOutcome {
  const expectedWire = req.bits;
  const expected = decode8N1(expectedWire);
  const payload = decode8N1(gotWire);
  const startOk = gotWire.length > 0 && gotWire[0] === 0;
  let match = startOk && gotWire.length === expectedWire.length;
  let miss = -1;
  if (match) {
    for (let i = 0; i < expectedWire.length; i++) {
      if (gotWire[i] !== expectedWire[i]) {
        match = false;
        miss = i;
        break;
      }
    }
  } else if (startOk) {
    miss = Math.min(gotWire.length, expectedWire.length);
  }
  let reason = "match";
  if (gotWire.length === 0) reason = "UART saw no start bit";
  else if (!startOk) reason = `UART start read as ${gotWire[0] ?? "?"} (wanted 0)`;
  else if (!match && miss >= 0) {
    const bytes = Math.max(1, Math.round(expected.length / 8));
    const slot = miss % 10;
    const kind = slot === 0 ? "start" : slot === 9 ? "stop" : `d${slot - 1}`;
    reason = `UART  ${bytes} B  byte ${Math.floor(miss / 10)} ${kind} got ${gotWire[miss] ?? "—"} wanted ${expectedWire[miss] ?? "—"}`;
  } else if (!match) {
    reason = `UART got ${payload.length} bits, wanted ${expected.length}`;
  }
  return {
    pass: match,
    decoded: payload,
    expected,
    fs,
    startIndex,
    phasePct,
    clockError,
    baudEff,
    reason,
  };
}

function majority3(a: 0 | 1, b: 0 | 1, c: 0 | 1): 0 | 1 {
  return a + b + c >= 2 ? 1 : 0;
}

function traceIndex(n: number, dt: number, t: number): number {
  if (n <= 0) return 0;
  return Math.min(n - 1, Math.max(0, Math.round(t / dt)));
}

function prevState(dig: Uint8Array, rx: Float32Array, vih: number, i: number): 0 | 1 {
  if (i <= 0) return rx[0]! >= vih ? 1 : 0;
  return dig[i - 1] ? 1 : 0;
}

/**
 * Absolute volts between the sample and the threshold for the level it reads.
 * A 1 is the distance from VIH. A 0 that has fallen through VIL is the
 * distance from VIL; a 0 that has not risen yet is the distance from VIH.
 */
export function sampleMargin(v: number, prev: 0 | 1, vil: number, vih: number): number {
  const high = prev === 1 ? !(v <= vil) : v >= vih;
  if (high) return Math.abs(v - vih);
  return Math.abs(prev === 1 ? vil - v : vih - v);
}

/**
 * Volts a uniform shift can move before a 3-sample majority flips.
 * With three 1s, that is the second-smallest 1 margin. With two, the weaker one.
 */
/** Margin of a 3-sample majority, and the sample time that set it. */
function majorityFocus(samples: { v: number; prev: 0 | 1; t?: number }[], vil: number, vih: number): { margin: number; t: number } {
  const ones: { margin: number; t: number }[] = [];
  const zeros: { margin: number; t: number }[] = [];
  for (const s of samples) {
    const high = s.prev === 1 ? !(s.v <= vil) : s.v >= vih;
    const item = { margin: sampleMargin(s.v, s.prev, vil, vih), t: s.t ?? 0 };
    (high ? ones : zeros).push(item);
  }
  const byMargin = (a: { margin: number }, b: { margin: number }) => a.margin - b.margin;
  ones.sort(byMargin);
  zeros.sort(byMargin);
  const decisive = (arr: { margin: number; t: number }[]) => (arr.length === 2 ? arr[0]! : arr[1]!);
  if (ones.length >= 2) return decisive(ones);
  if (zeros.length >= 2) return decisive(zeros);
  const all = ones.concat(zeros).sort(byMargin);
  return all.length > 0 ? all[0]! : { margin: 0, t: 0 };
}

export function majorityMargin(samples: { v: number; prev: 0 | 1 }[], vil: number, vih: number): number {
  return majorityFocus(samples, vil, vih).margin;
}

/**
 * PY32F002B UART RX at 16× (OVER8 = 0). The sample clock is free-running, so
 * the start edge is noticed 0–1 sample late. Start samples 3/5/7 and 8/9/10
 * must each be a majority 0. Data and stop use the majority of samples 8/9/10.
 * A disagreement sets the hardware noise flag; the majority value is still used.
 */
function decodePy32(
  req: SimRequest,
  result: SimResult,
  uart: DetectUart,
  dig: Uint8Array,
  corners: { times: Float64Array; levels: Float32Array },
  rx: Float32Array,
  vil: number,
  vih: number,
): {
  outcome: DetectOutcome;
  bits: number[];
  margins: number[];
  /** Time of the sample that set each margin. */
  marginTimes: number[];
  gpioTimes: Float64Array;
  gpioLevel: Float32Array;
  uartTimes: Float64Array;
  uartLevel: Float32Array;
} {
  const baud = uartRate(uart);
  const tick = 1 / (16 * baud);
  const phase = Math.min(0.999999, Math.max(0, uart.phase ?? 0));
  const t0 = phase * tick;
  const n = t0 > result.tEnd ? 0 : Math.floor((result.tEnd - t0) / tick) + 1;
  const at = (i: number): 0 | 1 => gpioAt(dig, result.dt, t0 + i * tick);
  const want = req.bits.length;
  const bits: number[] = [];
  const margins: number[] = [];
  const marginTimes: number[] = [];
  const sampleT: number[] = [];
  const sampleV: number[] = [];
  let startIndex = 0;
  let i = 0;
  const probed = (sampleIdx: number) => {
    const t = t0 + sampleIdx * tick;
    const atI = traceIndex(rx.length, result.dt, t);
    return { v: rx[atI] ?? 0, prev: prevState(dig, rx, vih, atI), t };
  };
  let h0: 0 | 1 = 1;
  let h1: 0 | 1 = 1;
  let h2: 0 | 1 = 1;

  const mark = (index: number) => {
    sampleT.push(t0 + index * tick);
    sampleV.push(at(index));
  };

  while (i < n && bits.length < want) {
    const v = at(i);
    if (h0 === 1 && h1 === 1 && h2 === 1 && v === 0) {
      const start = i;
      if (start + 9 >= n) break;
      const s = (k: number) => at(start + k - 1);
      const early = majority3(s(3), s(5), s(7));
      const mid = majority3(s(8), s(9), s(10));
      for (const k of [3, 5, 7, 8, 9, 10]) mark(start + k - 1);
      if (early === 0 && mid === 0) {
        const earlyV = majorityFocus([3, 5, 7].map((k) => probed(start + k - 1)), vil, vih);
        const midV = majorityFocus([8, 9, 10].map((k) => probed(start + k - 1)), vil, vih);
        const weaker = earlyV.margin <= midV.margin ? earlyV : midV;
        margins.push(weaker.margin);
        marginTimes.push(weaker.t);
      }
      if (early !== 0 || mid !== 0) {
        i = start + 10;
        if (i >= 3) {
          h0 = at(i - 3);
          h1 = at(i - 2);
          h2 = at(i - 1);
        }
        continue;
      }
      // Stop is decided at samples 8/9/10. The next start often falls in the
      // rest of that bit: the detected edge is late (slow slew to VIL), so
      // sample 16 is already inside the next start. Waiting for it swallows
      // the 1→0 and the following peak is never sampled.
      const stopBase = start + 16 * 9;
      if (stopBase + 9 >= n) break;
      const frame: number[] = [0];
      for (let b = 0; b < 9; b++) {
        const base = start + 16 * (b + 1);
        const bit = majority3(at(base + 7), at(base + 8), at(base + 9));
        frame.push(bit);
        const focus = majorityFocus([probed(base + 7), probed(base + 8), probed(base + 9)], vil, vih);
        margins.push(focus.margin);
        marginTimes.push(focus.t);
        mark(base + 7);
        mark(base + 8);
        mark(base + 9);
      }
      if (bits.length === 0) startIndex = Math.round((t0 + start * tick) / result.dt);
      bits.push(...frame);
      i = stopBase + 10;
      h0 = at(i - 3);
      h1 = at(i - 2);
      h2 = at(i - 1);
      continue;
    }
    h0 = h1;
    h1 = h2;
    h2 = v;
    i++;
  }

  const outcome = uartOutcome(req, bits, 16 * baud, startIndex, phase * 100, uart.clockError, baud);
  return {
    outcome,
    bits,
    margins,
    marginTimes,
    gpioTimes: corners.times,
    gpioLevel: corners.levels,
    uartTimes: Float64Array.from(sampleT),
    uartLevel: Float32Array.from(sampleV),
  };
}

function decodeUart(
  req: SimRequest,
  result: SimResult,
  uart: DetectUart,
): {
  outcome: DetectOutcome;
  bits: number[];
  gpioTimes: Float64Array;
  gpioLevel: Float32Array;
  uartTimes: Float64Array;
  uartLevel: Float32Array;
  margins: number[];
  marginTimes: number[];
} {
  const rx = req.transmitter === "controller" ? result.vDev : result.vCtl;
  const hyst = uart.hysteresis !== false;
  const schmitt = uart.schmitt ?? "nominal";
  const custom = { vil: uart.vil, vih: uart.vih };
  const { vil, vih } = resolveSchmitt(uart.midV ?? SIMPLE.midV, hyst, schmitt, custom);
  const dig = gpioDigital(rx, uart.midV ?? SIMPLE.midV, hyst, schmitt, custom);
  const corners = gpioCorners(dig, result.dt);
  if (uart.py32) return decodePy32(req, result, uart, dig, corners, rx, vil, vih);
  const baud = uartRate(uart);
  const os = Math.max(2, uart.oversample | 0);
  const tick = 1 / (os * baud);
  const half = Math.floor(os / 2);
  const want = req.bits.length;
  const bits: number[] = [];
  const margins: number[] = [];
  const marginTimes: number[] = [];
  const sampleT: number[] = [];
  const sampleV: number[] = [];
  const pushMargin = (t: number) => {
    const atI = traceIndex(rx.length, result.dt, t);
    margins.push(sampleMargin(rx[atI] ?? 0, prevState(dig, rx, vih, atI), vil, vih));
    marginTimes.push(t);
  };
  let startIndex = 0;
  let tBusy = 0;

  for (let i = 1; i < dig.length && bits.length < want; i++) {
    if (!(dig[i - 1] === 1 && dig[i] === 0)) continue;
    const tFall = i * result.dt;
    if (tFall < tBusy - 0.25 * tick) continue;
    const tStart = tFall + half * tick;
    if (tStart > result.tEnd) break;
    if (gpioAt(dig, result.dt, tStart) !== 0) continue;
    if (bits.length === 0) startIndex = i;
    const frame: number[] = [0];
    sampleT.push(tStart);
    sampleV.push(0);
    pushMargin(tStart);
    let t = tStart;
    let abort = false;
    for (let k = 0; k < 9; k++) {
      t += os * tick;
      if (t > result.tEnd) {
        abort = true;
        break;
      }
      frame.push(gpioAt(dig, result.dt, t));
      sampleT.push(t);
      sampleV.push(frame[frame.length - 1]!);
      pushMargin(t);
    }
    if (abort || frame.length < 10) break;
    bits.push(...frame);
    // Mid-stop sample. The next start falls ~0.5 bit later; do not push tBusy
    // out to the bit boundary or back-to-back frames skip that edge and lock
    // onto a later data 1→0 (0x55 then fails as “byte 1 d7 got 1”).
    tBusy = t + 2 * tick;
  }

  const outcome = uartOutcome(req, bits, os * baud, startIndex, 50, uart.clockError, baud);
  return {
    outcome,
    bits,
    margins,
    marginTimes,
    gpioTimes: corners.times,
    gpioLevel: corners.levels,
    uartTimes: Float64Array.from(sampleT),
    uartLevel: Float32Array.from(sampleV),
  };
}

/** Per-bit absolute voltage margin for a passing capture. Null when the frame fails. */
export function captureMargins(req: SimRequest, result: SimResult, uart: DetectUart): number[] | null {
  const decoded = decodeUart(req, result, uart);
  if (!decoded.outcome.pass || decoded.margins.length !== req.bits.length) return null;
  return decoded.margins;
}

export interface CaptureSample {
  t: number;
  v: number;
  /** Level the UART stored at this sample. */
  level: 0 | 1;
}

/** Receiver voltage, detected level, and UART samples in a window around the weak bit. */
export interface CaptureWindow {
  t0: number;
  dt: number;
  v: Float32Array;
  /** Detected level at the first stored sample. */
  dig0: 0 | 1;
  /** Times, inside the window, where the detected level changes. */
  edges: number[];
  /** Level the transmitter sent at the start of the window. */
  sent0: 0 | 1;
  /** Times, inside the window, where the sent bit changes. */
  sentEdges: number[];
  samples: CaptureSample[];
  weakT: number;
  vil: number;
  vih: number;
  pass: boolean;
  reason: string;
  /** Smallest per-bit margin when every bit passed. */
  margin: number | null;
  /** Full per-bit margins when the frame passed. */
  margins: number[] | null;
}

/** Voltage around the weakest passing bit, or around the first bit that failed. */
export function captureWindow(req: SimRequest, result: SimResult, uart: DetectUart): CaptureWindow {
  const decoded = decodeUart(req, result, uart);
  const rx = req.transmitter === "controller" ? result.vDev : result.vCtl;
  const hyst = uart.hysteresis !== false;
  const schmitt = uart.schmitt ?? "nominal";
  const custom = { vil: uart.vil, vih: uart.vih };
  const { vil, vih } = resolveSchmitt(uart.midV ?? SIMPLE.midV, hyst, schmitt, custom);
  const dig = gpioDigital(rx, uart.midV ?? SIMPLE.midV, hyst, schmitt, custom);
  const times = decoded.marginTimes;
  const bit = 1 / Math.max(1, uartRate(uart));
  const txBit = 1 / Math.max(1, req.baud);
  let weakT = req.idleBits * txBit;
  if (decoded.outcome.pass && times.length > 0) {
    let index = 0;
    for (let i = 1; i < decoded.margins.length && i < times.length; i++) {
      if (decoded.margins[i]! < decoded.margins[index]!) index = i;
    }
    weakT = times[index]!;
  } else {
    const expected = req.bits;
    const got = decoded.bits;
    let miss = 0;
    if (got.length > 0 && got[0] === 0) {
      miss = got.length;
      const n = Math.min(expected.length, got.length);
      for (let i = 0; i < n; i++) {
        if (got[i] !== expected[i]) {
          miss = i;
          break;
        }
      }
      if (got.length > expected.length) miss = Math.min(miss, expected.length);
    }
    if (miss < times.length) weakT = times[miss]!;
    else if (times.length > 0) weakT = times[times.length - 1]! + (miss - (times.length - 1)) * bit;
  }
  weakT = Math.min(result.tEnd, Math.max(0, weakT));
  const half = 4.5 * bit;
  const t0 = Math.max(0, weakT - half);
  const t1 = Math.min(result.tEnd, Math.max(weakT + half, t0 + bit));
  const i0 = traceIndex(rx.length, result.dt, t0);
  const i1 = traceIndex(rx.length, result.dt, t1);
  const v = rx.slice(i0, i1 + 1);
  const edges: number[] = [];
  const dig0: 0 | 1 = dig[i0] ? 1 : 0;
  for (let i = i0 + 1; i <= i1; i++) {
    if (dig[i] !== dig[i - 1]) edges.push(i * result.dt);
  }
  const sentEdges: number[] = [];
  const sent0: 0 | 1 = bitAt(i0 * result.dt, req) ? 1 : 0;
  let sentLevel = sent0;
  for (let i = i0 + 1; i <= i1; i++) {
    const level: 0 | 1 = bitAt(i * result.dt, req) ? 1 : 0;
    if (level !== sentLevel) {
      sentEdges.push(i * result.dt);
      sentLevel = level;
    }
  }
  const samples: CaptureSample[] = [];
  for (let i = 0; i < decoded.uartTimes.length; i++) {
    const t = decoded.uartTimes[i]!;
    if (t < t0 - 1e-12 || t > t1 + 1e-12) continue;
    const at = traceIndex(rx.length, result.dt, t);
    samples.push({ t, v: rx[at] ?? 0, level: decoded.uartLevel[i] ? 1 : 0 });
  }
  const pass = decoded.outcome.pass && decoded.margins.length === req.bits.length;
  let margin: number | null = null;
  if (pass) {
    margin = Infinity;
    for (const value of decoded.margins) margin = Math.min(margin, value);
  }
  return {
    t0: i0 * result.dt,
    dt: result.dt,
    v,
    dig0,
    edges,
    sent0,
    sentEdges,
    samples,
    weakT,
    vil,
    vih,
    pass,
    reason: decoded.outcome.reason,
    margin,
    margins: pass ? decoded.margins : null,
  };
}


export function runSimpleDetector(req: SimRequest, result: SimResult, uart: DetectUart): DetectOutcome {
  return decodeUart(req, result, uart).outcome;
}

export function detectUart(
  req: SimRequest,
  result: SimResult,
  uart: DetectUart,
): { outcome: DetectOutcome; overlay: DetectOverlay } {
  const simple = decodeUart(req, result, uart);
  return {
    outcome: simple.outcome,
    overlay: {
      gpioTimes: simple.gpioTimes,
      gpioLevel: simple.gpioLevel,
      uartTimes: simple.uartTimes,
      uartLevel: simple.uartLevel,
      uartBits: simple.bits,
      uartBitT: 1 / uartRate(uart),
      uartMidV: uart.midV,
      uartVil: gpioVilLine(uart.midV, uart.hysteresis !== false, uart.schmitt ?? "nominal", { vil: uart.vil, vih: uart.vih }),
      uartVih: gpioVihLine(uart.midV, uart.hysteresis !== false, uart.schmitt ?? "nominal", { vil: uart.vil, vih: uart.vih }),
    },
  };
}

export function cloneRequestForCase(base: SimRequest, detectCase: DetectCase): SimRequest {
  const { vLow: _drawn, vSupplyOff: _supply, ...rest } = base;
  return {
    ...rest,
    bits: encode8N1(detectCase.bits),
    startDischarged: false,
    skipSpatial: true,
    idleBits: Math.max(base.idleBits, 2),
    tailBits: Math.max(base.tailBits, 3),
    cable: { ...base.cable },
    circuit: { ...base.circuit },
  };
}
