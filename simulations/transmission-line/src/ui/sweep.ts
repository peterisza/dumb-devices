import { offsetLevels } from "../sim/params";
import { clockErrLabel, groundOffsetLabel, noiseLabel, offsetPairLabel, ptcLabel, pullDownLabel, pullUpSweepLabel, slewCaseLabel, tapCountLabel, uartMidLabel, type OffsetCorner, type SlewCase, type SweepPoint } from "../sim/sweep";

export interface UartSweepSeries {
  mid: number;
  points: SweepPoint[];
}

export interface ClockSweepSeries {
  errPct: number;
  points: SweepPoint[];
}

export interface PdSweepSeries {
  ma: number;
  points: SweepPoint[];
}

export interface VolSweepSeries {
  volts: number;
  points: SweepPoint[];
}

export interface NoiseSweepSeries {
  mv: number;
  points: SweepPoint[];
}

export interface TapSweepSeries {
  count: number;
  points: SweepPoint[];
}

export interface OffSweepSeries {
  gnd: OffsetCorner;
  supply: OffsetCorner;
  points: SweepPoint[];
}

export interface SlewSweepSeries {
  slew: SlewCase;
  points: SweepPoint[];
}

export interface PtcSweepSeries {
  ohm: number;
  points: SweepPoint[];
}

function rateLabel(p: SweepPoint | undefined): { text: string; title: string; rate: number; cls: string } {
  if (!p || p.n <= 0) return { text: "—", title: "", rate: NaN, cls: "" };
  const failed = p.fails > 0;
  const cls = [failed ? "fail" : "pass", p.last ? "last" : ""].filter(Boolean).join(" ");
  const outcome = failed ? `failed on try ${p.n}` : `${p.n} frames passed`;
  return {
    text: `${failed ? 1 : 0}/${p.n}`,
    title: p.last ? `${outcome} · last changed` : outcome,
    rate: failed ? 1 : 0,
    cls,
  };
}

function heatStyle(rate: number): string {
  if (!Number.isFinite(rate)) return "";
  const t = Math.min(1, Math.max(0, rate));
  const r = Math.round(46 + t * 190);
  const g = Math.round(160 - t * 130);
  const b = Math.round(72 + t * 40);
  const fg = t > 0.55 ? "#ffffff" : "#1a2330";
  return `background:${`rgb(${r},${g},${b})`};color:${fg}`;
}

export function renderSweepTable(el: HTMLElement, uart: UartSweepSeries[]): void {
  if (uart.every((s) => s.points.length === 0)) {
    el.replaceChildren();
    return;
  }
  const lengths: number[] = [];
  for (const s of uart) {
    for (const p of s.points) if (!lengths.includes(p.length)) lengths.push(p.length);
  }
  lengths.sort((a, b) => a - b);

  const head = `<th>L</th>` + uart.map((s) => `<th>UART ${uartMidLabel(s.mid)}</th>`).join("");
  const rows = lengths.map((L) => {
    const cells = uart.map((s) => {
      const c = rateLabel(s.points.find((p) => p.length === L));
      return `<td class="${c.cls}" title="${c.title}" style="${c.cls ? "" : heatStyle(c.rate)}">${c.text}</td>`;
    });
    return `<tr><th>${L} m</th>${cells.join("")}</tr>`;
  });
  el.innerHTML = `<table><thead><tr>${head}</tr></thead><tbody>${rows.join("")}</tbody></table>`;
}

function renderKeyedTable(el: HTMLElement, columns: { header: string; points: SweepPoint[] }[]): void {
  if (columns.every((c) => c.points.length === 0)) {
    el.replaceChildren();
    return;
  }
  const lengths: number[] = [];
  for (const c of columns) {
    for (const p of c.points) if (!lengths.includes(p.length)) lengths.push(p.length);
  }
  lengths.sort((a, b) => a - b);
  const head = `<th>L</th>` + columns.map((c) => `<th>${c.header}</th>`).join("");
  const rows = lengths.map((L) => {
    const cells = columns.map((c) => {
      const cell = rateLabel(c.points.find((p) => p.length === L));
      return `<td class="${cell.cls}" title="${cell.title}" style="${cell.cls ? "" : heatStyle(cell.rate)}">${cell.text}</td>`;
    });
    return `<tr><th>${L} m</th>${cells.join("")}</tr>`;
  });
  el.innerHTML = `<table><thead><tr>${head}</tr></thead><tbody>${rows.join("")}</tbody></table>`;
}

export function renderClockSweepTable(el: HTMLElement, uart: ClockSweepSeries[]): void {
  renderKeyedTable(el, uart.map((s) => ({ header: `UART ${clockErrLabel(s.errPct)}`, points: s.points })));
}

export function renderPdSweepTable(el: HTMLElement, uart: PdSweepSeries[], label: (v: number) => string = pullDownLabel): void {
  renderKeyedTable(el, uart.map((s) => ({ header: `UART ${label(s.ma)}`, points: s.points })));
}

export function renderPuSweepTable(el: HTMLElement, uart: PdSweepSeries[]): void {
  renderPdSweepTable(el, uart, pullUpSweepLabel);
}

export function renderVolSweepTable(el: HTMLElement, uart: VolSweepSeries[]): void {
  renderKeyedTable(el, uart.map((s) => ({ header: groundOffsetLabel(s.volts), points: s.points })));
}

export function renderOffSweepTable(
  el: HTMLElement,
  uart: OffSweepSeries[],
  gndMin: number,
  gndMax: number,
  supplyMin: number,
  supplyMax: number,
): void {
  const gnd = offsetLevels(gndMin, gndMax);
  const supply = offsetLevels(supplyMin, supplyMax);
  renderKeyedTable(
    el,
    uart.map((s) => ({ header: offsetPairLabel(gnd[s.gnd], supply[s.supply]), points: s.points })),
  );
}

export function renderNoiseSweepTable(el: HTMLElement, uart: NoiseSweepSeries[]): void {
  renderKeyedTable(el, uart.map((s) => ({ header: noiseLabel(s.mv), points: s.points })));
}

export function renderTapSweepTable(el: HTMLElement, uart: TapSweepSeries[], rPull: number): void {
  renderKeyedTable(el, uart.map((s) => ({ header: tapCountLabel(s.count, rPull), points: s.points })));
}

export function renderSlewSweepTable(el: HTMLElement, uart: SlewSweepSeries[]): void {
  renderKeyedTable(el, uart.map((s) => ({ header: slewCaseLabel(s.slew), points: s.points })));
}

export function renderPtcSweepTable(el: HTMLElement, uart: PtcSweepSeries[]): void {
  renderKeyedTable(el, uart.map((s) => ({ header: ptcLabel(s.ohm), points: s.points })));
}

export function renderSeriesSweepTable(el: HTMLElement, uart: PtcSweepSeries[]): void {
  renderKeyedTable(el, uart.map((s) => ({ header: `β ${s.ohm}`, points: s.points })));
}
