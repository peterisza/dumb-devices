import type { DetectOverlay } from "../sim/detect";
import { bitAt, tapDriveVoltage } from "../sim/params";
import type { SimRequest, SimResult } from "../sim/types";
import { fitCanvas, fmtTime, fmtV, sample, voltageRange } from "./draw";

export type ScopeTraceId = "ctl" | "dev" | "ideal" | "tap" | "gpio";

export interface ScopeVisible {
  ctl: boolean;
  dev: boolean;
  ideal: boolean;
  tap: boolean;
  gpio: boolean;
}

export const defaultScopeVisible = (): ScopeVisible => ({
  ctl: true,
  dev: true,
  ideal: true,
  tap: true,
  gpio: true,
});

export interface ScopeHover {
  t: number;
  vCtl: number;
  vDev: number;
  vIdeal: number;
  vTap: number;
}

function idealVoltage(req: SimRequest, t: number): number {
  return bitAt(t, req) === 0 ? 0 : req.circuit.vSupply;
}

function tapDriveCorners(req: SimRequest, tEnd: number): { t: number; v: number }[] {
  const v0 = tapDriveVoltage(0, req);
  if (!req.tapDrive || req.tapCount <= 0 || !(req.tapHz > 0) || req.tapVhi === req.tapVlo) {
    return [
      { t: 0, v: v0 },
      { t: tEnd, v: v0 },
    ];
  }
  const period = 1 / req.tapHz;
  const duty = Math.min(1, Math.max(0, req.tapDuty));
  const pts: { t: number; v: number }[] = [{ t: 0, v: v0 }];
  const add = (t: number, v: number) => {
    const last = pts[pts.length - 1]!;
    if (t <= last.t + 1e-15) return;
    if (last.v !== v) pts.push({ t, v: last.v });
    pts.push({ t, v });
  };
  for (let k = 0; k * period <= tEnd + period; k++) {
    add(k * period, req.tapVhi);
    add(k * period + duty * period, req.tapVlo);
  }
  add(tEnd, tapDriveVoltage(tEnd, req));
  return pts;
}

function idealCorners(req: SimRequest, tEnd: number): { t: number; v: number }[] {
  const bitT = 1 / req.baud;
  const duty = Math.min(1, Math.max(0, req.dutyCycle));
  const times = [0, tEnd];
  const tData = req.idleBits * bitT;
  times.push(tData);
  for (let i = 0; i < req.bits.length; i++) {
    const tBit = tData + i * bitT;
    times.push(tBit, tBit + bitT);
    if (req.bits[i] === 0 && duty > 0 && duty < 1) times.push(tBit + duty * bitT);
  }
  times.sort((a, b) => a - b);
  const pts: { t: number; v: number }[] = [];
  for (const t of times) {
    const v = idealVoltage(req, t);
    const last = pts[pts.length - 1];
    if (!last) {
      pts.push({ t, v });
      continue;
    }
    if (Math.abs(last.t - t) < 1e-15 && last.v === v) continue;
    if (last.v !== v) pts.push({ t, v: last.v });
    pts.push({ t, v });
  }
  return pts;
}

export function drawScope(
  canvas: HTMLCanvasElement,
  req: SimRequest,
  result: SimResult | null,
  playhead: number,
  hoverT: number | null,
  overlay: DetectOverlay | null = null,
  visible: ScopeVisible = defaultScopeVisible(),
): ScopeHover | null {
  const ctx = fitCanvas(canvas);
  const w = canvas.getBoundingClientRect().width;
  const h = canvas.getBoundingClientRect().height;
  ctx.clearRect(0, 0, w, h);

  const pad = { l: 46, r: 16, t: 12, b: 28 };
  const x0 = pad.l;
  const y0 = pad.t;
  const x1 = w - pad.r;
  const y1 = h - pad.b;
  const tEnd = result?.tEnd ?? (req.idleBits + req.bits.length + req.tailBits) / req.baud;
  const { vmin, vmax } = voltageRange(req, result);
  const xOf = (t: number) => x0 + (t / tEnd) * (x1 - x0);
  const yOf = (v: number) => y1 - ((v - vmin) / (vmax - vmin)) * (y1 - y0);

  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, w, h);

  ctx.strokeStyle = "#e6eaee";
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let v = 0; v <= vmax; v += 6) {
    const y = yOf(v);
    ctx.moveTo(x0, y);
    ctx.lineTo(x1, y);
  }
  const bitT = 1 / req.baud;
  for (let t = 0; t <= tEnd + 1e-12; t += bitT) {
    ctx.moveTo(xOf(t), y0);
    ctx.lineTo(xOf(t), y1);
  }
  ctx.stroke();

  ctx.setLineDash([4, 4]);
  ctx.strokeStyle = "#6a9a6a";
  ctx.beginPath();
  ctx.moveTo(x0, yOf(15));
  ctx.lineTo(x1, yOf(15));
  ctx.stroke();
  ctx.strokeStyle = "#c08080";
  ctx.beginPath();
  ctx.moveTo(x0, yOf(5));
  ctx.lineTo(x1, yOf(5));
  ctx.stroke();
  if (req.tvs) {
    ctx.strokeStyle = "#b080b0";
    ctx.beginPath();
    ctx.moveTo(x0, yOf(req.circuit.tvsVbr));
    ctx.lineTo(x1, yOf(req.circuit.tvsVbr));
    ctx.stroke();
  }
  ctx.setLineDash([]);

  ctx.fillStyle = "#5c6b78";
  ctx.font = "11px ui-monospace, SFMono-Regular, Menlo, monospace";
  ctx.textAlign = "right";
  const ticks = [0, 5, 15, req.circuit.vSupply];
  if (req.tvs) ticks.push(Math.round(req.circuit.tvsVbr));
  for (const v of ticks) ctx.fillText(`${v}`, x0 - 6, yOf(v) + 3);
  ctx.textAlign = "center";
  ctx.fillText("0", xOf(0), h - 8);
  ctx.fillText(fmtTime(tEnd), xOf(tEnd), h - 8);
  ctx.textAlign = "left";
  ctx.fillText(req.tvs ? "IEC 5 / 15 V · SMBJ26CA Vbr" : "IEC 5 / 15 V", x0 + 6, y0 + 12);

  const ideal = idealCorners(req, tEnd);
  if (visible.ideal && ideal.length > 1) {
    ctx.beginPath();
    ctx.setLineDash([5, 4]);
    ctx.strokeStyle = "#7d8a94";
    ctx.lineWidth = 1.2;
    ctx.globalAlpha = 0.85;
    for (let i = 0; i < ideal.length; i++) {
      const p = ideal[i]!;
      const x = xOf(p.t);
      const y = yOf(p.v);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
    ctx.globalAlpha = 1;
    ctx.setLineDash([]);
  }

  if (overlay?.uartVil != null && overlay.uartVih != null) {
    ctx.setLineDash([2, 4]);
    ctx.strokeStyle = "#7b5ea7";
    ctx.globalAlpha = 0.55;
    ctx.beginPath();
    ctx.moveTo(x0, yOf(overlay.uartVil));
    ctx.lineTo(x1, yOf(overlay.uartVil));
    ctx.moveTo(x0, yOf(overlay.uartVih));
    ctx.lineTo(x1, yOf(overlay.uartVih));
    ctx.stroke();
    ctx.globalAlpha = 1;
    ctx.setLineDash([]);
  }

  const tapWave = tapDriveCorners(req, tEnd);
  if (visible.tap && req.tapDrive && req.tapCount > 0 && tapWave.length > 1) {
    ctx.beginPath();
    ctx.setLineDash([3, 3]);
    ctx.strokeStyle = "#b45309";
    ctx.lineWidth = 1.3;
    ctx.globalAlpha = 0.9;
    for (let i = 0; i < tapWave.length; i++) {
      const p = tapWave[i]!;
      const x = xOf(p.t);
      const y = yOf(p.v);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
    ctx.globalAlpha = 1;
    ctx.setLineDash([]);
  }

  if (result && result.n > 1) {
    const drawTrace = (arr: Float32Array, color: string) => {
      ctx.beginPath();
      ctx.strokeStyle = color;
      ctx.lineWidth = 1.6;
      for (let i = 0; i < result.n; i++) {
        const t = i * result.dt;
        const x = xOf(t);
        const y = yOf(arr[i]!);
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
    };
    if (visible.ctl) drawTrace(result.vCtl, "#5eb0e8");
    if (visible.dev) drawTrace(result.vDev, "#e2a35a");
  }

  if (visible.gpio && overlay?.gpioTimes && overlay.gpioTimes.length > 1 && overlay.gpioLevel) {
    const vs = req.circuit.vSupply;
    ctx.beginPath();
    ctx.strokeStyle = "#7b5ea7";
    ctx.lineWidth = 1.4;
    for (let i = 0; i < overlay.gpioTimes.length; i++) {
      const x = xOf(overlay.gpioTimes[i]!);
      const y = yOf(overlay.gpioLevel[i]! * vs);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
    if (overlay.uartTimes && overlay.uartLevel) {
      ctx.fillStyle = "#7b5ea7";
      for (let i = 0; i < overlay.uartTimes.length; i++) {
        const t = overlay.uartTimes[i]!;
        if (t > tEnd) break;
        ctx.beginPath();
        ctx.arc(xOf(t), yOf(overlay.uartLevel[i]! * vs), 2.4, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }

  ctx.strokeStyle = "#334155";
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(xOf(playhead), y0);
  ctx.lineTo(xOf(playhead), y1);
  ctx.stroke();

  let hover: ScopeHover | null = null;
  if (hoverT !== null && result && result.n > 1) {
    const t = Math.min(tEnd, Math.max(0, hoverT));
    const idx = t / result.dt;
    hover = {
      t,
      vCtl: sample(result.vCtl, idx),
      vDev: sample(result.vDev, idx),
      vIdeal: idealVoltage(req, t),
      vTap: tapDriveVoltage(t, req),
    };
    ctx.strokeStyle = "#6a7884";
    ctx.beginPath();
    ctx.moveTo(xOf(t), y0);
    ctx.lineTo(xOf(t), y1);
    ctx.stroke();
    if (visible.ctl) {
      ctx.fillStyle = "#5eb0e8";
      ctx.beginPath();
      ctx.arc(xOf(t), yOf(hover.vCtl), 3.2, 0, Math.PI * 2);
      ctx.fill();
    }
    if (visible.dev) {
      ctx.fillStyle = "#e2a35a";
      ctx.beginPath();
      ctx.arc(xOf(t), yOf(hover.vDev), 3.2, 0, Math.PI * 2);
      ctx.fill();
    }
    if (visible.ideal) {
      ctx.fillStyle = "#7d8a94";
      ctx.beginPath();
      ctx.arc(xOf(t), yOf(hover.vIdeal), 2.6, 0, Math.PI * 2);
      ctx.fill();
    }
    if (visible.tap && req.tapDrive && req.tapCount > 0) {
      ctx.fillStyle = "#b45309";
      ctx.beginPath();
      ctx.arc(xOf(t), yOf(hover.vTap), 2.6, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  return hover;
}

export function timeFromPointer(canvas: HTMLCanvasElement, clientX: number, tEnd: number): number {
  const rect = canvas.getBoundingClientRect();
  const padL = 46;
  const padR = 16;
  const x0 = padL;
  const x1 = rect.width - padR;
  const u = (clientX - rect.left - x0) / (x1 - x0);
  return Math.min(tEnd, Math.max(0, u * tEnd));
}

export function hoverText(
  h: ScopeHover,
  visible: ScopeVisible = defaultScopeVisible(),
  rxEnd?: "controller" | "device",
): string {
  const parts = [fmtTime(h.t)];
  if (visible.ctl) parts.push(`${rxEnd === "controller" ? "controller RX" : "controller"} ${fmtV(h.vCtl)}`);
  if (visible.dev) parts.push(`${rxEnd === "device" ? "device RX" : "device"} ${fmtV(h.vDev)}`);
  if (visible.ideal) parts.push(`ideal ${fmtV(h.vIdeal)}`);
  if (visible.tap && h.vTap !== undefined) parts.push(`tap drive ${fmtV(h.vTap)}`);
  return parts.join("   ");
}
