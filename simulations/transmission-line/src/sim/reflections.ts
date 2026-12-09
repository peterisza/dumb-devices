import { nodeProtection, shuntCompanion, tvsCap } from "./devices";
import { capTerms, createTx, CTL_CAP_F, currentForCap, edgeFactors, keepAliveTarget, keepAliveTau, pullUpLimit, staticPullUp, stepTransmitter } from "./edge";
import { acLossGperM, bitAt, derivedCable, dielTau, nodeIndex, rxFilterStamp, rxPinGain, rxPinNext, segmentCount, simDuration, stampTapPulldowns, tapDriveVoltage } from "./params";
import type { ProgressFn, SimRequest, SimResult } from "./types";

export function simulateReflections(req: SimRequest, onProgress?: ProgressFn): SimResult {
  const t0 = performance.now();
  const length = req.cable.length;
  const nSeg = Math.max(8, req.segments || segmentCount(length));
  const nV = nSeg + 1;
  const dx = length / nSeg;
  const p = req.circuit;
  const derived = derivedCable(req.cable, p);
  const cfl = 0.45;
  const dt = (cfl * dx) / derived.velocity;
  const tEnd = simDuration(req);
  const nSteps = Math.ceil(tEnd / dt);

  const iCtl = nodeIndex(req.controllerPos, length, nSeg);
  const iDev = nodeIndex(req.devicePos, length, nSeg);

  const C = new Float64Array(nV);
  const Gdc = new Float64Array(nV);
  const Gac = new Float64Array(nV);
  const Gbase = new Float64Array(nV);
  const gAc = acLossGperM(req.cable);
  for (let i = 0; i < nV; i++) {
    const span = i === 0 || i === nV - 1 ? dx / 2 : dx;
    C[i] = req.cable.cPerM * span;
    Gdc[i] = req.cable.gPerM * span;
    Gac[i] = gAc * span;
  }
  C[iCtl]! += p.cPin + CTL_CAP_F;
  C[iDev]! += p.cPin;
  Gbase[iCtl]! += 1 / p.rIn;
  Gbase[iDev]! += 1 / p.rIn;
  const tapG = new Float64Array(nV);
  stampTapPulldowns(tapG, length, nSeg, req.tapCount, req.tapR);
  for (let i = 0; i < nV; i++) Gbase[i]! += tapG[i]!;

  const Lseg = req.cable.lPerM * dx;
  const Rseg = req.cable.rPerM * dx;
  const kR = (Rseg * dt) / (2 * Lseg);
  const iMul = (1 - kR) / (1 + kR);
  const iAdd = dt / (Lseg * (1 + kR));

  const V = new Float64Array(nV);
  const vSlow = new Float64Array(nV);
  const I = new Float64Array(nSeg);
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
  const aDiel = dt / (dielTau + dt);

  const maxScope = 6000;
  const stride = req.fullTrace ? 1 : Math.max(1, Math.floor(nSteps / maxScope));
  const nOut = Math.floor((nSteps - 1) / stride) + 1;
  const vCtl = new Float32Array(nOut);
  const vDev = new Float32Array(nOut);

  const nxOut = 220;
  const nFrames = req.skipSpatial ? 0 : Math.min(480, nOut);
  const frameEvery = nFrames > 0 ? Math.max(1, Math.floor(nOut / nFrames)) : 1;
  const frames = new Float32Array(nFrames * nxOut);
  let iOut = 0;
  let iFrame = 0;

  for (let step = 0; step < nSteps; step++) {
    for (let k = 0; k < nSeg; k++) {
      I[k] = iMul * I[k]! + iAdd * (V[k]! - V[k + 1]!);
    }

    const t = step * dt;
    const bit = bitAt(t, req);
    const vTap = tapDriveVoltage(t, req);
    const commanded = bit === 0;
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
    const iStatic = staticPullUp(V[iCtl]!, p.vSupply, iLim, txStep.falling);
    const rising = !commanded && tx.phase !== "fall" && tx.phase !== "fallWait";
    const vCtlOld = V[iCtl]!;
    const rxStamp = rxOn ? rxFilterStamp(vPin, dt, rxC) : null;

    for (let i = 0; i < nV; i++) {
      let g = Gbase[i]! + Gdc[i]! + Gac[i]!;
      let iExt = Gac[i]! * vSlow[i]! + tapG[i]! * vTap;
      let ci = C[i]!;
      if (i === iCtl) {
        g += dCtl.g;
        iExt += shuntCompanion(dCtl, V[i]!);
        ci += req.tvs ? tvsCap(V[i]!, p) : 0;
        if (iTx === iCtl) {
          g += txStep.gds;
          iExt += -txStep.id + txStep.gds * V[i]!;
          ci += txStep.cFollow;
        }
      }
      if (i === iDev) {
        g += dDev.g;
        iExt += shuntCompanion(dDev, V[i]!);
        ci += req.tvs ? tvsCap(V[i]!, p) : 0;
        if (iTx === iDev) {
          g += txStep.gds;
          iExt += -txStep.id + txStep.gds * V[i]!;
          ci += txStep.cFollow;
        }
      }
      if (rxStamp && i === iRx) {
        g += rxStamp.g;
        iExt += rxStamp.iIn;
      }
      const iL = i > 0 ? I[i - 1]! : 0;
      const iR = i < nSeg ? I[i]! : 0;
      const denom = ci / dt + g;
      let v = (ci / dt * V[i]! + iL - iR + iExt) / denom;
      if (i === iCtl) {
        const vAt0 = v;
        const vAtStatic = v + iStatic / denom;
        let iPu = iStatic;
        if (rising && iStatic > 0 && (vAtStatic - vCtlOld) / dt > sCap) {
          iPu = currentForCap(vAt0, vAtStatic, iStatic, vCtlOld, dt, capS0, capPer);
        }
        v = vAt0 + iPu / denom;
        tx.iPrev = iPu;
      }
      if (v > 50) v = 50;
      if (v < -8) v = -8;
      V[i] = v;
    }
    for (let i = 0; i < nV; i++) vSlow[i] += aDiel * (V[i]! - vSlow[i]!);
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

    if (onProgress && step % 4096 === 0) onProgress(step / nSteps);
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
    mode: "reflections",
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
