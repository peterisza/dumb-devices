export type SimMode = "simple" | "reflections";
export type Transmitter = "controller" | "device";
/** Current-limited FET, or the D6 quick pull-down. */
export type PullDownMode = "limit" | "quick";

export interface CableParams {
  length: number;
  rPerM: number;
  lPerM: number;
  cPerM: number;
  gPerM: number;
  tanDelta: number;
}

export interface CircuitParams {
  vSupply: number;
  iLimit: number;
  rOn: number;
  /** Pull-down current limit (0 = unlimited, just Rds(on)). Unused in slew mode. */
  iPullDown: number;
  /** Series resistor between DATA and the current-limit FET drain. Unused in quick mode. */
  rSeries: number;
  /** PTC between the slew-controlled drain and DATA. */
  rPtc: number;
  rIn: number;
  cPin: number;
  limDropout: number;
  limLambda: number;
  limTau: number;
  limCout: number;
  /** Series resistor between the pull-up limiter output and DATA. */
  rPullUp: number;
  rg: number;
  cgs: number;
  cgd: number;
  coss: number;
  vth: number;
  vDrive: number;
  fetLambda: number;
  nVt: number;
  isD: number;
  tvsVrwm: number;
  tvsVbr: number;
  tvsIbr: number;
  tvsIr: number;
  tvsNvt: number;
  tvsCj0: number;
  tvsVj: number;
  tvsM: number;
}

/**
 * Transmitter and controller-pull-up edge model.
 * Factors and dead times come from these; they are not drawn independently of each other.
 */
export interface EdgeParams {
  /** Switch threshold at 25 °C, V. */
  vth25: number;
  /** Device temperature, °C. Also sets the series-diode drop. */
  tNode: number;
  /** Device logic supply, V. */
  vcc: number;
  /** Tolerance of the transmitter timing parts, ratio. */
  rcTol: number;
  /** Spread of the switch feedback capacitance, ratio. */
  crssK: number;
  /** Spread of the switch input capacitance, ratio. Affects only the dead times. */
  cgsK: number;
  /** Controller temperature, °C. Scales the pull-up current limit. */
  tController: number;
  /** Tolerance of the slope-cap parts, ratio. */
  capTol: number;
  /** Pull-up transistor gain. */
  beta: number;
  /** Pull-up current limit at 25 °C, A. Temperature scales it. */
  iLimit25: number;
  /** 220 kΩ from the device rail to the drain. An idle drain climbs above DATA, so the next fall starts later. */
  keepAlive: boolean;
  /** DATA-diode leakage at 25 °C, A. 0.1 µA is the SPICE value. 0 gives the longest keep-alive delay. */
  iLeak25: number;
}

export interface SimRequest {
  mode: SimMode;
  edge: EdgeParams;
  /** Pull-down: 55 mA-class current limit, or delayed voltage-dependent slew. */
  pdMode: PullDownMode;
  transmitter: Transmitter;
  bits: number[];
  baud: number;
  controllerPos: number;
  devicePos: number;
  cable: CableParams;
  circuit: CircuitParams;
  idleBits: number;
  tailBits: number;
  /** Fraction of a 0-bit during which the open-collector stays on (1 = full bit). */
  dutyCycle: number;
  startDischarged: boolean;
  segments: number;
  /** Silent bus receivers, equally spaced. The one nearest the start of the cable is 171 kΩ; the rest use `tapR`. */
  tapCount: number;
  tapR: number;
  /** Low-pass the receiving pin through the 120 kΩ / 51 kΩ divider and `rxFilterC`. */
  rxFilter?: boolean;
  /** Capacitance across the RX pin, in farads. Used when `rxFilter` is on. */
  rxFilterC?: number;
  /** Square-wave voltage at the bottom of every tap resistor (replaces a hard 0 V). */
  tapVhi: number;
  tapVlo: number;
  tapHz: number;
  tapDuty: number;
  /** When false, tap resistors go to 0 V. When true, they go to the square-wave Vgen. */
  tapDrive: boolean;
  /** Skip spacetime frames (faster, used by the detection sweep). */
  skipSpatial?: boolean;
  /** Keep every integrator sample in the node traces. Scope runs stay capped. */
  fullTrace?: boolean;
  /** Gaussian RMS added to recorded node voltages (and spacetime frames). */
  noiseRms?: number;
  /** Cap the integrator step (seconds). Used to speed length sweeps. */
  dtMax?: number;
  /** FET source (return drop). Equal min and max hold that voltage; a span picks min, middle, or max per capture. */
  vLowMin: number;
  vLowMax: number;
  /** Pin this run's source offset; omit to draw min, middle, or max. */
  vLow?: number;
  /** Added to the supply rail. Drawn together with the ground offset from the allowed pairs. */
  vSupplyOffMin: number;
  vSupplyOffMax: number;
  /** Pin this run's supply offset; omit to draw min, middle, or max. */
  vSupplyOff?: number;
  /**
   * Controller sits next to the supply. Draws and sweeps four pairs:
   * ground middle or maximum with rail maximum, and ground minimum or middle with rail middle.
   * Off: the seven pairs that skip ground minimum with rail maximum, and ground maximum with rail minimum.
   */
  ctlNearSupply: boolean;
  /** Scan only. Cable length the advanced scan starts from, in metres. */
  scanStartM?: number;
  /** Quick mode only: turn-off through 2.2 kΩ (D6 + 2.2k) instead of D6 direct. */
  discharge22k: boolean;
  /** FET body diode at the controller and device. Clamps DATA below about −0.7 V. Off by default. */
  bodyDiode: boolean;
  /** SMBJ26CA on DATA–0 V at the controller and device. Avalanches around Vbr on the high side. Off by default. */
  tvs: boolean;
  /** Keep `circuit.vth`. Omit to draw Fast (0.9 V), Typical (1.5 V), or Slow (2.0 V). */
  pinVth?: boolean;
  /** Keep `circuit.rPtc`. Omit to draw 3.8, 30, or 50 Ω. */
  pinRptc?: boolean;
  /** Keep `tapCount`. Omit to draw a whole number from 2 to 30. */
  pinTapCount?: boolean;
  /** Keep `circuit.iPullDown`. Omit, in current-limit mode, to draw 55 or 85 mA. */
  pinIpd?: boolean;
  /** Keep `circuit.iLimit`. Omit to draw 18 or 23 mA. The pull-up sweep sets this. */
  pinIpu?: boolean;
}

export interface DerivedCable {
  z0: number;
  velocity: number;
  delay: number;
  rLoop: number;
  cTotal: number;
  tCharge: number;
  vStep: number;
}

export interface SimResult {
  dt: number;
  n: number;
  tEnd: number;
  vCtl: Float32Array;
  vDev: Float32Array;
  nx: number;
  nFrames: number;
  dx: number;
  frameDt: number;
  frames: Float32Array;
  iCtl: number;
  iDev: number;
  derived: DerivedCable;
  elapsedMs: number;
  mode: SimMode;
  /** FET source voltage used for this capture. */
  vLow: number;
  /** Supply offset added to the nominal rail for this capture. */
  vSupplyOff: number;
  /** Rail used for this capture (nominal supply plus the offset). */
  vSupply: number;
  /** D6 corner Vth used for this capture. */
  vth: number;
  /** PTC used for this capture. */
  rPtc: number;
  /** Bus-tap count used for this capture. */
  tapCount: number;
  /** Pull-down current cap used for this capture. Unused by quick mode. */
  iPullDown: number;
  /** Pull-up current used for this capture. */
  iLimit: number;
}

export type ProgressFn = (fraction: number) => void;
