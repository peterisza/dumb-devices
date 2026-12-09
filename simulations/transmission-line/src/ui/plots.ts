import type { SimRequest, SimResult } from "../sim/types";
import { fitCanvas, fmtV, voltageRange, voltageRgb } from "./draw";

let heatCache: { frames: Float32Array; vmax: number; canvas: HTMLCanvasElement } | null = null;

function heatmapBitmap(result: SimResult, vmax: number): HTMLCanvasElement {
  if (heatCache && heatCache.frames === result.frames && heatCache.vmax === vmax) return heatCache.canvas;
  const imgW = result.nx;
  const imgH = result.nFrames;
  const canvas = document.createElement("canvas");
  canvas.width = imgW;
  canvas.height = imgH;
  const ctx = canvas.getContext("2d");
  if (!ctx) return canvas;
  const img = ctx.createImageData(imgW, imgH);
  for (let j = 0; j < imgH; j++) {
    for (let i = 0; i < imgW; i++) {
      const v = result.frames[j * imgW + i]!;
      const [r, g, b] = voltageRgb(v, vmax);
      const p = (j * imgW + i) * 4;
      img.data[p] = r;
      img.data[p + 1] = g;
      img.data[p + 2] = b;
      img.data[p + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  heatCache = { frames: result.frames, vmax, canvas };
  return canvas;
}

export function drawSpatial(
  canvas: HTMLCanvasElement,
  req: SimRequest,
  result: SimResult | null,
  playhead: number,
): void {
  const ctx = fitCanvas(canvas);
  const w = canvas.getBoundingClientRect().width;
  const h = canvas.getBoundingClientRect().height;
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, w, h);

  const pad = { l: 46, r: 16, t: 10, b: 24 };
  const x0 = pad.l;
  const y0 = pad.t;
  const x1 = w - pad.r;
  const y1 = h - pad.b;
  const length = req.cable.length;
  const { vmin, vmax } = voltageRange(req, result);
  const xOf = (m: number) => x0 + (m / length) * (x1 - x0);
  const yOf = (v: number) => y1 - ((v - vmin) / (vmax - vmin)) * (y1 - y0);

  ctx.strokeStyle = "#e6eaee";
  ctx.beginPath();
  for (let v = 0; v <= vmax; v += 6) {
    ctx.moveTo(x0, yOf(v));
    ctx.lineTo(x1, yOf(v));
  }
  ctx.stroke();

  ctx.fillStyle = "#5c6b78";
  ctx.font = "11px ui-monospace, SFMono-Regular, Menlo, monospace";
  ctx.textAlign = "right";
  ctx.fillText("0", x0 - 6, yOf(0) + 3);
  ctx.fillText(String(vmax), x0 - 6, yOf(vmax) + 3);
  ctx.textAlign = "center";
  ctx.fillText("0 m", xOf(0), h - 6);
  ctx.fillText(`${length.toFixed(0)} m`, xOf(length), h - 6);

  if (result && result.nFrames > 0) {
    const fi = Math.min(result.nFrames - 1, Math.max(0, Math.round(playhead / result.frameDt)));
    const base = fi * result.nx;
    ctx.beginPath();
    ctx.strokeStyle = "#334155";
    ctx.lineWidth = 1.6;
    for (let i = 0; i < result.nx; i++) {
      const m = i * result.dx;
      const v = result.frames[base + i]!;
      const x = xOf(m);
      const y = yOf(v);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
  }

  function marker(pos: number, color: string, label: string): void {
    ctx.strokeStyle = color;
    ctx.setLineDash([3, 3]);
    ctx.beginPath();
    ctx.moveTo(xOf(pos), y0);
    ctx.lineTo(xOf(pos), y1);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = color;
    ctx.textAlign = "center";
    ctx.font = "11px ui-sans-serif, system-ui, sans-serif";
    ctx.fillText(label, xOf(pos), y0 + 12);
  }
  marker(req.controllerPos, "#5eb0e8", "CTL");
  marker(req.devicePos, "#e2a35a", "DEV");
}

export function drawHeatmap(
  canvas: HTMLCanvasElement,
  req: SimRequest,
  result: SimResult | null,
  playhead: number,
): void {
  const ctx = fitCanvas(canvas);
  const w = canvas.getBoundingClientRect().width;
  const h = canvas.getBoundingClientRect().height;
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, w, h);

  const pad = { l: 46, r: 16, t: 8, b: 24 };
  const x0 = pad.l;
  const y0 = pad.t;
  const x1 = w - pad.r;
  const y1 = h - pad.b;

  if (!result || result.nFrames < 2) {
    ctx.fillStyle = "#5c6b78";
    ctx.font = "12px ui-sans-serif, system-ui, sans-serif";
    ctx.fillText("Run a simulation to fill the spacetime plot.", x0, (y0 + y1) / 2);
    return;
  }

  const { vmax } = voltageRange(req, result);
  const off = heatmapBitmap(result, vmax);
  ctx.imageSmoothingEnabled = true;
  ctx.drawImage(off, x0, y0, x1 - x0, y1 - y0);

  ctx.strokeStyle = "#d0d7de";
  ctx.lineWidth = 1;
  ctx.strokeRect(x0, y0, x1 - x0, y1 - y0);

  const xOf = (m: number) => x0 + (m / req.cable.length) * (x1 - x0);
  const yOfT = (t: number) => y0 + (t / result.tEnd) * (y1 - y0);

  ctx.setLineDash([3, 3]);
  ctx.strokeStyle = "#5eb0e8";
  ctx.beginPath();
  ctx.moveTo(xOf(req.controllerPos), y0);
  ctx.lineTo(xOf(req.controllerPos), y1);
  ctx.stroke();
  ctx.strokeStyle = "#e2a35a";
  ctx.beginPath();
  ctx.moveTo(xOf(req.devicePos), y0);
  ctx.lineTo(xOf(req.devicePos), y1);
  ctx.stroke();
  ctx.setLineDash([]);

  ctx.strokeStyle = "#ffffff";
  ctx.globalAlpha = 0.85;
  ctx.beginPath();
  ctx.moveTo(x0, yOfT(playhead));
  ctx.lineTo(x1, yOfT(playhead));
  ctx.stroke();
  ctx.globalAlpha = 1;

  ctx.fillStyle = "#5c6b78";
  ctx.font = "11px ui-monospace, SFMono-Regular, Menlo, monospace";
  ctx.textAlign = "center";
  ctx.fillText("0 m", xOf(0), h - 6);
  ctx.fillText(`${req.cable.length.toFixed(0)} m`, xOf(req.cable.length), h - 6);
  ctx.textAlign = "right";
  ctx.fillText("0", x0 - 6, y0 + 8);
  ctx.fillText("t", x0 - 6, y1);
  ctx.fillStyle = "#ffffff";
  ctx.textAlign = "left";
  ctx.fillText(`${fmtV(0)}  →  ${fmtV(vmax)}`, x0 + 6, y0 + 12);
}
