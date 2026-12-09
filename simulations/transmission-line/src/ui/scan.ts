import { captureWindow, mulberry32, type CaptureWindow } from "../sim/detect";
import { pullUpLimit } from "../sim/edge";
import {
  SCAN_KEEP,
  SCAN_MIN_M,
  SCAN_SHRINK,
  SCAN_SIMILAR,
  SCAN_START_M,
  frameLabel,
  scanPass,
  type ScanSpan,
  scenarioRequest,
  scenarioUart,
  selectDiverse,
  type ScanHit,
  type ScanScenario,
  type ScanUartSettings,
} from "../sim/scan";
import type { SimRequest, SimResult } from "../sim/types";

export interface ScanRecord {
  id: number;
  length: number;
  scenario: ScanScenario;
  zoom: CaptureWindow;
  margins: number[] | null;
  margin: number | null;
  pass: boolean;
}

export interface ScanDisplay {
  length: number;
  epoch: number;
  status: string;
  /** The scenario that limited each length the scan has visited. */
  winners: ScanRecord[];
  /** The diverse worst scenarios still in play. */
  kept: ScanRecord[];
  /** Scenarios evaluated in the current pass or recheck. */
  attempts: ScanRecord[];
  focusId: number;
  stale: boolean;
}

export interface ScanHost {
  alive: () => boolean;
  readBase: () => SimRequest;
  readUart: () => ScanUartSettings;
  run: (req: SimRequest, onProgress: (fraction: number) => void) => Promise<SimResult>;
  onUpdate: (state: ScanDisplay) => void;
}

function spanOf(req: SimRequest): ScanSpan {
  return {
    pullDown: req.pdMode === "limit",
    nearSupply: req.ctlNearSupply,
  };
}

function asHit(record: ScanRecord): ScanHit {
  return { scenario: record.scenario, margins: record.margins ?? [], margin: record.margin ?? Infinity };
}

function lengthText(length: number): string {
  const rounded = Math.round(length * 10) / 10;
  const text = Number.isInteger(rounded) ? rounded.toFixed(0) : rounded.toFixed(1);
  return `${text} m`;
}

/** The scenario the chart shows. Changes only when a row is clicked. */
let pinned: ScanRecord | null = null;
let lastState: ScanDisplay | null = null;
let lastMeta: { pdMode: "limit" | "quick"; clockPct: number } = { pdMode: "quick", clockPct: 1 };

function compact(v: number, digits: number): string {
  return v.toFixed(digits).replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "");
}

function signed(v: number, digits: number): string {
  const text = compact(Math.abs(v), digits);
  return v < 0 ? `−${text}` : text;
}

function fact(label: string, value: string): HTMLElement {
  const wrap = document.createElement("div");
  const k = document.createElement("div");
  k.className = "scan-fact-k";
  k.textContent = label;
  const val = document.createElement("div");
  val.className = "scan-fact-v";
  val.textContent = value;
  wrap.append(k, val);
  return wrap;
}

function group(title: string, facts: HTMLElement[]): HTMLElement {
  const section = document.createElement("section");
  section.className = "scan-group";
  const heading = document.createElement("h4");
  heading.textContent = title;
  const row = document.createElement("div");
  row.className = "scan-facts";
  row.append(...facts);
  section.append(heading, row);
  return section;
}

function fillMeta(record: ScanRecord | null, meta: { pdMode: "limit" | "quick"; clockPct: number }): void {
  const host = document.getElementById("scan-zoom-meta");
  if (!host) return;
  host.replaceChildren();
  if (!record) return;
  const scenario = record.scenario;
  const top = document.createElement("div");
  top.className = "scan-meta-top";
  const length = document.createElement("div");
  length.className = "scan-meta-length";
  length.textContent = lengthText(record.length);
  const score = document.createElement("div");
  score.className = `scan-meta-score ${record.pass ? "pass" : "fail"}`;
  score.textContent = record.pass && record.margin != null ? `${record.margin.toFixed(2)} V` : "fail";
  top.append(length, score);
  const reason = document.createElement("p");
  reason.className = "scan-meta-reason";
  reason.textContent = record.zoom.reason;
  const pull = pullUpLimit({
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
  const clock = scenario.clock * meta.clockPct;
  const mid = scenario.midShift * 100;
  const transmitter = [
    fact("TX", scenario.controllerTx ? "Controller" : "Device"),
    fact("Vth", `${scenario.vth.toFixed(2)} V`),
    fact("T", `${compact(scenario.tNode, 0)} °C`),
    fact("VCC", `${compact(scenario.vcc, 2)} V`),
    fact("RC", compact(scenario.rcTol, 2)),
    fact("Crss", compact(scenario.crssK, 2)),
    fact("Cgs", compact(scenario.cgsK, 2)),
    fact("PTC", `${compact(scenario.rPtc, 1)} Ω`),
  ];
  if (meta.pdMode === "limit") transmitter.push(fact("Pull-down", `${compact(scenario.iPullDown * 1000, 1)} mA`));
  const groups = document.createElement("div");
  groups.className = "scan-groups";
  groups.append(
    group("Transmitter", transmitter),
    group("Controller", [
      fact("T", `${compact(scenario.tController, 0)} °C`),
      fact("Cap", compact(scenario.capTol, 2)),
      fact("β", compact(scenario.beta, 0)),
      fact("Pull-up", `${compact(pull, 1)} mA`),
    ]),
    group("Ground", [
      fact("t", `${scenario.t.toFixed(2)} V`),
      fact("r", `${scenario.r.toFixed(2)} V`),
      fact("c", `${scenario.c.toFixed(2)} V`),
      fact("rf", `${signed(scenario.rf, 2)} V`),
      fact("GND", `${signed(scenario.vLow, 2)} V`),
      fact("Rail", `${signed(scenario.vSupplyOff, 2)} V`),
    ]),
    group("UART", [
      fact("Taps", String(scenario.tapCount)),
      fact("Clock", `${clock < 0 ? "−" : "+"}${Math.abs(clock).toFixed(1)}%`),
      fact("Mid", `${mid < 0 ? "−" : "+"}${Math.abs(mid).toFixed(1)}%`),
      fact("Phase", scenario.phase.toFixed(2)),
      fact("Frame", frameLabel(scenario.bytes)),
    ]),
  );
  host.append(top, reason, groups);
}

function axisTicks(lo: number, hi: number): { step: number; ticks: number[] } {
  const span = Math.max(1e-6, hi - lo);
  const rough = span / 4;
  const pow = 10 ** Math.floor(Math.log10(rough));
  const err = rough / pow;
  const step = (err < 1.5 ? 1 : err < 3 ? 2 : err < 7 ? 5 : 10) * pow;
  const ticks: number[] = [];
  const first = Math.ceil(lo / step - 1e-9);
  const last = Math.floor(hi / step + 1e-9);
  for (let i = first; i <= last; i++) {
    const v = i * step;
    if (v > lo + span * 0.04 && v < hi - span * 0.04) ticks.push(v);
  }
  return { step, ticks };
}

function drawZoom(canvas: HTMLCanvasElement, zoom: CaptureWindow | null): void {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const dpr = window.devicePixelRatio || 1;
  const cssW = Math.max(320, canvas.clientWidth || 640);
  const cssH = 360;
  canvas.width = Math.round(cssW * dpr);
  canvas.height = Math.round(cssH * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, cssW, cssH);
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, cssW, cssH);
  if (!zoom || zoom.v.length === 0) {
    ctx.fillStyle = "#5c6b78";
    ctx.font = "13px sans-serif";
    ctx.fillText("Click a length or a scenario.", 16, 28);
    return;
  }
  const padL = 46;
  const padR = 16;
  const padT = 22;
  const split = cssH - 118;
  const plotW = cssW - padL - padR;
  const plotH = split - padT;
  const t1 = zoom.t0 + Math.max(zoom.dt, (zoom.v.length - 1) * zoom.dt);
  const spanT = Math.max(1e-12, t1 - zoom.t0);
  const xOf = (t: number) => padL + ((t - zoom.t0) / spanT) * plotW;
  let lo = Math.min(zoom.vil, zoom.vih);
  let hi = Math.max(zoom.vil, zoom.vih);
  for (const value of zoom.v) {
    lo = Math.min(lo, value);
    hi = Math.max(hi, value);
  }
  for (const sample of zoom.samples) {
    lo = Math.min(lo, sample.v);
    hi = Math.max(hi, sample.v);
  }
  const padV = Math.max(0.4, (hi - lo) * 0.08);
  lo -= padV;
  hi += padV;
  const spanV = Math.max(1e-6, hi - lo);
  const yOf = (v: number) => padT + (1 - (v - lo) / spanV) * plotH;

  const { step, ticks } = axisTicks(lo, hi);
  const voltText = (v: number) => {
    const digits = step >= 1 ? 0 : step >= 0.1 ? 1 : 2;
    const rounded = Number(v.toFixed(digits));
    return rounded < 0 ? `−${Math.abs(rounded).toFixed(digits)}` : rounded.toFixed(digits);
  };
  ctx.strokeStyle = "#e6eaee";
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(padL, padT);
  ctx.lineTo(padL, split);
  ctx.stroke();
  ctx.font = "11px sans-serif";
  ctx.fillStyle = "#5c6b78";
  ctx.textAlign = "right";
  ctx.textBaseline = "middle";
  for (const tick of ticks) {
    const y = yOf(tick);
    ctx.strokeStyle = "#eef2f5";
    ctx.beginPath();
    ctx.moveTo(padL, y);
    ctx.lineTo(padL + plotW, y);
    ctx.stroke();
    ctx.strokeStyle = "#d0d7de";
    ctx.beginPath();
    ctx.moveTo(padL - 4, y);
    ctx.lineTo(padL, y);
    ctx.stroke();
    ctx.fillText(voltText(tick), padL - 6, y);
  }
  ctx.textBaseline = "alphabetic";

  ctx.strokeStyle = "#e6eaee";
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(xOf(zoom.weakT), padT);
  ctx.lineTo(xOf(zoom.weakT), split);
  ctx.stroke();

  ctx.setLineDash([4, 4]);
  ctx.strokeStyle = "#c45c5c";
  ctx.beginPath();
  ctx.moveTo(padL, yOf(zoom.vih));
  ctx.lineTo(padL + plotW, yOf(zoom.vih));
  ctx.stroke();
  ctx.strokeStyle = "#4d7a52";
  ctx.beginPath();
  ctx.moveTo(padL, yOf(zoom.vil));
  ctx.lineTo(padL + plotW, yOf(zoom.vil));
  ctx.stroke();
  ctx.setLineDash([]);

  ctx.strokeStyle = "#2b7cb5";
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  for (let i = 0; i < zoom.v.length; i++) {
    const x = xOf(zoom.t0 + i * zoom.dt);
    const y = yOf(zoom.v[i]!);
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.stroke();

  for (const sample of zoom.samples) {
    ctx.beginPath();
    ctx.fillStyle = sample.level ? "#2a8a48" : "#c45c5c";
    ctx.arc(xOf(sample.t), yOf(sample.v), 3.4, 0, Math.PI * 2);
    ctx.fill();
  }
  const weak = zoom.samples.reduce<{ t: number; v: number; level: 0 | 1 } | null>((best, sample) => {
    if (!best || Math.abs(sample.t - zoom.weakT) < Math.abs(best.t - zoom.weakT)) return sample;
    return best;
  }, null);
  if (weak && Math.abs(weak.t - zoom.weakT) <= zoom.dt * 2 + 1e-9) {
    ctx.beginPath();
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = "#1a2330";
    ctx.arc(xOf(weak.t), yOf(weak.v), 6, 0, Math.PI * 2);
    ctx.stroke();
  }

  const drawStep = (level0: 0 | 1, edges: number[], yHigh: number, yLow: number) => {
    ctx.beginPath();
    let level: 0 | 1 = level0;
    ctx.moveTo(xOf(zoom.t0), level ? yHigh : yLow);
    for (const edge of edges) {
      ctx.lineTo(xOf(Math.min(t1, Math.max(zoom.t0, edge))), level ? yHigh : yLow);
      level = level ? 0 : 1;
      ctx.lineTo(xOf(Math.min(t1, Math.max(zoom.t0, edge))), level ? yHigh : yLow);
    }
    ctx.lineTo(xOf(t1), level ? yHigh : yLow);
    ctx.stroke();
  };
  const sentHigh = split + 16;
  const sentLow = split + 36;
  const digHigh = split + 54;
  const digLow = split + 74;
  ctx.strokeStyle = "#8aa0b4";
  ctx.lineWidth = 1.4;
  drawStep(zoom.sent0, zoom.sentEdges, sentHigh, sentLow);
  ctx.strokeStyle = "#1a2330";
  drawStep(zoom.dig0, zoom.edges, digHigh, digLow);
  for (const sample of zoom.samples) {
    ctx.fillStyle = sample.level ? "#2a8a48" : "#c45c5c";
    ctx.fillRect(xOf(sample.t) - 1.2, (sample.level ? digHigh : digLow) - 3, 2.4, 6);
  }

  ctx.font = "11px sans-serif";
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
  const vihY = yOf(zoom.vih);
  const vilY = yOf(zoom.vil);
  const close = Math.abs(vihY - vilY) < 16;
  ctx.fillStyle = "#c45c5c";
  ctx.fillText(`VIH ${zoom.vih.toFixed(2)} V`, padL + 8, Math.max(padT + 11, vihY - 5));
  ctx.fillStyle = "#4d7a52";
  ctx.fillText(`VIL ${zoom.vil.toFixed(2)} V`, padL + (close ? 108 : 8), Math.min(split - 4, vilY + 13));
  ctx.fillStyle = "#8aa0b4";
  ctx.fillText("sent", padL, sentHigh - 3);
  ctx.fillStyle = "#5c6b78";
  ctx.fillText("detected", padL, digHigh - 3);
  const us = (t: number) => `${(t * 1e6).toFixed(0)} µs`;
  ctx.fillText(us(zoom.t0), padL, cssH - 10);
  ctx.textAlign = "right";
  ctx.fillText(us(t1), padL + plotW, cssH - 10);
  ctx.textAlign = "center";
  ctx.fillText(zoom.pass ? "weak" : "fail", xOf(zoom.weakT), padT - 3);
}

function rowButton(record: ScanRecord, selected: boolean): HTMLButtonElement {
  const button = document.createElement("button");
  button.type = "button";
  button.className = `scan-row${selected ? " selected" : ""}${record.pass ? "" : " fail"}`;
  const head = document.createElement("div");
  head.className = "scan-row-head";
  const where = document.createElement("span");
  where.textContent = lengthText(record.length);
  const score = document.createElement("span");
  score.textContent = record.pass && record.margin != null ? `${record.margin.toFixed(2)} V` : "FAIL";
  head.append(where, score);
  button.append(head);
  button.addEventListener("click", () => {
    pinned = record;
    if (lastState) renderScan(lastState, lastMeta);
  });
  return button;
}

export function renderScan(state: ScanDisplay, meta: { pdMode: "limit" | "quick"; clockPct: number }): void {
  lastState = state;
  lastMeta = meta;
  if (state.epoch === 0 && state.winners.length === 0 && state.attempts.length === 0) pinned = null;
  const length = document.getElementById("scan-length");
  if (length) length.textContent = lengthText(state.length);
  const epoch = document.getElementById("scan-epoch");
  if (epoch) epoch.textContent = state.epoch > 0 ? `Pass ${state.epoch}` : "";
  const status = document.getElementById("scan-status");
  if (status) status.textContent = state.status;

  const selected = pinned;

  const canvas = document.getElementById("scan-zoom") as HTMLCanvasElement | null;
  const caption = document.getElementById("scan-zoom-caption");
  fillMeta(selected, meta);
  if (canvas) drawZoom(canvas, selected?.zoom ?? null);
  if (caption) {
    caption.hidden = selected != null;
    caption.textContent = selected
      ? ""
      : "Each length keeps the scenario that limited it. Click a row to see the receiver voltage, the detected level, and the sample points around the weak bit.";
  }

  const winners = document.getElementById("scan-winners");
  if (winners) {
    winners.replaceChildren();
    const ordered = [...state.winners].reverse();
    if (ordered.length === 0) {
      const empty = document.createElement("p");
      empty.className = "hint";
      empty.textContent = "No length recorded yet.";
      winners.append(empty);
    }
    for (const record of ordered) {
      winners.append(rowButton(record, record.id === selected?.id));
    }
  }

  const attempts = document.getElementById("scan-candidates");
  if (attempts) {
    attempts.replaceChildren();
    if (state.kept.length === 0) {
      const empty = document.createElement("p");
      empty.className = "hint";
      empty.textContent = "No candidates yet.";
      attempts.append(empty);
    }
    for (const row of state.kept) attempts.append(rowButton(row, row.id === selected?.id));
  }
}

export async function runAdvancedScan(host: ScanHost): Promise<void> {
  const startM = host.readBase().scanStartM ?? SCAN_START_M;
  let length = Math.max(SCAN_MIN_M, startM > 0 ? startM : SCAN_START_M);
  let epoch = 0;
  let elites: ScanRecord[] = [];
  let winners: ScanRecord[] = [];
  let attempts: ScanRecord[] = [];
  let focusId = 0;
  let nextId = 1;
  const rng = mulberry32((Math.random() * 0x7fffffff) | 0);

  const show = (status: string, stale = false) => {
    host.onUpdate({ length, epoch, status, winners, kept: elites, attempts, focusId, stale });
  };

  const reselect = (extra: ScanRecord[]): void => {
    const passing = [...elites, ...extra].filter((record) => record.pass && record.margins);
    const chosen = selectDiverse(passing.map(asHit), SCAN_KEEP, SCAN_SIMILAR, spanOf(host.readBase()));
    elites = chosen.map((hit) => passing.find((record) => record.scenario === hit.scenario)!);
  };

  const noteWinner = (record: ScanRecord, failed: boolean): void => {
    const index = winners.findIndex((item) => item.length === record.length);
    if (index < 0) {
      winners.push(record);
      return;
    }
    const prev = winners[index]!;
    if (!prev.pass) return;
    if (failed || record.pass) {
      winners.splice(index, 1);
      winners.push(record);
    }
  };

  const evalAt = async (scenario: ScanScenario): Promise<ScanRecord | "stop"> => {
    if (!host.alive()) return "stop";
    const base = host.readBase();
    const settings = host.readUart();
    const req = scenarioRequest(base, scenario, length);
    const uart = scenarioUart(base, scenario, settings);
    let sim: SimResult;
    try {
      sim = await host.run(req, () => undefined);
    } catch (err) {
      if (!host.alive() || (err instanceof Error && err.message === "cancelled")) return "stop";
      throw err;
    }
    if (!host.alive()) return "stop";
    const zoom = captureWindow(req, sim, uart);
    return {
      id: nextId++,
      length,
      scenario,
      zoom,
      margins: zoom.margins,
      margin: zoom.margin,
      pass: zoom.pass,
    };
  };

  const rescore = async (): Promise<"ok" | "fail" | "stop"> => {
    const pending = elites.map((record) => record.scenario);
    attempts = [];
    const hits: ScanRecord[] = [];
    for (let i = 0; i < pending.length; i++) {
      show(`Rechecking scenario ${i + 1} of ${pending.length} at ${length.toFixed(0)} m`, true);
      const hit = await evalAt(pending[i]!);
      if (hit === "stop") return "stop";
      attempts.push(hit);
      if (!hit.pass) {
        noteWinner(hit, true);
        focusId = hit.id;
        show(`Scenario ${i + 1} failed at ${length.toFixed(0)} m`);
        return "fail";
      }
      hits.push(hit);
    }
    elites = [];
    reselect(hits);
    if (elites[0]) noteWinner(elites[0], false);
    return "ok";
  };

  const shrink = async (): Promise<"ok" | "stop"> => {
    while (host.alive()) {
      if (length <= SCAN_MIN_M + 1e-6) {
        const kept: ScanRecord[] = [];
        attempts = [];
        for (const elite of elites) {
          const hit = await evalAt(elite.scenario);
          if (hit === "stop") return "stop";
          attempts.push(hit);
          if (hit.pass) kept.push(hit);
          else {
            noteWinner(hit, true);
            focusId = hit.id;
          }
        }
        elites = [];
        reselect(kept);
        if (elites[0]) noteWinner(elites[0], false);
        show(`Still failing at ${length.toFixed(0)} m. Dropped scenarios that do not pass.`);
        return "ok";
      }
      length = Math.max(SCAN_MIN_M, length * SCAN_SHRINK);
      show(`A frame failed. Cable is now ${length.toFixed(0)} m. Rechecking the current scenarios.`, true);
      const again = await rescore();
      if (again === "stop") return "stop";
      if (again === "ok") {
        if (elites[0]) focusId = elites[0].id;
        show(`${elites.length} scenario${elites.length === 1 ? "" : "s"} at ${length.toFixed(0)} m`);
        return "ok";
      }
    }
    return "stop";
  };

  show(`Starting at ${length.toFixed(0)} m`);
  while (host.alive()) {
    epoch += 1;
    const base = host.readBase();
    const batch = scanPass(base, elites.map((record) => record.scenario), rng);
    attempts = [];
    let failed = false;
    for (let i = 0; i < batch.length; i++) {
      if (!host.alive()) return;
      show(`Pass ${epoch} · scenario ${i + 1} of ${batch.length} · ${length.toFixed(0)} m`);
      const hit = await evalAt(batch[i]!);
      if (hit === "stop") return;
      attempts.push(hit);
      if (hit.pass) {
        reselect([hit]);
        if (elites[0]) {
          const had = winners.some((item) => item.length === length);
          noteWinner(elites[0], false);
          if (!had) focusId = elites[0].id;
        }
        show(`Pass ${epoch} · ${elites.length} kept · margin ${elites[0]?.margin != null ? elites[0].margin.toFixed(2) : "—"} V`);
        continue;
      }
      failed = true;
      noteWinner(hit, true);
      focusId = hit.id;
      if (length <= SCAN_MIN_M + 1e-6) {
        show(`Pass ${epoch} · a scenario still fails at ${length.toFixed(0)} m`);
        break;
      }
      const shrunk = await shrink();
      if (shrunk === "stop") return;
      break;
    }
    if (!failed && host.alive()) {
      show(`Pass ${epoch} · ${elites.length} kept · margin ${elites[0]?.margin != null ? elites[0].margin.toFixed(2) : "—"} V`);
    }
  }
}
