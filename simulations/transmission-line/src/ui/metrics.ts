import { edgeFactors, keepAliveLeak, keepAliveTau, pullUpLimit } from "../sim/edge";
import { TAP_DRAW_MAX, TAP_DRAW_MIN, derivedCable, rxTheveninOhm, segmentCount, tapParallelOhm } from "../sim/params";
import { ptcLabel } from "../sim/sweep";
import type { SimRequest, SimResult } from "../sim/types";
import { fmtTime } from "./draw";

function pullUpLabel(req: SimRequest, result: SimResult | null): string {
  const ma = (result?.iLimit ?? pullUpLimit(req.edge)) * 1000;
  return `${ma.toFixed(1)} mA`;
}

export function renderMetrics(el: HTMLElement, req: SimRequest, result: SimResult | null = null): void {
  const iLimit = result?.iLimit ?? pullUpLimit(req.edge);
  const d = derivedCable(req.cable, { ...req.circuit, iLimit });
  const items = [
    ["Z₀", `${d.z0.toFixed(0)} Ω`],
    ["One-way delay", fmtTime(d.delay)],
    ["Round trip", fmtTime(2 * d.delay)],
    ["Pull-up", pullUpLabel(req, result)],
    ["I·Z₀ step", `${d.vStep.toFixed(2)} V`],
    ["Loop R", `${d.rLoop.toFixed(1)} Ω`],
    ["C′", `${(req.cable.cPerM * 1e12).toFixed(0)} pF/m`],
    ["Total C", `${(d.cTotal * 1e9).toFixed(1)} nF`],
    ["Charge C·V/I", fmtTime(d.tCharge)],
    ["PU series", "533 Ω"],
    ["Bit time", fmtTime(1 / req.baud)],
    ["0-pulse", fmtTime((1 / req.baud) * req.dutyCycle)],
    ["Transmitter", `Vth ${req.edge.vth25.toFixed(2)} V · PTC ${ptcLabel(result?.rPtc ?? req.circuit.rPtc)}`],
    ["GND offset", offsetChoiceText(req.vLowMin, req.vLowMax)],
    ["Rail offset", offsetChoiceText(req.vSupplyOffMin, req.vSupplyOffMax)],
    ["Cells", `${segmentCount(req.cable.length)} × ${(req.cable.length / segmentCount(req.cable.length)).toFixed(1)} m`],
    [
      "Bus taps",
      result && result.tapCount > 0
        ? `${result.tapCount} taps → ${(tapParallelOhm(result.tapCount, req.tapR) / 1000).toFixed(2)} kΩ`
        : `${TAP_DRAW_MIN}–${TAP_DRAW_MAX}, one 171 kΩ`,
    ],
    [
      "Tap drive",
      result && result.tapCount <= 0
        ? "—"
        : req.tapDrive
          ? req.tapHz > 0
            ? `${req.tapVhi}/${req.tapVlo} V square @ ${req.tapHz} Hz`
            : `DC ${req.tapVlo} V`
          : "off (→ 0 V)",
    ],
  ];
  el.innerHTML = items
    .map(([k, v]) => `<div class="metric"><span class="k">${k}</span><span class="v">${v}</span></div>`)
    .join("");
}

function offsetChoiceText(min: number, max: number): string {
  if (min === max) return `${min.toFixed(2)} V`;
  const mid = (Math.min(min, max) + Math.max(min, max)) / 2;
  return `${Math.min(min, max).toFixed(2)} / ${mid.toFixed(2)} / ${Math.max(min, max).toFixed(2)} V`;
}

export function renderInsights(el: HTMLElement, req: SimRequest, result: SimResult | null): void {
  const iLimit = result?.iLimit ?? pullUpLimit(req.edge);
  const d = derivedCable(req.cable, { ...req.circuit, iLimit });
  const bit = 1 / req.baud;
  const items: string[] = [];
  const riseBits = d.tCharge / bit;
  const pullUpMa = iLimit * 1000;
  const factors = edgeFactors(req.edge);
  const rPtc = result?.rPtc ?? req.circuit.rPtc;
  const keepAlive = req.edge.keepAlive
    ? ` Keep-alive is on: the idle drain climbs toward the local rail through 220 kΩ, τ ${(keepAliveTau(req.edge) * 1e6).toFixed(0)} µs, diode leakage ${(keepAliveLeak(req.edge) * 1e6).toFixed(3)} µA at ${req.edge.tNode.toFixed(0)} °C.`
    : "";
  items.push(
    `Transmitter: fall dead time ${((factors.fallDead) * 1e6).toFixed(2)} µs, release dead time ${(factors.releaseDead * 1e6).toFixed(2)} µs, diode knee ${factors.knee.toFixed(2)} V, PTC ${rPtc.toFixed(1)} Ω. The drain stops at the ground offset (${offsetChoiceText(req.vLowMin, req.vLowMax)}). Pull-up limit is ${pullUpMa.toFixed(1)} mA into 533 Ω.${keepAlive}`,
  );
  if (req.tapR > 0) {
    const drive = req.tapDrive
      ? req.tapHz > 0
        ? `Tap drive is on: the divider bottoms are a shared ${req.tapVhi}/${req.tapVlo} V square wave at ${req.tapHz} Hz (${Math.round(req.tapDuty * 100)}% high).`
        : `Tap drive is on, DC ${req.tapVlo} V (tap f = 0).`
      : `Tap drive is off, so the divider bottoms sit at 0 V.`;
    const n = result?.tapCount;
    if (n != null && n > 0) {
      const rEq = tapParallelOhm(n, req.tapR);
      const rail = result?.vSupply ?? req.circuit.vSupply;
      const iTaps = rail / rEq;
      const mix =
        n === 1
          ? "It is 171 kΩ DATA→0 V (120 kΩ + 51 kΩ)."
          : `The one nearest the start of the cable is 171 kΩ DATA→0 V (120 kΩ + 51 kΩ). The other ${n - 1} are ${(req.tapR / 1000).toFixed(0)} kΩ (150 kΩ + 39 kΩ).`;
      items.push(
        `${n} silent receivers sit equally along the cable. ${mix} Together they are ${(rEq / 1000).toFixed(2)} kΩ and draw about ${(iTaps * 1000).toFixed(1)} mA at ${rail.toFixed(0)} V — no FET, no decode. Each capture draws ${TAP_DRAW_MIN}–${TAP_DRAW_MAX} taps. This run used ${n}. ${drive}`,
      );
    } else {
      items.push(
        `Each capture draws ${TAP_DRAW_MIN}–${TAP_DRAW_MAX} silent receivers, equally spaced. One is 171 kΩ DATA→0 V (120 kΩ + 51 kΩ), nearest the start of the cable. The rest are ${(req.tapR / 1000).toFixed(0)} kΩ (150 kΩ + 39 kΩ). ${drive}`,
      );
    }
  }
  if (req.rxFilter) {
    const c = Math.max(0, req.rxFilterC ?? 0);
    const rth = rxTheveninOhm();
    const tauUs = (rth * c) * 1e6;
    items.push(
      `RX filter is on. The receiving pin sits behind 120 kΩ / 51 kΩ, so the capacitor sees ${(rth / 1000).toFixed(1)} kΩ. ${(c * 1e12).toFixed(0)} pF across that pin is a ${tauUs.toFixed(2)} µs low-pass. The receiver trace is that pin voltage referred back to DATA. The cable plot stays the bus voltage.`,
    );
  }
  items.push(
    `The ${pullUpMa.toFixed(1)} mA pull-up needs about ${fmtTime(d.tCharge)} to charge C′ × ${req.cable.length.toFixed(0)} m = ${(d.cTotal * 1e9).toFixed(0)} nF (${riseBits.toFixed(1)} bit times) if the slope cap is not what limits it. A rise is capped, and the first 1.75 V uses 2.05 V/µs.`,
  );
  items.push(
    req.vSupplyOffMin === req.vSupplyOffMax
      ? `The rail offset is fixed at ${req.vSupplyOffMin.toFixed(2)} V, so the rail is ${(req.circuit.vSupply + req.vSupplyOffMin).toFixed(2)} V.`
      : req.ctlNearSupply
        ? `Controller is near the supply. Each capture draws one of four pairs and adds the rail offset to the ${req.circuit.vSupply.toFixed(0)} V supply. Ground is ${offsetChoiceText(req.vLowMin, req.vLowMax)}. Rail is ${offsetChoiceText(req.vSupplyOffMin, req.vSupplyOffMax)}. Middle or maximum ground goes with maximum rail. Minimum or middle ground goes with middle rail. Rail minimum is not used.` +
          (result ? ` This run used ground ${result.vLow.toFixed(2)} V and rail ${result.vSupply.toFixed(2)} V.` : "")
        : `Each capture draws ground offset and rail offset together and adds the rail offset to the ${req.circuit.vSupply.toFixed(0)} V supply. Rail offset is ${offsetChoiceText(req.vSupplyOffMin, req.vSupplyOffMax)}. Ground minimum with rail maximum, and ground maximum with rail minimum, are not used.` +
          (result ? ` This run used ${result.vSupply.toFixed(2)} V.` : ""),
  );
  const diodeNote = req.bodyDiode
    ? "The body diode is on, so DATA cannot fall much below −0.7 V."
    : "The body diode is off, so nothing clamps DATA at 0 V.";
  const tvsNote = req.tvs
    ? `The SMBJ26CA is on and avalanches around ${req.circuit.tvsVbr.toFixed(1)} V.`
    : "The high-side TVS is off, so overshoot is not clamped.";
  items.push(`${diodeNote} ${tvsNote}`);
  if (req.mode === "reflections") {
    items.push(
      `Each bounce adds roughly I·Z₀ = ${d.vStep.toFixed(2)} V. Open ends reflect with Γ ≈ +1.`,
    );
    items.push(
      `Round-trip delay is ${((2 * d.delay) / bit * 100).toFixed(0)}% of a bit. Move a node off the cable end to leave an unterminated stub.`,
    );
  } else {
    items.push(
      `Simple mode drops inductance, so there are no travelling waves — only RC diffusion. Total C scales with length (C′ × L); moving a node leaves the stub capacitance in place.`,
    );
  }
  if (result) {
    items.push(`Last run: ${result.elapsedMs.toFixed(0)} ms (background worker).`);
  }
  el.innerHTML = items.map((t) => `<li>${t}</li>`).join("");
}
