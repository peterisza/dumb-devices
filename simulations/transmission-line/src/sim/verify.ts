import { nodeExtraC, nodeProtection } from "./devices";
import { applyEdgeDraw, controllerStack, defaultEdge, deviceStack, edgeCorners, edgeFactors, keepAliveLeak, keepAliveTau, pullUpLimit } from "./edge";
import { DETECT, SIMPLE, captureMargins, captureWindow, cloneRequestForCase, generateDetectCases, gpioVihLine, gpioVilLine, majorityMargin, mulberry32, origUartMidV, pickUart, runSimpleDetector, sampleMargin, sweepFrameForPass } from "./detect";
import { PD_DRAW_AMPS, PTC_DRAW_OHMS, PU_DRAW_AMPS, SLEW_CORNER_VTH, TAP_DRAW_MAX, TAP_DRAW_MIN, defaultRequest, offsetLevels, offsetPairs, pickOffsetPair, pickPullDown, pickPullDownV, pickPullUp, pickSlewDraw, pickTapCount, rxPinGain, rxPinNext, rxTheveninOhm, segmentCount, stampTapPulldowns, sweepSegmentCount, tapDriveVoltage, tapPositions } from "./params";
import { simulate } from "./run";
import { SCAN_EXTREME, SCAN_MID_SHIFT, SCAN_MIN_DISTANCE, SCAN_RANDOM, SCAN_SHRINK, SCAN_TWEAKS, comparableFootprint, footprintSimilarity, mutateScenario, randomScenario, scanPass, scenarioDistance, scenarioRequest, scenarioUart, selectDiverse, type ScanHit, type ScanScenario, type ScanSpan } from "./scan";
import { cellsForScan, clockErrLabel, fitLogistic, groundOffsetLabel, logisticAt, makePoint, makeVerdict, nextFrontier, noiseLabel, offsetPairLabel, ptcLabel, pullDownLabel, pullUpSweepLabel, signedVolts, slewCaseLabel, sweepClockErrors, sweepGroundOffsets, sweepLengths, sweepNoiseLevels, sweepPtcResistances, sweepPullDowns, sweepPullUps, sweepSeriesResistances, sweepSlewCases, sweepTapCounts, sweepUartMids, tapCountLabel } from "./sweep";
import type { EdgeParams, SimRequest } from "./types";
import { runFrontier } from "../ui/frontier";

/** Held DATA when the diode is on: ground offset + knee + I × (4.7 + PTC + 0.09). */
function busLow(vSource: number, rPtc: number, iA = 0.0192, tNode = 25): number {
  const knee = 0.34 - 0.00136 * (tNode - 25) - 0.09;
  return vSource + knee + iA * (4.7 + rPtc + 0.09);
}

function approx(name: string, got: number, expect: number, tol: number) {
  const ok = Math.abs(got - expect) <= tol;
  const mark = ok ? "ok" : "FAIL";
  console.log(`${mark}  ${name}: got ${got.toFixed(4)}, expected ${expect.toFixed(4)} ± ${tol}`);
  if (!ok) throw new Error(name);
}

const base = defaultRequest();
if (base.circuit.rSeries !== 50) throw new Error(`default series R is ${base.circuit.rSeries}, expected 50`);
if (base.circuit.rPullUp !== 500) throw new Error(`default pull-up series R is ${base.circuit.rPullUp}, expected 500`);
if (base.circuit.limLambda !== 0) throw new Error(`default limiter Early slope is ${base.circuit.limLambda}, expected 0`);
if (base.tapCount !== 5) throw new Error(`default taps ${base.tapCount}, expected 5`);
if (base.vLowMin !== -2.6 || base.vLowMax !== 3) throw new Error(`default VOL ${base.vLowMin}–${base.vLowMax}, expected -2.6–3 V`);
if (base.vSupplyOffMin !== -4 || base.vSupplyOffMax !== 0) {
  throw new Error(`default rail offset ${base.vSupplyOffMin}–${base.vSupplyOffMax}, expected -4–0 V`);
}
if (base.ctlNearSupply) throw new Error("controller near supply should default off");
if (base.bodyDiode || base.tvs) throw new Error("body diode and TVS should default off");
if (!base.rxFilter) throw new Error("RX filter should default on");
if (Math.abs((base.rxFilterC ?? 0) - 220e-12) > 1e-18) throw new Error(`default RX C ${base.rxFilterC}`);
if (!base.edge.keepAlive) throw new Error("keep-alive should default on");
if (Math.abs(base.edge.iLeak25 - 0.1e-6) > 1e-15) throw new Error(`default i_leak25 ${base.edge.iLeak25}`);
{
  const p = base.circuit;
  const off = nodeProtection(-2, p);
  if (off.i !== 0 || off.g !== 0) throw new Error("protection off should draw no current");
  const diode = nodeProtection(-2, p, { bodyDiode: true });
  if (diode.i < 1) throw new Error(`body diode at −2 V should source current, got ${diode.i}`);
  const diodeHi = nodeProtection(40, p, { bodyDiode: true });
  if (diodeHi.i < -1e-6) throw new Error(`body diode should not clamp +40 V, got ${diodeHi.i}`);
  const tvs = nodeProtection(40, p, { tvs: true });
  if (tvs.i > -1e-3) throw new Error(`TVS at 40 V should sink, got ${tvs.i}`);
  if (nodeExtraC(24, p, { tvs: true }) <= nodeExtraC(24, p)) throw new Error("TVS capacitance should add when the TVS is on");
  console.log("ok  body diode and high-side TVS are off unless enabled");
}
if (Math.abs((base.noiseRms ?? 0) - 0.25) > 1e-9) throw new Error(`default noise ${base.noiseRms}, expected 0.25`);
if (SIMPLE.midV !== 8.5) throw new Error(`default UART mid ${SIMPLE.midV}, expected 8.5 V`);
if (DETECT.clockErrorPct !== 1 || DETECT.noiseMv !== 250) {
  throw new Error(`defaults clock ${DETECT.clockErrorPct}% noise ${DETECT.noiseMv} mV`);
}
base.pdMode = "limit";
base.noiseRms = 0;
base.tapCount = 0;
base.vLowMin = 0;
base.vLowMax = 0;
base.vLow = 0;
base.vSupplyOffMin = 0;
base.vSupplyOffMax = 0;
base.vSupplyOff = 0;
base.circuit = { ...base.circuit, iPullDown: 0, vth: 1.6, rPtc: 30, rSeries: 0 };
base.pinVth = true;
base.pinRptc = true;
base.pinTapCount = true;
base.pinIpd = true;
base.pinIpu = true;
base.rxFilter = false;
base.edge = { ...base.edge, keepAlive: false };
base.bits = [0, 1, 0];
base.idleBits = 1;
base.tailBits = 3;
base.baud = 10_000;
base.segments = 160;

{
  const req = { ...base, mode: "simple" as const, startDischarged: false };
  const r = simulate(req);
  const vIdle = r.vCtl[0]!;
  approx("simple idle ~24 V", vIdle, 24, 0.3);

  let minCtl = Infinity;
  for (const v of r.vCtl) minCtl = Math.min(minCtl, v);
  approx("simple pull-down near 0 V", minCtl, 0.3, 0.8);

  const tCharge = r.derived.tCharge;
  approx("charge time order 100 µs", tCharge, 120e-6, 80e-6);
  console.log(`   simple ran in ${r.elapsedMs.toFixed(0)} ms, delay ${ (r.derived.delay * 1e6).toFixed(2)} µs`);
}

{
  const common = {
    ...base,
    mode: "simple" as const,
    cable: { ...base.cable, length: 50 },
    segments: 16,
    bits: [1, 1, 1, 1, 1],
    idleBits: 0,
    tailBits: 0,
    startDischarged: true,
    tapCount: 0,
    baud: 100_000,
  };
  const at = (series: Float32Array, dt: number, volts: number) => {
    for (let i = 0; i < series.length; i++) if (series[i]! >= volts) return i * dt;
    return Infinity;
  };
  const bare = simulate({ ...common, circuit: { ...base.circuit, rPullUp: 0 } });
  const withR = simulate({ ...common, circuit: { ...base.circuit, rPullUp: 500 } });
  const t8bare = at(bare.vCtl, bare.dt, 8);
  const t8r = at(withR.vCtl, withR.dt, 8);
  approx("retired 500 Ω series does not move the rise", t8r, t8bare, Math.max(t8bare * 0.02, 50e-9));
  console.log("ok  pull-up uses the 533 Ω law and ignores the retired series resistor");
}

{
  const low = (rPullUp: number) => {
    const req = defaultRequest();
    req.mode = "simple";
    req.cable = { ...req.cable, length: 1 };
    req.devicePos = 1;
    req.segments = 8;
    req.noiseRms = 0;
    req.bits = [0];
    req.idleBits = 2;
    req.tailBits = 2;
    req.circuit = { ...req.circuit, rPullUp };
    req.vLow = 3;
    req.vLowMin = 3;
    req.vLowMax = 3;
    req.vSupplyOff = 0;
    req.pinTapCount = true;
    req.pinVth = true;
    req.pinRptc = true;
    req.pinIpu = true;
    const r = simulate(req);
    const i = Math.min(r.n - 1, Math.round(((req.idleBits + 0.6) / req.baud) / r.dt));
    return r.vCtl[i]!;
  };
  const without = low(0);
  const withR = low(500);
  approx("1 m start bit, 500 Ω does not shift the low", withR, without, 0.002);
}

{
  const req = { ...base, mode: "reflections" as const, startDischarged: true, bits: [1, 1, 1, 1, 1, 1, 1, 1] };
  const r = simulate(req);
  const first = r.vCtl[Math.min(8, r.n - 1)]!;
  if (!(first > 0.02)) throw new Error(`released line should leave 0 V, got ${first.toFixed(3)} V`);
  const rIn = req.circuit.rIn;
  const vIdle = ((req.circuit.vSupply - 0.25) * rIn) / (533 + rIn);
  const last = r.vCtl[r.n - 1]!;
  approx("open line settles on the 533 Ω law", last, vIdle, 0.5);
  console.log(`   reflections ran in ${r.elapsedMs.toFixed(0)} ms, idle ${last.toFixed(2)} V`);
}

{
  const req = {
    ...base,
    mode: "reflections" as const,
    transmitter: "controller" as const,
    bits: [0, 0, 0, 0],
    startDischarged: false,
  };
  const r = simulate(req);
  const tLow = (req.idleBits + 2) / req.baud;
  const i = Math.min(r.n - 1, Math.round(tLow / r.dt));
  const low = busLow(0, req.circuit.rPtc);
  approx("held low at controller", r.vCtl[i]!, low, 0.25);
  approx("held low at device (controller TX)", r.vDev[i]!, low, 0.25);
}

{
  const req = {
    ...base,
    mode: "reflections" as const,
    transmitter: "device" as const,
    bits: [0, 0, 0, 0],
    startDischarged: false,
  };
  const r = simulate(req);
  const tLow = (req.idleBits + 2) / req.baud;
  const i = Math.min(r.n - 1, Math.round(tLow / r.dt));
  const low = busLow(0, req.circuit.rPtc);
  const drop = 0.0192 * req.cable.rPerM * req.cable.length;
  approx("device TX: device is diode plus PTC", r.vDev[i]!, low, 0.3);
  approx("device TX: controller sees the cable drop", r.vCtl[i]!, low + drop, 0.45);
}

{
  const riseAt = (length: number) => {
    const req = { ...base, mode: "simple" as const, startDischarged: false, bits: [0, 1, 1, 1] };
    req.cable = { ...base.cable, length };
    req.controllerPos = 0;
    req.devicePos = length;
    const r = simulate(req);
    const t = (req.idleBits + 1) / req.baud + 50e-6;
    const i = Math.min(r.n - 1, Math.round(t / r.dt));
    return { v: r.vCtl[i]!, cTotal: r.derived.cTotal };
  };
  const short = riseAt(200);
  const long = riseAt(1000);
  approx("RC total C scales with length", long.cTotal / short.cTotal, 5, 0.05);
  if (!(short.v > long.v + 5)) {
    throw new Error(`RC rise should be faster on a short cable: 200m ${short.v.toFixed(2)} V vs 1000m ${long.v.toFixed(2)} V at 50 µs`);
  }
  console.log(`ok  RC shorter cable charges faster: 200m ${short.v.toFixed(2)} V vs 1000m ${long.v.toFixed(2)} V at 50 µs`);
}

{
  const req = {
    ...base,
    mode: "simple" as const,
    bits: [0, 0],
    dutyCycle: 0.5,
    startDischarged: false,
  };
  const r = simulate(req);
  const bit = 1 / req.baud;
  const t0 = req.idleBits * bit;
  const during = r.vCtl[Math.min(r.n - 1, Math.round((t0 + 0.35 * bit) / r.dt))]!;
  const after = r.vCtl[Math.min(r.n - 1, Math.round((t0 + 0.85 * bit) / r.dt))]!;
  if (!(during < 15)) {
    throw new Error(`50% duty should pull down in the first half: ${during.toFixed(2)} V`);
  }
  if (!(after > during + 2)) {
    throw new Error(`50% duty should release mid-bit: first half ${during.toFixed(2)} V, second ${after.toFixed(2)} V`);
  }
  console.log(`ok  50% duty releases mid-bit: ${during.toFixed(2)} V then ${after.toFixed(2)} V`);
}

{
  const n = generateDetectCases(100).length;
  if (n !== 100) throw new Error(`expected 100 detect cases, got ${n}`);
  const req = cloneRequestForCase(
    { ...base, mode: "simple", segments: 80, skipSpatial: true },
    { id: 1, bits: [0, 1, 0, 1, 0, 1, 0, 1] },
  );
  if (req.bits.length !== 10 || req.bits[0] !== 0 || req.bits[9] !== 1) {
    throw new Error(`8N1 encode was ${req.bits.join("")}`);
  }
  const r = simulate(req);

  approx("UART mid 12 V → VIL", gpioVilLine(12), 7.2, 0.05);
  approx("UART mid 12 V → VIH", gpioVihLine(12), 16.8, 0.05);
  approx("UART mid 7 V → VIL", gpioVilLine(7), 4.2, 0.05);
  approx("UART mid 7 V → VIH", gpioVihLine(7), 9.8, 0.05);
  approx("UART mid 7 V, no hyst → VIL", gpioVilLine(7, false), 7, 1e-6);
  approx("UART mid 7 V, no hyst → VIH", gpioVihLine(7, false), 7, 1e-6);
  approx("UART mid 7 V worst → VIL", gpioVilLine(7, true, "worst"), 3.64, 1e-6);
  approx("UART mid 7 V worst → VIH", gpioVihLine(7, true, "worst"), 11.06, 1e-6);
  approx("worst ignored when hyst off → VIL", gpioVilLine(7, false, "worst"), 7, 1e-6);
  const uart = { baudNom: 10_000, clockError: 0, oversample: 16, midV: 12 };
  const uartLow = { ...uart, midV: 7 };
  const shortReq = cloneRequestForCase(
    { ...base, mode: "simple", segments: 80, skipSpatial: true, cable: { ...base.cable, length: 100 } },
    { id: 1, bits: [0, 1, 0, 1, 0, 1, 0, 1] },
  );
  shortReq.controllerPos = 0;
  shortReq.devicePos = 100;
  const short = simulate(shortReq);
  const uartShort = runSimpleDetector(shortReq, short, uart);
  if (!uartShort.pass) throw new Error(`UART missed 8N1 0x55 at 100 m: ${uartShort.reason}`);
  console.log(`ok  UART recovered 8N1 0x55 at 100 m`);

  const twoReq = cloneRequestForCase(
    { ...base, mode: "simple", segments: 80, skipSpatial: true, cable: { ...base.cable, length: 100 } },
    { id: 2, bits: [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1] },
  );
  twoReq.controllerPos = 0;
  twoReq.devicePos = 100;
  const two = simulate(twoReq);
  const uartTwo = runSimpleDetector(twoReq, two, uart);
  if (!uartTwo.pass) throw new Error(`UART missed 2×0x55 at 100 m: ${uartTwo.reason}`);
  console.log(`ok  UART recovered 2×0x55 at 100 m`);

  const uartLong = runSimpleDetector(req, r, uart);
  if (uartLong.pass) throw new Error("UART should fail 0x55 at 1000 m with 12 V mid (20 mA rise never reaches VIH mid-bit)");
  const failedZoom = captureWindow(req, r, uart);
  if (failedZoom.pass) throw new Error("the 1000 m failure window should stay on the failed bit");
  const failBit = 1 / req.baud;
  const failSlot = uartLong.reason.includes(" d0 ") ? 1 : uartLong.reason.includes("start") ? 0 : -1;
  if (failSlot >= 0) {
    const failStart = req.idleBits * failBit + failSlot * failBit;
    if (failedZoom.weakT < failStart - 1e-6 || failedZoom.weakT > failStart + failBit + 1e-6) {
      throw new Error(`failure marker ${(failedZoom.weakT * 1e6).toFixed(1)} µs is outside bit ${failSlot} at ${(failStart * 1e6).toFixed(1)} µs`);
    }
  }
  if (failedZoom.sentEdges.length < 1) throw new Error("sent bits missing from the failure window");
  console.log(`ok  UART fails 8N1 0x55 at 1000 m with 12 V mid (${uartLong.reason})`);
  const uartLong7 = runSimpleDetector(req, r, uartLow);
  if (!uartLong7.pass) {
    throw new Error(`UART should recover 0x55 at 1000 m with a 7 V mid: ${uartLong7.reason}`);
  }
  console.log("ok  UART recovers 8N1 0x55 at 1000 m with a 7 V mid");

  const bit = 1 / 10_000;
  const dt = bit / 32;
  const span = 12 * bit;
  const nSamp = Math.round(span / dt) + 1;
  const wave = new Float32Array(nSamp);
  for (let i = 0; i < nSamp; i++) {
    const t = i * dt;
    const k = Math.floor(t / bit);
    if (k < 2) wave[i] = 20;
    else if (k === 2) wave[i] = 2;
    else if (k === 3) wave[i] = 8;
    else if (k < 11) wave[i] = 2;
    else wave[i] = 20;
  }
  const midReq = {
    ...base,
    transmitter: "controller" as const,
    baud: 10_000,
    bits: [0, 1, 0, 0, 0, 0, 0, 0, 0, 1],
  };
  const midSim = {
    dt,
    n: nSamp,
    tEnd: (nSamp - 1) * dt,
    vCtl: wave,
    vDev: wave,
    nx: 1,
    nFrames: 0,
    dx: 1,
    frameDt: dt,
    frames: new Float32Array(0),
    iCtl: 0,
    iDev: 0,
    derived: r.derived,
    elapsedMs: 0,
    mode: "simple" as const,
    vLow: 0,
    vSupplyOff: 0,
    vSupply: 24,
    vth: 1.5,
    rPtc: 50,
    tapCount: 0,
    iPullDown: 0.055,
    iLimit: 0.02,
  };
  const hystOn = runSimpleDetector(midReq, midSim, uartLow);
  const hystOff = runSimpleDetector(midReq, midSim, { ...uartLow, hysteresis: false });
  if (hystOn.pass) throw new Error("8 V data bit should miss VIH 9.8 V with Schmitt on");
  if (!hystOff.pass) throw new Error(`8 V data bit should pass a 7 V threshold: ${hystOff.reason}`);
  console.log("ok  Schmitt off reads 8 V as 1; Schmitt on still wants 9.8 V");
  for (let i = 0; i < nSamp; i++) {
    if (Math.floor((i * dt) / bit) === 3) wave[i] = 10.5;
  }
  const nominalHi = runSimpleDetector(midReq, midSim, { ...uartLow, hysteresis: true, schmitt: "nominal" });
  const worstHi = runSimpleDetector(midReq, midSim, { ...uartLow, hysteresis: true, schmitt: "worst" });
  if (!nominalHi.pass) throw new Error(`10.5 V should clear 0.7×VCC: ${nominalHi.reason}`);
  if (worstHi.pass) throw new Error("10.5 V should miss worst-case 0.79×VCC");
  console.log("ok  worst-case Schmitt is 0.26/0.79 × VCC; 0.3/0.7 stays the original");
  const custom = { vil: 4, vih: 10 };
  approx("custom falling threshold", gpioVilLine(8.5, true, "custom", custom), 4, 1e-6);
  approx("custom rising threshold", gpioVihLine(8.5, true, "custom", custom), 10, 1e-6);
  approx("custom swaps a reversed window", gpioVilLine(8.5, true, "custom", { vil: 12, vih: 4 }), 4, 1e-6);
  approx("custom ignored when hyst off", gpioVilLine(7, false, "custom", custom), 7, 1e-6);
  const customPass = runSimpleDetector(midReq, midSim, { ...uartLow, hysteresis: true, schmitt: "custom", vil: 4, vih: 10 });
  const customMiss = runSimpleDetector(midReq, midSim, { ...uartLow, hysteresis: true, schmitt: "custom", vil: 4, vih: 12 });
  if (!customPass.pass) throw new Error(`10.5 V should clear a custom 10 V rise: ${customPass.reason}`);
  if (customMiss.pass) throw new Error("10.5 V should miss a custom 12 V rise");
  console.log("ok  custom Schmitt uses the falling and rising DATA thresholds");

  {
    const baud = 10_000;
    const tick = 1 / (16 * baud);
    const wire = [0, 1, 0, 1, 0, 1, 0, 1, 0, 1];
    const levels: number[] = [];
    for (let n = 0; n < 8; n++) levels.push(1);
    for (const bit of wire) for (let n = 0; n < 16; n++) levels.push(bit);
    for (let n = 0; n < 8; n++) levels.push(1);
    const spike = levels.slice();
    const data0 = 8 + 16;
    spike[data0 + 8] = 0;
    const glitch = levels.slice();
    glitch[8 + 2] = 1;
    glitch[8 + 4] = 1;
    glitch[8 + 6] = 1;
    const asSim = (seq: number[]) => {
      const wave = Float32Array.from(seq, (b) => (b ? 24 : 0));
      return {
        req: {
          ...base,
          transmitter: "controller" as const,
          baud,
          bits: wire,
        },
        sim: {
          dt: tick,
          n: wave.length,
          tEnd: (wave.length - 1) * tick,
          vCtl: wave,
          vDev: wave,
          nx: 1,
          nFrames: 0,
          dx: 1,
          frameDt: tick,
          frames: new Float32Array(0),
          iCtl: 0,
          iDev: 0,
          derived: r.derived,
          elapsedMs: 0,
          mode: "simple" as const,
          vLow: 0,
          vSupplyOff: 0,
          vSupply: 24,
          vth: 1.5,
          rPtc: 50,
          tapCount: 0,
          iPullDown: 0.055,
          iLimit: 0.02,
        },
      };
    };
    const clean = asSim(levels);
    const py32 = { baudNom: baud, clockError: 0, oversample: 16, midV: 7, hysteresis: true, py32: true, phase: 0 };
    const pyClean = runSimpleDetector(clean.req, clean.sim, py32);
    const midClean = runSimpleDetector(clean.req, clean.sim, { ...py32, py32: false });
    if (!pyClean.pass) throw new Error(`PY32 missed a clean 0x55: ${pyClean.reason}`);
    if (!midClean.pass) throw new Error(`mid-bit missed a clean 0x55: ${midClean.reason}`);
    const spiked = asSim(spike);
    const pySpike = runSimpleDetector(spiked.req, spiked.sim, py32);
    const midSpike = runSimpleDetector(spiked.req, spiked.sim, { ...py32, py32: false });
    if (!pySpike.pass) throw new Error(`PY32 should outvote one bad sample: ${pySpike.reason}`);
    if (midSpike.pass) throw new Error("mid-bit should fail when sample 9 of a 1-bit is low");
    const rejected = asSim(glitch);
    const pyGlitch = runSimpleDetector(rejected.req, rejected.sim, py32);
    const midGlitch = runSimpleDetector(rejected.req, rejected.sim, { ...py32, py32: false });
    if (pyGlitch.pass) throw new Error(`PY32 should drop a start bit that fails samples 3/5/7: ${pyGlitch.reason}`);
    if (!midGlitch.pass) throw new Error(`mid-bit should still accept that start: ${midGlitch.reason}`);
    console.log("ok  PY32 votes samples 8/9/10 and drops a start that fails 3/5/7");

    // Second start falls at sample 12 of the first stop bit. Waiting until
    // sample 16 misses that edge and never samples the next byte's peak.
    const z = [0, 0, 0, 0, 0, 0, 0, 0, 0, 1];
    const early: number[] = [];
    for (let n = 0; n < 8; n++) early.push(1);
    for (const bit of z.slice(0, 9)) for (let n = 0; n < 16; n++) early.push(bit);
    for (let n = 0; n < 11; n++) early.push(1);
    for (const bit of z) for (let n = 0; n < 16; n++) early.push(bit);
    for (let n = 0; n < 8; n++) early.push(1);
    const earlyReq = { ...asSim(early).req, bits: [...z, ...z] };
    const earlySim = asSim(early).sim;
    const pyEarly = runSimpleDetector(earlyReq, earlySim, py32);
    if (!pyEarly.pass) throw new Error(`PY32 missed a start that falls during the stop bit: ${pyEarly.reason}`);
    console.log("ok  PY32 catches a start bit that falls before sample 16 of stop");
  }

  const late100 = cloneRequestForCase(
    { ...base, mode: "reflections", skipSpatial: true, cable: { ...base.cable, length: 100 } },
    { id: 1, bits: [0, 1, 0, 1, 0, 1, 0, 1] },
  );
  late100.controllerPos = 0;
  late100.devicePos = 100;
  late100.segments = 20;
  late100.noiseRms = 0;
  const lateSim = simulate(late100);
  const lateUart = runSimpleDetector(late100, lateSim, {
    baudNom: late100.baud,
    clockError: -0.025,
    oversample: 16,
    midV: 12,
  });
  if (!lateUart.pass) throw new Error(`UART missed 0x55 at 100 m with -2.5% clock: ${lateUart.reason}`);
  if (late100.idleBits < 2) throw new Error(`detect/sweep preamble should be ≥2 idle bits, got ${late100.idleBits}`);
  console.log("ok  UART recovers 8N1 0x55 at 100 m with −2.5% clock");
}

{
  const n = generateDetectCases(100, 8).length;
  if (n !== 100) throw new Error(`expected 100 sweep cases, got ${n}`);
  const tooLong = generateDetectCases(100, 8).some((c) => c.bits.length > 64);
  if (tooLong) throw new Error("sweep cases exceeded 8 bytes");
  console.log("ok  sweep case set is 100 × ≤8 bytes");
}

{
  const lens = sweepLengths();
  if (lens.length !== 12 || lens[0] !== 1 || lens[lens.length - 1] !== 2000) {
    throw new Error(`sweep lengths ${lens.join(",")}`);
  }
  for (let i = 1; i < lens.length; i++) {
    if (!(lens[i]! > lens[i - 1]!)) throw new Error(`lengths not increasing ${lens.join(",")}`);
  }
  if (lens.join(",") !== "1,18,67,150,265,414,596,811,1058,1339,1653,2000") {
    throw new Error(`quadratic lengths ${lens.join(",")}`);
  }
  if (sweepLengths(1, 100, 5).join(",") !== "1,7,26,57,100") {
    throw new Error(`quadratic lengths ${sweepLengths(1, 100, 5).join(",")}`);
  }
  console.log(`ok  sweep lengths ${lens.length} quadratic points, ${lens[0]}–${lens[lens.length - 1]} m`);
}

{
  if (sweepSegmentCount(200, "simple") === segmentCount(200)) {
    throw new Error("simple sweep should stay coarser than the scope grid at 200 m");
  }
  if (sweepSegmentCount(200, "reflections") !== segmentCount(200)) {
    throw new Error(
      `reflections sweep at 200 m should match detection cells ${segmentCount(200)}, got ${sweepSegmentCount(200, "reflections")}`,
    );
  }
  console.log(`ok  reflections sweep at 200 m uses ${sweepSegmentCount(200, "reflections")} cells (same as detection)`);
}

{
  const mids = sweepUartMids();
  if (mids.slice(0, 11).join(",") !== "1,2,3,4,5,6,7,8,9,10,11") throw new Error(`uart mids ${mids.join(",")}`);
  const narrow = sweepUartMids(2, 3, 11);
  if (narrow.length !== 11 || narrow[0] !== 2 || narrow[10] !== 3 || narrow.some((v) => Math.abs(v - origUartMidV()) < 0.5)) {
    throw new Error(`uart mid 2–3 in 11 steps ${narrow.join(",")}`);
  }
  approx("UART sweep last mid is 150/39", mids[11]!, origUartMidV(), 1e-6);
  approx("original 150/39 VIL", gpioVilLine(origUartMidV()), (5 * 0.3 * 189_000) / 39_000, 1e-6);
  approx("original 150/39 VIH", gpioVihLine(origUartMidV()), (5 * 0.7 * 189_000) / 39_000, 1e-6);
  console.log(`ok  UART mid sweep ${mids[0]}–11 V + 150/39`);
}

{
  const errs = sweepClockErrors();
  if (errs[0] !== 0 || errs[errs.length - 1] !== 3 || errs.length !== 7) {
    throw new Error(`clock errors ${errs.join(",")}`);
  }
  if (errs[1] !== 0.5) throw new Error(`clock step ${errs[1]}`);
  if (clockErrLabel(3) !== "±3.0%") throw new Error(`clock label ${clockErrLabel(3)}`);
  console.log(`ok  clock error sweep ${clockErrLabel(errs[0]!)}–${clockErrLabel(errs[errs.length - 1]!)} in ${errs.length} steps`);
  const rng = mulberry32(1);
  const seen = new Set<number>();
  for (let i = 0; i < 40; i++) seen.add(Math.round(pickUart(rng, 10_000, 0.025).clockError * 1e6));
  if (seen.size !== 2 || !seen.has(25_000) || !seen.has(-25_000)) {
    throw new Error(`clock error should be ±2.5%, got ${[...seen].join(",")}`);
  }
  console.log("ok  clock error is +max or −max");
}

{
  const pds = sweepPullDowns();
  if (pds.join(",") !== "0.9,1.175,1.45,1.725,2") throw new Error(`pull-down sweep ${pds.join(",")}`);
  if (pullDownLabel(2) !== "2 V" || pullDownLabel(0.9) !== "0.9 V") throw new Error(`pull-down label ${pullDownLabel(0.9)}`);
  console.log(`ok  pull-down sweep ${pullDownLabel(pds[0]!)}–${pullDownLabel(pds[pds.length - 1]!)} in ${pds.length} steps`);
}

{
  const pus = sweepPullUps();
  if (pus.join(",") !== "10,15,20,25,30,35,40") throw new Error(`pull-up sweep ${pus.join(",")}`);
  console.log(`ok  pull-up sweep ${pus.map(pullUpSweepLabel).join(", ")}`);
}

{
  const slews = sweepSlewCases();
  if (slews.length !== 9) throw new Error(`slew sweep count ${slews.length}`);
  if (slews[0]!.vth !== 0.9 || slews[0]!.rPtc !== 3.8 || slewCaseLabel(slews[0]!) !== "Fast 3.8 Ω") {
    throw new Error(`slew sweep first ${slewCaseLabel(slews[0]!)}`);
  }
  if (slews[8]!.vth !== 2 || slews[8]!.rPtc !== 50 || slewCaseLabel(slews[8]!) !== "Slow 50 Ω") {
    throw new Error(`slew sweep last ${slewCaseLabel(slews[8]!)}`);
  }
  const ptcs = new Set(slews.map((s) => s.rPtc));
  if (![3.8, 26.9, 50].every((r) => ptcs.has(r))) throw new Error(`slew PTC ${[...ptcs].join(",")}`);
  console.log(`ok  slew sweep ${slews.length} corners`);
}

{
  const vols = sweepGroundOffsets();
  if (vols[0] !== 0 || vols[1] !== 0.5 || vols[vols.length - 1] !== 4 || vols.length !== 9) {
    throw new Error(`offset sweep ${vols.join(",")}`);
  }
  if (groundOffsetLabel(3) !== "3.0 V") throw new Error(`offset label ${groundOffsetLabel(3)}`);
  const fine = sweepGroundOffsets(2, 3, 11);
  if (fine.length !== 11 || fine[0] !== 2 || fine[1] !== 2.1 || fine[10] !== 3 || groundOffsetLabel(2.1) !== "2.1 V") {
    throw new Error(`offset 2–3 in 11 steps ${fine.join(",")}`);
  }
  console.log(`ok  offset sweep ${groundOffsetLabel(vols[0]!)}–${groundOffsetLabel(vols[vols.length - 1]!)} in ${vols.length} steps`);
}

{
  const noises = sweepNoiseLevels();
  if (noises.join(",") !== "0,250,500,750,1000") throw new Error(`noise sweep ${noises.join(",")}`);
  if (noiseLabel(250) !== "250 mV" || noiseLabel(12.5) !== "12.5 mV") throw new Error(`noise label ${noiseLabel(250)} ${noiseLabel(12.5)}`);
  const fine = sweepNoiseLevels(0, 200, 5);
  if (fine.join(",") !== "0,50,100,150,200") throw new Error(`noise 0–200 in 5 steps ${fine.join(",")}`);
  console.log(`ok  noise sweep ${noiseLabel(noises[0]!)}–${noiseLabel(noises[noises.length - 1]!)} in ${noises.length} steps`);
}

{
  const taps = sweepTapCounts();
  if (taps.join(",") !== "0,5,10,15,20") throw new Error(`tap sweep ${taps.join(",")}`);
  if (tapCountLabel(0) !== "0" || tapCountLabel(5) !== "5 · 37.02 kΩ" || tapCountLabel(20) !== "20 · 9.4 kΩ") {
    throw new Error(`tap label ${tapCountLabel(0)} ${tapCountLabel(5)} ${tapCountLabel(20)}`);
  }
  const rounded = sweepTapCounts(0, 10, 4);
  if (rounded.join(",") !== "0,3,7,10") throw new Error(`tap 0–10 in 4 steps ${rounded.join(",")}`);
  const collapsed = sweepTapCounts(1, 3, 8);
  if (collapsed.join(",") !== "1,2,3") throw new Error(`tap collapse ${collapsed.join(",")}`);
  const reverse = sweepTapCounts(20, 0, 5);
  if (reverse.join(",") !== "20,15,10,5,0") throw new Error(`tap reverse ${reverse.join(",")}`);
  console.log(`ok  tap sweep ${tapCountLabel(taps[0]!)}–${tapCountLabel(taps[taps.length - 1]!)} in ${taps.length} steps`);
}

{
  const ptcs = sweepPtcResistances();
  if (ptcs[0] !== 30 || ptcs[1] !== 40 || ptcs[ptcs.length - 1] !== 100 || ptcs.length !== 8) {
    throw new Error(`PTC sweep ${ptcs.join(",")}`);
  }
  if (ptcLabel(30) !== "30 Ω") throw new Error(`PTC label ${ptcLabel(30)}`);
  console.log(`ok  PTC sweep ${ptcLabel(ptcs[0]!)}–${ptcLabel(ptcs[ptcs.length - 1]!)} in ${ptcs.length} steps`);
}

{
  const sers = sweepSeriesResistances();
  if (sers.join(",") !== "100,150,200,250") throw new Error(`gain sweep ${sers.join(",")}`);
  console.log(`ok  pull-up gain sweep β ${sers[0]}–${sers[sers.length - 1]} in ${sers.length} steps`);
}

{
  const rng = mulberry32(7);
  const passes = [0, 1, 2, 3].map((pass) => sweepFrameForPass(pass, rng));
  const patterns = [
    [0, 0, 0, 0, 0, 0, 0, 0],
    [1, 1, 1, 1, 1, 1, 1, 1],
    [0, 1, 0, 1, 0, 1, 0, 1],
    [1, 0, 1, 0, 1, 0, 1, 0],
  ];
  const names = ["00", "FF", "55", "AA"];
  for (let i = 0; i < passes.length; i++) {
    const frame = passes[i]!;
    if (frame.bits.length !== 64 * 8 || frame.bytes.length !== 64) throw new Error(`pass ${i} length`);
    if (frame.bits.some((b, bit) => b !== patterns[i]![bit % 8])) throw new Error(`pass ${i} should be ${names[i]}`);
    if (!frame.text.startsWith(`Pass ${i + 1} · 64 × ${names[i]}`)) throw new Error(`pass label ${frame.text}`);
  }
  const randomA = sweepFrameForPass(4, rng);
  const randomB = sweepFrameForPass(5, rng);
  if (randomA.bits.length !== 64 * 8 || randomB.bytes.length !== 64) throw new Error("random sweep frame length");
  if (randomA.bits.join("") === randomB.bits.join("")) throw new Error("later passes should draw a new frame");
  if (!randomA.text.startsWith("Pass 5 · ")) throw new Error(`random label ${randomA.text}`);
  const again = sweepFrameForPass(4, mulberry32(7));
  if (again.bits.join("") !== randomA.bits.join("")) throw new Error("the first random pass should follow the rng seed");
  const other = sweepFrameForPass(4, mulberry32(8));
  if (other.bits.join("") === randomA.bits.join("")) throw new Error("a different seed should draw a different frame");
  console.log("ok  sweep passes are 00, FF, 55, AA, then a new random frame");
  const solidNames = ["00", "FF", "55", "AA"];
  const tenth = sweepFrameForPass(9, mulberry32(7));
  if (!solidNames.some((name) => tenth.text.startsWith(`Pass 10 · 64 × ${name}`))) {
    throw new Error(`pass 10 should be a solid pattern, got ${tenth.text.slice(0, 32)}`);
  }
  if (!tenth.bytes.every((b) => b === tenth.bytes[0])) throw new Error("pass 10 should be one repeated byte");
  const tenthAgain = sweepFrameForPass(9, mulberry32(7));
  if (tenthAgain.bytes.join() !== tenth.bytes.join()) throw new Error("pass 10 should follow the rng seed");
  const twentieth = sweepFrameForPass(19, mulberry32(3));
  if (!solidNames.some((name) => twentieth.text.startsWith(`Pass 20 · 64 × ${name}`))) {
    throw new Error(`pass 20 should be a solid pattern, got ${twentieth.text.slice(0, 32)}`);
  }
  const ninth = sweepFrameForPass(8, mulberry32(7));
  if (ninth.bytes.every((b) => b === ninth.bytes[0])) throw new Error("pass 9 should stay a random frame");
  console.log("ok  every tenth sweep pass is 00, AA, 55, or FF");
  const green = [
    [false, false, false, false],
    [false, false, false, false],
    [false, false, false, false],
    [false, false, false, false],
  ];
  if (cellsForScan(green, 0, 0).length !== 16) throw new Error("the first scan should cover every cell");
  if (cellsForScan(green, 0, 1).length !== 12) throw new Error("a rescan should drop interior green cells");
  if (nextFrontier(green, 0).length !== 16) throw new Error("first frontier round should cover every cell");
  const edges = nextFrontier(green, 1);
  if (edges.some((c) => c.row === 1 && c.col === 1) || edges.some((c) => c.row === 2 && c.col === 2)) {
    throw new Error("later rounds should skip a green interior cell");
  }
  if (edges.length !== 12) throw new Error(`a 4×4 edge should be 12 cells, got ${edges.length}`);
  const marked = green.map((row) => row.slice());
  marked[1]![1] = true;
  const beside = nextFrontier(marked, 1);
  if (beside.some((c) => c.row === 1 && c.col === 1)) throw new Error("a red cell should not be retried");
  if (!beside.some((c) => c.row === 1 && c.col === 2)) throw new Error("a green cell beside red should be retried");
  if (!beside.some((c) => c.row === 2 && c.col === 1)) throw new Error("a green cell below red should be retried");
  if (beside.some((c) => c.row === 2 && c.col === 2)) throw new Error("a diagonal green cell should wait");
  const columnEdges = nextFrontier(green, 1, "column");
  if (columnEdges.length !== 8 || columnEdges.some((c) => c.row === 1 || c.row === 2)) {
    throw new Error(`a column frontier should be only the top and bottom rows, got ${columnEdges.length}`);
  }
  const columnBeside = nextFrontier(marked, 1, "column");
  if (!columnBeside.some((c) => c.row === 2 && c.col === 1)) throw new Error("the cell below red should be retried in that column");
  if (columnBeside.some((c) => c.row === 1 && c.col === 2)) throw new Error("the cell beside red should wait for its own column");
  if (columnBeside.some((c) => c.row === 2 && c.col === 2)) throw new Error("a diagonal green cell should wait in a column frontier");
  console.log("ok  frontier repeats edges and orthogonal red neighbors");
  const failCell = makeVerdict(10, "fail", 4);
  if (failCell.fails !== 1 || failCell.n !== 4) throw new Error("fail cell count");
}

{
  const calls: string[] = [];
  let stop = false;
  await runFrontier({
    rowCount: 4,
    columnCount: 4,
    alive: () => !stop,
    frameForPass: (pass) => {
      if (pass > 2) stop = true;
      return { id: pass + 1, bits: [pass] };
    },
    onCell: () => undefined,
    runGroup: async (row, frame, cols, report) => {
      for (const col of cols) {
        calls.push(`${frame.id}@${row},${col}`);
        report(col, !(frame.id === 3 && row === 1 && col === 0));
      }
    },
  });
  const joined = calls.filter((call) => call.endsWith("@1,1"));
  const replay = joined.indexOf("2@1,1");
  const current = joined.indexOf("3@1,1");
  if (joined[0] !== "1@1,1" || replay < 0 || current < replay) {
    throw new Error(`late cell frames ${joined.join(" ")}`);
  }
  if (joined.filter((call) => call === "2@1,1").length !== 1) {
    throw new Error(`missed frame should replay once, got ${joined.join(" ")}`);
  }
  if (calls.filter((call) => call === "3@0,0").length !== 1) {
    throw new Error(`a cell that passed this pass should not be rolled again, got ${calls.filter((call) => call.startsWith("3@")).join(" ")}`);
  }
  console.log("ok  a late frontier cell replays the saved frames it missed");
}

{
  const calls: string[] = [];
  let stop = false;
  await runFrontier({
    axis: "column",
    rowCount: 4,
    columnCount: 3,
    alive: () => !stop,
    frameForPass: (pass) => {
      if (pass > 1) stop = true;
      return { id: pass + 1, bits: [pass] };
    },
    onCell: () => undefined,
    runGroup: async (row, frame, cols, report) => {
      for (const col of cols) {
        calls.push(`${frame.id}@${row},${col}`);
        report(col, !(row === 1 && col === 1));
      }
    },
  });
  const below = calls.filter((call) => call.endsWith("@2,1")).join(" ");
  const beside = calls.filter((call) => call.endsWith("@1,0")).join(" ");
  const diagonal = calls.filter((call) => call.endsWith("@2,0")).join(" ");
  if (below !== "1@2,1 2@2,1") throw new Error(`the cell under a red should rerun in that column, got ${below}`);
  if (beside !== "1@1,0") throw new Error(`the cell beside a red should stay on its own column, got ${beside}`);
  if (diagonal !== "1@2,0") throw new Error(`a diagonal cell should wait, got ${diagonal}`);
  if (calls.filter((call) => call.endsWith("@1,1")).join(" ") !== "1@1,1") {
    throw new Error("a red cell should stay red");
  }
  console.log("ok  column frontier retries up and down, not across");
}

{
  const calls: string[] = [];
  const seen = new Map<string, string>();
  let stop = false;
  await runFrontier({
    fillRow: true,
    rowCount: 4,
    columnCount: 4,
    alive: () => !stop,
    frameForPass: (pass) => {
      if (pass > 1) stop = true;
      return { id: pass + 1, bits: [pass] };
    },
    onCell: (row, col, fails, tried) => {
      seen.set(`${row},${col}`, `${fails}/${tried}`);
    },
    runGroup: async (row, frame, cols, report) => {
      calls.push(`${frame.id}@${row}:[${cols.join(",")}]`);
      for (const col of cols) report(col, !(frame.id === 1 && row === 0 && col === 0));
    },
  });
  const row1 = calls.filter((call) => call.startsWith("2@1:"));
  const row2 = calls.filter((call) => call.startsWith("2@2:"));
  const redRow = calls.filter((call) => call.startsWith("2@0:"));
  if (row1.join(" ") !== "2@1:[0,1,2,3]") throw new Error(`a shared row should score every column, got ${row1.join(" ")}`);
  if (row2.join(" ") !== "2@2:[0,1,2,3]") throw new Error(`an interior column should update with its row, got ${row2.join(" ")}`);
  if (!redRow.some((call) => call.includes("0,1,2,3"))) throw new Error(`a red cell should update with its row, got ${redRow.join(" ")}`);
  if (seen.get("0,0") !== "1/2") throw new Error(`red cell should stay failed and gain a try, got ${seen.get("0,0")}`);
  if (seen.get("1,1") !== "0/2") throw new Error(`an interior pass should count, got ${seen.get("1,1")}`);
  if (calls.filter((call) => call.startsWith("1@0:")).length !== 1) throw new Error("the first pass should score each row once");
  console.log("ok  a shared capture updates every cell in the row, including red");
}

{
  const calls: string[] = [];
  let stop = false;
  await runFrontier({
    rowCount: 4,
    columnCount: 4,
    alive: () => !stop,
    frameForPass: (pass) => {
      if (pass > 2) stop = true;
      return { id: pass + 1, bits: [pass] };
    },
    onCell: () => undefined,
    runGroup: async (row, frame, cols, report) => {
      for (const col of cols) {
        calls.push(`${frame.id}@${row},${col}`);
        const catchUpFail = frame.id === 2 && row === 1 && col === 1;
        const edgeFail = frame.id === 3 && row === 1 && col === 0;
        report(col, !(catchUpFail || edgeFail));
      }
    },
  });
  const joined = calls.filter((call) => call.endsWith("@1,1"));
  if (!joined.includes("2@1,1") || joined.includes("3@1,1")) {
    throw new Error(`a failed catch-up should stop the cell, got ${joined.join(" ")}`);
  }
  console.log("ok  a failed catch-up frame leaves the cell red");
}

{
  const pts = [makePoint(100, 5, 100), makePoint(1000, 40, 100), makePoint(2000, 80, 100)];
  const fit = fitLogistic(pts);
  if (!fit.ok || !(logisticAt(fit, 2000) > logisticAt(fit, 100))) {
    throw new Error(`logistic fit failed: a=${fit.a} b=${fit.b}`);
  }
  console.log(`ok  logistic fit rises with length (a=${fit.a.toFixed(2)}, b=${fit.b.toExponential(2)})`);
}

{
  const req = {
    ...base,
    mode: "reflections" as const,
    tapCount: 60,
    tapR: 189_000,
    bits: [0, 0, 0, 0],
    startDischarged: false,
  };
  const r = simulate(req);
  const tLow = (req.idleBits + 2) / req.baud;
  const i = Math.min(r.n - 1, Math.round(tLow / r.dt));
  approx("60 taps: controller stays low (no FET chatter)", r.vCtl[i]!, 0.3, 0.8);
  if (r.vCtl[i]! > 4) throw new Error(`controller chatter with taps: ${r.vCtl[i]!.toFixed(2)} V`);
}

{
  const req = defaultRequest();
  req.tapDrive = true;
  req.tapHz = 1000;
  req.tapDuty = 0.5;
  req.tapVhi = 1;
  req.tapVlo = 0;
  if (tapDriveVoltage(0, req) !== 1) throw new Error("tap drive should start high");
  if (tapDriveVoltage(0.4e-3, req) !== 1) throw new Error("tap drive still high at 0.4 ms");
  if (tapDriveVoltage(0.6e-3, req) !== 0) throw new Error("tap drive should be low at 0.6 ms");
  req.tapHz = 0;
  if (tapDriveVoltage(0.6e-3, req) !== 0) throw new Error("tap f=0 should hold Vlo");
  req.tapDrive = false;
  if (tapDriveVoltage(0, req) !== 0) throw new Error("tap drive off should be 0 V");
  console.log("ok  tap drive 1/0 V square at 1 kHz, DC when f=0, off → 0 V");
}

{
  const lo = { ...base, mode: "simple" as const, tapCount: 60, tapR: 189_000, tapDrive: true, tapHz: 0, tapVlo: 0, tapVhi: 0, bits: [1, 1, 1], startDischarged: false };
  const hi = { ...lo, tapVlo: 12, tapVhi: 12 };
  const a = simulate(lo);
  const b = simulate(hi);
  const ia = a.n - 1;
  const ib = b.n - 1;
  if (!(b.vCtl[ib]! > a.vCtl[ia]! + 0.05)) {
    throw new Error(`DC tap drive should lift idle: 0 V → ${a.vCtl[ia]!.toFixed(3)} V, 12 V → ${b.vCtl[ib]!.toFixed(3)} V`);
  }
  console.log(`ok  DC tap drive lifts idle ${a.vCtl[ia]!.toFixed(2)} V → ${b.vCtl[ib]!.toFixed(2)} V`);
}

{
  const pos = tapPositions(1000, 60);
  if (pos.length !== 60) throw new Error(`expected 60 tap positions, got ${pos.length}`);
  if (Math.abs(pos[0]! - 1000 / 61) > 1e-9) throw new Error(`first tap at ${pos[0]}, expected ${1000 / 61}`);
  if (Math.abs(pos[59]! - (60 * 1000) / 61) > 1e-9) throw new Error(`last tap at ${pos[59]}`);
  const G = new Float64Array(321);
  stampTapPulldowns(G, 1000, 320, 60, 189_000);
  let sum = 0;
  let at171 = 0;
  let at189 = 0;
  for (const g of G) {
    sum += g;
    if (Math.abs(g - 1 / 171_000) < 1e-12) at171++;
    else if (Math.abs(g - 1 / 189_000) < 1e-12) at189++;
    else if (g !== 0) throw new Error(`unexpected tap conductance ${g}`);
  }
  if (at171 !== 1 || at189 !== 59) throw new Error(`tap mix ${at171} × 171 kΩ and ${at189} × 189 kΩ`);
  approx("59 × 189 kΩ + 1 × 171 kΩ tap conductance", sum, 59 / 189_000 + 1 / 171_000, 1e-12);
}

{
  const rth = rxTheveninOhm();
  approx("RX divider Thevenin", rth, 35_789.473, 0.01);
  const c = 220e-12;
  const tau = rth * c;
  let vPin = 0;
  const dt = tau / 400;
  for (let i = 0; i < 400; i++) vPin = rxPinNext(vPin, 1, dt, c);
  approx("RX filter step at one tau", vPin / rxPinGain(), 1 - Math.exp(-1), 0.005);
}

{
  const common = {
    ...base,
    mode: "simple" as const,
    bits: [1, 1],
    idleBits: 0,
    tailBits: 1,
    startDischarged: true,
    cable: { ...base.cable, length: 1 },
    devicePos: 1,
    controllerPos: 0,
    segments: 8,
    rxFilterC: 47e-9,
  };
  const plain = simulate({ ...common, rxFilter: false });
  const filtered = simulate({ ...common, rxFilter: true });
  const i = plain.n - 1;
  const j = filtered.n - 1;
  if (!(plain.vDev[i]! > 18)) throw new Error(`unfiltered device should reach the rail, got ${plain.vDev[i]}`);
  if (!(filtered.vCtl[j]! > 18)) throw new Error(`filtered bus at the controller should stay up, got ${filtered.vCtl[j]}`);
  if (!(filtered.vDev[j]! < plain.vDev[i]! - 8)) {
    throw new Error(`RX filter should lag the device pin: filtered ${filtered.vDev[j]} V, bus ${plain.vDev[i]} V`);
  }
  console.log(`ok  RX filter lags the device pin ${filtered.vDev[j]!.toFixed(2)} V against bus ${plain.vDev[i]!.toFixed(2)} V`);
}

{
  const req = {
    ...base,
    mode: "simple" as const,
    bits: [0, 0, 0, 0],
    startDischarged: false,
    cable: { ...base.cable, length: 10 },
    controllerPos: 0,
    devicePos: 10,
    segments: 8,
    vLow: 0,
  };
  const r = simulate(req);
  const t0 = req.idleBits / req.baud;
  const during = r.vCtl[Math.min(r.n - 1, Math.round((t0 + 1e-6) / r.dt))]!;
  const later = r.vCtl[Math.min(r.n - 1, Math.round((t0 + 40e-6) / r.dt))]!;
  if (!(during > 15)) throw new Error(`fall dead time should still be high at +1 µs: ${during.toFixed(2)} V`);
  if (!(later < 3)) throw new Error(`fall should be low by +40 µs: ${later.toFixed(2)} V`);
  console.log(`ok  fall waits out the dead time (${during.toFixed(1)} V) then reaches ${later.toFixed(2)} V`);
}

{
  const heldAt = (rPtc: number) => {
    const req = {
      ...base,
      mode: "simple" as const,
      bits: [0, 0, 0, 0],
      startDischarged: false,
      cable: { ...base.cable, length: 10, rPerM: 1e-4 },
      controllerPos: 0,
      devicePos: 10,
      segments: 8,
      circuit: { ...base.circuit, rPtc, iLimit: 0.0192, cPin: 0 },
      edge: defaultEdge(),
      vLow: 0,
    };
    const r = simulate(req);
    const tLow = (req.idleBits + 2) / req.baud;
    const i = Math.min(r.n - 1, Math.round(tLow / r.dt));
    return r.vDev[i]!;
  };
  approx("PTC 15 Ω low", heldAt(15), 0.63, 0.05);
  approx("PTC 3.8 Ω low", heldAt(3.8), 0.41, 0.05);
  approx("PTC 50 Ω low", heldAt(50), 1.3, 0.06);
  console.log("ok  held low is the diode knee plus I × (4.7 + PTC + 0.09)");
}

{
  const req = {
    ...base,
    mode: "simple" as const,
    bits: [0, 0, 0, 0],
    startDischarged: false,
    circuit: { ...base.circuit, iPullDown: 0 },
    vLow: 2,
  };
  const r = simulate(req);
  const tLow = (req.idleBits + 2) / req.baud;
  const i = Math.min(r.n - 1, Math.round(tLow / r.dt));
  approx("pinned ground 2 V plus diode and PTC", r.vCtl[i]!, busLow(2, req.circuit.rPtc), 0.25);
  if (Math.abs(r.vLow - 2) > 1e-9) throw new Error(`result.vLow ${r.vLow} !== 2`);
}

{
  const req = {
    ...base,
    mode: "reflections" as const,
    bits: [0, 0, 0, 0],
    startDischarged: false,
    circuit: { ...base.circuit, iPullDown: 0.055 },
    vLow: 0,
  };
  const r = simulate(req);
  let minCtl = Infinity;
  let minDev = Infinity;
  for (let i = 0; i < r.n; i++) {
    minCtl = Math.min(minCtl, r.vCtl[i]!);
    minDev = Math.min(minDev, r.vDev[i]!);
  }
  if (minCtl < -1.5) {
    throw new Error(`controller undershoot ${minCtl.toFixed(2)} V`);
  }
  if (minDev < -2.5) {
    throw new Error(`device undershoot ${minDev.toFixed(2)} V`);
  }
  const tLow = (req.idleBits + 2) / req.baud;
  const i = Math.min(r.n - 1, Math.round(tLow / r.dt));
  approx("reflections held low", r.vCtl[i]!, busLow(0, req.circuit.rPtc), 0.45);
  console.log(`ok  reflections undershoot ctl ${minCtl.toFixed(2)} V / dev ${minDev.toFixed(2)} V`);
}

{
  const req = { ...base, vLowMin: -2.6, vLowMax: 3, vSupplyOffMin: -4, vSupplyOffMax: 0 };
  delete req.vLow;
  delete req.vSupplyOff;
  const gnd = offsetLevels(-2.6, 3);
  const rail = offsetLevels(-4, 0);
  approx("ground offset middle", gnd.mid, 0.2, 1e-9);
  approx("rail offset middle", rail.mid, -2, 1e-9);
  const pairs = offsetPairs();
  if (pairs.length !== 7) throw new Error(`expected 7 offset corners, got ${pairs.length}`);
  if (pairs.some((p) => (p.gnd === "min" && p.supply === "max") || (p.gnd === "max" && p.supply === "min"))) {
    throw new Error("offset pairs include a forbidden corner");
  }
  const allowed = new Set(pairs.map((p) => `${gnd[p.gnd]}|${rail[p.supply]}`));
  const seen = new Set<string>();
  for (let k = 0; k < 80; k++) {
    const drawn = pickOffsetPair(req);
    const key = `${drawn.vLow}|${drawn.vSupplyOff}`;
    if (!allowed.has(key)) throw new Error(`offset pair ${drawn.vLow} / ${drawn.vSupplyOff} is not one of the 7`);
    seen.add(key);
  }
  if (seen.size !== 7) throw new Error(`offset draw missed a corner, saw ${seen.size}`);
  const pinned = pickPullDownV({ ...req, vLow: 1.7 });
  if (pinned !== 1.7) throw new Error(`pinned VOL ${pinned}`);
  if (offsetPairLabel(gnd.min, rail.min) !== "G -2.6 V · rail -4.0 V") {
    throw new Error(`pair label ${offsetPairLabel(gnd.min, rail.min)}`);
  }
  if (offsetPairLabel(gnd.max, rail.max) !== "G 3.0 V · rail +0.0 V") {
    throw new Error(`pair label ${offsetPairLabel(gnd.max, rail.max)}`);
  }
  if (signedVolts(-2) !== "-2.0 V") throw new Error(`signed -2 is ${signedVolts(-2)}`);
  const lowRail = simulate({
    ...base,
    mode: "simple",
    cable: { ...base.cable, length: 1 },
    devicePos: 1,
    segments: 8,
    bits: [1, 1, 1, 1, 1, 1, 1, 1],
    startDischarged: false,
    vSupplyOff: -4,
    noiseRms: 0,
  });
  approx("1 m idle at 24−4 V", lowRail.vCtl[lowRail.n - 1]!, 20, 1.5);
  if (Math.abs(lowRail.vSupply - 20) > 1e-9) throw new Error(`result rail ${lowRail.vSupply}`);
  console.log("ok  offsets draw one of 7 pairs; rail minimum is 24−4 V");
  const nearReq = { ...req, ctlNearSupply: true };
  const near = offsetPairs(true);
  if (near.length !== 4) throw new Error(`expected 4 near-supply corners, got ${near.length}`);
  const nearKeys = near.map((p) => `${p.gnd}|${p.supply}`);
  const expectNear = ["mid|max", "max|max", "min|mid", "mid|mid"];
  if (nearKeys.join() !== expectNear.join()) throw new Error(`near-supply pairs ${nearKeys.join(" ")}`);
  const nearAllowed = new Set(near.map((p) => `${gnd[p.gnd]}|${rail[p.supply]}`));
  const nearSeen = new Set<string>();
  for (let k = 0; k < 80; k++) {
    const drawn = pickOffsetPair(nearReq);
    const key = `${drawn.vLow}|${drawn.vSupplyOff}`;
    if (!nearAllowed.has(key)) throw new Error(`near-supply pair ${drawn.vLow} / ${drawn.vSupplyOff} is not one of the 4`);
    if (drawn.vSupplyOff === rail.min) throw new Error("near-supply draw used rail minimum");
    nearSeen.add(key);
  }
  if (nearSeen.size !== 4) throw new Error(`near-supply draw missed a corner, saw ${nearSeen.size}`);
  console.log("ok  controller near the supply draws 4 offset pairs");
}

{
  const open = { ...base, pinVth: undefined, pinRptc: undefined };
  const allowed = new Set<number>(SLEW_CORNER_VTH.map((c) => c.vth));
  const seen = new Set<string>();
  for (let k = 0; k < 200; k++) {
    const drawn = pickSlewDraw(open);
    if (!allowed.has(drawn.vth)) throw new Error(`corner Vth ${drawn.vth}`);
    if (!(PTC_DRAW_OHMS as readonly number[]).includes(drawn.rPtc)) throw new Error(`PTC ${drawn.rPtc}`);
    seen.add(`${drawn.vth}|${drawn.rPtc}`);
  }
  if (seen.size !== 9) throw new Error(`slew draw missed a corner, saw ${seen.size}`);
  const pinned = pickSlewDraw({ ...open, pinVth: true, pinRptc: true, circuit: { ...open.circuit, vth: 1.6, rPtc: 30 } });
  if (pinned.vth !== 1.6 || pinned.rPtc !== 30) throw new Error(`pinned slew ${pinned.vth} / ${pinned.rPtc}`);
  const ran = simulate({
    ...open,
    mode: "simple",
    noiseRms: 0,
    bits: [1, 1],
    cable: { ...open.cable, length: 1 },
    devicePos: 1,
    segments: 8,
    startDischarged: false,
  });
  if (ran.vth !== open.edge.vth25 || ran.rPtc !== open.circuit.rPtc) {
    throw new Error(`simulate should keep the Scope threshold and PTC, got ${ran.vth} V / ${ran.rPtc} Ω`);
  }
  console.log("ok  captures keep the Scope threshold and PTC");
}

{
  const open = { ...base, pinTapCount: false, tapCount: 5 };
  const seen = new Set<number>();
  for (let k = 0; k < 800; k++) {
    const n = pickTapCount(open);
    if (!Number.isInteger(n) || n < TAP_DRAW_MIN || n > TAP_DRAW_MAX) throw new Error(`tap count ${n}`);
    seen.add(n);
  }
  if (seen.size !== TAP_DRAW_MAX - TAP_DRAW_MIN + 1) throw new Error(`tap draw missed a count, saw ${seen.size}`);
  const pinned = pickTapCount({ ...open, pinTapCount: true, tapCount: 7 });
  if (pinned !== 7) throw new Error(`pinned taps ${pinned}`);
  const ran = simulate({
    ...open,
    mode: "simple",
    noiseRms: 0,
    bits: [1, 1],
    cable: { ...open.cable, length: 1 },
    devicePos: 1,
    segments: 8,
    startDischarged: false,
    pinVth: true,
    pinRptc: true,
  });
  if (ran.tapCount < TAP_DRAW_MIN || ran.tapCount > TAP_DRAW_MAX) throw new Error(`simulate drew ${ran.tapCount} taps`);
  console.log("ok  captures draw 2–30 bus taps");
}

{
  const open = { ...base, pinIpd: false, pdMode: "limit" as const, circuit: { ...base.circuit, iPullDown: 0.01 } };
  const seen = new Set<number>();
  for (let k = 0; k < 40; k++) {
    const drawn = pickPullDown(open);
    if (!(PD_DRAW_AMPS as readonly number[]).includes(drawn)) throw new Error(`pull-down ${drawn}`);
    seen.add(drawn);
  }
  if (seen.size !== 2) throw new Error(`pull-down draw missed a current, saw ${[...seen].join(" ")}`);
  const pinned = pickPullDown({ ...open, pinIpd: true, circuit: { ...open.circuit, iPullDown: 0.04 } });
  if (pinned !== 0.04) throw new Error(`pinned pull-down ${pinned}`);
  const quick = pickPullDown({ ...open, pdMode: "quick" });
  if (quick !== 0.01) throw new Error(`quick mode should keep ${quick}`);
  const ran = simulate({
    ...open,
    mode: "simple",
    noiseRms: 0,
    bits: [1, 1],
    cable: { ...open.cable, length: 1 },
    devicePos: 1,
    segments: 8,
    startDischarged: false,
    pinVth: true,
    pinRptc: true,
    pinTapCount: true,
  });
  if (ran.iPullDown !== open.circuit.iPullDown) throw new Error(`simulate changed the panel pull-down to ${ran.iPullDown} A`);
  console.log("ok  captures keep the panel pull-down field");
}

{
  const open = { ...base, pinIpu: false, circuit: { ...base.circuit, iLimit: 0.02 } };
  const seen = new Set<number>();
  for (let k = 0; k < 40; k++) {
    const drawn = pickPullUp(open);
    if (!(PU_DRAW_AMPS as readonly number[]).includes(drawn)) throw new Error(`pull-up ${drawn}`);
    seen.add(drawn);
  }
  if (seen.size !== 2) throw new Error(`pull-up draw missed a current, saw ${[...seen].join(" ")}`);
  const pinned = pickPullUp({ ...open, pinIpu: true, circuit: { ...open.circuit, iLimit: 0.01 } });
  if (pinned !== 0.01) throw new Error(`pinned pull-up ${pinned}`);
  const ran = simulate({
    ...open,
    mode: "simple",
    noiseRms: 0,
    bits: [1, 1],
    cable: { ...open.cable, length: 1 },
    devicePos: 1,
    segments: 8,
    startDischarged: false,
    pinVth: true,
    pinRptc: true,
    pinTapCount: true,
    pinIpd: true,
  });
  if (Math.abs(ran.iLimit - open.edge.iLimit25) > 1e-6) {
    throw new Error(`simulate should use the Scope pull-up ${open.edge.iLimit25} A, got ${ran.iLimit}`);
  }
  console.log("ok  captures use the Scope pull-up at 25 °C");
}

{
  const typ = edgeFactors(defaultEdge());
  approx("typical fall factor", typ.fallFactor, 1, 0.008);
  approx("typical release factor", typ.releaseFactor, 1, 0.008);
  approx("typical fall dead µs", typ.fallDead * 1e6, 2.47, 0.03);
  approx("typical release dead µs", typ.releaseDead * 1e6, 1.57, 0.03);
  const fast = edgeFactors({ ...defaultEdge(), ...deviceStack("fast") });
  approx("device FAST fall factor", fast.fallFactor, 1.435, 0.012);
  approx("device FAST release factor", fast.releaseFactor, 0.509, 0.012);
  approx("device FAST fall dead µs", fast.fallDead * 1e6, 0.71, 0.03);
  approx("device FAST release dead µs", fast.releaseDead * 1e6, 2.02, 0.03);
  const slow = edgeFactors({ ...defaultEdge(), ...deviceStack("slow") });
  approx("device SLOW fall factor", slow.fallFactor, 0.652, 0.012);
  approx("device SLOW release factor", slow.releaseFactor, 1.345, 0.012);
  approx("device SLOW fall dead µs", slow.fallDead * 1e6, 5.65, 0.04);
  approx("device SLOW release dead µs", slow.releaseDead * 1e6, 1.37, 0.03);
  approx("keep-alive tau µs", keepAliveTau(defaultEdge()) * 1e6, 136, 0.01);
  const fastTau = 136 * (0.37 + 0.63 * 0.94) * (0.96 + 0.04 * 0.6);
  approx("keep-alive FAST tau µs", keepAliveTau({ ...defaultEdge(), ...deviceStack("fast") }) * 1e6, fastTau, 0.02);
  approx("keep-alive leak 25 °C µA", keepAliveLeak(defaultEdge()) * 1e6, 0.1, 1e-6);
  approx("keep-alive leak 85 °C µA", keepAliveLeak({ ...defaultEdge(), tNode: 85 }) * 1e6, 0.1 * Math.exp(60 / 13.4), 0.002);
  approx("controller FAST limit mA", pullUpLimit({ ...defaultEdge(), tController: controllerStack("fast").tController }) * 1000, 16.6, 0.08);
  approx("controller SLOW limit mA", pullUpLimit({ ...defaultEdge(), tController: controllerStack("slow").tController }) * 1000, 20.6, 0.08);
  console.log("ok  edge factors match the typical, fast, and slow stacks");
}

{
  const vth = edgeCorners("vth25");
  if (vth[0] !== 0.9 || vth[1] !== 1.45 || vth[2] !== 2) throw new Error(`Vth corners ${vth.join(",")}`);
  const temp = edgeCorners("tNode");
  if (temp[0] !== -40 || temp[1] !== 22.5 || temp[2] !== 85) throw new Error(`temperature corners ${temp.join(",")}`);
  const beta = edgeCorners("beta");
  if (beta[0] !== 100 || beta[1] !== 175 || beta[2] !== 250) throw new Error(`beta corners ${beta.join(",")}`);
  const req = defaultRequest();
  req.edge = { ...req.edge, vth25: 1.2 };
  const rng = mulberry32(3);
  const seen = new Set<string>();
  for (let i = 0; i < 400; i++) {
    const copy = { ...req, edge: { ...req.edge }, circuit: { ...req.circuit } };
    applyEdgeDraw(copy, rng, ["vth25"]);
    if (copy.edge.vth25 !== 1.2) throw new Error(`skipped Vth moved to ${copy.edge.vth25}`);
    for (const key of ["tNode", "vcc", "rcTol", "crssK", "cgsK", "tController", "capTol", "beta"] as const) {
      const corners = edgeCorners(key);
      if (!corners.includes(copy.edge[key])) throw new Error(`${key} drew ${copy.edge[key]}`);
    }
    if (!edgeCorners("rPtc").includes(copy.circuit.rPtc)) throw new Error(`PTC drew ${copy.circuit.rPtc}`);
    seen.add(`${copy.edge.tNode}|${copy.edge.beta}|${copy.circuit.rPtc}`);
  }
  if (seen.size < 12) throw new Error(`edge draw barely varied, saw ${seen.size}`);
  console.log("ok  sweep draws are min, mid, or max, and a column can be held");
}

{
  const sample = (r: { dt: number; n: number; vCtl: ArrayLike<number> }, t: number) =>
    r.vCtl[Math.min(r.n - 1, Math.max(0, Math.round(t / r.dt)))]!;
  const req = {
    ...base,
    mode: "simple" as const,
    pdMode: "quick" as const,
    discharge22k: true,
    bits: [0, 1],
    idleBits: 1,
    tailBits: 2,
    baud: 10_000,
    tapCount: 0,
    noiseRms: 0,
    startDischarged: false,
    cable: { ...base.cable, length: 200 },
    controllerPos: 0,
    devicePos: 200,
    segments: 40,
    vLow: 0,
    circuit: { ...base.circuit, vth: 1.5, vDrive: 5, rPtc: 50, iLimit: 0.02 },
  };
  const r = simulate(req);
  const tEdge = req.idleBits / req.baud;
  const duringDelay = sample(r, tEdge + 2e-6);
  const afterSlew = sample(r, tEdge + 30e-6);
  const held = sample(r, tEdge + 80e-6);
  if (!(duringDelay > 18)) throw new Error(`quick delay should still be high at +2 µs: ${duringDelay.toFixed(2)} V`);
  if (!(afterSlew < duringDelay - 5)) {
    throw new Error(`quick should have fallen by +30 µs: ${afterSlew.toFixed(2)} V after ${duringDelay.toFixed(2)} V`);
  }
  const expectLow = busLow(0, 50, 0.02);
  approx("bus low is knee plus I × (PTC + 4.79 Ω)", held, expectLow, 0.4);
  const raised = simulate({ ...req, vLow: 3 });
  approx("quick bus low includes 3 V offset", sample(raised, tEdge + 80e-6), held + 3, 0.15);
  const dropped = simulate({ ...req, vLow: -2.6 });
  const droppedLow = sample(dropped, tEdge + 80e-6);
  if (!(droppedLow < 0)) throw new Error(`negative source should pull the bus below 0 V, got ${droppedLow.toFixed(2)} V`);
  approx("quick bus low includes −2.6 V offset", droppedLow, held - 2.6, 0.2);
  const tRise = tEdge + 1 / req.baud;
  const stillHeld = sample(r, tRise + 0.15e-6);
  const released = sample(r, tRise + 3e-6);
  if (!(stillHeld < expectLow + 0.45)) {
    throw new Error(`turn-off should still be low at +0.15 µs: ${stillHeld.toFixed(2)} V`);
  }
  if (!(released > stillHeld + 0.4)) {
    throw new Error(`pull-up should rise after turn-off: ${stillHeld.toFixed(2)} → ${released.toFixed(2)} V`);
  }
  console.log(
    `ok  quick typical + 2.2k: delay ${duringDelay.toFixed(1)} V, +30 µs ${afterSlew.toFixed(1)} V, low ${held.toFixed(2)} V, release ${stillHeld.toFixed(2)} → ${released.toFixed(2)} V`,
  );

  const refl = simulate({
    ...req,
    mode: "reflections",
    cable: { ...req.cable, length: 100 },
    devicePos: 100,
    segments: 16,
    skipSpatial: true,
  });
  const reflLow = sample(refl, tEdge + 80e-6);
  approx("reflections quick bus low", reflLow, expectLow, 0.6);
  console.log(`ok  reflections quick held low ${reflLow.toFixed(2)} V`);
}

{
  const req = {
    ...base,
    noiseRms: 0.05,
    mode: "simple" as const,
    bits: [1, 1],
    cable: { ...base.cable, length: 30 },
    devicePos: 30,
    segments: 12,
    startDischarged: false,
    skipSpatial: true,
  };
  const a = simulate(req);
  const b = simulate(req);
  if (a.vCtl.length !== b.vCtl.length) throw new Error("noise length mismatch");
  for (let i = 0; i < a.vCtl.length; i++) {
    if (a.vCtl[i] !== b.vCtl[i] || a.vDev[i] !== b.vDev[i]) throw new Error(`noise diverged at sample ${i}`);
  }
  console.log("ok  noise sequence repeats for each simulation");
}

{
  approx("sample margin to VIH", sampleMargin(12, 0, 5.1, 11.9), 0.1, 1e-9);
  approx("held-high margin is still the distance above VIH", sampleMargin(12, 1, 5.1, 11.9), 0.1, 1e-9);
  approx("margin below VIH is absolute", sampleMargin(11, 1, 5.1, 11.9), 0.9, 1e-9);
  const vote = majorityMargin(
    [
      { v: 11.9 + 1, prev: 0 },
      { v: 11.9 + 3, prev: 0 },
      { v: 11.9 + 5, prev: 0 },
    ],
    5.1,
    11.9,
  );
  approx("majority margin is the second-weakest 1", vote, 3, 1e-9);
  const flat = [2, 2, 2];
  const shaped = [0, 4, 0];
  if (footprintSimilarity(flat, [3, 3, 3]) !== 1) throw new Error("flat footprints should match");
  if (footprintSimilarity(flat, shaped) !== 0) throw new Error("a flat footprint should not block a shaped one");
  const blank = (): ScanScenario => ({
    bytes: [],
    controllerTx: true,
    t: 0,
    r: 0,
    c: 0,
    rf: 0,
    vLow: 0.4,
    vSupplyOff: 0,
    vth: 1.5,
    tNode: 25,
    vcc: 5,
    rcTol: 1,
    crssK: 1,
    cgsK: 1,
    rPtc: 30,
    tController: 25,
    capTol: 1,
    beta: 160,
    tapCount: 2,
    iLimit: 0.02,
    iPullDown: 0.055,
    clock: 1,
    midShift: 0,
    phase: 0,
  });
  const wireMargins = (bytes: number[], starts: number[], stops: number[], low: number, high: number): number[] => {
    const margins: number[] = [];
    for (let i = 0; i < bytes.length; i++) {
      margins.push(starts[i]!);
      for (let b = 0; b < 8; b++) margins.push((bytes[i]! >> b) & 1 ? high : low);
      margins.push(stops[i]!);
    }
    return margins;
  };
  const falling = [8, 7, 6, 5, 4, 3, 2, 1];
  const rising = [1, 2, 3, 4, 5, 6, 7, 8];
  const level = [4, 4, 4, 4, 4, 4, 4, 4];
  const bytesA = [0x00, 0xff, 0x55, 0xaa, 0x0f, 0xf0, 0x01, 0x80];
  const bytesB = [0xff, 0x00, 0xaa, 0x55, 0xf0, 0x0f, 0x80, 0x01];
  const sameShape = footprintSimilarity(
    comparableFootprint(wireMargins(bytesA, falling, level, 2, 6), bytesA),
    comparableFootprint(wireMargins(bytesB, falling, level, 2, 6), bytesB),
  );
  if (sameShape < 0.999) throw new Error(`different payloads with the same start/stop shape should match, got ${sameShape.toFixed(3)}`);
  const flipped = footprintSimilarity(
    comparableFootprint(wireMargins(bytesA, falling, level, 2, 6), bytesA),
    comparableFootprint(wireMargins(bytesA, rising, level, 2, 6), bytesA),
  );
  if (flipped >= 0.85) throw new Error(`opposite start-bit profiles should not match, got ${flipped.toFixed(3)}`);
  const hit = (bytes: number[], starts: number[], margin: number, vth = 1.5, clock = 1): ScanHit => ({
    scenario: { ...blank(), bytes, vth, clock },
    margins: wireMargins(bytes, starts, level, 2, 6),
    margin,
  });
  const span: ScanSpan = { pullDown: false, nearSupply: false };
  const near = scenarioDistance({ ...blank(), clock: 0.8, bytes: bytesA }, { ...blank(), clock: 1, bytes: bytesB }, span);
  if (near >= SCAN_MIN_DISTANCE) throw new Error(`a clock nudge should not count as a new setup, distance ${near.toFixed(3)}`);
  const far = scenarioDistance({ ...blank(), vth: 0.9 }, { ...blank(), vth: 2 }, span);
  if (far < SCAN_MIN_DISTANCE) throw new Error(`Fast and Slow should count as different setups, distance ${far.toFixed(3)}`);
  const picked = selectDiverse(
    [
      hit(bytesA, rising, 0.04, 0.9, 0.8),
      hit(bytesB, falling, 0.05, 0.9, 1),
      hit(bytesA, falling, 0.5, 2, 0.8),
    ],
    5,
    0.85,
    span,
  );
  if (picked.length !== 2 || picked[0]!.margin !== 0.04 || picked[1]!.margin !== 0.5) {
    throw new Error(`diverse pick ${picked.map((p) => p.margin).join(",")}`);
  }
  console.log("ok  footprint matches start and stop margins across different frames");
}

{
  const scenario: ScanScenario = {
    bytes: [0x55],
    controllerTx: true,
    t: 0,
    r: 0,
    c: 0,
    rf: -0.4,
    vLow: 0,
    vSupplyOff: 0,
    vth: 1.5,
    tNode: 25,
    vcc: 5,
    rcTol: 1,
    crssK: 1,
    cgsK: 1,
    rPtc: 6,
    tController: 25,
    capTol: 1,
    beta: 160,
    tapCount: 0,
    iLimit: 0.02,
    iPullDown: 0.055,
    clock: 1,
    midShift: 0,
    phase: 0.2,
  };
  const req = scenarioRequest({ ...base, pdMode: "quick", noiseRms: 0, discharge22k: true }, scenario, 40);
  const sim = simulate(req);
  const uart = scenarioUart(req, scenario, { clockError: 0, uartMid: 8.5, hysteresis: true, schmitt: "nominal", vil: 5.1, vih: 11.9, py32: true });
  const margins = captureMargins(req, sim, uart);
  if (!margins || margins.length !== req.bits.length) throw new Error(`expected a 10-bit margin vector, got ${margins?.length ?? "fail"}`);
  const worst = Math.min(...margins);
  if (!(worst > 0)) throw new Error(`easy 40 m frame should have positive margin, got ${worst.toFixed(3)} V`);
  const windowed = captureWindow(req, sim, uart);
  if (!windowed.pass || windowed.margin == null || Math.abs(windowed.margin - worst) > 1e-6) {
    throw new Error(`zoom margin ${windowed.margin} vs ${worst}`);
  }
  if (windowed.v.length < 8 || windowed.samples.length < 1) throw new Error("zoom window is empty");
  if (windowed.weakT < windowed.t0 - 1e-9 || windowed.weakT > windowed.t0 + windowed.v.length * windowed.dt + 1e-9) {
    throw new Error("weak sample is outside the zoom window");
  }
  if (!(windowed.vil < windowed.vih)) throw new Error("zoom thresholds");
  console.log(`ok  passing frame footprint min ${worst.toFixed(2)} V over ${margins.length} bits`);
}

{
  if (SCAN_SHRINK !== 0.95) throw new Error(`shrink ${SCAN_SHRINK}`);
  const rng = mulberry32(0x5ca11);
  const quick = defaultRequest();
  const limit = { ...defaultRequest(), pdMode: "limit" as const };
  const assertGround = (s: ScanScenario, req: SimRequest, name: string): void => {
    const eps = 1e-9;
    if (s.t < -eps || s.t > 2 + eps) throw new Error(`${name} t ${s.t}`);
    if (s.r < -eps || s.r > 2 + eps) throw new Error(`${name} r ${s.r}`);
    if (s.c < -eps || s.c > 2 + eps) throw new Error(`${name} c ${s.c}`);
    if (s.rf < -0.6 - eps || s.rf > 0.6 + eps) throw new Error(`${name} rf ${s.rf}`);
    if (req.ctlNearSupply && Math.abs(s.c) > eps) throw new Error(`${name} near-supply c ${s.c}`);
    if (s.controllerTx) {
      if (Math.abs(s.t - s.c) > eps) throw new Error(`${name} controller TX should tie t to c (${s.t} vs ${s.c})`);
    } else if (Math.abs(s.r - s.c) > eps) throw new Error(`${name} device TX should tie r to c (${s.r} vs ${s.c})`);
    if (Math.abs(s.vLow - (s.t - s.r + s.rf)) > 1e-6) throw new Error(`${name} ground offset ${s.vLow}`);
    if (Math.abs(s.vSupplyOff + (s.c + s.r)) > 1e-6) throw new Error(`${name} rail offset ${s.vSupplyOff}`);
  };
  const checkCommon = (s: ScanScenario, req: SimRequest, name: string): void => {
    assertGround(s, req, name);
    if (Math.abs(s.iLimit - req.edge.iLimit25) > 1e-9) throw new Error(`${name} pull-up current should stay the Scope value, got ${s.iLimit}`);
    const inSpan = (v: number, lo: number, hi: number) => v >= lo - 1e-9 && v <= hi + 1e-9;
    if (!inSpan(s.vth, 0.9, 2) || !inSpan(s.tNode, -40, 85) || !inSpan(s.vcc, 4.8, 5.2)) throw new Error(`${name} device edge`);
    if (!inSpan(s.rcTol, 0.94, 1.06) || !inSpan(s.crssK, 0.6, 1.5) || !inSpan(s.cgsK, 0.75, 1.45)) throw new Error(`${name} device spread`);
    if (!inSpan(s.rPtc, 3.8, 50) || !inSpan(s.tController, 0, 70) || !inSpan(s.capTol, 0.94, 1.06) || !inSpan(s.beta, 100, 250)) {
      throw new Error(`${name} controller edge`);
    }
    if (s.tapCount < TAP_DRAW_MIN || s.tapCount > TAP_DRAW_MAX || s.tapCount !== Math.floor(s.tapCount)) {
      throw new Error(`${name} taps ${s.tapCount}`);
    }
    if (s.clock < -1 - 1e-9 || s.clock > 1 + 1e-9) throw new Error(`${name} clock ${s.clock}`);
    if (s.midShift < -SCAN_MID_SHIFT - 1e-9 || s.midShift > SCAN_MID_SHIFT + 1e-9) throw new Error(`${name} mid shift ${s.midShift}`);
    if (s.phase < 0 || s.phase > 1) throw new Error(`${name} phase ${s.phase}`);
    if (s.bytes.length !== 64) throw new Error(`${name} frame ${s.bytes.length}`);
  };
  let midVth = false;
  let edged = false;
  let frameChanged = false;
  let sawCtlTx = false;
  let sawDevTx = false;
  for (const near of [false, true]) {
    const src = { ...quick, transmitter: "controller" as const, ctlNearSupply: near };
    for (let i = 0; i < 80; i++) {
      const s = randomScenario(src, rng);
      checkCommon(s, src, "quick");
      if (s.controllerTx) sawCtlTx = true;
      else sawDevTx = true;
      const built = scenarioRequest(src, s, 100);
      if (built.transmitter !== (s.controllerTx ? "controller" : "device")) {
        throw new Error("scenario transmitter should follow the draw, not the Scope setting");
      }
      if (built.edge.tNode !== s.tNode || built.edge.vcc !== s.vcc || built.edge.beta !== s.beta || built.circuit.rPtc !== s.rPtc) {
        throw new Error("scenario request should copy the drawn edge");
      }
      if (built.edge.iLimit25 !== s.iLimit) throw new Error("scenario request should keep the Scope pull-up current");
      if (s.iPullDown !== src.circuit.iPullDown) throw new Error(`quick pull-down moved to ${s.iPullDown}`);
      if (s.tNode > -40 + 1e-6 && s.tNode < 85 - 1e-6) midVth = true;
      const child = mutateScenario(src, s, rng);
      checkCommon(child, src, "quick tweak");
      if (child.iPullDown !== src.circuit.iPullDown) throw new Error("quick tweak moved the pull-down");
      if (Math.abs(child.vth - 0.9) < 1e-9 || Math.abs(child.vth - 2) < 1e-9) edged = true;
      if (Math.abs(child.tNode + 40) < 1e-9 || Math.abs(child.tNode - 85) < 1e-9) edged = true;
      if (child.bytes.some((b, k) => b !== s.bytes[k])) frameChanged = true;
    }
  }
  if (!midVth) throw new Error("scan never drew an intermediate device temperature");
  if (!edged) throw new Error("scan never tweaked a threshold or temperature to an end");
  if (!frameChanged) throw new Error("scan never tweaked a frame");
  if (!sawCtlTx || !sawDevTx) throw new Error("scan should draw both transmitters regardless of the Scope setting");
  for (let i = 0; i < 20; i++) {
    const s = randomScenario(limit, rng);
    checkCommon(s, limit, "limit");
    if (s.vth < 0.9 - 1e-9 || s.vth > 2 + 1e-9 || s.beta < 100 - 1e-9 || s.beta > 250 + 1e-9) {
      throw new Error(`limit-mode request still draws the edge, got Vth ${s.vth} β ${s.beta}`);
    }
  }
  const openPass = scanPass(quick, [], rng);
  if (openPass.length !== SCAN_RANDOM + SCAN_EXTREME) throw new Error(`empty pass ${openPass.length}`);
  const seeded = randomScenario(quick, rng);
  const fullPass = scanPass(quick, [seeded], rng);
  if (fullPass.length !== SCAN_TWEAKS + SCAN_RANDOM + SCAN_EXTREME) throw new Error(`full pass ${fullPass.length}`);
  const atEnd = (v: number, lo: number, hi: number) => Math.abs(v - lo) < 1e-9 || Math.abs(v - hi) < 1e-9;
  for (const s of fullPass.slice(SCAN_TWEAKS + SCAN_RANDOM)) {
    checkCommon(s, quick, "extreme");
    if (!atEnd(s.vth, 0.9, 2) || !atEnd(s.rPtc, 3.8, 50) || !atEnd(s.tapCount, 2, 30)) {
      throw new Error("extreme corner");
    }
    if (!atEnd(s.tNode, -40, 85) || !atEnd(s.vcc, 4.8, 5.2) || !atEnd(s.rcTol, 0.94, 1.06)) throw new Error("extreme device");
    if (!atEnd(s.crssK, 0.6, 1.5) || !atEnd(s.cgsK, 0.75, 1.45)) throw new Error("extreme capacitance");
    if (!atEnd(s.tController, 0, 70) || !atEnd(s.capTol, 0.94, 1.06) || !atEnd(s.beta, 100, 250)) throw new Error("extreme controller");
    if (!atEnd(s.clock, -1, 1) || !atEnd(s.midShift, -SCAN_MID_SHIFT, SCAN_MID_SHIFT)) {
      throw new Error("extreme clock or mid");
    }
    if (!atEnd(s.rf, -0.6, 0.6) || !atEnd(s.c, 0, 2)) throw new Error("extreme ground");
    if (s.controllerTx ? !atEnd(s.r, 0, 2) : !atEnd(s.t, 0, 2)) throw new Error("extreme free rise");
  }
  const shifted = scenarioUart(quick, { ...seeded, midShift: SCAN_MID_SHIFT }, {
    clockError: 0.01,
    uartMid: 8.5,
    hysteresis: true,
    schmitt: "nominal",
    vil: 5.1,
    vih: 11.9,
    py32: true,
  });
  if (Math.abs(shifted.midV - 8.755) > 1e-9) throw new Error(`uart mid +3% is ${shifted.midV}`);
  const groundScenario = randomScenario(quick, rng);
  groundScenario.vLow = 99;
  const rebuilt = scenarioRequest(quick, groundScenario, 40);
  const rebuiltLow = rebuilt.vLow ?? NaN;
  if (Math.abs(rebuiltLow - (groundScenario.t - groundScenario.r + groundScenario.rf)) > 1e-6) {
    throw new Error(`scenario request ground ${rebuiltLow}`);
  }
  console.log("ok  scan draws intermediate values and tweaks toward the ends");
}

{
  const cross = (
    series: Float32Array,
    dt: number,
    t0: number,
    level: number,
    dir: "down" | "up",
  ): number => {
    const i0 = Math.max(1, Math.ceil(t0 / dt));
    for (let i = i0; i < series.length; i++) {
      const a = series[i - 1]!;
      const b = series[i]!;
      const hit = dir === "down" ? a > level && b <= level : a < level && b >= level;
      if (!hit) continue;
      const span = a === b ? 0 : (level - a) / (b - a);
      return ((i - 1) + span) * dt - t0;
    }
    return NaN;
  };
  const runSpice = (opts: {
    length: number;
    cCable: number;
    edge?: Partial<EdgeParams>;
    vSupply?: number;
    rPtc?: number;
    taps?: number;
    keepAlive?: boolean;
    /** High time, µs, between a 100 µs LOW and the LOW under test. */
    gapUs?: number;
  }) => {
    const edge: EdgeParams = { ...defaultEdge(), ...opts.edge, keepAlive: opts.keepAlive ?? false };
    const length = opts.length;
    const highs = opts.gapUs == null ? 0 : Math.round(opts.gapUs / 100);
    const bits = opts.gapUs == null ? [0] : [0, ...Array.from({ length: highs }, () => 1), 0];
    const req: SimRequest = {
      ...defaultRequest(),
      mode: "simple",
      transmitter: "device",
      bits,
      baud: 10_000,
      idleBits: opts.keepAlive ? 12 : 6,
      tailBits: 8,
      dutyCycle: 1,
      noiseRms: 0,
      tapCount: opts.taps ?? 30,
      tapR: 171_000,
      pinTapCount: true,
      pinIpu: true,
      bodyDiode: false,
      tvs: false,
      rxFilter: false,
      startDischarged: false,
      skipSpatial: true,
      dtMax: 20e-9,
      segments: 8,
      controllerPos: 0,
      devicePos: length,
      vLow: 0,
      vLowMin: 0,
      vLowMax: 0,
      vSupplyOff: 0,
      vSupplyOffMin: 0,
      vSupplyOffMax: 0,
      edge,
      cable: {
        length,
        rPerM: 1e-6,
        lPerM: 0.7e-6,
        cPerM: opts.cCable / length,
        gPerM: 0,
        tanDelta: 0,
      },
      circuit: {
        ...defaultRequest().circuit,
        vSupply: opts.vSupply ?? 24,
        iLimit: edge.iLimit25,
        rPtc: opts.rPtc ?? 15,
        rIn: 1e12,
        cPin: 0,
      },
    };
    return { req, sim: simulate(req) };
  };
  const sampleIdle = (vSupply: number, taps: number): number => {
    const { req, sim } = runSpice({ length: 10, cCable: 1.5e-9, vSupply, taps });
    const i = Math.max(0, Math.round((req.idleBits / req.baud - 30e-6) / sim.dt));
    return sim.vCtl[Math.min(sim.n - 1, i)]!;
  };
  approx("idle, 30 devices, 24 V", sampleIdle(24, 30), 21.72, 0.08);
  approx("idle, 30 devices, 22 V", sampleIdle(22, 30), 19.9, 0.08);
  approx("idle, 30 devices, 26 V", sampleIdle(26, 30), 23.54, 0.08);
  approx("idle, 1 device, 24 V", sampleIdle(24, 1), (23.75 * 171_000) / (533 + 171_000), 0.08);
  const checkEdges = (
    name: string,
    opts: Parameters<typeof runSpice>[0],
    fall: readonly [number, number, number],
    rise: readonly [number, number, number],
    fallTol = 1.6,
    riseTol = 2.6,
  ) => {
    const { req, sim } = runSpice(opts);
    const tFall = req.idleBits / req.baud;
    const tRise = tFall + 1 / req.baud;
    const fallLevels = [11.7, 8.4, 5] as const;
    const riseLevels = [5, 8.4, 11.7] as const;
    const gotFall = fallLevels.map((v) => cross(sim.vCtl, sim.dt, tFall, v, "down") * 1e6);
    const gotRise = riseLevels.map((v) => cross(sim.vCtl, sim.dt, tRise, v, "up") * 1e6);
    for (let i = 0; i < 3; i++) {
      if (!Number.isFinite(gotFall[i]!)) throw new Error(`${name} fall missed ${fallLevels[i]} V`);
      if (!Number.isFinite(gotRise[i]!)) throw new Error(`${name} rise missed ${riseLevels[i]} V`);
      approx(`${name} fall to ${fallLevels[i]} V µs`, gotFall[i]!, fall[i]!, fallTol);
      approx(`${name} rise to ${riseLevels[i]} V µs`, gotRise[i]!, rise[i]!, riseTol);
    }
  };
  const cable = (m: number) => (m === 10 ? 1.5e-9 : m === 100 ? 11.5e-9 : m === 200 ? 23e-9 : 46e-9);
  checkEdges("nominal 10 m", { length: 10, cCable: cable(10) }, [13.1, 16.5, 20.2], [5.2, 8.5, 11.8]);
  checkEdges("nominal 400 m", { length: 400, cCable: cable(400) }, [14.0, 17.5, 21.2], [13.1, 22.3, 31.5], 2.2, 4);
  checkEdges("Vth 0.9, 10 m", { length: 10, cCable: cable(10), edge: { vth25: 0.9 } }, [10.4, 13.3, 16.4], [5.9, 9.3, 12.6]);
  checkEdges("device FAST 10 m", { length: 10, cCable: cable(10), edge: deviceStack("fast") }, [8.3, 10.6, 13.1], [5.8, 9.1, 12.4]);
  checkEdges("device SLOW 10 m", { length: 10, cCable: cable(10), edge: deviceStack("slow") }, [21.8, 27.1, 32.8], [4.8, 8.2, 11.5]);
  checkEdges("PTC 50 Ω, 10 m", { length: 10, cCable: cable(10), rPtc: 50 }, [13.8, 17.3, 21.0], [4.6, 8.0, 11.2]);
  checkEdges("PTC 3.8 Ω, 10 m", { length: 10, cCable: cable(10), rPtc: 3.8 }, [12.9, 16.3, 19.9], [5.3, 8.7, 12.0]);
  checkEdges("keep-alive 10 m", { length: 10, cCable: cable(10), keepAlive: true }, [15.4, 18.8, 22.4], [5.1, 8.5, 11.8]);
  const checkFall84 = (
    name: string,
    opts: Parameters<typeof runSpice>[0],
    expectUs: number,
    tol = 0.5,
  ) => {
    const { req, sim } = runSpice(opts);
    const bit = 1 / req.baud;
    const tFall = (req.idleBits + req.bits.length - 1) * bit;
    const got = cross(sim.vCtl, sim.dt, tFall, 8.4, "down") * 1e6;
    if (!Number.isFinite(got)) throw new Error(`${name} missed 8.4 V`);
    approx(`${name} µs`, got, expectUs, tol);
  };
  checkFall84("keep-alive 10 m gap 100 µs", { length: 10, cCable: cable(10), keepAlive: true, gapUs: 100 }, 17.3);
  checkFall84("keep-alive 10 m gap 500 µs", { length: 10, cCable: cable(10), keepAlive: true, gapUs: 500 }, 18.7);
  checkFall84("keep-alive 10 m gap 1000 µs", { length: 10, cCable: cable(10), keepAlive: true, gapUs: 1000 }, 18.8);
  checkFall84("keep-alive 10 m Vth 0.9 long", { length: 10, cCable: cable(10), keepAlive: true, edge: { vth25: 0.9 } }, 15.3);
  checkFall84("keep-alive 10 m FAST long", { length: 10, cCable: cable(10), keepAlive: true, edge: deviceStack("fast") }, 10.9);
  checkFall84("keep-alive 10 m SLOW long", { length: 10, cCable: cable(10), keepAlive: true, edge: deviceStack("slow") }, 30.7, 1.6);
  checkFall84("keep-alive 10 m 85 °C Vth 0.9", { length: 10, cCable: cable(10), keepAlive: true, edge: { tNode: 85, vth25: 0.9 } }, 12.5);
  checkFall84("keep-alive 10 m −40 °C Vth 2.0", { length: 10, cCable: cable(10), keepAlive: true, edge: { tNode: -40, vth25: 2 } }, 25.5);
  checkFall84("keep-alive 10 m supply 22 V", { length: 10, cCable: cable(10), keepAlive: true, vSupply: 22 }, 16.8);
  checkFall84("keep-alive 10 m supply 26 V", { length: 10, cCable: cable(10), keepAlive: true, vSupply: 26 }, 20.8);
  checkFall84("keep-alive 10 m 85 °C zero leak", { length: 10, cCable: cable(10), keepAlive: true, edge: { tNode: 85, vth25: 0.9, iLeak25: 0 } }, 14.0, 0.5);
  checkFall84("keep-alive 400 m long", { length: 400, cCable: cable(400), keepAlive: true }, 19.7, 0.8);
  checkFall84("keep-alive 400 m gap 100 µs", { length: 400, cCable: cable(400), keepAlive: true, gapUs: 100 }, 16.9, 0.8);
  checkFall84("keep-alive 400 m 85 °C Vth 0.9", { length: 400, cCable: cable(400), keepAlive: true, edge: { tNode: 85, vth25: 0.9 } }, 13.5, 0.8);
  checkFall84("keep-alive 400 m FAST long", { length: 400, cCable: cable(400), keepAlive: true, edge: deviceStack("fast") }, 11.8, 0.8);
  checkFall84("keep-alive 400 m SLOW long", { length: 400, cCable: cable(400), keepAlive: true, edge: deviceStack("slow") }, 31.8, 1.6);
  const ctlFast = controllerStack("fast");
  checkEdges(
    "controller FAST 10 m",
    { length: 10, cCable: cable(10), vSupply: ctlFast.vSupply, edge: ctlFast },
    [15.0, 18.4, 22.0],
    [4.8, 7.6, 10.4],
  );
  console.log("ok  section 9 edges");
}

console.log("verify: all checks passed");
