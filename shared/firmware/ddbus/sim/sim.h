// ddbus bus simulator (host only).
//
// Event-driven, integer nanoseconds. One controller node and up to
// kSimMaxDevices device nodes, each running the real library code (Port,
// Device / ControllerLine) on its own clock, with its own UART receiver model.
//
// Line model: digital ("quick mode"). The line is the wired-AND of all
// transmitter outputs; every receiver sees it through a fall and a rise delay
// (slew-limited edges crossing the comparator threshold). Faults force the
// line high (short to 24 V) or low (stuck low). Noise flips what one receiver
// sees (local) or what all receivers see (global) for a short time.
#pragma once

#include <stdint.h>

#include "ddbus/controller.h"
#include "ddbus/device.h"

namespace sim {

constexpr int kSimMaxDevices = 32;
constexpr int kSimMaxNodes   = kSimMaxDevices + 1;
constexpr int kMaxMessages   = 1000; // per device, each direction

struct Params {
    int      devices         = 8;
    uint64_t seed            = 1;
    const ddbus::Timing* timing = &ddbus::kDefaultTiming;
    double   clock_spread    = 0.01;     // each device's clock error, uniform in +-spread (spec: 1 %)
    double   ctrl_clock      = 0.01;     // controller's clock error, uniform in +-this (spec: 1 %)
    int64_t  isr_jitter_ns   = 2000;     // tick ISR latency, uniform 0..jitter
    int64_t  fall_delay_ns   = 16000;    // line edge to receiver threshold
    int64_t  rise_delay_ns   = 8000;
    int64_t  main_loop_ns    = 1000000;  // main loop period (poll calls)
    double   ber_local       = 0;        // bit error probability seen by one receiver
    double   ber_global      = 0;        // bit error probability seen by everyone
    int64_t  glitch_ns       = 50000;    // width of one noise pulse
    // Traffic: every device presses its button `presses` times (each press
    // must reach the host through the status counter) and receives `messages`
    // commands with R from the host. Everything starts once all devices are
    // assigned, so it all competes at once.
    int      presses         = 0;
    int64_t  press_spacing_ns = 50000000; // mean time between presses of one device (exponential)
    int      messages        = 0;
    bool     resubmit        = true;     // host sends "no reply" messages again
    int      payload_mode    = 0;        // 0 random lengths, 1 same length (packed), 2 same payload (multicast)
    // Faults: [start, end) in ns, 0 = none
    int64_t  short_from = 0, short_to = 0;
    int64_t  stuck_from = 0, stuck_to = 0;
    int64_t  limit_ns        = 600LL * 1000000000; // give up after this much simulated time
    int      verbose         = 0;
    int64_t  legacy_every_ns = 0;        // host sends a legacy lighting frame this often (0 = never)
    int64_t  host_start_ns   = 0;        // host commands start this long after all devices are assigned
};

struct Result {
    bool    ok;
    char    why[160];
    int64_t assigned_ns;      // all devices assigned
    int64_t done_ns;          // all traffic delivered
    int64_t max_press_latency_ns;
    int64_t max_cmd_latency_ns;   // command delay: the host submits it -> the device has it
    double  mean_cmd_latency_ns;
    double  mean_press_latency_ns;
    int64_t max_conduction_ns; // longest continuous drive into a short to 24 V
    long    frames_sent, collisions, tx_failed, rx_overruns;
    long    crc_rejects;      // frames the controller or devices rejected
    long    bad_payloads;     // corrupted data accepted (must be 0)
    long    no_reply;         // host messages that needed resubmitting
    long    restarts;         // unexpected "device restarted" reports
    long    shorts;           // shorts to 24 V detected (all nodes)
    long    ctrl_frames;      // frames the controller sent
    long    busy;             // host messages answered "busy"
    long    host_errors;      // host link problems (must be 0)
    long    events;           // simulator events processed
    long    legacy_sent;      // legacy frames the host sent
    long    legacy_out;       // ... reported as sent by the controller
    long    legacy_on_bus;    // legacy frames seen on the bus
    int64_t legacy_min_gap_ns; // shortest silence (last edge to next edge) around a legacy frame
};

Result run(const Params& p);
void   print(const Params& p, const Result& r);

} // namespace sim
