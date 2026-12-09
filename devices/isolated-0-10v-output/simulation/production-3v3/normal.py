#!/usr/bin/env python3
"""Study normal accuracy of the 3.3 V direct-drive isolated analog output.

Run with Python 3; --check-ngspice adds an independent check of the RC solver.
The model does not resolve output-stage dynamics, protection transients or EMI.

Part data and assumptions:
* LHR4033DFGR, Legendsemi LHR40xx pp. 5, 8: ±0.1% initial, 15 ppm/°C
  maximum box drift, 20 ppm/mA load and 30 ppm/V line regulation (typical).
  https://cdn.semikey.com/upload/pdfs/6c/de/6cde04a80613b44ccc9134b8cb209254.pdf
* CA-IS3721CLS, Chipanalog v1.02 pp. 10–13: 50 ohm nominal ±40% driver
  impedance, 10 ns maximum pulse-width distortion at the stated test load.
  Source and sink are varied independently. Their applicability to the actual
  mixed 5 V/3.3 V supplies and time-varying filter load requires validation.
  https://e.chipanalog.com/Public/Uploads/uploadfile/files/20250206/CAIS372xCdatasheetVersion1.02en20241217.pdf
* LM358BA, TI SLOS068AB p. 6: ±2.5 mV offset, −50 nA bias and 5 nA
  mismatch, 316 µV/V CMRR, and 35 kV/V open-loop gain across temperature.
  Bias is specified by characterization. The DC PSRR limit is a 25 °C
  value. The open-loop gain at high output voltage is an extrapolation.
  https://www.ti.com/lit/ds/symlink/lm358.pdf
* Switched 3.3 V comparison: UMW SN74LVC1G3157 on 5 V with 0–25 ohm
  source/sink path impedance and 20 ns combined PWM edge-timing sensitivity.
  The isolator is on 5 V and the reference drives only the filter through the
  selected switch. At 4.5 V supply the switch has tabulated on resistances up
  to 15 ohms and nanosecond timing under its stated test conditions.
  https://www.umw-ic.com/static/pdf/6ca8223731241494e32e0af7f5f69603.pdf
* The reference transients and feedback-clamp leakage sweeps are
  imposed inputs, expressed in physical units. They are not vendor bounds.
"""

import argparse
import csv
import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import re
import subprocess
import tempfile


SCRIPT_DIR = Path(__file__).resolve().parent
TIMER_CLOCK_HZ = 24e6
PWM_COUNTS = 4096
PERIOD_S = PWM_COUNTS / TIMER_CLOCK_HZ
REFERENCE_V = 3.3
FEEDBACK_OHMS = 21_000
DIVIDER_OHMS = 10_000
SENSE_OHMS = 22_000
NOMINAL_GAIN = 1 + FEEDBACK_OHMS / DIVIDER_OHMS
FILTER_OHMS = 10_000
FILTER_CAP_F = 220e-9
OUTPUT_SERIES_OHMS = 3_000
REF_BOX_PPM = 15 * (125 - (-40))


@dataclass(frozen=True)
class ReferenceResponse:
    plateau_v: float = 0.0
    edge_v: float = 0.0
    edge_us: float = 0.0
    tail_us: float = 0.0


@dataclass(frozen=True)
class ReferenceRecovery:
    dynamic_ohm: float
    tau_us: float
    step_ma: float


QUIET = ReferenceResponse()
# Rectangular edge envelopes intentionally retain the full peak for the listed time.
EDGE = ReferenceResponse(edge_v=0.050, edge_us=1)
LARGE_EDGE = ReferenceResponse(edge_v=0.200, edge_us=2)
PLATEAU = ReferenceResponse(plateau_v=-0.020)
# Example recovery waveform: half- and quarter-amplitude tails after the first pulse.
RECOVERY_TAIL = ReferenceResponse(edge_v=-0.020, edge_us=2, tail_us=10)


@dataclass(frozen=True)
class Corner:
    label: str
    feedback_tcr: float = 10e-6
    divider_tcr: float = 25e-6
    driver_span: tuple[float, float] = (30, 70)
    leakage_a: float = 0.0
    response: ReferenceResponse = QUIET
    either_edge_polarity: bool = True
    recovery: ReferenceRecovery | None = None
    reference_load_ma: float = 6.0
    pulse_distortion_ns: float = 10.0
    reference_sags_only: bool = False


CORNERS = (
    Corner("mixed_tcr_quiet"),
    Corner("mixed_tcr_edge_50mV_1us", response=EDGE),
    Corner("mixed_tcr_edge_200mV_2us", response=LARGE_EDGE),
    Corner("mixed_tcr_recovery_tail", response=RECOVERY_TAIL, either_edge_polarity=False),
    Corner("mixed_tcr_high_sag_20mV", response=PLATEAU),
    Corner("mixed_tcr_200ohm_driver_mismatch", driver_span=(0, 200)),
    *(Corner(f"mixed_tcr_edge_leakage_{leak:g}uA", leakage_a=leak * 1e-6, response=EDGE)
      for leak in (0.25, 0.5, 1, 2)),
    Corner("both_10ppm_edge_leakage_1uA", divider_tcr=10e-6,
           leakage_a=1e-6, response=EDGE),
    Corner("mixed_tcr_ref_5ohm_200us_1.5mA_leakage_0.1uA", leakage_a=0.1e-6,
           recovery=ReferenceRecovery(5, 200, 1.5)),
    Corner("both_10ppm_ref_5ohm_200us_1.5mA_leakage_0.1uA", divider_tcr=10e-6,
           leakage_a=0.1e-6, recovery=ReferenceRecovery(5, 200, 1.5)),
    Corner("mixed_tcr_ref_15ohm_200us_0.35mA", recovery=ReferenceRecovery(15, 200, 0.35)),
    Corner("mixed_tcr_ref_15ohm_200us_1.5mA", recovery=ReferenceRecovery(15, 200, 1.5)),
    Corner("mixed_tcr_ref_20ohm_200us_3mA", recovery=ReferenceRecovery(20, 200, 3)),
    Corner("both_10ppm_ref_20ohm_200us_3mA_leakage_1uA", divider_tcr=10e-6,
           leakage_a=1e-6, recovery=ReferenceRecovery(20, 200, 3)),
    Corner("switched_mixed_tcr_ref_5ohm_200us_0.33mA_leakage_0.08uA", driver_span=(0, 25),
           leakage_a=80e-9, recovery=ReferenceRecovery(5, 200, 0.33), reference_load_ma=0.33,
           pulse_distortion_ns=20, reference_sags_only=True),
    Corner("switched_mixed_tcr_ref_20ohm_200us_0.33mA_leakage_0.08uA", driver_span=(0, 25),
           leakage_a=80e-9, recovery=ReferenceRecovery(20, 200, 0.33), reference_load_ma=0.33,
           pulse_distortion_ns=20, reference_sags_only=True),
    Corner("switched_both_10ppm_ref_20ohm_200us_0.33mA_leakage_0.08uA", divider_tcr=10e-6,
           driver_span=(0, 25), leakage_a=80e-9, recovery=ReferenceRecovery(20, 200, 0.33),
           reference_load_ma=0.33, pulse_distortion_ns=20, reference_sags_only=True),
)


@dataclass(frozen=True)
class Segment:
    time_s: float
    source_v: float
    series_ohm: float


@dataclass(frozen=True)
class FilterResult:
    average_v: float
    min_v: float
    max_v: float


@dataclass(frozen=True)
class RCSection:
    """Two unbuffered RCs. Solve each constant-source interval in two modes."""

    segment: Segment
    cap_f: float
    input_bias_a: float

    def modes(self, initial):
        series_1 = self.segment.series_ohm
        series_2 = FILTER_OHMS
        current = self.input_bias_a
        equilibrium_v2 = self.segment.source_v - current * (series_1 + series_2)
        first_conductance = 1 / series_1 / self.cap_f
        second_conductance = 1 / series_2 / self.cap_f
        trace = -first_conductance - 2 * second_conductance
        separation = math.hypot(first_conductance, 2 * second_conductance)
        slow = (trace + separation) / 2
        fast = (trace - separation) / 2
        initial_v2_derivative = ((initial[0] - initial[1]) / series_2 - current) / self.cap_f
        deviation = initial[1] - equilibrium_v2
        slow_amplitude = (initial_v2_derivative - fast * deviation) / separation
        fast_amplitude = deviation - slow_amplitude
        return equilibrium_v2, slow, fast, slow_amplitude, fast_amplitude

    def endpoint(self, initial, measure=False):
        equilibrium, slow, fast, slow_amplitude, fast_amplitude = self.modes(initial)
        elapsed = self.segment.time_s
        slow_v = slow_amplitude * math.exp(slow * elapsed)
        fast_v = fast_amplitude * math.exp(fast * elapsed)
        v2 = equilibrium + slow_v + fast_v
        dv2dt = slow * slow_v + fast * fast_v
        v1 = v2 + FILTER_OHMS * (self.cap_f * dv2dt + self.input_bias_a)
        if not measure:
            return (v1, v2)

        # A sum of two real exponential modes has at most one interior extremum.
        extremes = [initial[1], v2]
        if slow_amplitude * fast_amplitude < 0:
            peak_time = math.log(-fast * fast_amplitude / (slow * slow_amplitude)) / (slow - fast)
            if 0 < peak_time < elapsed:
                peak = equilibrium + (slow_amplitude * math.exp(slow * peak_time)
                                      + fast_amplitude * math.exp(fast * peak_time))
                extremes.append(peak)
        area = (equilibrium * elapsed + slow_amplitude * math.expm1(slow * elapsed) / slow
                + fast_amplitude * math.expm1(fast * elapsed) / fast)
        return (v1, v2), area, min(extremes), max(extremes)


def get_duty(command_v):
    """One common nominal firmware scale, including the 12-bit timer rounding."""
    return round(command_v * PWM_COUNTS / (NOMINAL_GAIN * REFERENCE_V)) / PWM_COUNTS


def reference_recovery_segments(high_s, low_s, nominal_high_v, series_ohm, recovery):
    """Use a load step with high-pass response R*s*tau/(1+s*tau).

    Rising-load undershoot and falling-load overshoot share one periodic
    regulator state. The preceding low phase determines the amount of recovery
    at the next rising edge. The PWM output low does not pass the rail overshoot.
    Each RC interval uses the exact average rail voltage of the exponential in it.
    Typical LHR4025 traces with 1 µF (LHR40xx Fig. 10–11) suggest a slow
    tail of approximately 5 Ω and 200 µs. The higher impedances and other
    time constants are sensitivities. The traces do not specify LHR4033 limits.
    """
    tau_s = recovery.tau_us * 1e-6
    ratio = math.expm1(-low_s / tau_s) / math.expm1(-(high_s + low_s) / tau_s)
    initial_droop_v = 1e-3 * recovery.step_ma * recovery.dynamic_ohm * ratio
    divisions = 16
    segment_s = high_s / divisions
    mean_over_segment = -math.expm1(-segment_s / tau_s) * tau_s / segment_s
    return [Segment(segment_s,
                    nominal_high_v - initial_droop_v * mean_over_segment * math.exp(-i * segment_s / tau_s),
                    series_ohm) for i in range(divisions)]


def pwm_segments(duty, rail_v, rh, rl, response, pwm_distortion_s=0.0, recovery=None):
    low = Segment(PERIOD_S, 0, FILTER_OHMS + rl)
    if duty == 0:
        return [low]
    high_s = min(PERIOD_S, max(0, PERIOD_S * duty + pwm_distortion_s))
    low_s = PERIOD_S - high_s
    high_v = rail_v + response.plateau_v
    if low_s == 0:
        return [Segment(PERIOD_S, rail_v, FILTER_OHMS + rh)]
    if recovery is not None:
        high = reference_recovery_segments(high_s, low_s, high_v, FILTER_OHMS + rh, recovery)
        return [*high, Segment(low_s, low.source_v, low.series_ohm)]

    high_steps = []
    for duration_us, step_v in ((response.edge_us, response.edge_v),
                                (response.tail_us / 2, response.edge_v / 2),
                                (response.tail_us / 2, response.edge_v / 4)):
        duration_s = min(high_s, duration_us * 1e-6)
        if duration_s > 0:
            high_steps.append(Segment(duration_s, high_v + step_v, FILTER_OHMS + rh))
            high_s -= duration_s
    return [*high_steps, Segment(high_s, high_v, FILTER_OHMS + rh),
            Segment(low_s, low.source_v, low.series_ohm)]


def measure_filter(segments, cap_f, input_bias_a):
    sections = [RCSection(seg, cap_f, input_bias_a) for seg in segments if seg.time_s > 0]

    def one_cycle(initial):
        for section in sections:
            initial = section.endpoint(initial)
        return initial

    # Construct and solve the affine periodic map x_end = A x_start + b.
    b0, b1 = one_cycle((0, 0))
    a00, a10 = one_cycle((1, 0))
    a01, a11 = one_cycle((0, 1))
    u, v = 1 - (a00 - b0), b0 - a01
    w, z = b1 - a10, 1 - (a11 - b1)
    determinant = u * z - v * w
    initial = ((z * b0 - v * b1) / determinant, (u * b1 - w * b0) / determinant)

    accumulated_area = 0.0
    min_v, max_v = math.inf, -math.inf
    for section in sections:
        initial, area, minimum, maximum = section.endpoint(initial, measure=True)
        accumulated_area += area
        min_v = min(min_v, minimum)
        max_v = max(max_v, maximum)
    return FilterResult(accumulated_area / PERIOD_S, min_v, max_v)


def nominal_voltage(command_v):
    sections = pwm_segments(get_duty(command_v), REFERENCE_V, 50, 50, QUIET)
    result = measure_filter(sections, FILTER_CAP_F, -10e-9)
    return max(0, NOMINAL_GAIN * result.average_v - 10e-9 * (NOMINAL_GAIN * SENSE_OHMS + FEEDBACK_OHMS))


def range_at_temperature(temperature_c):
    if temperature_c == 25:
        return (2e-3, 35e-9, 4e-9, 100e-6, 70_000)
    return (2.5e-3, 50e-9, 5e-9, 316e-6, 35_000)


def rails_and_ratio(corner, temperature_c, direction):
    temperature_offset = abs(temperature_c - 25)
    feedback = FEEDBACK_OHMS * (1 + direction * (0.001 + corner.feedback_tcr * temperature_offset))
    divider = DIVIDER_OHMS * (1 - direction * (0.001 + corner.divider_tcr * temperature_offset))
    # The box specification bounds the full reference range, not a local slope.
    # At any temperature other than 25 °C, the whole 2475 ppm is possible.
    box_ppm = REF_BOX_PPM if temperature_offset else 0
    # The direct-drive case supplies the isolator and filter. The separated
    # reference case supplies the filter only. The ±0.1 V 5 V rail excursion
    # and typical data-sheet line and load sensitivity apply in both cases.
    line_and_load_ppm = 20 * corner.reference_load_ma + 30 * 0.1
    reference = REFERENCE_V * (1 + direction * (1000 + box_ppm + line_and_load_ppm) * 1e-6)
    return reference, feedback, divider


def corner_output(command_v, temperature_c, field_v, load_ohm, corner, direction):
    reference, feedback, divider = rails_and_ratio(corner, temperature_c, direction)
    gain = 1 + feedback / divider
    response = corner.response
    if corner.either_edge_polarity:
        response = ReferenceResponse(response.plateau_v, direction * response.edge_v,
                                     response.edge_us, response.tail_us)
    low_r, high_r = corner.driver_span
    rh, rl = (low_r, high_r) if direction > 0 else (high_r, low_r)
    # Use the smaller of the two cap endpoints for ripple in the corner table.
    # At 5.86 kHz,
    # changing C over this range barely changes the mean from resistance mismatch.
    cap = 0.60 * FILTER_CAP_F
    duty = get_duty(command_v)
    recovery = corner.recovery
    if recovery is not None:
        # With the switch, the higher high-phase reference load is known. Its
        # effect lowers the output, so the upper envelope uses zero sag.
        step_factor = max(0, -direction) if corner.reference_sags_only else -direction
        recovery = ReferenceRecovery(recovery.dynamic_ohm, recovery.tau_us, step_factor * recovery.step_ma)
    widths = pwm_segments(duty, reference, rh, rl, response, direction * corner.pulse_distortion_ns * 1e-9,
                          recovery)

    vos, bias_max, bias_mismatch, cmrr, aol = range_at_temperature(temperature_c)
    # Positive pin currents flow into the amp. With PNP inputs, source current
    # raises the filtered voltage but lowers the set point at the inverting pin.
    bias_plus, bias_minus = (-bias_mismatch, 0) if direction > 0 else (-(bias_max - bias_mismatch), -bias_max)
    filt = measure_filter(widths, cap, bias_plus)
    analog_rail_v = field_v - 0.5  # fixed diode/filter drop for CMRR and PSRR sensitivity
    psrr_offset = 15e-6 * abs(field_v - 24)
    cmrr_offset = cmrr * abs(filt.average_v - analog_rail_v / 2)
    amplifier_offset = direction * (vos + psrr_offset + cmrr_offset)

    # Reverse leakage drains the feedback tap, creating a positive output error.
    leakage = corner.leakage_a if direction > 0 else 0
    offset_at_terminal = (gain * amplifier_offset + bias_minus * (gain * SENSE_OHMS + feedback)
                          + feedback * leakage)
    # Finite loop gain correction. The upper estimate uses an ideal amplifier;
    # the lower estimate includes the minimum tabulated open-loop gain.
    load_factor = 1 + OUTPUT_SERIES_OHMS * (1 / load_ohm + 1 / (feedback + divider))
    if direction < 0:
        correction = 1 + gain * load_factor / aol
        offset_at_terminal = (offset_at_terminal - 0.6 * gain / aol) / correction
        gain /= correction

    def terminal(v):
        return max(0, gain * v + offset_at_terminal)

    return FilterResult(terminal(filt.average_v), terminal(filt.min_v), terminal(filt.max_v))


def table_rows():
    for corner in CORNERS:
        for temperature in (-40, 25, 85):
            for field_v in (19.2, 24.0, 28.8):
                for load in (10_000, 100_000, math.inf):
                    for direction in (-1, 1):
                        for tenth_volt in range(101):
                            command = tenth_volt / 10
                            result = corner_output(command, temperature, field_v, load, corner, direction)
                            yield (corner.label, temperature, field_v, load, direction, command,
                                   result.average_v, 1000 * (result.average_v - command),
                                   1000 * (result.max_v - result.min_v),
                                   1000 * max(abs(result.max_v - command), abs(result.min_v - command)))


def write_rows(name, header, rows):
    with (SCRIPT_DIR / name).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        for row in rows:
            writer.writerow(f"{value:.6g}" if isinstance(value, float) else value for value in row)


def waveform_rows():
    responses = (("clean", QUIET), ("edge_50mV_1us", EDGE), ("edge_200mV_2us", LARGE_EDGE),
                 ("recovery_tail", RECOVERY_TAIL), ("high_sag_20mV", PLATEAU))
    for command in (0, 1, 2.5, 5, 7.5, 10):
        duty = get_duty(command)
        for cap_scale in (0.60, 1.0, 1.2):
            cap_f = FILTER_CAP_F * cap_scale
            clean_v = measure_filter(pwm_segments(duty, REFERENCE_V, 50, 50, QUIET), cap_f, 0).average_v
            for name, response in responses:
                widths = pwm_segments(duty, REFERENCE_V, 50, 50, response)
                result = measure_filter(widths, cap_f, 0)
                total_area_v_s = sum(s.time_s * s.source_v for s in widths) - PERIOD_S * duty * REFERENCE_V
                yield (name, command, duty, cap_f * 1e9, total_area_v_s * 1e6,
                       result.average_v * NOMINAL_GAIN, 1000 * (result.average_v - clean_v) * NOMINAL_GAIN,
                       1000 * (result.max_v - result.min_v) * NOMINAL_GAIN)


def recovery_rows():
    for r in (5, 15, 20):
        for tau in (50, 200, 500):
            for step in (0.33, 0.35, 1.5, 3):
                recovery = ReferenceRecovery(r, tau, step)
                for command in (0, 1, 2.5, 5, 7.5, 10):
                    duty = get_duty(command)
                    widths = pwm_segments(duty, REFERENCE_V, 50, 50, QUIET, recovery=recovery)
                    result = measure_filter(widths, FILTER_CAP_F, 0)
                    area_v_s = sum(s.time_s * s.source_v for s in widths) - PERIOD_S * duty * REFERENCE_V
                    peak_droop_v = 0 if duty == 0 else (r * step * 0.001
                        * math.expm1(-(1 - duty) * PERIOD_S / (tau * 1e-6))
                        / math.expm1(-PERIOD_S / (tau * 1e-6)))
                    yield (r, tau, step, command, duty, peak_droop_v * 1000, area_v_s * 1e6,
                           1000 * (result.average_v - REFERENCE_V * duty) * NOMINAL_GAIN,
                           1000 * (result.max_v - result.min_v) * NOMINAL_GAIN)


def self_check():
    for duty in (0, 0.1, 0.5, 0.98):
        widths = pwm_segments(duty, REFERENCE_V, 50, 50, EDGE)
        source_mean = sum(s.source_v * s.time_s for s in widths) / PERIOD_S
        bias = -20e-9
        # With equal driver resistances, average-voltage conservation is exact.
        expected = source_mean - bias * (2 * FILTER_OHMS + 50)
        result = measure_filter(widths, FILTER_CAP_F, bias)
        assert math.isclose(result.average_v, expected, abs_tol=1e-11)
        assert result.min_v - 1e-12 <= result.average_v <= result.max_v + 1e-12
    # With a reference that recovers much more slowly than a PWM cycle,
    # the high-phase sag is approximately R * delta-I * (1 - duty).
    slow_response = ReferenceRecovery(20, 1e5, 3)
    widths = pwm_segments(0.5, REFERENCE_V, 50, 50, QUIET, recovery=slow_response)
    result = measure_filter(widths, FILTER_CAP_F, 0)
    assert math.isclose(result.average_v, 0.5 * (REFERENCE_V - 0.030), abs_tol=1e-8)


def check_ngspice():
    # Independently solve a physical ladder at 50% duty with unequal driver
    # resistances. Two switched sources implement the driver Thevenin states.
    with tempfile.TemporaryDirectory() as work_dir:
        netlist = Path(work_dir) / "normal-check.cir"
        period = PERIOD_S
        stop = 768 * period
        netlist.write_text(f"""* periodic RC check against normal.py
VSUP hi 0 {REFERENCE_V}
VPHASE phase 0 PULSE(0 1 1n 1n 1n {period / 2 - 1e-9:.14g} {period:.14g})
BLOW phase_low 0 V=1-V(phase)
SH hi ph phase 0 ONOFF
SL 0 pl phase_low 0 ONOFF
RH ph src 30
RL pl src 70
R1 src n1 {FILTER_OHMS}
R2 n1 n2 {FILTER_OHMS}
C1 n1 0 {FILTER_CAP_F}
C2 n2 0 {FILTER_CAP_F}
IB n2 0 -20n
.model ONOFF SW(Ron=1u Roff=1e12 Vt=0.5 Vh=0.01)
.options reltol=1e-7 abstol=1e-13 vntol=1e-9
.tran 1u {stop:.14g} {stop - 2 * period:.14g} 1u
.meas tran mean AVG v(n2) from={stop - period:.14g} to={stop:.14g}
.meas tran ripple PP v(n2) from={stop - period:.14g} to={stop:.14g}
.end
""", encoding="utf-8")
        result = subprocess.run(["ngspice", "-b", str(netlist)], check=True,
                                capture_output=True, text=True)
    measurements = {name: float(value) for name, value in
                    re.findall(r"^(mean|ripple)\s+=\s+([-e+\d.]+)", result.stdout, re.M | re.I)}
    widths = pwm_segments(0.5, REFERENCE_V, 30, 70, QUIET)
    analytic = measure_filter(widths, FILTER_CAP_F, -20e-9)
    assert math.isclose(measurements["mean"], analytic.average_v, abs_tol=6e-6), (measurements, analytic)
    assert math.isclose(measurements["ripple"], analytic.max_v - analytic.min_v, abs_tol=3e-6), (measurements, analytic)
    print(f"ngspice RC check: mean {measurements['mean']:.6f} V, "
          f"ripple {1000 * measurements['ripple']:.4f} mV p-p before amplifier")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-ngspice", action="store_true", help="compare one node waveform with ngspice")
    args = parser.parse_args()
    self_check()
    if args.check_ngspice:
        check_ngspice()

    rows_by_group = defaultdict(list)
    rows_by_corner = defaultdict(list)
    for row in table_rows():
        corner, temperature, field, load = row[:4]
        rows_by_group[(corner, temperature, field, load)].append(row)
        rows_by_corner[corner].append(row)

    def bounds(rows):
        return min(rows, key=lambda row: row[7]), max(rows, key=lambda row: row[7])

    def summary_rows():
        for name, rows in rows_by_corner.items():
            lo, hi = bounds(rows)
            ripple = max(row[8] for row in rows)
            settled_deviation = max(row[9] for row in rows)
            yield (name, lo[7], lo[5], lo[1], lo[2], lo[3], hi[7], hi[5], hi[1], hi[2], hi[3],
                   ripple, settled_deviation)
            print(f"{name}: {lo[7]:+.1f} to {hi[7]:+.1f} mV; ripple ≤ {ripple:.2f} mV p-p")

    write_rows("normal-summary.csv",
               ("scenario", "min_error_mV", "min_at_command_V", "min_temp_C", "min_field_V", "min_load_ohm",
                "max_error_mV", "max_at_command_V", "max_temp_C", "max_field_V", "max_load_ohm",
                "max_est_filter_ripple_mVpp", "max_abs_est_settled_error_including_ripple_mV"), summary_rows())
    write_rows("normal-corners.csv",
               ("scenario", "temp_C", "field_supply_V", "load_ohm", "sweep_min_error_mV",
                "sweep_max_error_mV", "error_envelope_at_zero_low_mV", "error_envelope_at_zero_high_mV",
                "error_envelope_at_five_low_mV", "error_envelope_at_five_high_mV",
                "error_envelope_at_ten_low_mV", "error_envelope_at_ten_high_mV", "max_est_filter_ripple_mVpp"),
               ((*key, *(row[7] for row in bounds(rows)),
                 *(row[7] for target in (0, 5, 10) for row in bounds([r for r in rows if r[5] == target])),
                 max(row[8] for row in rows)) for key, rows in rows_by_group.items()))
    write_rows("normal-waveforms.csv",
               ("scenario", "command_V", "pwm_duty", "effective_cap_each_nF", "pulse_area_V_us",
                "ideal_output_average_V", "mean_delta_vs_clean_mV", "estimated_filter_ripple_mVpp"),
               waveform_rows())
    write_rows("normal-reference-response.csv",
               ("dynamic_resistance_ohm", "recovery_tau_us", "high_phase_current_step_mA", "command_V",
                "pwm_duty", "high_edge_droop_mV", "pulse_area_V_us", "mean_delta_vs_clean_mV",
                "estimated_filter_ripple_mVpp"), recovery_rows())
    print("Nominal minus command, including typical bias and PWM rounding:")
    for command in (0, 1, 5, 10):
        print(f"  {command:g} V: {1000 * (nominal_voltage(command) - command):+.2f} mV")


if __name__ == "__main__":
    main()
