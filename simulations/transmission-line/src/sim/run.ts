import { mulberry32 } from "./detect";
import { pullUpLimit } from "./edge";
import { pickOffsetPair, pickTapCount } from "./params";
import { simulateReflections } from "./reflections";
import { simulateSimple } from "./simple";
import type { ProgressFn, SimRequest, SimResult } from "./types";

/** Restarted at the beginning of every simulation, so the noise trace repeats. */
export const NOISE_SEED = 0x4e6f6973;

function gaussFrom(rng: () => number): number {
  const u = Math.max(1e-12, rng());
  const v = rng();
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
}

function addOutputNoise(result: SimResult, rms: number): void {
  if (!(rms > 0)) return;
  const rng = mulberry32(NOISE_SEED);
  const kick = (series: Float32Array) => {
    for (let i = 0; i < series.length; i++) series[i]! += gaussFrom(rng) * rms;
  };
  kick(result.vCtl);
  kick(result.vDev);
  kick(result.frames);
}

export function simulate(req: SimRequest, onProgress?: ProgressFn): SimResult {
  const drawn = pickOffsetPair(req);
  const tapCount = pickTapCount(req);
  const vLow = drawn.vLow;
  const vSupplyOff = drawn.vSupplyOff;
  const vSupply = req.circuit.vSupply + vSupplyOff;
  const edge = { ...req.edge, iLimit25: req.pinIpu ? req.circuit.iLimit : req.edge.iLimit25 };
  const iLimit = pullUpLimit(edge);
  const runReq = {
    ...req,
    tapCount,
    vLow,
    vSupplyOff,
    edge,
    circuit: { ...req.circuit, vSupply, vth: edge.vth25, iLimit },
  };
  const result = runReq.mode === "simple" ? simulateSimple(runReq, onProgress) : simulateReflections(runReq, onProgress);
  result.vLow = vLow;
  result.vSupplyOff = vSupplyOff;
  result.vSupply = vSupply;
  result.vth = edge.vth25;
  result.rPtc = req.circuit.rPtc;
  result.tapCount = tapCount;
  result.iPullDown = req.circuit.iPullDown;
  result.iLimit = iLimit;
  addOutputNoise(result, req.noiseRms ?? 0);
  return result;
}
