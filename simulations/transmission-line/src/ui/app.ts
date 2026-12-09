import {
  cloneRequestForCase,
  DETECT,
  SIMPLE,
  SWEEP,
  detectUart,
  generateDetectCases,
  mulberry32,
  sweepFrameForPass,
  pickUart,
  runSimpleDetector,
  type DetectOverlay,
  type DetectUart,
  type SchmittKind,
} from "../sim/detect";
import {
  cableFromPreset,
  cablePresets,
  clampPos,
  defaultRequest,
  matchCablePreset,
  offsetLevels,
  parseBits,
  pickOffsetPair,
  RX_FILTER_C_F,
  TAP_DRAW_MAX,
  TAP_DRAW_MIN,
  segmentCount,
  sweepSegmentCount,
  type CablePresetId,
} from "../sim/params";
import { applyEdgeDraw, deviceStack } from "../sim/edge";
import { clockErrLabel, groundOffsetLabel, makePoint, noiseLabel, offsetPairLabel, offsetPairs, ptcLabel, pullDownLabel, pullUpSweepLabel, signedVolts, slewCaseLabel, sweepClockErrors, sweepGroundOffsets, sweepLengths, sweepNoiseLevels, sweepPtcResistances, sweepPullDowns, sweepPullUps, sweepSeriesResistances, sweepSlewCases, sweepTapCounts, sweepUartMids, tapCountLabel, uartMidLabel } from "../sim/sweep";
import type { SimRequest, SimResult } from "../sim/types";
import { createSimClient } from "./client";
import { runFrontier } from "./frontier";
import {
  appendDetectRow,
  renderDetectAlgo,
  renderDetectSummary,
  resetDetectList,
  type DetectRow,
} from "./detect";
import { renderInsights, renderMetrics } from "./metrics";
import { drawHeatmap, drawSpatial } from "./plots";
import { SCAN_MIN_M, SCAN_START_M } from "../sim/scan";
import { renderScan, runAdvancedScan } from "./scan";
import { mountSchematic } from "./schematic";
import { defaultScopeVisible, drawScope, hoverText, timeFromPointer, type ScopeTraceId } from "./scope";
import { renderClockSweepTable, renderNoiseSweepTable, renderOffSweepTable, renderPdSweepTable, renderPtcSweepTable, renderPuSweepTable, renderSeriesSweepTable, renderSlewSweepTable, renderSweepTable, renderTapSweepTable, renderVolSweepTable, type ClockSweepSeries, type NoiseSweepSeries, type OffSweepSeries, type PdSweepSeries, type PtcSweepSeries, type SlewSweepSeries, type TapSweepSeries, type UartSweepSeries, type VolSweepSeries } from "./sweep";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

export function startApp(): void {
  const req = defaultRequest();
  const client = createSimClient();
  let result: SimResult | null = null;
  let overlay: DetectOverlay | null = null;
  let scopeUart: DetectUart | null = null;
  let playhead = 0;
  let hoverT: number | null = null;
  let playing = false;
  let playFrom = 0;
  let runId = 0;
  let detectGen = 0;
  let sweepGen = 0;
  let clockGen = 0;
  let pdGen = 0;
  let puGen = 0;
  let slewGen = 0;
  let ptcGen = 0;
  let serGen = 0;
  let volGen = 0;
  let noiseGen = 0;
  let tapGen = 0;
  let offsGen = 0;
  let scanGen = 0;
  let scanActive = false;
  type SweepKind = "sweep" | "clock" | "pd" | "pu" | "slew" | "ptc" | "ser" | "vol" | "offs" | "noise" | "taps";
  const sweepButtons: Record<SweepKind, { id: string; label: string; status: string }> = {
    sweep: { id: "btn-sweep", label: "Run length sweep", status: "sweep-status" },
    clock: { id: "btn-clock", label: "Run clock sweep", status: "clock-status" },
    pd: { id: "btn-pd", label: "Run pull-down sweep", status: "pd-status" },
    pu: { id: "btn-pu", label: "Run pull-up sweep", status: "pu-status" },
    slew: { id: "btn-slew", label: "Run slew sweep", status: "slew-status" },
    ptc: { id: "btn-ptc", label: "Run PTC sweep", status: "ptc-status" },
    ser: { id: "btn-ser", label: "Run series sweep", status: "ser-status" },
    vol: { id: "btn-vol", label: "Run ground offset sweep", status: "vol-status" },
    offs: { id: "btn-offs", label: "Run offset sweep", status: "offs-status" },
    noise: { id: "btn-noise", label: "Run noise sweep", status: "noise-status" },
    taps: { id: "btn-taps", label: "Run tap sweep", status: "taps-status" },
  };
  let activeSweep: SweepKind | null = null;

  function lockSweepButtons(kind: SweepKind): void {
    activeSweep = kind;
    for (const key of Object.keys(sweepButtons) as SweepKind[]) {
      const meta = sweepButtons[key];
      const b = $(meta.id) as HTMLButtonElement;
      if (key === kind) {
        b.disabled = false;
        b.textContent = "Stop";
      } else {
        b.disabled = true;
      }
    }
    ($("btn-run") as HTMLButtonElement).disabled = true;
  }

  function releaseSweepButtons(): void {
    activeSweep = null;
    for (const meta of Object.values(sweepButtons)) {
      const b = $(meta.id) as HTMLButtonElement;
      b.disabled = false;
      b.textContent = meta.label;
    }
    ($("btn-run") as HTMLButtonElement).disabled = scanActive;
  }

  function stopSweeps(): void {
    if (!activeSweep) return;
    const statusId = sweepButtons[activeSweep].status;
    client.cancel();
    sweepGen += 1;
    clockGen += 1;
    pdGen += 1;
    puGen += 1;
    slewGen += 1;
    ptcGen += 1;
    serGen += 1;
    volGen += 1;
    noiseGen += 1;
    tapGen += 1;
    offsGen += 1;
    scanGen += 1;
    runId += 1;
    releaseSweepButtons();
    $("run-status").textContent = "Stopped";
    $(statusId).textContent = "Stopped";
  }
  let debounceTimer = 0;
  let sweepUart: UartSweepSeries[] = [];
  let clockUart: ClockSweepSeries[] = [];
  let pdUart: PdSweepSeries[] = [];
  let puUart: PdSweepSeries[] = [];
  let slewUart: SlewSweepSeries[] = [];
  let ptcUart: PtcSweepSeries[] = [];
  let serUart: PtcSweepSeries[] = [];
  let volUart: VolSweepSeries[] = [];
  let noiseUart: NoiseSweepSeries[] = [];
  let tapsUart: TapSweepSeries[] = [];
  let offsUart: OffSweepSeries[] = [];
  const traces = defaultScopeVisible();

  const schematic = mountSchematic($("schematic"), () => shownRequest(), (which, meters) => {
    if (which === "controller") req.controllerPos = meters;
    else req.devicePos = meters;
    ($("pos-ctl") as HTMLInputElement).value = req.controllerPos.toFixed(0);
    ($("pos-dev") as HTMLInputElement).value = req.devicePos.toFixed(0);
    schematic.redraw();
    drawAll();
    scheduleRun();
  });

  function radio(name: string): string {
    const el = document.querySelector<HTMLInputElement>(`input[name="${name}"]:checked`);
    return el?.value ?? "";
  }

  function readSigned(id: string): number {
    const v = Number(($(id) as HTMLInputElement).value);
    return Number.isFinite(v) ? v : 0;
  }

  function readForm(): void {
    req.mode = radio("mode") === "reflections" ? "reflections" : "simple";
    req.pdMode = "quick";
    req.discharge22k = false;
    req.bodyDiode = ($("body-diode") as HTMLInputElement).checked;
    req.tvs = ($("tvs") as HTMLInputElement).checked;
    req.transmitter = radio("tx") === "device" ? "device" : "controller";
    req.bits = parseBits(($("bits") as HTMLInputElement).value);
    req.baud = Math.max(100, Number(($("baud") as HTMLInputElement).value) || 10_000);
    req.dutyCycle = Math.min(1, Math.max(0.01, (Number(($("duty") as HTMLInputElement).value) || 100) / 100));
    req.startDischarged = ($("discharged") as HTMLInputElement).checked;
    const newLen = Math.max(10, Number(($("length") as HTMLInputElement).value) || 1000);
    const oldLen = req.cable.length;
    if (newLen !== oldLen && oldLen > 0) {
      const s = newLen / oldLen;
      const posCtl = clampPos(Number(($("pos-ctl") as HTMLInputElement).value), oldLen);
      const posDev = clampPos(Number(($("pos-dev") as HTMLInputElement).value), oldLen);
      req.controllerPos = clampPos(posCtl * s, newLen);
      req.devicePos = clampPos(posDev * s, newLen);
      ($("pos-ctl") as HTMLInputElement).value = req.controllerPos.toFixed(0);
      ($("pos-dev") as HTMLInputElement).value = req.devicePos.toFixed(0);
    } else {
      req.controllerPos = clampPos(Number(($("pos-ctl") as HTMLInputElement).value), newLen);
      req.devicePos = clampPos(Number(($("pos-dev") as HTMLInputElement).value), newLen);
    }
    req.cable.length = newLen;
    req.segments = segmentCount(newLen);
    ($("segments") as HTMLInputElement).value = String(req.segments);
    req.cable.rPerM = Math.max(0, Number(($("r-km") as HTMLInputElement).value) / 1000);
    req.cable.lPerM = Math.max(1e-8, Number(($("l-uhm") as HTMLInputElement).value) * 1e-6);
    req.cable.cPerM = Math.max(1e-12, Number(($("c-pfm") as HTMLInputElement).value) * 1e-12);
    const matched = matchCablePreset(req.cable);
    if (matched !== "custom") {
      const preset = cablePresets.find((p) => p.id === matched)!;
      req.cable.gPerM = preset.gPerM;
      req.cable.tanDelta = preset.tanDelta;
    } else {
      req.cable.tanDelta = Math.max(0, Number(($("tan-d") as HTMLInputElement).value) || 0);
    }
    req.edge.iLimit25 = Math.max(0.001, Number(($("ilim") as HTMLInputElement).value) / 1000);
    req.edge.tNode = readSigned("t-node");
    req.edge.vcc = Math.max(1, Number(($("vcc") as HTMLInputElement).value) || 5);
    req.edge.rcTol = Math.max(0.2, Number(($("rc-tol") as HTMLInputElement).value) || 1);
    req.edge.crssK = Math.max(0.2, Number(($("crss-k") as HTMLInputElement).value) || 1);
    req.edge.cgsK = Math.max(0.2, Number(($("cgs-k") as HTMLInputElement).value) || 1);
    req.edge.tController = readSigned("t-ctl");
    req.edge.capTol = Math.max(0.2, Number(($("cap-tol") as HTMLInputElement).value) || 1);
    req.edge.beta = Math.max(1, Number(($("beta") as HTMLInputElement).value) || 160);
    req.edge.keepAlive = ($("keep-alive") as HTMLInputElement).checked;
    const leakUa = Number(($("ileak") as HTMLInputElement).value);
    req.edge.iLeak25 = (Number.isFinite(leakUa) ? Math.max(0, leakUa) : 0.1) * 1e-6;
    req.edge.vth25 = Math.max(0.2, Number(($("vth25") as HTMLInputElement).value) || 1.5);
    req.circuit.iLimit = req.edge.iLimit25;
    req.circuit.vth = req.edge.vth25;
    req.circuit.vDrive = req.edge.vcc;
    req.circuit.vSupply = Math.max(1, Number(($("vsup") as HTMLInputElement).value) || 24);
    req.vSupplyOffMin = readSigned("vsup-off-min");
    req.vSupplyOffMax = readSigned("vsup-off-max");
    if (req.vSupplyOffMax < req.vSupplyOffMin) {
      const t = req.vSupplyOffMin;
      req.vSupplyOffMin = req.vSupplyOffMax;
      req.vSupplyOffMax = t;
    }
    req.circuit.rPtc = Math.max(0, Number(($("rptc") as HTMLInputElement).value) || 0);
    req.vLowMin = readSigned("vlow-min");
    req.vLowMax = readSigned("vlow-max");
    req.ctlNearSupply = ($("ctl-near-supply") as HTMLInputElement).checked;
    req.scanStartM = Math.max(SCAN_MIN_M, Number(($("scan-start") as HTMLInputElement).value) || SCAN_START_M);
    if (req.vLowMax < req.vLowMin) {
      const t = req.vLowMin;
      req.vLowMin = req.vLowMax;
      req.vLowMax = t;
    }
    req.circuit.rIn = Math.max(100, Number(($("rin") as HTMLInputElement).value) || 100_000);
    req.tapCount = Math.max(0, Math.floor(Number(($("tap-n") as HTMLInputElement).value) || 0));
    req.tapR = Math.max(1000, Number(($("tap-r") as HTMLInputElement).value) || 189_000);
    req.tapVhi = Number(($("tap-vhi") as HTMLInputElement).value);
    if (!Number.isFinite(req.tapVhi)) req.tapVhi = 1;
    req.tapVlo = Number(($("tap-vlo") as HTMLInputElement).value);
    if (!Number.isFinite(req.tapVlo)) req.tapVlo = 0;
    req.tapHz = Math.max(0, Number(($("tap-hz") as HTMLInputElement).value) || 0);
    req.tapDuty = Math.min(1, Math.max(0, (Number(($("tap-duty") as HTMLInputElement).value) || 0) / 100));
    req.tapDrive = ($("tap-drive") as HTMLInputElement).checked;
    syncTapDriveFields();
    req.circuit.cPin = Math.max(0, Number(($("cpin") as HTMLInputElement).value) * 1e-12);
    req.rxFilter = ($("rx-filter") as HTMLInputElement).checked;
    req.rxFilterC = Math.max(0, Number(($("rx-c") as HTMLInputElement).value) || 0) * 1e-12;
    req.noiseRms = Math.max(0, Number(($("noise") as HTMLInputElement).value) || 0) / 1000;
    syncPresetSelect();
    syncSubtitle();
  }

  function syncSlewFields(): void {
    /* The edge model has no separate pull-down mode. */
  }

  function applyPreset(id: CablePresetId): void {
    const length = req.cable.length;
    req.cable = cableFromPreset(id, length);
    ($("r-km") as HTMLInputElement).value = (req.cable.rPerM * 1000).toFixed(1);
    ($("l-uhm") as HTMLInputElement).value = (req.cable.lPerM * 1e6).toFixed(2);
    ($("c-pfm") as HTMLInputElement).value = (req.cable.cPerM * 1e12).toFixed(0);
    ($("tan-d") as HTMLInputElement).value = req.cable.tanDelta.toFixed(3);
    syncPresetSelect();
    syncSubtitle();
  }

  function syncPresetSelect(): void {
    const sel = $("cable-preset") as HTMLSelectElement;
    const matched = matchCablePreset(req.cable);
    const custom = sel.querySelector('option[value="custom"]') as HTMLOptionElement | null;
    if (custom) custom.hidden = matched !== "custom";
    sel.value = matched;
  }

  function pdSweepLabel(): string {
    return `Vth ${req.edge.vth25.toFixed(2)} V · PTC ${req.circuit.rPtc.toFixed(1)} Ω`;
  }

  function syncSubtitle(): void {
    const matched = matchCablePreset(req.cable);
    const name =
      matched === "custom"
        ? "Custom cable"
        : (cablePresets.find((p) => p.id === matched)?.label ?? "Cable");
    const tapDrive =
      req.tapDrive
        ? req.tapHz > 0
          ? ` ${req.tapVhi}/${req.tapVlo} V @ ${req.tapHz} Hz`
          : ` → ${req.tapVlo} V`
        : "";
    const rx = req.rxFilter ? ` · RX filter ${((req.rxFilterC ?? 0) * 1e12).toFixed(0)} pF` : "";
    const taps = ` · taps ${TAP_DRAW_MIN}–${TAP_DRAW_MAX}, one 171 kΩ, rest ${(req.tapR / 1000).toFixed(0)} kΩ${tapDrive}${rx}`;
    const pu = `${(req.edge.iLimit25 * 1000).toFixed(1)} mA at 25 °C`;
    const pd = `Vth ${req.edge.vth25.toFixed(2)} V · PTC ${req.circuit.rPtc.toFixed(1)} Ω`;
    $("page-sub").textContent =
      `${name} · DATA + 0 V · ${pu} · 533 Ω to ${req.circuit.vSupply} V (${signedVolts(req.vSupplyOffMin)}…${signedVolts(req.vSupplyOffMax)}) · ${pd} · ${req.baud} baud${taps}`;
  }

  function writeForm(): void {
    ($("bits") as HTMLInputElement).value = req.bits.join("");
    ($("baud") as HTMLInputElement).value = String(req.baud);
    ($("duty") as HTMLInputElement).value = String(Math.round(req.dutyCycle * 100));
    ($("pos-ctl") as HTMLInputElement).value = String(req.controllerPos);
    ($("pos-dev") as HTMLInputElement).value = String(req.devicePos);
    ($("discharged") as HTMLInputElement).checked = req.startDischarged;
    ($("length") as HTMLInputElement).value = String(req.cable.length);
    ($("r-km") as HTMLInputElement).value = (req.cable.rPerM * 1000).toFixed(1);
    ($("l-uhm") as HTMLInputElement).value = (req.cable.lPerM * 1e6).toFixed(2);
    ($("c-pfm") as HTMLInputElement).value = (req.cable.cPerM * 1e12).toFixed(0);
    ($("tan-d") as HTMLInputElement).value = req.cable.tanDelta.toFixed(3);
    ($("ilim") as HTMLInputElement).value = (req.edge.iLimit25 * 1000).toFixed(1);
    ($("vth25") as HTMLInputElement).value = String(req.edge.vth25);
    ($("t-node") as HTMLInputElement).value = String(req.edge.tNode);
    ($("vcc") as HTMLInputElement).value = String(req.edge.vcc);
    ($("rc-tol") as HTMLInputElement).value = String(req.edge.rcTol);
    ($("crss-k") as HTMLInputElement).value = String(req.edge.crssK);
    ($("cgs-k") as HTMLInputElement).value = String(req.edge.cgsK);
    ($("t-ctl") as HTMLInputElement).value = String(req.edge.tController);
    ($("cap-tol") as HTMLInputElement).value = String(req.edge.capTol);
    ($("beta") as HTMLInputElement).value = String(req.edge.beta);
    ($("keep-alive") as HTMLInputElement).checked = req.edge.keepAlive;
    ($("ileak") as HTMLInputElement).value = String(Math.round(req.edge.iLeak25 * 1e9) / 1000);
    ($("vsup") as HTMLInputElement).value = String(req.circuit.vSupply);
    ($("vsup-off-min") as HTMLInputElement).value = String(req.vSupplyOffMin);
    ($("vsup-off-max") as HTMLInputElement).value = String(req.vSupplyOffMax);
    ($("rptc") as HTMLInputElement).value = String(req.circuit.rPtc);
    ($("vlow-min") as HTMLInputElement).value = String(req.vLowMin);
    ($("vlow-max") as HTMLInputElement).value = String(req.vLowMax);
    ($("ctl-near-supply") as HTMLInputElement).checked = req.ctlNearSupply;
    ($("scan-start") as HTMLInputElement).value = String(req.scanStartM ?? SCAN_START_M);
    ($("rin") as HTMLInputElement).value = String(req.circuit.rIn);
    ($("tap-n") as HTMLInputElement).value = String(req.tapCount);
    ($("tap-r") as HTMLInputElement).value = String(req.tapR);
    ($("tap-vhi") as HTMLInputElement).value = String(req.tapVhi);
    ($("tap-vlo") as HTMLInputElement).value = String(req.tapVlo);
    ($("tap-hz") as HTMLInputElement).value = String(req.tapHz);
    ($("tap-duty") as HTMLInputElement).value = String(Math.round(req.tapDuty * 100));
    ($("tap-drive") as HTMLInputElement).checked = req.tapDrive;
    syncTapDriveFields();
    ($("cpin") as HTMLInputElement).value = (req.circuit.cPin * 1e12).toFixed(0);
    ($("rx-filter") as HTMLInputElement).checked = req.rxFilter === true;
    ($("rx-c") as HTMLInputElement).value = ((req.rxFilterC ?? RX_FILTER_C_F) * 1e12).toFixed(0);
    ($("segments") as HTMLInputElement).value = String(req.segments);
    ($("clock-err") as HTMLInputElement).value = String(DETECT.clockErrorPct);
    ($("noise") as HTMLInputElement).value = String(DETECT.noiseMv);
    ($("uart-mid") as HTMLInputElement).value = String(SIMPLE.midV);
    ($("uart-hyst") as HTMLInputElement).checked = true;
    const nominal = document.querySelector<HTMLInputElement>('input[name="hystmode"][value="nominal"]');
    if (nominal) nominal.checked = true;
    ($("hyst-vil") as HTMLInputElement).value = (SIMPLE.midV * (SIMPLE.vilFrac / 0.5)).toFixed(1);
    ($("hyst-vih") as HTMLInputElement).value = (SIMPLE.midV * (SIMPLE.vihFrac / 0.5)).toFixed(1);
    syncHystFields();
    ($("uart-py32") as HTMLInputElement).checked = true;
    renderDetectAlgo($("detect-algo"), SIMPLE.midV, true, true, "nominal", {
      vil: SIMPLE.midV * (SIMPLE.vilFrac / 0.5),
      vih: SIMPLE.midV * (SIMPLE.vihFrac / 0.5),
    });
    const mode = document.querySelector<HTMLInputElement>(`input[name="mode"][value="${req.mode}"]`);
    if (mode) mode.checked = true;
    ($("body-diode") as HTMLInputElement).checked = req.bodyDiode;
    ($("tvs") as HTMLInputElement).checked = req.tvs;
    syncSlewFields();
    const tx = document.querySelector<HTMLInputElement>(`input[name="tx"][value="${req.transmitter}"]`);
    if (tx) tx.checked = true;
    syncPresetSelect();
    syncSubtitle();
  }

  function shownRequest(): SimRequest {
    if (!result) return req;
    return {
      ...req,
      tapCount: result.tapCount,
      circuit: {
        ...req.circuit,
        vSupply: result.vSupply,
        vth: result.vth,
        rPtc: result.rPtc,
        iLimit: result.iLimit,
        iPullDown: result.iPullDown,
      },
    };
  }

  function drawAll(): void {
    const view = shownRequest();
    const hover = drawScope($("scope") as HTMLCanvasElement, view, result, playhead, hoverT, overlay, traces);
    const rxEnd = view.rxFilter ? (view.transmitter === "controller" ? "device" : "controller") : undefined;
    $("readout").textContent = hover
      ? hoverText(hover, traces, rxEnd)
      : "Move the cursor on the trace · click to set the playhead";
    const gpioBtn = $("scope-legend").querySelector<HTMLButtonElement>('[data-trace="gpio"]');
    if (gpioBtn) gpioBtn.hidden = !(overlay?.gpioTimes && overlay.gpioTimes.length > 1);
    const tapBtn = $("scope-legend").querySelector<HTMLButtonElement>('[data-trace="tap"]');
    if (tapBtn) tapBtn.hidden = !(view.tapDrive && view.tapCount > 0);
    syncLegendButtons();
    drawSpatial($("spatial") as HTMLCanvasElement, view, result, playhead);
    drawHeatmap($("heatmap") as HTMLCanvasElement, view, result, playhead);
    const ht = $("heatmap-title");
    ht.textContent = req.mode === "reflections" ? "Spacetime (travelling waves)" : "Spacetime (RC diffusion)";
    renderMetrics($("metrics"), req, result);
    renderInsights($("insights"), req, result);
    const scrub = $("scrub") as HTMLInputElement;
    const tEnd = result?.tEnd ?? 0;
    scrub.value = tEnd > 0 ? String(Math.round((playhead / tEnd) * 1000)) : "0";
  }

  function abortDetect(): void {
    detectGen += 1;
    scanGen += 1;
    const btn = $("btn-detect") as HTMLButtonElement;
    btn.disabled = false;
    btn.textContent = "Run detection test";
  }

  function readVolts(id: string, fallback: number): number {
    const raw = ($(id) as HTMLInputElement).value.trim();
    if (raw === "") return fallback;
    const n = Number(raw);
    return Number.isFinite(n) ? n : fallback;
  }

  function readDetectSettings(): {
    clockError: number;
    uartMid: number;
    hysteresis: boolean;
    schmitt: SchmittKind;
    vil: number;
    vih: number;
    py32: boolean;
  } {
    const clockError = Math.max(0, Number(($("clock-err") as HTMLInputElement).value) || 0) / 100;
    const uartMid = Math.max(1, Number(($("uart-mid") as HTMLInputElement).value) || SIMPLE.midV);
    const hysteresis = ($("uart-hyst") as HTMLInputElement).checked;
    const hystPick = document.querySelector<HTMLInputElement>('input[name="hystmode"]:checked')?.value;
    const schmitt: SchmittKind = hystPick === "worst" ? "worst" : hystPick === "custom" ? "custom" : "nominal";
    const vil = readVolts("hyst-vil", uartMid * (SIMPLE.vilFrac / 0.5));
    const vih = readVolts("hyst-vih", uartMid * (SIMPLE.vihFrac / 0.5));
    const py32 = ($("uart-py32") as HTMLInputElement).checked;
    return { clockError, uartMid, hysteresis, schmitt, vil, vih, py32 };
  }

  function uartModeLabel(py32: boolean): string {
    return py32 ? "PY32 16×" : "mid-bit";
  }

  function hystLabel(on: boolean, schmitt: SchmittKind = "nominal", vil = 5.1, vih = 11.9): string {
    if (!on) return "Schmitt off";
    if (schmitt === "worst") return "Schmitt 0.26/0.79";
    if (schmitt === "custom") {
      const lo = Math.min(vil, vih);
      const hi = Math.max(vil, vih);
      return `Schmitt ${lo.toFixed(1)}/${hi.toFixed(1)} V`;
    }
    return "Schmitt 0.3/0.7";
  }

  function syncHystFields(): void {
    const on = ($("uart-hyst") as HTMLInputElement).checked;
    const custom = document.querySelector<HTMLInputElement>('input[name="hystmode"]:checked')?.value === "custom";
    for (const el of document.querySelectorAll<HTMLInputElement>('input[name="hystmode"]')) {
      el.disabled = !on;
    }
    ($("hyst-vil") as HTMLInputElement).disabled = !on || !custom;
    ($("hyst-vih") as HTMLInputElement).disabled = !on || !custom;
  }

  function syncTapDriveFields(): void {
    const on = ($("tap-drive") as HTMLInputElement).checked;
    ($("tap-n") as HTMLInputElement).disabled = true;
    for (const id of ["tap-vhi", "tap-vlo", "tap-hz", "tap-duty"]) {
      ($(id) as HTMLInputElement).disabled = !on;
    }
  }

  const maxSweepAxis = 80;

  function readSpan(id: string): { start: number; end: number; steps: number } {
    return {
      start: Number(($(`${id}-start`) as HTMLInputElement).value),
      end: Number(($(`${id}-end`) as HTMLInputElement).value),
      steps: Number(($(`${id}-steps`) as HTMLInputElement).value),
    };
  }

  function readLengths(id: string): number[] {
    const start = Number(($(`${id}-start`) as HTMLInputElement).value);
    const end = Number(($(`${id}-end`) as HTMLInputElement).value);
    const steps = Number(($(`${id}-steps`) as HTMLInputElement).value);
    return sweepLengths(start, end, steps);
  }

  function axisError(name: string, count: number): string | null {
    if (count <= 0) return `Enter a valid ${name} range.`;
    if (count > maxSweepAxis) return `${name} is ${count} points. Use at most ${maxSweepAxis}.`;
    return null;
  }

  function midRangeText(mids: number[]): string {
    if (mids.length === 0) return "UART mid";
    const last = mids[mids.length - 1]!;
    if (uartMidLabel(last) === "150/39" && mids.length > 1) {
      return `UART mid ${uartMidLabel(mids[0]!)}–${uartMidLabel(mids[mids.length - 2]!)} + 150/39`;
    }
    return `UART mid ${uartMidLabel(mids[0]!)}–${uartMidLabel(last)}`;
  }

  function sweepReadoutIdle(): string {
    const span = readSpan("sweep-mid");
    const mids = sweepUartMids(span.start, span.end, span.steps);
    return `${midRangeText(mids)} · failed/tried`;
  }

  function clockReadoutIdle(): string {
    const span = readSpan("clock-err");
    const errs = sweepClockErrors(span.start, span.end, span.steps);
    if (errs.length === 0) return "UART clock · failed/tried";
    return `UART ${clockErrLabel(errs[0]!)}–${clockErrLabel(errs[errs.length - 1]!)} (Scope mid) · failed/tried`;
  }

  function redrawSweep(): void {
    renderSweepTable($("sweep-table"), sweepUart);
  }

  function redrawClockSweep(): void {
    renderClockSweepTable($("clock-table"), clockUart);
  }

  function pdReadoutIdle(): string {
    const span = readSpan("pd-ma");
    const pds = sweepPullDowns(span.start, span.end, span.steps);
    if (pds.length === 0) return "UART pull-down · failed/tried";
    return `UART ${pullDownLabel(pds[0]!)}–${pullDownLabel(pds[pds.length - 1]!)} · failed/tried`;
  }

  function redrawPdSweep(): void {
    renderPdSweepTable($("pd-table"), pdUart);
  }

  function puReadoutIdle(): string {
    const span = readSpan("pu-ma");
    const pus = sweepPullUps(span.start, span.end, span.steps);
    if (pus.length === 0) return "UART pull-up · failed/tried";
    return `UART ${pullUpSweepLabel(pus[0]!)}–${pullUpSweepLabel(pus[pus.length - 1]!)} · failed/tried`;
  }

  function redrawPuSweep(): void {
    renderPuSweepTable($("pu-table"), puUart);
  }

  function slewReadoutIdle(): string {
    const span = readSpan("slew-ptc");
    const corners = sweepSlewCases(span.start, span.end, span.steps);
    const ohms = [...new Set(corners.map((c) => c.rPtc))];
    if (ohms.length === 0) return "Slew · failed/tried";
    return `Fast / Typical / Slow × ${ohms.map((ohm) => ptcLabel(ohm)).join(", ")} · failed/tried`;
  }

  function redrawSlewSweep(): void {
    renderSlewSweepTable($("slew-table"), slewUart);
  }

  function ptcReadoutIdle(): string {
    const span = readSpan("ptc-ohm");
    const ohms = sweepPtcResistances(span.start, span.end, span.steps);
    if (ohms.length === 0) return "PTC · failed/tried";
    return `PTC ${ptcLabel(ohms[0]!)}–${ptcLabel(ohms[ohms.length - 1]!)} · failed/tried`;
  }

  function redrawPtcSweep(): void {
    renderPtcSweepTable($("ptc-table"), ptcUart);
  }

  function serReadoutIdle(): string {
    const span = readSpan("ser-ohm");
    const ohms = sweepSeriesResistances(span.start, span.end, span.steps);
    if (ohms.length === 0) return "Series · failed/tried";
    return `β ${ohms[0]}–${ohms[ohms.length - 1]} · failed/tried`;
  }

  function redrawSerSweep(): void {
    renderSeriesSweepTable($("ser-table"), serUart);
  }

  function volReadoutIdle(): string {
    const span = readSpan("vol-off");
    const vols = sweepGroundOffsets(span.start, span.end, span.steps);
    if (vols.length === 0) return "Ground offset · failed/tried";
    return `Ground offset ${groundOffsetLabel(vols[0]!)}–${groundOffsetLabel(vols[vols.length - 1]!)} · failed/tried`;
  }

  function noiseReadoutIdle(): string {
    const span = readSpan("noise-mv");
    const levels = sweepNoiseLevels(span.start, span.end, span.steps);
    if (levels.length === 0) return "Noise · failed/tried";
    return `Noise ${noiseLabel(levels[0]!)}–${noiseLabel(levels[levels.length - 1]!)} · failed/tried`;
  }

  function redrawNoiseSweep(): void {
    renderNoiseSweepTable($("noise-table"), noiseUart);
  }

  function scopeTapR(): number {
    const v = Number(($("tap-r") as HTMLInputElement).value);
    return Number.isFinite(v) && v > 0 ? v : req.tapR;
  }

  function tapsReadoutIdle(): string {
    const span = readSpan("taps-n");
    const counts = sweepTapCounts(span.start, span.end, span.steps);
    if (counts.length === 0) return "Taps · failed/tried";
    const r = scopeTapR();
    return `Taps ${tapCountLabel(counts[0]!, r)}–${tapCountLabel(counts[counts.length - 1]!, r)} · failed/tried`;
  }

  function redrawTapSweep(): void {
    renderTapSweepTable($("taps-table"), tapsUart, scopeTapR());
  }

  function offsReadoutIdle(): string {
    const gnd = offsetLevels(req.vLowMin, req.vLowMax);
    const supply = offsetLevels(req.vSupplyOffMin, req.vSupplyOffMax);
    const n = offsetPairs(req.ctlNearSupply).length;
    const place = req.ctlNearSupply ? "controller near supply · " : "";
    return `${place}${n} corners · GND ${groundOffsetLabel(gnd.min)} / ${groundOffsetLabel(gnd.mid)} / ${groundOffsetLabel(gnd.max)} · rail ${signedVolts(supply.min)} / ${signedVolts(supply.mid)} / ${signedVolts(supply.max)}`;
  }

  function redrawOffSweep(): void {
    renderOffSweepTable($("offs-table"), offsUart, req.vLowMin, req.vLowMax, req.vSupplyOffMin, req.vSupplyOffMax);
  }

  function refreshSweepReadouts(): void {
    $("sweep-readout").textContent = sweepReadoutIdle();
    $("clock-readout").textContent = clockReadoutIdle();
    $("pd-readout").textContent = pdReadoutIdle();
    $("pu-readout").textContent = puReadoutIdle();
    $("slew-readout").textContent = slewReadoutIdle();
    $("ptc-readout").textContent = ptcReadoutIdle();
    $("ser-readout").textContent = serReadoutIdle();
    $("vol-readout").textContent = volReadoutIdle();
    $("offs-readout").textContent = offsReadoutIdle();
    $("noise-readout").textContent = noiseReadoutIdle();
    $("taps-readout").textContent = tapsReadoutIdle();
  }

  function redrawVolSweep(): void {
    renderVolSweepTable($("vol-table"), volUart);
  }

  function syncLegendButtons(): void {
    for (const btn of $("scope-legend").querySelectorAll<HTMLButtonElement>("button[data-trace]")) {
      const id = btn.dataset.trace as ScopeTraceId | undefined;
      if (!id || !(id in traces)) continue;
      const on = traces[id];
      btn.classList.toggle("on", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    }
  }

  function applyReceiverMode(): void {
    traces.gpio = true;
    syncLegendButtons();
    const shown = readDetectSettings();
    renderDetectAlgo($("detect-algo"), shown.uartMid, shown.hysteresis, shown.py32, shown.schmitt, { vil: shown.vil, vih: shown.vih });
    refreshSweepReadouts();
    if (!$("page-sweep").hidden) redrawSweep();
    if (!$("page-clock").hidden) redrawClockSweep();
    if (!$("page-pd").hidden) redrawPdSweep();
    if (!$("page-pu").hidden) redrawPuSweep();
    if (!$("page-slew").hidden) redrawSlewSweep();
    if (!$("page-ptc").hidden) redrawPtcSweep();
    if (!$("page-ser").hidden) redrawSerSweep();
    if (!$("page-vol").hidden) redrawVolSweep();
    if (!$("page-offs").hidden) redrawOffSweep();
    if (!$("page-noise").hidden) redrawNoiseSweep();
    if (!$("page-taps").hidden) redrawTapSweep();
    drawAll();
  }

  function syncDetectAlgo(): void {
    const settings = readDetectSettings();
    renderDetectAlgo($("detect-algo"), settings.uartMid, settings.hysteresis, settings.py32, settings.schmitt, { vil: settings.vil, vih: settings.vih });
  }

  function refreshScopeDecode(): void {
    const settings = readDetectSettings();
    syncDetectAlgo();
    if (result && scopeUart) {
      scopeUart = {
        ...scopeUart,
        midV: settings.uartMid,
        hysteresis: settings.hysteresis,
        schmitt: settings.schmitt,
        vil: settings.vil,
        vih: settings.vih,
        py32: settings.py32,
      };
      overlay = detectUart(req, result, scopeUart).overlay;
    }
    drawAll();
  }

  async function runNow(): Promise<void> {
    abortDetect();
    readForm();
    schematic.redraw();
    const id = ++runId;
    const status = $("run-status");
    const btn = $("btn-run") as HTMLButtonElement;
    status.textContent = "Computing…";
    btn.disabled = true;
    try {
      const next = await client.run({ ...req, cable: { ...req.cable }, circuit: { ...req.circuit }, bits: [...req.bits] }, (f) => {
        if (id !== runId) return;
        status.textContent = `Computing ${(f * 100).toFixed(0)}%`;
      });
      if (id !== runId) return;
      result = next;
      playhead = 0;
      schematic.redraw();
      const settings = readDetectSettings();
      const rng = mulberry32((Math.random() * 1e9) | 0);
      const uart = pickUart(rng, req.baud, settings.clockError, settings.uartMid, settings.hysteresis, settings.py32, settings.schmitt, { vil: settings.vil, vih: settings.vih });
      scopeUart = uart;
      overlay = detectUart(req, next, uart).overlay;
      status.textContent = `Done in ${next.elapsedMs.toFixed(0)} ms`;
      applyReceiverMode();
    } catch (err) {
      if (id !== runId) return;
      if (err instanceof Error && err.message === "cancelled") return;
      status.textContent = err instanceof Error ? err.message : "Simulation failed";
    } finally {
      if (id === runId) btn.disabled = false;
    }
  }

  function scheduleRun(): void {
    window.clearTimeout(debounceTimer);
    debounceTimer = window.setTimeout(() => void runNow(), 140);
  }

  writeForm();
  schematic.redraw();
  drawAll();
  void runNow();

  for (const id of [
    "bits", "baud", "duty", "pos-ctl", "pos-dev", "length", "r-km", "l-uhm", "c-pfm", "tan-d",
    "ilim", "vsup", "rin", "tap-n", "tap-r", "tap-drive", "tap-vhi", "tap-vlo", "tap-hz", "tap-duty", "cpin",
    "rx-filter", "rx-c",
    "vth25", "t-node", "vcc", "rc-tol", "crss-k", "cgs-k", "t-ctl", "cap-tol", "beta", "keep-alive", "ileak", "rptc",
    "vlow-min", "vlow-max", "ctl-near-supply", "vsup-off-min", "vsup-off-max",
    "noise", "body-diode", "tvs",
  ]) {
    $(id).addEventListener("change", () => {
      readForm();
      schematic.redraw();
      drawAll();
      scheduleRun();
    });
  }
  $("discharged").addEventListener("change", () => {
    readForm();
    scheduleRun();
  });
  $("cable-preset").addEventListener("change", () => {
    const id = ($("cable-preset") as HTMLSelectElement).value;
    if (id === "custom") {
      syncSubtitle();
      return;
    }
    applyPreset(id as CablePresetId);
    schematic.redraw();
    void runNow();
  });
  for (const el of document.querySelectorAll('input[name="mode"], input[name="tx"]')) {
    el.addEventListener("change", () => {
      readForm();
      schematic.redraw();
      void runNow();
    });
  }
  $("btn-run").addEventListener("click", () => void runNow());

  $("uart-mid").addEventListener("input", () => syncDetectAlgo());
  $("uart-mid").addEventListener("change", () => refreshScopeDecode());
  $("uart-hyst").addEventListener("change", () => {
    syncHystFields();
    refreshScopeDecode();
  });
  for (const el of document.querySelectorAll('input[name="hystmode"]')) {
    el.addEventListener("change", () => {
      syncHystFields();
      refreshScopeDecode();
    });
  }
  $("hyst-vil").addEventListener("input", () => syncDetectAlgo());
  $("hyst-vih").addEventListener("input", () => syncDetectAlgo());
  $("hyst-vil").addEventListener("change", () => refreshScopeDecode());
  $("hyst-vih").addEventListener("change", () => refreshScopeDecode());
  $("uart-py32").addEventListener("change", () => refreshScopeDecode());

  $("btn-detect").addEventListener("click", () => void runDetection());

  async function runDetection(): Promise<void> {
    readForm();
    const gen = ++detectGen;
    const settings = readDetectSettings();
    const cases = generateDetectCases(DETECT.caseCount);
    const list = $("detect-results");
    const summary = $("detect-summary");
    const btn = $("btn-detect") as HTMLButtonElement;
    const status = $("run-status");
    const btnRun = $("btn-run") as HTMLButtonElement;
    resetDetectList(list);
    renderDetectSummary(summary, 0, cases.length, 0, true);
    btn.disabled = true;
    btnRun.disabled = true;
    btn.textContent = "Testing…";
    let passUart = 0;
    const rng = mulberry32((Math.random() * 1e9) | 0);
    try {
      for (let i = 0; i < cases.length; i++) {
        if (gen !== detectGen) return;
        const c = cases[i]!;
        const caseReq = cloneRequestForCase(req, c);
        status.textContent = `Detect ${i + 1} / ${cases.length}`;
        const sim = await client.run(caseReq, () => undefined);
        if (gen !== detectGen) return;
        const uart = pickUart(rng, req.baud, settings.clockError, settings.uartMid, settings.hysteresis, settings.py32, settings.schmitt, { vil: settings.vil, vih: settings.vih });
        const decoded = detectUart(caseReq, sim, uart);
        if (decoded.outcome.pass) passUart++;
        const row: DetectRow = {
          detectCase: c,
          outcome: decoded.outcome,
          result: sim,
          overlay: decoded.overlay,
          bits: [...caseReq.bits],
        };
        appendDetectRow(list, row, (picked) => inspectDetect(picked));
        renderDetectSummary(summary, i + 1, cases.length, passUart, true);
        result = sim;
        overlay = decoded.overlay;
        playhead = 0;
        req.bits = [...caseReq.bits];
        ($("bits") as HTMLInputElement).value = req.bits.join("");
        applyReceiverMode();
      }
      if (gen !== detectGen) return;
      renderDetectSummary(summary, cases.length, cases.length, passUart, false);
      status.textContent = `Detection  UART ${passUart} / ${cases.length}`;
    } catch (err) {
      if (gen !== detectGen) return;
      if (err instanceof Error && err.message === "cancelled") return;
      status.textContent = err instanceof Error ? err.message : "Detection failed";
    } finally {
      if (gen === detectGen) {
        btn.disabled = false;
        btnRun.disabled = false;
        btn.textContent = "Run detection test";
      }
    }
  }

  function inspectDetect(row: DetectRow): void {
    abortDetect();
    req.bits = [...row.bits];
    ($("bits") as HTMLInputElement).value = req.bits.join("");
    result = row.result;
    overlay = row.overlay;
    playhead = 0;
    $("run-status").textContent = row.outcome.pass
      ? `Case ${row.detectCase.id}  UART  PASS`
      : `Case ${row.detectCase.id}  ${row.outcome.reason}`;
    applyReceiverMode();
  }

  const scope = $("scope") as HTMLCanvasElement;
  scope.addEventListener("pointermove", (ev) => {
    const tEnd = result?.tEnd ?? (req.idleBits + req.bits.length + req.tailBits) / req.baud;
    hoverT = timeFromPointer(scope, ev.clientX, tEnd);
    drawAll();
  });
  scope.addEventListener("pointerleave", () => {
    hoverT = null;
    drawAll();
  });
  scope.addEventListener("click", (ev) => {
    const tEnd = result?.tEnd ?? 0;
    playhead = timeFromPointer(scope, ev.clientX, tEnd);
    drawAll();
  });

  $("scope-legend").addEventListener("click", (ev) => {
    const btn = (ev.target as HTMLElement).closest<HTMLButtonElement>("button[data-trace]");
    if (!btn) return;
    const id = btn.dataset.trace as ScopeTraceId | undefined;
    if (!id || !(id in traces)) return;
    traces[id] = !traces[id];
    btn.classList.toggle("on", traces[id]);
    btn.setAttribute("aria-pressed", traces[id] ? "true" : "false");
    drawAll();
  });

  const scrub = $("scrub") as HTMLInputElement;
  scrub.addEventListener("input", () => {
    const tEnd = result?.tEnd ?? 0;
    playhead = (Number(scrub.value) / 1000) * tEnd;
    drawAll();
  });

  const btnPlay = $("btn-play") as HTMLButtonElement;
  btnPlay.addEventListener("click", () => {
    playing = !playing;
    btnPlay.textContent = playing ? "Pause" : "Play";
    playFrom = performance.now();
    if (playing) requestAnimationFrame(tick);
  });

  function tick(now: number): void {
    if (!playing || !result) return;
    const dt = Math.min(0.05, (now - playFrom) / 1000);
    playFrom = now;
    const windowS = 4;
    playhead += (result.tEnd / windowS) * dt;
    if (playhead > result.tEnd) playhead = 0;
    drawAll();
    requestAnimationFrame(tick);
  }

  const ro = new ResizeObserver(() => {
    drawAll();
  });
  for (const id of ["scope", "spatial", "heatmap"]) ro.observe($(id));

  function showPage(name: "scope" | "sweep" | "clock" | "pd" | "pu" | "slew" | "ptc" | "ser" | "vol" | "offs" | "noise" | "taps" | "scan"): void {
    $("page-scope").hidden = name !== "scope";
    $("page-sweep").hidden = name !== "sweep";
    $("page-clock").hidden = name !== "clock";
    $("page-pd").hidden = name !== "pd";
    $("page-pu").hidden = name !== "pu";
    $("page-slew").hidden = name !== "slew";
    $("page-ptc").hidden = name !== "ptc";
    $("page-ser").hidden = name !== "ser";
    $("page-vol").hidden = name !== "vol";
    $("page-offs").hidden = name !== "offs";
    $("page-noise").hidden = name !== "noise";
    $("page-taps").hidden = name !== "taps";
    $("page-scan").hidden = name !== "scan";
    ($("btn-run") as HTMLButtonElement).hidden = name !== "scope";
    $("tab-scope").classList.toggle("on", name === "scope");
    $("tab-sweep").classList.toggle("on", name === "sweep");
    $("tab-clock").classList.toggle("on", name === "clock");
    $("tab-pd").classList.toggle("on", name === "pd");
    $("tab-pu").classList.toggle("on", name === "pu");
    $("tab-slew").classList.toggle("on", name === "slew");
    $("tab-ptc").classList.toggle("on", name === "ptc");
    $("tab-ser").classList.toggle("on", name === "ser");
    $("tab-vol").classList.toggle("on", name === "vol");
    $("tab-offs").classList.toggle("on", name === "offs");
    $("tab-noise").classList.toggle("on", name === "noise");
    $("tab-taps").classList.toggle("on", name === "taps");
    $("tab-scan").classList.toggle("on", name === "scan");
    if (name === "sweep") {
      redrawSweep();
      $("sweep-readout").textContent = sweepReadoutIdle();
    } else if (name === "clock") {
      redrawClockSweep();
      $("clock-readout").textContent = clockReadoutIdle();
    } else if (name === "pd") {
      redrawPdSweep();
      $("pd-readout").textContent = pdReadoutIdle();
    } else if (name === "pu") {
      redrawPuSweep();
      $("pu-readout").textContent = puReadoutIdle();
    } else if (name === "slew") {
      redrawSlewSweep();
      $("slew-readout").textContent = slewReadoutIdle();
    } else if (name === "ptc") {
      redrawPtcSweep();
      $("ptc-readout").textContent = ptcReadoutIdle();
    } else if (name === "ser") {
      redrawSerSweep();
      $("ser-readout").textContent = serReadoutIdle();
    } else if (name === "vol") {
      redrawVolSweep();
      $("vol-readout").textContent = volReadoutIdle();
    } else if (name === "offs") {
      redrawOffSweep();
      $("offs-readout").textContent = offsReadoutIdle();
    } else if (name === "noise") {
      redrawNoiseSweep();
      $("noise-readout").textContent = noiseReadoutIdle();
    } else if (name === "taps") {
      redrawTapSweep();
      $("taps-readout").textContent = tapsReadoutIdle();
    } else if (name === "scope") {
      drawAll();
    }
  }

  $("tab-scope").addEventListener("click", () => showPage("scope"));
  $("tab-sweep").addEventListener("click", () => showPage("sweep"));
  $("tab-clock").addEventListener("click", () => showPage("clock"));
  $("tab-pd").addEventListener("click", () => showPage("pd"));
  $("tab-pu").addEventListener("click", () => showPage("pu"));
  $("tab-slew").addEventListener("click", () => showPage("slew"));
  $("tab-ptc").addEventListener("click", () => showPage("ptc"));
  $("tab-ser").addEventListener("click", () => showPage("ser"));
  $("tab-vol").addEventListener("click", () => showPage("vol"));
  $("tab-offs").addEventListener("click", () => showPage("offs"));
  $("tab-noise").addEventListener("click", () => showPage("noise"));
  $("tab-taps").addEventListener("click", () => showPage("taps"));
  $("tab-scan").addEventListener("click", () => showPage("scan"));

  $("btn-scan").addEventListener("click", () => {
    if (scanActive) {
      scanGen += 1;
      client.cancel();
      scanActive = false;
      ($("btn-scan") as HTMLButtonElement).textContent = "Start scan";
      ($("btn-run") as HTMLButtonElement).disabled = false;
      $("scan-status").textContent = "Stopped";
      return;
    }
    void (async () => {
      stopSweeps();
      abortDetect();
      const gen = ++scanGen;
      scanActive = true;
      ($("btn-scan") as HTMLButtonElement).textContent = "Stop scan";
      ($("btn-run") as HTMLButtonElement).disabled = true;
      try {
        await runAdvancedScan({
          alive: () => gen === scanGen,
          readBase: () => {
            readForm();
            return req;
          },
          readUart: () => readDetectSettings(),
          run: (caseReq, onProgress) => client.run(caseReq, onProgress),
          onUpdate: (state) => {
            renderScan(state, { pdMode: req.pdMode, clockPct: readDetectSettings().clockError * 100 });
          },
        });
      } catch (err) {
        if (gen === scanGen && !(err instanceof Error && err.message === "cancelled")) {
          $("scan-status").textContent = err instanceof Error ? err.message : "Scan failed";
        }
      } finally {
        if (gen === scanGen) {
          scanActive = false;
          ($("btn-scan") as HTMLButtonElement).textContent = "Start scan";
          ($("btn-run") as HTMLButtonElement).disabled = false;
        }
      }
    })();
  });

  function onSweepClick(kind: SweepKind, run: () => Promise<void>): void {
    if (activeSweep === kind) {
      stopSweeps();
      return;
    }
    if (activeSweep) return;
    void run();
  }
  $("btn-sweep").addEventListener("click", () => onSweepClick("sweep", runSweep));
  $("btn-clock").addEventListener("click", () => onSweepClick("clock", runClockSweep));
  $("btn-pd").addEventListener("click", () => onSweepClick("pd", runPdSweep));
  $("btn-pu").addEventListener("click", () => onSweepClick("pu", runPuSweep));
  $("btn-slew").addEventListener("click", () => onSweepClick("slew", runSlewSweep));
  $("btn-ptc").addEventListener("click", () => onSweepClick("ptc", runPtcSweep));
  $("btn-ser").addEventListener("click", () => onSweepClick("ser", runSerSweep));
  $("btn-vol").addEventListener("click", () => onSweepClick("vol", runVolSweep));
  $("btn-offs").addEventListener("click", () => onSweepClick("offs", runOffsSweep));
  $("btn-noise").addEventListener("click", () => onSweepClick("noise", runNoiseSweep));
  $("btn-taps").addEventListener("click", () => onSweepClick("taps", runTapSweep));
  for (const input of document.querySelectorAll<HTMLInputElement>(".sweep-range input")) {
    input.addEventListener("input", refreshSweepReadouts);
  }

  function blankPoints(lengths: number[]) {
    return lengths.map((length) => makePoint(length, 0, 0));
  }

  function recordSweepCell(
    series: { points: ReturnType<typeof makePoint>[] }[],
    row: number,
    col: number,
    fails: number,
    tried: number,
    length: number,
  ): void {
    for (const entry of series) for (const cell of entry.points) cell.last = false;
    const point = makePoint(length, fails, tried);
    point.last = true;
    series[col]!.points[row] = point;
  }

  function sweepLengthRequest(length: number) {
    return {
      ...req,
      cable: { ...req.cable, length },
      controllerPos: 0,
      devicePos: length,
      segments: sweepSegmentCount(length, req.mode),
      skipSpatial: true as const,
      dtMax: req.mode === "simple" ? SWEEP.dtMax : undefined,
    };
  }

  function detectorOpts(
    settings: ReturnType<typeof readDetectSettings>,
    clockError: number,
    phase: number,
    midV: number,
  ) {
    return {
      baudNom: req.baud,
      clockError,
      oversample: SIMPLE.oversample,
      midV,
      hysteresis: settings.hysteresis,
      schmitt: settings.schmitt,
      vil: settings.vil,
      vih: settings.vih,
      py32: settings.py32,
      phase,
    };
  }

  function bindSweepFrames(rng: () => number, frameId: string): (pass: number) => ReturnType<typeof sweepFrameForPass> {
    const el = $(frameId);
    el.textContent = "";
    return (pass) => {
      const frame = sweepFrameForPass(pass, rng);
      el.textContent = frame.text;
      return frame;
    };
  }

  function sweepIntro(
    tail: string,
    noiseNote = `${(req.noiseRms ?? 0) * 1000} mV RMS`,
    tapNote = `taps ${TAP_DRAW_MIN}–${TAP_DRAW_MAX}, one 171 kΩ and the rest ${(req.tapR / 1000).toFixed(0)} kΩ`,
    close = `Each pass keeps its ${SWEEP.frameBytes}-byte frame (00, FF, 55, AA, then random; every tenth pass is 00, AA, 55, or FF). A cell that joins the frontier late replays the saved frames it missed.`,
    edgeDraw: "all" | "no-vth" | "no-ptc" | "no-beta" | "controller" = "all",
    tapDraw = true,
    puDraw = true,
  ): string {
    const preset = matchCablePreset(req.cable);
    const cableName = preset === "custom" ? "custom cable" : cablePresets.find((p) => p.id === preset)?.label ?? preset;
    const draw =
      edgeDraw === "controller"
        ? "Each capture draws min, mid, or max for controller temperature, slope-cap tolerance, and pull-up gain. "
        : edgeDraw === "no-vth"
          ? "Each capture draws min, mid, or max for every edge parameter except Vth, which is the column. "
          : edgeDraw === "no-ptc"
            ? "Each capture draws min, mid, or max for every edge parameter except the PTC, which is the column. "
            : edgeDraw === "no-beta"
              ? "Each capture draws min, mid, or max for every edge parameter except pull-up gain, which is the column. "
              : "Each capture draws min, mid, or max, independently, for Vth, device temperature, VCC, RC tolerance, Crss, Cgs, PTC, controller temperature, slope-cap tolerance, and pull-up gain. ";
    const taps = tapDraw ? `Each capture draws ${TAP_DRAW_MIN}–${TAP_DRAW_MAX} bus taps. ` : "";
    const pullUp = puDraw
      ? `Pull-up is ${(req.edge.iLimit25 * 1000).toFixed(1)} mA at 25 °C. `
      : "This sweep keeps the pull-up of its column. ";
    const rxNote = req.rxFilter ? ` · RX filter ${((req.rxFilterC ?? 0) * 1e12).toFixed(0)} pF` : "";
    return (
      `${req.mode === "simple" ? "Simple RC" : "Reflections"} · ${cableName} · ${req.baud / 1000} kbaud · ` +
      `${tapNote}${rxNote} · ${noiseNote} · ${tail} · ` +
      draw +
      taps +
      pullUp +
      close
    );
  }

  async function runSweep(): Promise<void> {
    const lengths = readLengths("sweep-len");
    const mid = readSpan("sweep-mid");
    const mids = sweepUartMids(mid.start, mid.end, mid.steps);
    const problem = axisError("Length", lengths.length) ?? axisError("UART mid", mids.length);
    if (problem) {
      $("sweep-status").textContent = problem;
      return;
    }
    abortDetect();
    runId += 1;
    clockGen += 1;
    pdGen += 1;
    puGen += 1;
    slewGen += 1;
    ptcGen += 1;
    serGen += 1;
    volGen += 1;
    noiseGen += 1;
    tapGen += 1;
    offsGen += 1;
    readForm();
    const gen = ++sweepGen;
    const settings = readDetectSettings();
    const status = $("run-status");
    const local = $("sweep-status");
    lockSweepButtons("sweep");
    sweepUart = mids.map((mid) => ({ mid, points: blankPoints(lengths) }));
    redrawSweep();
    $("sweep-readout").textContent = sweepReadoutIdle();
    const rng = mulberry32((Math.random() * 1e9) | 0);
    const frameForPass = bindSweepFrames(rng, "sweep-frame");
    $("sweep-settings").textContent = sweepIntro(
      `±${(settings.clockError * 100).toFixed(1)}% UART clock · ${hystLabel(settings.hysteresis, settings.schmitt, settings.vil, settings.vih)} · ${uartModeLabel(settings.py32)} · ${midRangeText(mids)}. Every UART mid shares each capture`,
      undefined,
      undefined,
      `Each pass keeps its ${SWEEP.frameBytes}-byte frame (00, FF, 55, AA, then random; every tenth pass is 00, AA, 55, or FF). One capture updates every cell in that length row, including red cells. A cell that joins the frontier late replays the saved frames it missed.`,
    );
    try {
      const outcome = await runFrontier({
        alive: () => gen === sweepGen,
        rowCount: lengths.length,
        columnCount: mids.length,
        fillRow: true,
        frameForPass,
        onCell: (row, col, fails, tried) => {
          recordSweepCell(sweepUart, row, col, fails, tried, lengths[row]!);
          status.textContent = `Sweep ${lengths[row]} m  ${uartMidLabel(mids[col]!)}  ${fails}/${tried}`;
          local.textContent = `${fails}/${tried}  ·  ${lengths[row]} m  ·  ${uartMidLabel(mids[col]!)}`;
          redrawSweep();
        },
        runGroup: async (row, frame, cols, report) => {
          const base = sweepLengthRequest(lengths[row]!);
          const caseReq = cloneRequestForCase(base, frame);
          caseReq.segments = base.segments;
          caseReq.dtMax = base.dtMax;
          applyEdgeDraw(caseReq, rng);
          const sim = await client.run(caseReq, () => undefined);
          if (gen !== sweepGen) return;
          const uartBase = pickUart(rng, req.baud, settings.clockError, settings.uartMid, settings.hysteresis, settings.py32, settings.schmitt, { vil: settings.vil, vih: settings.vih });
          for (const col of cols) {
            if (gen !== sweepGen) return;
            report(col, runSimpleDetector(caseReq, sim, { ...uartBase, midV: mids[col]! }).pass);
          }
        },
      });
      if (gen !== sweepGen) return;
      status.textContent = outcome === "done" ? `Sweep settled  ${lengths.length} lengths` : "Stopped";
      local.textContent = outcome === "done" ? "No green frontier cells left" : "Stopped";
    } catch (err) {
      if (gen !== sweepGen) return;
      if (err instanceof Error && err.message === "cancelled") return;
      status.textContent = err instanceof Error ? err.message : "Sweep failed";
    } finally {
      if (gen === sweepGen) releaseSweepButtons();
    }
  }

  async function runClockSweep(): Promise<void> {
    const lengths = readLengths("clock-len");
    const err = readSpan("clock-err");
    const errs = sweepClockErrors(err.start, err.end, err.steps);
    const problem = axisError("Length", lengths.length) ?? axisError("Clock error", errs.length);
    if (problem) {
      $("clock-status").textContent = problem;
      return;
    }
    abortDetect();
    runId += 1;
    sweepGen += 1;
    pdGen += 1;
    puGen += 1;
    slewGen += 1;
    ptcGen += 1;
    serGen += 1;
    volGen += 1;
    noiseGen += 1;
    tapGen += 1;
    offsGen += 1;
    readForm();
    const gen = ++clockGen;
    const settings = readDetectSettings();
    const status = $("run-status");
    const local = $("clock-status");
    lockSweepButtons("clock");
    clockUart = errs.map((errPct) => ({ errPct, points: blankPoints(lengths) }));
    redrawClockSweep();
    $("clock-readout").textContent = clockReadoutIdle();
    const rng = mulberry32((Math.random() * 1e9) | 0);
    const frameForPass = bindSweepFrames(rng, "clock-frame");
    $("clock-settings").textContent = sweepIntro(
      `UART mid ${settings.uartMid.toFixed(1)} V · ${hystLabel(settings.hysteresis, settings.schmitt, settings.vil, settings.vih)} · ${uartModeLabel(settings.py32)} · UART clock ${clockErrLabel(errs[0]!)}–${clockErrLabel(errs[errs.length - 1]!)}. Each capture draws one random sign`,
      undefined,
      undefined,
      `Each pass keeps its ${SWEEP.frameBytes}-byte frame (00, FF, 55, AA, then random; every tenth pass is 00, AA, 55, or FF). One capture updates every cell in that length row, including red cells. A cell that joins the frontier late replays the saved frames it missed.`,
    );
    try {
      const outcome = await runFrontier({
        alive: () => gen === clockGen,
        rowCount: lengths.length,
        columnCount: errs.length,
        fillRow: true,
        frameForPass,
        onCell: (row, col, fails, tried) => {
          recordSweepCell(clockUart, row, col, fails, tried, lengths[row]!);
          status.textContent = `Clock sweep ${lengths[row]} m  ${clockErrLabel(errs[col]!)}  ${fails}/${tried}`;
          local.textContent = `${fails}/${tried}  ·  ${lengths[row]} m  ·  ${clockErrLabel(errs[col]!)}`;
          redrawClockSweep();
        },
        runGroup: async (row, frame, cols, report) => {
          const base = sweepLengthRequest(lengths[row]!);
          const caseReq = cloneRequestForCase(base, frame);
          caseReq.segments = base.segments;
          caseReq.dtMax = base.dtMax;
          applyEdgeDraw(caseReq, rng);
          const sim = await client.run(caseReq, () => undefined);
          if (gen !== clockGen) return;
          const sign = rng() < 0.5 ? -1 : 1;
          const phase = rng();
          for (const col of cols) {
            if (gen !== clockGen) return;
            report(col, runSimpleDetector(caseReq, sim, detectorOpts(settings, sign * (errs[col]! / 100), phase, settings.uartMid)).pass);
          }
        },
      });
      if (gen !== clockGen) return;
      status.textContent = outcome === "done" ? `Clock sweep settled  ${lengths.length} lengths` : "Stopped";
      local.textContent = outcome === "done" ? "No green frontier cells left" : "Stopped";
    } catch (err) {
      if (gen !== clockGen) return;
      if (err instanceof Error && err.message === "cancelled") return;
      status.textContent = err instanceof Error ? err.message : "Clock sweep failed";
    } finally {
      if (gen === clockGen) releaseSweepButtons();
    }
  }

  async function runPdSweep(): Promise<void> {
    const lengths = readLengths("pd-len");
    const ma = readSpan("pd-ma");
    const currents = sweepPullDowns(ma.start, ma.end, ma.steps);
    const problem = axisError("Length", lengths.length) ?? axisError("Pull-down", currents.length);
    if (problem) {
      $("pd-status").textContent = problem;
      return;
    }
    abortDetect();
    runId += 1;
    sweepGen += 1;
    clockGen += 1;
    slewGen += 1;
    ptcGen += 1;
    serGen += 1;
    volGen += 1;
    noiseGen += 1;
    tapGen += 1;
    offsGen += 1;
    puGen += 1;
    readForm();
    const gen = ++pdGen;
    const settings = readDetectSettings();
    const status = $("run-status");
    const local = $("pd-status");
    lockSweepButtons("pd");
    pdUart = currents.map((ma) => ({ ma, points: blankPoints(lengths) }));
    redrawPdSweep();
    $("pd-readout").textContent = pdReadoutIdle();
    const rng = mulberry32((Math.random() * 1e9) | 0);
    const frameForPass = bindSweepFrames(rng, "pd-frame");
    $("pd-settings").textContent = sweepIntro(
      `±${(settings.clockError * 100).toFixed(1)}% clock · UART mid ${settings.uartMid.toFixed(1)} V · ${hystLabel(settings.hysteresis, settings.schmitt, settings.vil, settings.vih)} · ${uartModeLabel(settings.py32)} · Vth ${currents[0]}–${currents[currents.length - 1]} V. Each threshold is a new simulation`,
      undefined,
      undefined,
      undefined,
      "no-vth",
    );
    try {
      const outcome = await runFrontier({
        alive: () => gen === pdGen,
        rowCount: lengths.length,
        columnCount: currents.length,
        frameForPass,
        onCell: (row, col, fails, tried) => {
          recordSweepCell(pdUart, row, col, fails, tried, lengths[row]!);
          status.textContent = `Vth ${currents[col]} V  ${lengths[row]} m  ${fails}/${tried}`;
          local.textContent = `${fails}/${tried}  ·  ${lengths[row]} m  ·  Vth ${currents[col]} V`;
          redrawPdSweep();
        },
        runGroup: async (row, frame, cols, report) => {
          const base = { ...sweepLengthRequest(lengths[row]!), pdMode: "limit" as const };
          const sign = rng() < 0.5 ? -1 : 1;
          const phase = rng();
          const drawn = pickOffsetPair(req);
          for (const col of cols) {
            if (gen !== pdGen) return;
            const caseReq = cloneRequestForCase(base, frame);
            caseReq.segments = base.segments;
            caseReq.dtMax = base.dtMax;
            caseReq.vLow = drawn.vLow;
            caseReq.vSupplyOff = drawn.vSupplyOff;
            caseReq.edge = { ...caseReq.edge, vth25: currents[col]! };
            caseReq.circuit.vth = currents[col]!;
            caseReq.pinVth = true;
            applyEdgeDraw(caseReq, rng, ["vth25"]);
            const sim = await client.run(caseReq, () => undefined);
            if (gen !== pdGen) return;
            report(col, runSimpleDetector(caseReq, sim, detectorOpts(settings, sign * settings.clockError, phase, settings.uartMid)).pass);
          }
        },
      });
      if (gen !== pdGen) return;
      status.textContent = outcome === "done" ? `Pull-down sweep settled  ${lengths.length} lengths` : "Stopped";
      local.textContent = outcome === "done" ? "No green frontier cells left" : "Stopped";
    } catch (err) {
      if (gen !== pdGen) return;
      if (err instanceof Error && err.message === "cancelled") return;
      status.textContent = err instanceof Error ? err.message : "Pull-down sweep failed";
    } finally {
      if (gen === pdGen) releaseSweepButtons();
    }
  }

  async function runPuSweep(): Promise<void> {
    const lengths = readLengths("pu-len");
    const ma = readSpan("pu-ma");
    const currents = sweepPullUps(ma.start, ma.end, ma.steps);
    const problem = axisError("Length", lengths.length) ?? axisError("Pull-up", currents.length);
    if (problem) {
      $("pu-status").textContent = problem;
      return;
    }
    abortDetect();
    runId += 1;
    sweepGen += 1;
    clockGen += 1;
    pdGen += 1;
    slewGen += 1;
    ptcGen += 1;
    serGen += 1;
    volGen += 1;
    noiseGen += 1;
    tapGen += 1;
    offsGen += 1;
    readForm();
    const gen = ++puGen;
    const settings = readDetectSettings();
    const status = $("run-status");
    const local = $("pu-status");
    lockSweepButtons("pu");
    puUart = currents.map((ma) => ({ ma, points: blankPoints(lengths) }));
    redrawPuSweep();
    $("pu-readout").textContent = puReadoutIdle();
    const rng = mulberry32((Math.random() * 1e9) | 0);
    const frameForPass = bindSweepFrames(rng, "pu-frame");
    $("pu-settings").textContent = sweepIntro(
      `±${(settings.clockError * 100).toFixed(1)}% clock · UART mid ${settings.uartMid.toFixed(1)} V · ${hystLabel(settings.hysteresis, settings.schmitt, settings.vil, settings.vih)} · ${uartModeLabel(settings.py32)} · ${pdSweepLabel()} · pull-up ${currents.join("/")} mA. Each current is a new simulation`,
      undefined,
      undefined,
      undefined,
      "all",
      true,
      false,
    );
    try {
      const outcome = await runFrontier({
        alive: () => gen === puGen,
        rowCount: lengths.length,
        columnCount: currents.length,
        frameForPass,
        onCell: (row, col, fails, tried) => {
          recordSweepCell(puUart, row, col, fails, tried, lengths[row]!);
          status.textContent = `Pull-up ${currents[col]} mA  ${lengths[row]} m  ${fails}/${tried}`;
          local.textContent = `${fails}/${tried}  ·  ${lengths[row]} m  ·  ${currents[col]} mA`;
          redrawPuSweep();
        },
        runGroup: async (row, frame, cols, report) => {
          const base = sweepLengthRequest(lengths[row]!);
          const sign = rng() < 0.5 ? -1 : 1;
          const phase = rng();
          const drawn = pickOffsetPair(req);
          for (const col of cols) {
            if (gen !== puGen) return;
            const caseReq = cloneRequestForCase(base, frame);
            caseReq.segments = base.segments;
            caseReq.dtMax = base.dtMax;
            caseReq.vLow = drawn.vLow;
            caseReq.vSupplyOff = drawn.vSupplyOff;
            caseReq.circuit.iLimit = currents[col]! / 1000;
            caseReq.pinIpu = true;
            applyEdgeDraw(caseReq, rng);
            const sim = await client.run(caseReq, () => undefined);
            if (gen !== puGen) return;
            report(col, runSimpleDetector(caseReq, sim, detectorOpts(settings, sign * settings.clockError, phase, settings.uartMid)).pass);
          }
        },
      });
      if (gen !== puGen) return;
      status.textContent = outcome === "done" ? `Pull-up sweep settled  ${lengths.length} lengths` : "Stopped";
      local.textContent = outcome === "done" ? "No green frontier cells left" : "Stopped";
    } catch (err) {
      if (gen !== puGen) return;
      if (err instanceof Error && err.message === "cancelled") return;
      status.textContent = err instanceof Error ? err.message : "Pull-up sweep failed";
    } finally {
      if (gen === puGen) releaseSweepButtons();
    }
  }

  async function runSlewSweep(): Promise<void> {
    const lengths = readLengths("slew-len");
    const ptc = readSpan("slew-ptc");
    const corners = sweepSlewCases(ptc.start, ptc.end, ptc.steps);
    const problem = axisError("Length", lengths.length) ?? axisError("R PTC", corners.length);
    if (problem) {
      $("slew-status").textContent = problem;
      return;
    }
    abortDetect();
    runId += 1;
    sweepGen += 1;
    clockGen += 1;
    pdGen += 1;
    puGen += 1;
    ptcGen += 1;
    serGen += 1;
    volGen += 1;
    noiseGen += 1;
    tapGen += 1;
    offsGen += 1;
    readForm();
    const gen = ++slewGen;
    const settings = readDetectSettings();
    const status = $("run-status");
    const local = $("slew-status");
    lockSweepButtons("slew");
    slewUart = corners.map((slew) => ({ slew, points: blankPoints(lengths) }));
    redrawSlewSweep();
    $("slew-readout").textContent = slewReadoutIdle();
    const rng = mulberry32((Math.random() * 1e9) | 0);
    const frameForPass = bindSweepFrames(rng, "slew-frame");
    const volNote = req.vLowMin === req.vLowMax ? `${req.vLowMin.toFixed(1)} V` : `${req.vLowMin.toFixed(1)}–${req.vLowMax.toFixed(1)} V`;
    $("slew-settings").textContent = sweepIntro(
      `±${(settings.clockError * 100).toFixed(1)}% clock · UART mid ${settings.uartMid.toFixed(1)} V · ${hystLabel(settings.hysteresis, settings.schmitt, settings.vil, settings.vih)} · ${uartModeLabel(settings.py32)} · VOL ${volNote} · Fast/Typical/Slow device stacks × ${[...new Set(corners.map((c) => ptcLabel(c.rPtc)))].join(", ")}. Each corner is a new simulation`,
      undefined,
      undefined,
      undefined,
      "controller",
    );
    try {
      const outcome = await runFrontier({
        alive: () => gen === slewGen,
        rowCount: lengths.length,
        columnCount: corners.length,
        frameForPass,
        onCell: (row, col, fails, tried) => {
          recordSweepCell(slewUart, row, col, fails, tried, lengths[row]!);
          status.textContent = `Slew ${slewCaseLabel(corners[col]!)}  ${lengths[row]} m  ${fails}/${tried}`;
          local.textContent = `${fails}/${tried}  ·  ${lengths[row]} m  ·  ${slewCaseLabel(corners[col]!)}`;
          redrawSlewSweep();
        },
        runGroup: async (row, frame, cols, report) => {
          const base = { ...sweepLengthRequest(lengths[row]!), pdMode: "quick" as const };
          const sign = rng() < 0.5 ? -1 : 1;
          const phase = rng();
          for (const col of cols) {
            if (gen !== slewGen) return;
            const corner = corners[col]!;
            const caseReq = cloneRequestForCase(base, frame);
            caseReq.segments = base.segments;
            caseReq.dtMax = base.dtMax;
            caseReq.edge = { ...caseReq.edge, ...deviceStack(corner.corner) };
            caseReq.circuit.vth = caseReq.edge.vth25;
            caseReq.circuit.vDrive = caseReq.edge.vcc;
            caseReq.circuit.rPtc = corner.rPtc;
            caseReq.pinVth = true;
            caseReq.pinRptc = true;
            applyEdgeDraw(caseReq, rng, ["vth25", "tNode", "vcc", "rcTol", "crssK", "cgsK", "rPtc"]);
            const sim = await client.run(caseReq, () => undefined);
            if (gen !== slewGen) return;
            report(col, runSimpleDetector(caseReq, sim, detectorOpts(settings, sign * settings.clockError, phase, settings.uartMid)).pass);
          }
        },
      });
      if (gen !== slewGen) return;
      status.textContent = outcome === "done" ? `Slew sweep settled  ${lengths.length} lengths` : "Stopped";
      local.textContent = outcome === "done" ? "No green frontier cells left" : "Stopped";
    } catch (err) {
      if (gen !== slewGen) return;
      if (err instanceof Error && err.message === "cancelled") return;
      status.textContent = err instanceof Error ? err.message : "Slew sweep failed";
    } finally {
      if (gen === slewGen) releaseSweepButtons();
    }
  }

  async function runPtcSweep(): Promise<void> {
    const lengths = readLengths("ptc-len");
    const ohm = readSpan("ptc-ohm");
    const ohms = sweepPtcResistances(ohm.start, ohm.end, ohm.steps);
    const problem = axisError("Length", lengths.length) ?? axisError("R PTC", ohms.length);
    if (problem) {
      $("ptc-status").textContent = problem;
      return;
    }
    abortDetect();
    runId += 1;
    sweepGen += 1;
    clockGen += 1;
    pdGen += 1;
    puGen += 1;
    slewGen += 1;
    serGen += 1;
    volGen += 1;
    noiseGen += 1;
    tapGen += 1;
    offsGen += 1;
    readForm();
    const gen = ++ptcGen;
    const settings = readDetectSettings();
    const status = $("run-status");
    const local = $("ptc-status");
    lockSweepButtons("ptc");
    ptcUart = ohms.map((ohm) => ({ ohm, points: blankPoints(lengths) }));
    redrawPtcSweep();
    $("ptc-readout").textContent = ptcReadoutIdle();
    const rng = mulberry32((Math.random() * 1e9) | 0);
    const frameForPass = bindSweepFrames(rng, "ptc-frame");
    const volNote = req.vLowMin === req.vLowMax ? `${req.vLowMin.toFixed(1)} V` : `${req.vLowMin.toFixed(1)}–${req.vLowMax.toFixed(1)} V`;
    $("ptc-settings").textContent = sweepIntro(
      `±${(settings.clockError * 100).toFixed(1)}% clock · UART mid ${settings.uartMid.toFixed(1)} V · ${hystLabel(settings.hysteresis, settings.schmitt, settings.vil, settings.vih)} · ${uartModeLabel(settings.py32)} · VOL ${volNote} · PTC ${ptcLabel(ohms[0]!)}–${ptcLabel(ohms[ohms.length - 1]!)}. Each resistance is a new simulation`,
      undefined,
      undefined,
      undefined,
      "no-ptc",
    );
    try {
      const outcome = await runFrontier({
        alive: () => gen === ptcGen,
        rowCount: lengths.length,
        columnCount: ohms.length,
        frameForPass,
        onCell: (row, col, fails, tried) => {
          recordSweepCell(ptcUart, row, col, fails, tried, lengths[row]!);
          status.textContent = `PTC ${ptcLabel(ohms[col]!)}  ${lengths[row]} m  ${fails}/${tried}`;
          local.textContent = `${fails}/${tried}  ·  ${lengths[row]} m  ·  ${ptcLabel(ohms[col]!)}`;
          redrawPtcSweep();
        },
        runGroup: async (row, frame, cols, report) => {
          const base = { ...sweepLengthRequest(lengths[row]!), pdMode: "quick" as const };
          const sign = rng() < 0.5 ? -1 : 1;
          const phase = rng();
          const drawn = pickOffsetPair(req);
          for (const col of cols) {
            if (gen !== ptcGen) return;
            const caseReq = cloneRequestForCase(base, frame);
            caseReq.segments = base.segments;
            caseReq.dtMax = base.dtMax;
            caseReq.pdMode = "quick";
            caseReq.vLow = drawn.vLow;
            caseReq.vSupplyOff = drawn.vSupplyOff;
            caseReq.circuit.rPtc = ohms[col]!;
            caseReq.pinRptc = true;
            applyEdgeDraw(caseReq, rng, ["rPtc"]);
            const sim = await client.run(caseReq, () => undefined);
            if (gen !== ptcGen) return;
            report(col, runSimpleDetector(caseReq, sim, detectorOpts(settings, sign * settings.clockError, phase, settings.uartMid)).pass);
          }
        },
      });
      if (gen !== ptcGen) return;
      status.textContent = outcome === "done" ? `PTC sweep settled  ${lengths.length} lengths` : "Stopped";
      local.textContent = outcome === "done" ? "No green frontier cells left" : "Stopped";
    } catch (err) {
      if (gen !== ptcGen) return;
      if (err instanceof Error && err.message === "cancelled") return;
      status.textContent = err instanceof Error ? err.message : "PTC sweep failed";
    } finally {
      if (gen === ptcGen) releaseSweepButtons();
    }
  }

  async function runSerSweep(): Promise<void> {
    const lengths = readLengths("ser-len");
    const ohm = readSpan("ser-ohm");
    const ohms = sweepSeriesResistances(ohm.start, ohm.end, ohm.steps);
    const problem = axisError("Length", lengths.length) ?? axisError("Gain", ohms.length);
    if (problem) {
      $("ser-status").textContent = problem;
      return;
    }
    abortDetect();
    runId += 1;
    sweepGen += 1;
    clockGen += 1;
    pdGen += 1;
    puGen += 1;
    slewGen += 1;
    ptcGen += 1;
    volGen += 1;
    noiseGen += 1;
    tapGen += 1;
    offsGen += 1;
    readForm();
    const gen = ++serGen;
    const settings = readDetectSettings();
    const status = $("run-status");
    const local = $("ser-status");
    lockSweepButtons("ser");
    serUart = ohms.map((ohm) => ({ ohm, points: blankPoints(lengths) }));
    redrawSerSweep();
    $("ser-readout").textContent = serReadoutIdle();
    const rng = mulberry32((Math.random() * 1e9) | 0);
    const frameForPass = bindSweepFrames(rng, "ser-frame");
    const volNote = req.vLowMin === req.vLowMax ? `${req.vLowMin.toFixed(1)} V` : `${req.vLowMin.toFixed(1)}–${req.vLowMax.toFixed(1)} V`;
    $("ser-settings").textContent = sweepIntro(
      `±${(settings.clockError * 100).toFixed(1)}% clock · UART mid ${settings.uartMid.toFixed(1)} V · ${hystLabel(settings.hysteresis, settings.schmitt, settings.vil, settings.vih)} · ${uartModeLabel(settings.py32)} · VOL ${volNote} · pull-up gain β ${ohms[0]}–${ohms[ohms.length - 1]}. Each gain is a new simulation`,
      undefined,
      undefined,
      undefined,
      "no-beta",
    );
    try {
      const outcome = await runFrontier({
        alive: () => gen === serGen,
        rowCount: lengths.length,
        columnCount: ohms.length,
        frameForPass,
        onCell: (row, col, fails, tried) => {
          recordSweepCell(serUart, row, col, fails, tried, lengths[row]!);
          status.textContent = `β ${ohms[col]}  ${lengths[row]} m  ${fails}/${tried}`;
          local.textContent = `${fails}/${tried}  ·  ${lengths[row]} m  ·  β ${ohms[col]}`;
          redrawSerSweep();
        },
        runGroup: async (row, frame, cols, report) => {
          const base = { ...sweepLengthRequest(lengths[row]!), pdMode: "limit" as const };
          const sign = rng() < 0.5 ? -1 : 1;
          const phase = rng();
          const drawn = pickOffsetPair(req);
          for (const col of cols) {
            if (gen !== serGen) return;
            const caseReq = cloneRequestForCase(base, frame);
            caseReq.segments = base.segments;
            caseReq.dtMax = base.dtMax;
            caseReq.vLow = drawn.vLow;
            caseReq.vSupplyOff = drawn.vSupplyOff;
            caseReq.edge = { ...caseReq.edge, beta: ohms[col]! };
            applyEdgeDraw(caseReq, rng, ["beta"]);
            const sim = await client.run(caseReq, () => undefined);
            if (gen !== serGen) return;
            report(col, runSimpleDetector(caseReq, sim, detectorOpts(settings, sign * settings.clockError, phase, settings.uartMid)).pass);
          }
        },
      });
      if (gen !== serGen) return;
      status.textContent = outcome === "done" ? `Series sweep settled  ${lengths.length} lengths` : "Stopped";
      local.textContent = outcome === "done" ? "No green frontier cells left" : "Stopped";
    } catch (err) {
      if (gen !== serGen) return;
      if (err instanceof Error && err.message === "cancelled") return;
      status.textContent = err instanceof Error ? err.message : "Series sweep failed";
    } finally {
      if (gen === serGen) releaseSweepButtons();
    }
  }

  async function runVolSweep(): Promise<void> {
    const lengths = readLengths("vol-len");
    const off = readSpan("vol-off");
    const offsets = sweepGroundOffsets(off.start, off.end, off.steps);
    const problem = axisError("Length", lengths.length) ?? axisError("Ground offset", offsets.length);
    if (problem) {
      $("vol-status").textContent = problem;
      return;
    }
    abortDetect();
    runId += 1;
    sweepGen += 1;
    clockGen += 1;
    pdGen += 1;
    puGen += 1;
    slewGen += 1;
    ptcGen += 1;
    serGen += 1;
    noiseGen += 1;
    tapGen += 1;
    offsGen += 1;
    readForm();
    const gen = ++volGen;
    const supplyMid = offsetLevels(req.vSupplyOffMin, req.vSupplyOffMax).mid;
    const settings = readDetectSettings();
    const status = $("run-status");
    const local = $("vol-status");
    lockSweepButtons("vol");
    volUart = offsets.map((volts) => ({ volts, points: blankPoints(lengths) }));
    redrawVolSweep();
    $("vol-readout").textContent = volReadoutIdle();
    const rng = mulberry32((Math.random() * 1e9) | 0);
    const frameForPass = bindSweepFrames(rng, "vol-frame");
    $("vol-settings").textContent = sweepIntro(
      `±${(settings.clockError * 100).toFixed(1)}% clock · UART mid ${settings.uartMid.toFixed(1)} V · ${hystLabel(settings.hysteresis, settings.schmitt, settings.vil, settings.vih)} · ${uartModeLabel(settings.py32)} · ${pdSweepLabel()} · ground offset ${groundOffsetLabel(offsets[0]!)}–${groundOffsetLabel(offsets[offsets.length - 1]!)} · rail offset held at ${signedVolts(supplyMid)}. Each ground offset is a new simulation`,
    );
    try {
      const outcome = await runFrontier({
        alive: () => gen === volGen,
        rowCount: lengths.length,
        columnCount: offsets.length,
        frameForPass,
        onCell: (row, col, fails, tried) => {
          recordSweepCell(volUart, row, col, fails, tried, lengths[row]!);
          status.textContent = `Ground ${groundOffsetLabel(offsets[col]!)}  ${lengths[row]} m  ${fails}/${tried}`;
          local.textContent = `${fails}/${tried}  ·  ${lengths[row]} m  ·  ${groundOffsetLabel(offsets[col]!)}`;
          redrawVolSweep();
        },
        runGroup: async (row, frame, cols, report) => {
          const base = sweepLengthRequest(lengths[row]!);
          const sign = rng() < 0.5 ? -1 : 1;
          const phase = rng();
          for (const col of cols) {
            if (gen !== volGen) return;
            const volts = offsets[col]!;
            const caseReq = cloneRequestForCase(base, frame);
            caseReq.segments = base.segments;
            caseReq.dtMax = base.dtMax;
            caseReq.vLow = volts;
            caseReq.vLowMin = volts;
            caseReq.vLowMax = volts;
            caseReq.vSupplyOff = supplyMid;
            applyEdgeDraw(caseReq, rng);
            const sim = await client.run(caseReq, () => undefined);
            if (gen !== volGen) return;
            report(col, runSimpleDetector(caseReq, sim, detectorOpts(settings, sign * settings.clockError, phase, settings.uartMid)).pass);
          }
        },
      });
      if (gen !== volGen) return;
      status.textContent = outcome === "done" ? `Ground offset sweep settled  ${lengths.length} lengths` : "Stopped";
      local.textContent = outcome === "done" ? "No green frontier cells left" : "Stopped";
    } catch (err) {
      if (gen !== volGen) return;
      if (err instanceof Error && err.message === "cancelled") return;
      status.textContent = err instanceof Error ? err.message : "Ground offset sweep failed";
    } finally {
      if (gen === volGen) releaseSweepButtons();
    }
  }

  async function runNoiseSweep(): Promise<void> {
    const lengths = readLengths("noise-len");
    const span = readSpan("noise-mv");
    const levels = sweepNoiseLevels(span.start, span.end, span.steps);
    const problem = axisError("Length", lengths.length) ?? axisError("Noise", levels.length);
    if (problem) {
      $("noise-status").textContent = problem;
      return;
    }
    abortDetect();
    runId += 1;
    sweepGen += 1;
    clockGen += 1;
    pdGen += 1;
    puGen += 1;
    slewGen += 1;
    ptcGen += 1;
    serGen += 1;
    volGen += 1;
    tapGen += 1;
    offsGen += 1;
    readForm();
    const gen = ++noiseGen;
    const settings = readDetectSettings();
    const status = $("run-status");
    const local = $("noise-status");
    lockSweepButtons("noise");
    noiseUart = levels.map((mv) => ({ mv, points: blankPoints(lengths) }));
    redrawNoiseSweep();
    $("noise-readout").textContent = noiseReadoutIdle();
    const rng = mulberry32((Math.random() * 1e9) | 0);
    const frameForPass = bindSweepFrames(rng, "noise-frame");
    $("noise-settings").textContent = sweepIntro(
      `±${(settings.clockError * 100).toFixed(1)}% clock · UART mid ${settings.uartMid.toFixed(1)} V · ${hystLabel(settings.hysteresis, settings.schmitt, settings.vil, settings.vih)} · ${uartModeLabel(settings.py32)} · ${pdSweepLabel()}. Each noise level is a new simulation`,
      `noise ${noiseLabel(levels[0]!)}–${noiseLabel(levels[levels.length - 1]!)}`,
    );
    try {
      const outcome = await runFrontier({
        alive: () => gen === noiseGen,
        rowCount: lengths.length,
        columnCount: levels.length,
        frameForPass,
        onCell: (row, col, fails, tried) => {
          recordSweepCell(noiseUart, row, col, fails, tried, lengths[row]!);
          status.textContent = `Noise ${noiseLabel(levels[col]!)}  ${lengths[row]} m  ${fails}/${tried}`;
          local.textContent = `${fails}/${tried}  ·  ${lengths[row]} m  ·  ${noiseLabel(levels[col]!)}`;
          redrawNoiseSweep();
        },
        runGroup: async (row, frame, cols, report) => {
          const base = sweepLengthRequest(lengths[row]!);
          const sign = rng() < 0.5 ? -1 : 1;
          const phase = rng();
          for (const col of cols) {
            if (gen !== noiseGen) return;
            const caseReq = cloneRequestForCase(base, frame);
            caseReq.segments = base.segments;
            caseReq.dtMax = base.dtMax;
            caseReq.noiseRms = levels[col]! / 1000;
            applyEdgeDraw(caseReq, rng);
            const sim = await client.run(caseReq, () => undefined);
            if (gen !== noiseGen) return;
            report(col, runSimpleDetector(caseReq, sim, detectorOpts(settings, sign * settings.clockError, phase, settings.uartMid)).pass);
          }
        },
      });
      if (gen !== noiseGen) return;
      status.textContent = outcome === "done" ? `Noise sweep settled  ${lengths.length} lengths` : "Stopped";
      local.textContent = outcome === "done" ? "No green frontier cells left" : "Stopped";
    } catch (err) {
      if (gen !== noiseGen) return;
      if (err instanceof Error && err.message === "cancelled") return;
      status.textContent = err instanceof Error ? err.message : "Noise sweep failed";
    } finally {
      if (gen === noiseGen) releaseSweepButtons();
    }
  }

  async function runTapSweep(): Promise<void> {
    const lengths = readLengths("taps-len");
    const span = readSpan("taps-n");
    const counts = sweepTapCounts(span.start, span.end, span.steps);
    const problem = axisError("Length", lengths.length) ?? axisError("Taps", counts.length);
    if (problem) {
      $("taps-status").textContent = problem;
      return;
    }
    abortDetect();
    runId += 1;
    sweepGen += 1;
    clockGen += 1;
    pdGen += 1;
    puGen += 1;
    slewGen += 1;
    ptcGen += 1;
    serGen += 1;
    volGen += 1;
    noiseGen += 1;
    offsGen += 1;
    readForm();
    const gen = ++tapGen;
    const settings = readDetectSettings();
    const status = $("run-status");
    const local = $("taps-status");
    lockSweepButtons("taps");
    tapsUart = counts.map((count) => ({ count, points: blankPoints(lengths) }));
    redrawTapSweep();
    $("taps-readout").textContent = tapsReadoutIdle();
    const rng = mulberry32((Math.random() * 1e9) | 0);
    const frameForPass = bindSweepFrames(rng, "taps-frame");
    const rPull = req.tapR;
    const first = tapCountLabel(counts[0]!, rPull);
    const last = tapCountLabel(counts[counts.length - 1]!, rPull);
    $("taps-settings").textContent = sweepIntro(
      `±${(settings.clockError * 100).toFixed(1)}% clock · UART mid ${settings.uartMid.toFixed(1)} V · ${hystLabel(settings.hysteresis, settings.schmitt, settings.vil, settings.vih)} · ${uartModeLabel(settings.py32)} · ${pdSweepLabel()}. Each tap count is a new simulation`,
      `${(req.noiseRms ?? 0) * 1000} mV RMS`,
      `taps ${first}–${last}`,
      undefined,
      "all",
      false,
    );
    try {
      const outcome = await runFrontier({
        alive: () => gen === tapGen,
        rowCount: lengths.length,
        columnCount: counts.length,
        frameForPass,
        onCell: (row, col, fails, tried) => {
          recordSweepCell(tapsUart, row, col, fails, tried, lengths[row]!);
          const label = tapCountLabel(counts[col]!, rPull);
          status.textContent = `Taps ${label}  ${lengths[row]} m  ${fails}/${tried}`;
          local.textContent = `${fails}/${tried}  ·  ${lengths[row]} m  ·  ${label}`;
          redrawTapSweep();
        },
        runGroup: async (row, frame, cols, report) => {
          const base = sweepLengthRequest(lengths[row]!);
          const sign = rng() < 0.5 ? -1 : 1;
          const phase = rng();
          for (const col of cols) {
            if (gen !== tapGen) return;
            const caseReq = cloneRequestForCase(base, frame);
            caseReq.segments = base.segments;
            caseReq.dtMax = base.dtMax;
            caseReq.tapCount = counts[col]!;
            caseReq.pinTapCount = true;
            applyEdgeDraw(caseReq, rng);
            const sim = await client.run(caseReq, () => undefined);
            if (gen !== tapGen) return;
            report(col, runSimpleDetector(caseReq, sim, detectorOpts(settings, sign * settings.clockError, phase, settings.uartMid)).pass);
          }
        },
      });
      if (gen !== tapGen) return;
      status.textContent = outcome === "done" ? `Tap sweep settled  ${lengths.length} lengths` : "Stopped";
      local.textContent = outcome === "done" ? "No green frontier cells left" : "Stopped";
    } catch (err) {
      if (gen !== tapGen) return;
      if (err instanceof Error && err.message === "cancelled") return;
      status.textContent = err instanceof Error ? err.message : "Tap sweep failed";
    } finally {
      if (gen === tapGen) releaseSweepButtons();
    }
  }

  async function runOffsSweep(): Promise<void> {
    const lengths = readLengths("offs-len");
    const problem = axisError("Length", lengths.length);
    if (problem) {
      $("offs-status").textContent = problem;
      return;
    }
    abortDetect();
    runId += 1;
    sweepGen += 1;
    clockGen += 1;
    pdGen += 1;
    puGen += 1;
    slewGen += 1;
    ptcGen += 1;
    serGen += 1;
    volGen += 1;
    noiseGen += 1;
    tapGen += 1;
    readForm();
    const gen = ++offsGen;
    const pairs = offsetPairs(req.ctlNearSupply);
    const gnd = offsetLevels(req.vLowMin, req.vLowMax);
    const supply = offsetLevels(req.vSupplyOffMin, req.vSupplyOffMax);
    const settings = readDetectSettings();
    const status = $("run-status");
    const local = $("offs-status");
    lockSweepButtons("offs");
    offsUart = pairs.map((pair) => ({ gnd: pair.gnd, supply: pair.supply, points: blankPoints(lengths) }));
    redrawOffSweep();
    $("offs-readout").textContent = offsReadoutIdle();
    const rng = mulberry32((Math.random() * 1e9) | 0);
    const frameForPass = bindSweepFrames(rng, "offs-frame");
    const place = req.ctlNearSupply
      ? "Controller near the supply: ground middle or maximum with rail maximum, and ground minimum or middle with rail middle. Rail minimum is left out."
      : "Ground minimum with rail maximum, and ground maximum with rail minimum, are left out.";
    $("offs-settings").textContent = sweepIntro(
      `±${(settings.clockError * 100).toFixed(1)}% clock · UART mid ${settings.uartMid.toFixed(1)} V · ${hystLabel(settings.hysteresis, settings.schmitt, settings.vil, settings.vih)} · ${uartModeLabel(settings.py32)} · ${pdSweepLabel()} · ${pairs.length} corners of GND ${groundOffsetLabel(gnd.min)} / ${groundOffsetLabel(gnd.mid)} / ${groundOffsetLabel(gnd.max)} and rail ${signedVolts(supply.min)} / ${signedVolts(supply.mid)} / ${signedVolts(supply.max)}. ${place} Each corner is a new simulation`,
      undefined,
      undefined,
      `Each pass keeps its ${SWEEP.frameBytes}-byte frame (00, FF, 55, AA, then random; every tenth pass is 00, AA, 55, or FF). The frontier runs up and down inside each column.`,
    );
    try {
      const outcome = await runFrontier({
        alive: () => gen === offsGen,
        rowCount: lengths.length,
        columnCount: pairs.length,
        axis: "column",
        frameForPass,
        onCell: (row, col, fails, tried) => {
          recordSweepCell(offsUart, row, col, fails, tried, lengths[row]!);
          const pair = pairs[col]!;
          const label = offsetPairLabel(gnd[pair.gnd], supply[pair.supply]);
          status.textContent = `${label}  ${lengths[row]} m  ${fails}/${tried}`;
          local.textContent = `${fails}/${tried}  ·  ${lengths[row]} m  ·  ${label}`;
          redrawOffSweep();
        },
        runGroup: async (row, frame, cols, report) => {
          const base = sweepLengthRequest(lengths[row]!);
          const sign = rng() < 0.5 ? -1 : 1;
          const phase = rng();
          for (const col of cols) {
            if (gen !== offsGen) return;
            const pair = pairs[col]!;
            const volts = gnd[pair.gnd];
            const caseReq = cloneRequestForCase(base, frame);
            caseReq.segments = base.segments;
            caseReq.dtMax = base.dtMax;
            caseReq.vLow = volts;
            caseReq.vLowMin = volts;
            caseReq.vLowMax = volts;
            caseReq.vSupplyOff = supply[pair.supply];
            applyEdgeDraw(caseReq, rng);
            const sim = await client.run(caseReq, () => undefined);
            if (gen !== offsGen) return;
            report(col, runSimpleDetector(caseReq, sim, detectorOpts(settings, sign * settings.clockError, phase, settings.uartMid)).pass);
          }
        },
      });
      if (gen !== offsGen) return;
      status.textContent = outcome === "done" ? `Offset sweep settled  ${lengths.length} lengths` : "Stopped";
      local.textContent = outcome === "done" ? "No green frontier cells left" : "Stopped";
    } catch (err) {
      if (gen !== offsGen) return;
      if (err instanceof Error && err.message === "cancelled") return;
      status.textContent = err instanceof Error ? err.message : "Offset sweep failed";
    } finally {
      if (gen === offsGen) releaseSweepButtons();
    }
  }
}
