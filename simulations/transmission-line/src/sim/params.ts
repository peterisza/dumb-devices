import { defaultEdge } from "./edge";
import type { CableParams, CircuitParams, DerivedCable, SimMode, SimRequest } from "./types";

export type CablePresetId = "pvc-1.5" | "pvc-0.75" | "pvc-2.5" | "pe-0.75";

export interface CablePreset {
  id: CablePresetId;
  label: string;
  rPerM: number;
  lPerM: number;
  cPerM: number;
  gPerM: number;
  tanDelta: number;
}

/**
 * Loop R = 2 × IEC 60228 class 1 (solid) at 20 °C.
 * L/C from 3-core trefoil geometry; C includes the 24 V core as an AC return.
 * PE uses εr ≈ 2.3 vs PVC εr_eff ≈ 4, so lower C, higher Z0 and velocity.
 * tanδ: PVC ~0.03 (damps HF reflections), PE is nearly lossless.
 */
export const cablePresets: CablePreset[] = [
  { id: "pvc-1.5", label: "3×1.5 mm² PVC", rPerM: 0.0242, lPerM: 0.70e-6, cPerM: 100e-12, gPerM: 1e-9, tanDelta: 0.03 },
  { id: "pvc-0.75", label: "3×0.75 mm² PVC", rPerM: 0.0490, lPerM: 0.73e-6, cPerM: 90e-12, gPerM: 1e-9, tanDelta: 0.03 },
  { id: "pvc-2.5", label: "3×2.5 mm² PVC", rPerM: 0.01482, lPerM: 0.66e-6, cPerM: 115e-12, gPerM: 1e-9, tanDelta: 0.03 },
  { id: "pe-0.75", label: "3×0.75 mm² PE", rPerM: 0.0490, lPerM: 0.73e-6, cPerM: 55e-12, gPerM: 3e-10, tanDelta: 0.0004 },
];

export function cableFromPreset(id: CablePresetId, length: number): CableParams {
  const p = cablePresets.find((x) => x.id === id) ?? cablePresets[0]!;
  return {
    length,
    rPerM: p.rPerM,
    lPerM: p.lPerM,
    cPerM: p.cPerM,
    gPerM: p.gPerM,
    tanDelta: p.tanDelta,
  };
}

export function matchCablePreset(cable: CableParams): CablePresetId | "custom" {
  for (const p of cablePresets) {
    if (
      relClose(cable.rPerM, p.rPerM) &&
      relClose(cable.lPerM, p.lPerM) &&
      relClose(cable.cPerM, p.cPerM)
    ) {
      return p.id;
    }
  }
  return "custom";
}

function relClose(a: number, b: number): boolean {
  const scale = Math.max(Math.abs(b), 1e-18);
  return Math.abs(a - b) / scale < 0.02;
}

/** 3×1.5 mm² PVC (NYM-style): loop R of DATA+0 V, C includes coupling to the 24 V core. */
export const defaultCable = (): CableParams => cableFromPreset("pvc-1.5", 1000);

export const defaultCircuit = (): CircuitParams => ({
  vSupply: 24,
  iLimit: 0.0192,
  rOn: 1.5,
  iPullDown: 0.055,
  rSeries: 50,
  rPtc: 15,
  rIn: 100_000,
  cPin: 40e-12,
  limDropout: 1.8,
  /** 0: the feedback limiter holds current. A bare transistor would be about 0.01. */
  limLambda: 0,
  limTau: 0.8e-6,
  limCout: 100e-12,
  rPullUp: 500,
  rg: 220,
  cgs: 180e-12,
  cgd: 20e-12,
  coss: 35e-12,
  vth: 1.5,
  vDrive: 5,
  fetLambda: 0.02,
  nVt: 0.035,
  isD: 2e-9,
  tvsVrwm: 26,
  tvsVbr: 30.4,
  tvsIbr: 1e-3,
  tvsIr: 1e-6,
  tvsNvt: 1.22,
  tvsCj0: 280e-12,
  tvsVj: 0.8,
  tvsM: 0.4,
});

/** Corner for dielectric loss (HF G, DC is a Debye high-pass so it does not load the limiter). */
export const dielTau = 5e-6;

export function acLossGperM(cable: CableParams): number {
  return 2 * Math.PI * 2e5 * cable.cPerM * Math.max(0, cable.tanDelta);
}

export function derivedCable(cable: CableParams, circuit: CircuitParams): DerivedCable {
  const z0 = Math.sqrt(cable.lPerM / cable.cPerM);
  const velocity = 1 / Math.sqrt(cable.lPerM * cable.cPerM);
  return {
    z0,
    velocity,
    delay: cable.length / velocity,
    rLoop: cable.rPerM * cable.length,
    cTotal: cable.cPerM * cable.length,
    tCharge: (cable.cPerM * cable.length * circuit.vSupply) / circuit.iLimit,
    vStep: circuit.iLimit * z0,
  };
}

export function parseBits(text: string): number[] {
  const bits: number[] = [];
  for (const ch of text) {
    if (ch === "0") bits.push(0);
    else if (ch === "1") bits.push(1);
  }
  return bits.length > 0 ? bits : [0, 1, 0, 0, 1, 1, 0, 1];
}

/** Spatial cells: ~3.1 m at 1000 m / 320, floored so short cables stay fast. */
export function segmentCount(length: number): number {
  const n = Math.round((Math.max(10, length) / 1000) * 320);
  return Math.min(320, Math.max(40, n));
}

/**
 * Sweep grid. Simple RC only needs the far-end envelope, so it stays coarse.
 * Reflections bounce is the UART-5 V failure mode at short length — use the
 * same density as the detection test, capped so 5 km stays practical.
 */
export function sweepSegmentCount(length: number, mode: SimMode = "simple"): number {
  if (mode === "reflections") return Math.min(80, segmentCount(length));
  return Math.min(40, Math.max(20, Math.round(Math.max(10, length) / 50)));
}

export function defaultRequest(): SimRequest {
  const length = 1000;
  return {
    mode: "simple",
    pdMode: "quick",
    edge: defaultEdge(),
    discharge22k: true,
    transmitter: "controller",
    bits: parseBits("0100110101"),
    baud: 10_000,
    controllerPos: 0,
    devicePos: 1000,
    cable: defaultCable(),
    circuit: defaultCircuit(),
    idleBits: 1,
    tailBits: 4,
    dutyCycle: 1,
    startDischarged: false,
    segments: segmentCount(length),
    noiseRms: 0.25,
    tapCount: BUS_TAPS.count,
    tapR: BUS_TAPS.rPull,
    tapVhi: BUS_TAPS.vHi,
    tapVlo: BUS_TAPS.vLo,
    tapHz: BUS_TAPS.hz,
    tapDuty: BUS_TAPS.duty,
    tapDrive: false,
    rxFilter: true,
    rxFilterC: RX_FILTER_C_F,
    bodyDiode: false,
    tvs: false,
    vLowMin: -2.6,
    vLowMax: 3,
    vSupplyOffMin: -4,
    vSupplyOffMax: 0,
    ctlNearSupply: false,
    scanStartM: 1000,
  };
}

/** Minimum, middle, and maximum of an offset range. Middle is the average of the two ends. */
export function offsetLevels(min: number, max: number): { min: number; mid: number; max: number } {
  const lo = Math.min(min, max);
  const hi = Math.max(min, max);
  return { min: lo, mid: (lo + hi) / 2, max: hi };
}

export type OffsetCorner = "min" | "mid" | "max";

export interface OffsetPair {
  gnd: OffsetCorner;
  supply: OffsetCorner;
}

/**
 * Ground offset and rail offset, each minimum, middle, or maximum.
 * With the controller away from the supply, ground minimum with rail maximum,
 * and ground maximum with rail minimum, are not used (seven pairs).
 * With the controller near the supply, only four pairs are real:
 * ground middle or maximum with rail maximum, and ground minimum or middle with rail middle.
 */
export function offsetPairs(ctlNearSupply = false): OffsetPair[] {
  if (ctlNearSupply) {
    return [
      { gnd: "mid", supply: "max" },
      { gnd: "max", supply: "max" },
      { gnd: "min", supply: "mid" },
      { gnd: "mid", supply: "mid" },
    ];
  }
  const corners: OffsetCorner[] = ["min", "mid", "max"];
  const out: OffsetPair[] = [];
  for (const gnd of corners) {
    for (const supply of corners) {
      if (gnd === "min" && supply === "max") continue;
      if (gnd === "max" && supply === "min") continue;
      out.push({ gnd, supply });
    }
  }
  return out;
}

function offsetCorner(v: number, levels: { min: number; mid: number; max: number }): OffsetCorner | null {
  if (levels.min === levels.max) return null;
  if (v === levels.min) return "min";
  if (v === levels.mid) return "mid";
  if (v === levels.max) return "max";
  return null;
}

/** One allowed pair for this placement. Pinned values are kept; an unpinned side is chosen to match. */
export function pickOffsetPair(req: SimRequest): { vLow: number; vSupplyOff: number } {
  const gnd = offsetLevels(req.vLowMin ?? 0, req.vLowMax ?? 0);
  const rail = offsetLevels(req.vSupplyOffMin ?? 0, req.vSupplyOffMax ?? 0);
  const gndPinned = typeof req.vLow === "number" && Number.isFinite(req.vLow);
  const railPinned = typeof req.vSupplyOff === "number" && Number.isFinite(req.vSupplyOff);
  if (gndPinned && railPinned) return { vLow: req.vLow!, vSupplyOff: req.vSupplyOff! };

  const allowed = offsetPairs(req.ctlNearSupply);
  let choices = allowed;
  if (gndPinned) {
    const corner = offsetCorner(req.vLow!, gnd);
    if (corner) choices = choices.filter((p) => p.gnd === corner);
  }
  if (railPinned) {
    const corner = offsetCorner(req.vSupplyOff!, rail);
    if (corner) choices = choices.filter((p) => p.supply === corner);
  }
  if (choices.length === 0) choices = allowed;
  const pick = choices[Math.floor(Math.random() * choices.length)]!;
  return {
    vLow: gndPinned ? req.vLow! : gnd[pick.gnd],
    vSupplyOff: railPinned ? req.vSupplyOff! : rail[pick.supply],
  };
}

/** D6 corners drawn for a capture. Fast / Typical / Slow. */
export const SLEW_CORNER_VTH = [
  { name: "Fast", vth: 0.9 },
  { name: "Typical", vth: 1.5 },
  { name: "Slow", vth: 2 },
] as const;

/** PTC values drawn for a capture, in ohms. */
export const PTC_DRAW_OHMS = [3.8, 30, 50] as const;

export function slewCornerName(vth: number): string {
  const hit = SLEW_CORNER_VTH.find((c) => Math.abs(c.vth - vth) < 0.05);
  return hit ? hit.name : `${vth.toFixed(2)} V`;
}

/** Inclusive bus-tap counts drawn for a capture. */
export const TAP_DRAW_MIN = 2;
export const TAP_DRAW_MAX = 30;

/** Current-limit pull-down currents drawn for a capture, in amperes. */
export const PD_DRAW_AMPS = [0.055, 0.085] as const;

/** Pull-up currents drawn for a capture, in amperes. */
export const PU_DRAW_AMPS = [0.018, 0.023] as const;

/** 55 or 85 mA in current-limit mode. Quick mode and a pin keep the request value. */
export function pickPullDown(req: SimRequest): number {
  if (req.pdMode !== "limit" || req.pinIpd) return req.circuit.iPullDown;
  return PD_DRAW_AMPS[Math.floor(Math.random() * PD_DRAW_AMPS.length)]!;
}

/** 18 or 23 mA. A pin keeps the request current. */
export function pickPullUp(req: SimRequest): number {
  if (req.pinIpu) return req.circuit.iLimit;
  return PU_DRAW_AMPS[Math.floor(Math.random() * PU_DRAW_AMPS.length)]!;
}

/** A whole number from 2 to 30. A pin keeps the request count. */
export function pickTapCount(req: SimRequest): number {
  if (req.pinTapCount) return Math.max(0, Math.floor(req.tapCount));
  const span = TAP_DRAW_MAX - TAP_DRAW_MIN + 1;
  return TAP_DRAW_MIN + Math.floor(Math.random() * span);
}

/** Fast, Typical, or Slow, and 3.8, 30, or 50 Ω. A pin keeps the request value. */
export function pickSlewDraw(req: SimRequest): { vth: number; rPtc: number } {
  const corner = SLEW_CORNER_VTH[Math.floor(Math.random() * SLEW_CORNER_VTH.length)]!;
  const rPtc = PTC_DRAW_OHMS[Math.floor(Math.random() * PTC_DRAW_OHMS.length)]!;
  return {
    vth: req.pinVth ? req.circuit.vth : corner.vth,
    rPtc: req.pinRptc ? req.circuit.rPtc : rPtc,
  };
}

export function pickPullDownV(req: SimRequest): number {
  if (typeof req.vLow === "number" && Number.isFinite(req.vLow)) return req.vLow;
  return pickOffsetPair(req).vLow;
}

export function bitAt(t: number, req: SimRequest): number {
  const bitTime = 1 / req.baud;
  const t0 = req.idleBits * bitTime;
  if (t < t0) return 1;
  const i = Math.floor((t - t0) / bitTime);
  if (i < 0 || i >= req.bits.length) return 1;
  const bit = req.bits[i]!;
  if (bit !== 0) return 1;
  const duty = Math.min(1, Math.max(0, req.dutyCycle ?? 1));
  if (duty >= 1) return 0;
  const frac = (t - t0) / bitTime - i;
  return frac < duty ? 0 : 1;
}

export function simDuration(req: SimRequest): number {
  const bitTime = 1 / req.baud;
  return (req.idleBits + req.bits.length + req.tailBits) * bitTime;
}

export function clampPos(x: number, length: number): number {
  if (!Number.isFinite(x)) return 0;
  return Math.min(length, Math.max(0, x));
}

export function nodeIndex(pos: number, length: number, nSeg: number): number {
  const x = clampPos(pos, length);
  return Math.round((x / length) * nSeg);
}

/** 150 kΩ + 39 kΩ on every tap except the one nearest the cable start, which is 120 kΩ + 51 kΩ. */
export const BUS_TAPS = {
  count: 5,
  rPull: 189_000,
  vHi: 1,
  vLo: 0,
  hz: 2000,
  duty: 0.5,
};

/** Voltage at the bottom of every tap resistor. Off → 0 V. Hz ≤ 0 holds Vlo (DC). High interval is first (1 0 1 0). */
export function tapDriveVoltage(t: number, req: SimRequest): number {
  if (!req.tapDrive) return 0;
  const lo = req.tapVlo;
  const hi = req.tapVhi;
  const hz = req.tapHz;
  if (!(hz > 0) || hi === lo) return lo;
  const duty = Math.min(1, Math.max(0, req.tapDuty));
  if (duty <= 0) return lo;
  if (duty >= 1) return hi;
  const period = 1 / hz;
  let phase = t / period;
  phase -= Math.floor(phase);
  if (phase < 0) phase += 1;
  return phase < duty ? hi : lo;
}

export function tapPositions(length: number, count: number): number[] {
  const n = Math.max(0, Math.floor(count));
  if (n <= 0 || length <= 0) return [];
  const out: number[] = [];
  for (let k = 1; k <= n; k++) out.push((k / (n + 1)) * length);
  return out;
}

/** 120 kΩ + 51 kΩ, the DC load of the newer RX divider. One tap uses this. */
export const TAP_ALT_OHM = 171_000;

/** Top and bottom of the RX divider. The pin sits at their junction. */
export const RX_R_TOP = 120_000;
export const RX_R_BOT = 51_000;
/** Default capacitance across the RX pin. */
export const RX_FILTER_C_F = 220e-12;

/** 120 kΩ || 51 kΩ. The pin capacitor sees this resistance. */
export function rxTheveninOhm(): number {
  return (RX_R_TOP * RX_R_BOT) / (RX_R_TOP + RX_R_BOT);
}

/** DC pin voltage divided by the bus voltage. */
export function rxPinGain(): number {
  return RX_R_BOT / (RX_R_TOP + RX_R_BOT);
}

/**
 * Backward-Euler companion of bus — 120 kΩ — pin — 51 kΩ to 0 V, with C across the pin.
 * `g` adds to the bus-node conductance. `iIn` is history current into the bus node.
 */
export function rxFilterStamp(vPin: number, dt: number, c: number): { g: number; iIn: number } {
  const g1 = 1 / RX_R_TOP;
  const g2 = 1 / RX_R_BOT;
  const gc = c > 0 ? c / dt : 0;
  const den = gc + g1 + g2;
  return { g: (g1 * (gc + g2)) / den, iIn: (g1 * gc * vPin) / den };
}

/** Next pin voltage after one backward-Euler step, given the new bus voltage. */
export function rxPinNext(vPin: number, vBus: number, dt: number, c: number): number {
  const g1 = 1 / RX_R_TOP;
  const g2 = 1 / RX_R_BOT;
  const gc = c > 0 ? c / dt : 0;
  return (gc * vPin + g1 * vBus) / (gc + g1 + g2);
}

/** Parallel resistance of `count` taps: the first is 171 kΩ, the rest are `rPull`. */
export function tapParallelOhm(count: number, rPull: number): number {
  const n = Math.max(0, Math.round(count));
  if (n <= 0 || !(rPull > 0)) return Infinity;
  const g = 1 / TAP_ALT_OHM + (n > 1 ? (n - 1) / rPull : 0);
  return 1 / g;
}

export function stampTapPulldowns(
  G: Float64Array,
  length: number,
  nSeg: number,
  count: number,
  rPull: number,
): void {
  if (!(rPull > 0)) return;
  const positions = tapPositions(length, count);
  for (let k = 0; k < positions.length; k++) {
    const r = k === 0 ? TAP_ALT_OHM : rPull;
    G[nodeIndex(positions[k]!, length, nSeg)]! += 1 / r;
  }
}
