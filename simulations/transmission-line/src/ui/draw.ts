export function fmtTime(s: number): string {
  const us = s * 1e6;
  if (Math.abs(us) < 1000) return `${us.toFixed(1)} µs`;
  return `${(s * 1e3).toFixed(2)} ms`;
}

export function fmtV(v: number): string {
  return `${v.toFixed(2)} V`;
}

export function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

export function sample(arr: Float32Array, i: number): number {
  if (arr.length === 0) return 0;
  const x = Math.min(arr.length - 1, Math.max(0, i));
  const i0 = Math.floor(x);
  const i1 = Math.min(arr.length - 1, i0 + 1);
  return lerp(arr[i0]!, arr[i1]!, x - i0);
}

export function fitCanvas(canvas: HTMLCanvasElement): CanvasRenderingContext2D {
  const dpr = Math.max(1, window.devicePixelRatio || 1);
  const rect = canvas.getBoundingClientRect();
  const w = Math.max(1, Math.round(rect.width * dpr));
  const h = Math.max(1, Math.round(rect.height * dpr));
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w;
    canvas.height = h;
  }
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("canvas");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return ctx;
}

export function voltageRgb(v: number, vmax: number): [number, number, number] {
  const t = Math.min(1, Math.max(0, v / vmax));
  const r = Math.round(11 + t * 220 + Math.max(0, t - 0.55) * 80);
  const g = Math.round(18 + t * 140 + (t > 0.5 ? (t - 0.5) * 80 : 0));
  const b = Math.round(32 + (1 - t) * 40 + t * 20 - Math.max(0, t - 0.7) * 90);
  return [Math.min(255, r), Math.min(255, g), Math.max(0, b)];
}

export function voltageRange(
  req: { circuit: { vSupply: number; tvsVbr: number }; tvs?: boolean },
  result: { n: number; vCtl: Float32Array; vDev: Float32Array } | null,
): { vmin: number; vmax: number } {
  let vmax = req.tvs ? Math.max(req.circuit.vSupply, req.circuit.tvsVbr) : req.circuit.vSupply;
  let vmin = -1;
  if (result) {
    for (let i = 0; i < result.n; i++) {
      const a = result.vCtl[i]!;
      const b = result.vDev[i]!;
      if (a > vmax) vmax = a;
      if (b > vmax) vmax = b;
      if (a < vmin) vmin = a;
      if (b < vmin) vmin = b;
    }
  }
  return { vmin: Math.min(-1, vmin - 0.3), vmax: vmax + 1.5 };
}
