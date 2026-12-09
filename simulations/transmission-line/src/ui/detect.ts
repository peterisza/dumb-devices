import { detectAlgoText, type DetectCase, type DetectOutcome, type DetectOverlay, type SchmittKind } from "../sim/detect";
import type { SimResult } from "../sim/types";

export interface DetectRow {
  detectCase: DetectCase;
  outcome: DetectOutcome;
  result: SimResult;
  overlay: DetectOverlay;
  bits: number[];
}

function bitsToHex(bits: number[]): string {
  const hex: string[] = [];
  for (let i = 0; i < bits.length; i += 8) {
    let v = 0;
    for (let b = 0; b < 8 && i + b < bits.length; b++) v = (v << 1) | (bits[i + b] ? 1 : 0);
    hex.push(v.toString(16).toUpperCase().padStart(2, "0"));
  }
  return hex.join("");
}

function formatPayload(bits: number[]): { label: string; title: string } {
  const n = Math.max(1, Math.round(bits.length / 8));
  const hex = bitsToHex(bits);
  const head = hex.length > 16 ? `${hex.slice(0, 16)}…` : hex;
  return {
    label: `${n} B  ${head}`,
    title: `${n} byte${n === 1 ? "" : "s"}  ${hex}`,
  };
}

export function renderDetectAlgo(
  el: HTMLElement,
  midV?: number,
  hysteresis = true,
  py32 = true,
  schmitt: SchmittKind = "nominal",
  custom?: { vil?: number; vih?: number },
): void {
  el.textContent = detectAlgoText(midV, hysteresis, py32, schmitt, custom);
}

export function renderDetectSummary(
  el: HTMLElement,
  done: number,
  total: number,
  passUart: number,
  running: boolean,
): void {
  if (total === 0) {
    el.textContent = "Not run";
    return;
  }
  const prefix = running ? "Running" : "Done";
  el.textContent = `${prefix}  ${done} / ${total}  ·  UART ${passUart} pass`;
}

export function resetDetectList(el: HTMLElement): void {
  el.replaceChildren();
}

export function appendDetectRow(
  el: HTMLElement,
  row: DetectRow,
  onSelect: (row: DetectRow) => void,
): void {
  const { detectCase: c, outcome } = row;
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = `detect-row ${outcome.pass ? "pass" : "fail"}`;
  const preview = formatPayload(c.bits);
  const detail = outcome.pass ? formatPayload(outcome.decoded).label : outcome.reason;
  const meta = `±${(Math.abs(outcome.clockError) * 100).toFixed(1)}%  ${Math.round(outcome.baudEff)} baud`;
  const metaTitle = `UART clock ${outcome.clockError >= 0 ? "+" : ""}${(outcome.clockError * 100).toFixed(1)}%  ·  ${Math.round(outcome.baudEff)} baud`;
  btn.innerHTML =
    `<span class="detect-id">${c.id}</span>` +
    `<span class="detect-bits" title="${preview.title}">${preview.label}</span>` +
    `<span class="detect-meta" title="${metaTitle}">${meta}</span>` +
    `<span class="detect-mark ${outcome.pass ? "pass" : "fail"}" title="${outcome.reason}">UART ${outcome.pass ? "PASS" : "FAIL"}</span>` +
    `<span class="detect-got" title="${outcome.reason}">${detail}</span>`;
  btn.addEventListener("click", () => onSelect(row));
  el.appendChild(btn);
  btn.scrollIntoView({ block: "nearest" });
}
