// ddbus-sim: run one simulation from the command line.
//   build/ddbus-sim devices=32 presses=100 messages=100 ber=1e-4 seed=1
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "sim.h"

int main(int argc, char** argv) {
    sim::Params   p;
    ddbus::Timing t = ddbus::kDefaultTiming;
    p.timing        = &t;
    bool json       = false;
    for (int i = 1; i < argc; i++) {
        const char* a = argv[i];
        const char* v = strchr(a, '=');
        if (!v) { printf("bad argument %s\n", a); return 2; }
        v++;
        if (!strncmp(a, "devices=", 8)) p.devices = atoi(v);
        else if (!strncmp(a, "presses=", 8)) p.presses = atoi(v);
        else if (!strncmp(a, "messages=", 9)) p.messages = atoi(v);
        else if (!strncmp(a, "ber=", 4)) p.ber_local = p.ber_global = atof(v);
        else if (!strncmp(a, "ber_local=", 10)) p.ber_local = atof(v);
        else if (!strncmp(a, "ber_global=", 11)) p.ber_global = atof(v);
        else if (!strncmp(a, "seed=", 5)) p.seed = strtoull(v, 0, 10);
        else if (!strncmp(a, "clocks=", 7)) p.clock_spread = atof(v) / 100;
        else if (!strncmp(a, "ctrl_clock=", 11)) p.ctrl_clock = atof(v) / 100;
        else if (!strncmp(a, "spacing_ms=", 11)) p.press_spacing_ns = (int64_t)(atof(v) * 1e6);
        else if (!strncmp(a, "limit_s=", 8)) p.limit_ns = (int64_t)(atof(v) * 1e9);
        else if (!strncmp(a, "resubmit=", 9)) p.resubmit = atoi(v) != 0;
        else if (!strncmp(a, "verbose=", 8)) p.verbose = atoi(v);
        else if (!strncmp(a, "json=", 5)) json = atoi(v) != 0;
        else if (!strncmp(a, "payload=", 8)) p.payload_mode = atoi(v);
        else if (!strncmp(a, "legacy_ms=", 10)) p.legacy_every_ns = (int64_t)(atof(v) * 1e6);
        else if (!strncmp(a, "start_s=", 8)) p.host_start_ns = (int64_t)(atof(v) * 1e9);
        else if (!strncmp(a, "byte_check=", 11)) t.byte_check = (uint8_t)atoi(v);
        else if (!strncmp(a, "keep_random=", 12)) t.keep_random = (uint8_t)atoi(v);
        else if (!strncmp(a, "short_s=", 8)) { double a0, a1; if (sscanf(v, "%lf,%lf", &a0, &a1) == 2) { p.short_from = (int64_t)(a0 * 1e9); p.short_to = (int64_t)(a1 * 1e9); } }
        else if (!strncmp(a, "stuck_s=", 8)) { double a0, a1; if (sscanf(v, "%lf,%lf", &a0, &a1) == 2) { p.stuck_from = (int64_t)(a0 * 1e9); p.stuck_to = (int64_t)(a1 * 1e9); } }
        else { printf("unknown argument %s\n", a); return 2; }
    }
    if (p.devices < 1 || p.devices > sim::kSimMaxDevices || p.presses > sim::kMaxMessages ||
        p.messages > sim::kMaxMessages) {
        printf("out of range\n");
        return 2;
    }
    sim::Result r = sim::run(p);
    if (json) {
        printf("{\"ok\":%d,\"why\":\"%s\",\"ticks_per_bit\":%d,\"assigned_s\":%.4f,\"done_s\":%.4f,"
               "\"lat_mean_ms\":%.2f,\"lat_max_ms\":%.2f,\"conduction_us\":%.2f,\"frames\":%ld,\"collisions\":%ld,"
               "\"tx_failed\":%ld,\"rx_overruns\":%ld,\"bad_payloads\":%ld,\"no_reply\":%ld,\"restarts\":%ld,\"shorts\":%ld,\"ctrl_frames\":%ld,\"busy\":%ld,\"host_errors\":%ld,"
               "\"cmd_mean_ms\":%.2f,\"cmd_max_ms\":%.2f,\"legacy_sent\":%ld,\"legacy_out\":%ld,\"legacy_on_bus\":%ld,\"legacy_min_gap_ms\":%.3f,\"events\":%ld}\n",
               r.ok, r.why, (int)ddbus::kTicksPerBit, r.assigned_ns / 1e9, r.done_ns / 1e9,
               r.mean_press_latency_ns / 1e6, r.max_press_latency_ns / 1e6, r.max_conduction_ns / 1e3, r.frames_sent,
               r.collisions, r.tx_failed, r.rx_overruns, r.bad_payloads, r.no_reply, r.restarts, r.shorts, r.ctrl_frames, r.busy, r.host_errors, r.mean_cmd_latency_ns / 1e6,
               r.max_cmd_latency_ns / 1e6, r.legacy_sent, r.legacy_out,
               r.legacy_on_bus, r.legacy_min_gap_ns / 1e6, r.events);
        return r.ok ? 0 : 1;
    }
    sim::print(p, r);
    return r.ok ? 0 : 1;
}
