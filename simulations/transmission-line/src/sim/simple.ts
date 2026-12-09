import { nodeProtection, shuntCompanion, tvsCap } from "./devices";
import { capTerms, createTx, CTL_CAP_F, currentForCap, edgeFactors, keepAliveTarget, keepAliveTau, pullUpLimit, staticPullUp, stepTransmitter } from "./edge";
import { acLossGperM, bitAt, derivedCable, dielTau, nodeIndex, rxFilterStamp, rxPinGain, rxPinNext, segmentCount, simDuration, stampTapPulldowns, tapDriveVoltage } from "./params";
import type { ProgressFn, SimRequest, SimResult } from "./types";

function thomas(
  a: Float64Array,
  b: Float64Array,
  c: Float64Array,
  d: Float64Array,
  x: Float64Array,
): void {
  const n = b.length;
  const cp = c;
  const dp = d;
  let inv = 1 / b[0]!;
  cp[0] = c[0]! * inv;
  dp[0] = d[0]! * inv;
  for (let i = 1; i < n; i++) {
    inv = 1 / (b[i]! - a[i]! * cp[i - 1]!);
    cp[i] = (i < n - 1 ? c[i]! : 0) * inv;
    dp[i] = (d[i]! - a[i]! * dp[i - 1]!) * inv;
  }
  x[n - 1] = dp[n - 1]!;
  for (let i = n - 2; i >= 0; i--) x[i] = dp[i]! - cp[i]! * x[i + 1]!;
}

export function simulateSimple(req: SimRequest, onProgress?: ProgressFn): SimResult {
  const t0 = performance.now();
  const length = req.cable.length;
  const nSeg = Math.max(8, req.segments || segmentCount(length));
  const n = nSeg + 1;
  const dx = length / nSeg;
  const p = req.circuit;
  const dt = req.dtMax && req.dtMax > 0
    ? req.dtMax
    : Math.min(80e-9, Math.max(20e-9, 1 / req.baud / 500));
  const tEnd = simDuration(req);
  const nSteps = Math.ceil(tEnd / dt);
  const derived = derivedCable(req.cable, p);

  const iCtl = nodeIndex(req.controllerPos, length, nSeg);
  const iDev = nodeIndex(req.devicePos, length, nSeg);

  const C = new Float64Array(n);
  const Gdc = new Float64Array(n);
  const Gac = new Float64Array(n);
  const gAc = acLossGperM(req.cable);
  for (let i = 0; i < n; i++) {
    const span = i === 0 || i === n - 1 ? dx / 2 : dx;
    C[i] = req.cable.cPerM * span;
    Gdc[i] = req.cable.gPerM * span;
    Gac[i] = gAc * span;
  }
  C[iCtl]! += p.cPin + CTL_CAP_F;
  C[iDev]! += p.cPin;
  const Gbase = new Float64Array(n);
  Gbase[iCtl]! += 1 / p.rIn;
  Gbase[iDev]! += 1 / p.rIn;
  const tapG = new Float64Array(n);
  stampTapPulldowns(tapG, length, nSeg, req.tapCount, req.tapR);
  for (let i = 0; i < n; i++) Gbase[i]! += tapG[i]!;

  const V = new Float64Array(n);
  const vSlow = new Float64Array(n);
  const fill = req.startDischarged ? 0 : p.vSupply;
  V.fill(fill);
  vSlow.fill(fill);
  const rxOn = req.rxFilter === true;
  const rxC = Math.max(0, req.rxFilterC ?? 0);
  const iRx = req.transmitter === "controller" ? iDev : iCtl;
  let vPin = rxPinGain() * fill;

  const factors = edgeFactors(req.edge);
  const iLim = pullUpLimit(req.edge);
  const iTx = req.transmitter === "controller" ? iCtl : iDev;
  const tx = createTx(V[iTx]!, factors.knee, req.edge.keepAlive, keepAliveTarget(p.vSupply, req.edge));
  tx.iPrev = staticPullUp(V[iCtl]!, p.vSupply, iLim, false);
  const vSource = req.vLow ?? 0;

  const maxScope = 6000;
  const stride = req.fullTrace ? 1 : Math.max(1, Math.floor(nSteps / maxScope));
  const nOut = Math.floor((nSteps - 1) / stride) + 1;
  const vCtl = new Float32Array(nOut);
  const vDev = new Float32Array(nOut);

  const nxOut = 200;
  const nFrames = req.skipSpatial ? 0 : Math.min(420, nOut);
  const frameEvery = nFrames > 0 ? Math.max(1, Math.floor(nOut / nFrames)) : 1;
  const frames = new Float32Array(nFrames * nxOut);
  let iOut = 0;
  let iFrame = 0;

  const a = new Float64Array(n);
  const b = new Float64Array(n);
  const c = new Float64Array(n);
  const rhs = new Float64Array(n);
  const x = new Float64Array(n);
  const Rseg = req.cable.rPerM * dx;
  const gLeft = 1 / Rseg;
  const aDiel = dt / (dielTau + dt);

  for (let step = 0; step < nSteps; step++) {
    const t = step * dt;
    const bit = bitAt(t, req);
    const vTap = tapDriveVoltage(t, req);
    const commanded = req.transmitter === "controller" ? bit === 0 : req.transmitter === "device" && bit === 0;
    if (tx.commanded && !commanded) tx.vRiseBase = V[iCtl]!;
    const terms = capTerms(V[iCtl]!, p.vSupply, req.edge);
    const kick = !commanded && V[iCtl]! < tx.vRiseBase + 1.75;
    const capS0 = kick ? 2.05e6 : terms.s0;
    const capPer = kick ? 0 : terms.perAmp;
    const sCap = commanded ? Number.POSITIVE_INFINITY : capS0 - capPer * tx.iPrev;
    const txPos = req.transmitter === "controller" ? req.controllerPos : req.devicePos;
    const vLocal = p.vSupply - tx.iPrev * req.cable.rPerM * Math.abs(txPos - req.controllerPos);
    const txStep = stepTransmitter(
      tx,
      commanded,
      V[iTx]!,
      dt,
      factors,
      vSource,
      p.rPtc,
      sCap,
      req.edge.keepAlive,
      keepAliveTarget(vLocal, req.edge),
      keepAliveTau(req.edge),
    );
    const protect = { bodyDiode: req.bodyDiode, tvs: req.tvs };
    const dCtl = nodeProtection(V[iCtl]!, p, protect);
    const dDev = nodeProtection(V[iDev]!, p, protect);
    const cFollow = txStep.cFollow;
    const cCtl = C[iCtl]! + (req.tvs ? tvsCap(V[iCtl]!, p) : 0) + (iTx === iCtl ? cFollow : 0);
    const cDev = C[iDev]! + (req.tvs ? tvsCap(V[iDev]!, p) : 0) + (iTx === iDev ? cFollow : 0);
    const iStatic = staticPullUp(V[iCtl]!, p.vSupply, iLim, txStep.falling);
    const rising = !commanded && tx.phase !== "fall" && tx.phase !== "fallWait";

    const assemble = (iPu: number): void => {
      for (let i = 0; i < n; i++) {
        const ci = i === iCtl ? cCtl : i === iDev ? cDev : C[i]!;
        const g = Gbase[i]! + Gdc[i]! + Gac[i]!;
        const gl = i > 0 ? gLeft : 0;
        const gr = i < n - 1 ? gLeft : 0;
        a[i] = i > 0 ? -gl : 0;
        c[i] = i < n - 1 ? -gr : 0;
        b[i] = ci / dt + gl + gr + g;
        rhs[i] = (ci / dt) * V[i]! + Gac[i]! * vSlow[i]! + tapG[i]! * vTap;
      }
      b[iCtl]! += dCtl.g;
      rhs[iCtl]! += iPu + shuntCompanion(dCtl, V[iCtl]!);
      b[iDev]! += dDev.g;
      rhs[iDev]! += shuntCompanion(dDev, V[iDev]!);
      if (iTx === iCtl) {
        b[iCtl]! += txStep.gds;
        rhs[iCtl]! += -txStep.id + txStep.gds * V[iCtl]!;
      } else {
        b[iDev]! += txStep.gds;
        rhs[iDev]! += -txStep.id + txStep.gds * V[iDev]!;
      }
      if (rxOn) {
        const stamp = rxFilterStamp(vPin, dt, rxC);
        b[iRx]! += stamp.g;
        rhs[iRx]! += stamp.iIn;
      }
    };

    assemble(iStatic);
    thomas(a, b, c, rhs, x);
    let iPu = iStatic;
    if (rising && iStatic > 0 && (x[iCtl]! - V[iCtl]!) / dt > sCap) {
      const vStaticCtl = x[iCtl]!;
      const vStatic = new Float64Array(n);
      vStatic.set(x);
      assemble(0);
      thomas(a, b, c, rhs, x);
      iPu = currentForCap(x[iCtl]!, vStaticCtl, iStatic, V[iCtl]!, dt, capS0, capPer);
      const alpha = iStatic > 0 ? iPu / iStatic : 0;
      for (let i = 0; i < n; i++) x[i] = x[i]! + alpha * (vStatic[i]! - x[i]!);
    }
    tx.iPrev = iPu;

    for (let i = 0; i < n; i++) {
      let v = x[i]!;
      if (v > 50) v = 50;
      if (v < -8) v = -8;
      V[i] = v;
      vSlow[i] += aDiel * (v - vSlow[i]!);
    }
    if (rxOn) vPin = rxPinNext(vPin, V[iRx]!, dt, rxC);

    if (step % stride === 0 && iOut < nOut) {
      const vEq = rxOn ? vPin / rxPinGain() : 0;
      vCtl[iOut] = rxOn && iCtl === iRx ? vEq : V[iCtl]!;
      vDev[iOut] = rxOn && iDev === iRx ? vEq : V[iDev]!;
      if (iOut % frameEvery === 0 && iFrame < nFrames) {
        const base = iFrame * nxOut;
        for (let j = 0; j < nxOut; j++) {
          const s = (j / (nxOut - 1)) * nSeg;
          const i0 = Math.min(nSeg - 1, Math.floor(s));
          const f = s - i0;
          frames[base + j] = (1 - f) * V[i0]! + f * V[i0 + 1]!;
        }
        iFrame++;
      }
      iOut++;
    }

    if (onProgress && step % 2048 === 0) onProgress(step / nSteps);
  }

  onProgress?.(1);
  return {
    dt: stride * dt,
    n: iOut,
    tEnd: (iOut - 1) * stride * dt,
    vCtl: vCtl.subarray(0, iOut) as Float32Array,
    vDev: vDev.subarray(0, iOut) as Float32Array,
    nx: nxOut,
    nFrames: iFrame,
    dx: length / (nxOut - 1),
    frameDt: frameEvery * stride * dt,
    frames: frames.subarray(0, iFrame * nxOut) as Float32Array,
    iCtl,
    iDev,
    derived,
    elapsedMs: performance.now() - t0,
    mode: "simple",
    vLow: req.vLow ?? 0,
    vSupplyOff: req.vSupplyOff ?? 0,
    vSupply: p.vSupply,
    vth: p.vth,
    rPtc: p.rPtc,
    tapCount: req.tapCount,
    iPullDown: p.iPullDown,
    iLimit: iLim,
  };
}
