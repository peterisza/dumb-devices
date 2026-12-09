// Simulator scenarios with pass criteria (part of make test).
#include "check.h"
#include "sim.h"

using namespace sim;

static Result run_case(const char* name, const Params& p) {
    printf("-- %s\n", name);
    Result r = run(p);
    print(p, r);
    return r;
}

void test_sim() {
    {
        // A scene on a quiet bus: 32 lamps, one command each. Identical
        // commands fit one multicast frame; the delay is the frame time.
        Params p;
        p.devices       = 32;
        p.messages      = 1;
        p.payload_mode  = 2;
        p.host_start_ns = 5000000000LL;
        p.seed          = 3;
        Result r        = run_case("scene on a quiet bus: 32 identical commands", p);
        CHECK(r.ok);
        CHECK(r.max_cmd_latency_ns < 25000000); // all 32 within 25 ms
    }
    {
        // Three commands to every lamp in a row: each goes as soon as the
        // device has answered the one before, not a round later.
        Params p;
        p.devices       = 32;
        p.messages      = 3;
        p.payload_mode  = 1;
        p.host_start_ns = 5000000000LL;
        p.seed          = 3;
        Result r        = run_case("three commands to 32 lamps in a row", p);
        CHECK(r.ok);
        CHECK(r.max_cmd_latency_ns < 250000000);
    }
    {
        // Legacy lighting frames during heavy traffic: each needs 6 ms of idle bus
        // before and after it (the lights end a frame after 3-4 ms of silence).
        Params p;
        p.devices         = 8;
        p.presses         = 40;
        p.messages        = 40;
        p.ber_local       = 1e-4;
        p.legacy_every_ns = 150000000; // every 150 ms
        p.seed            = 21;
        Result r          = run_case("legacy lighting frames in heavy traffic", p);
        printf("      legacy: %ld sent by the host, %ld reported sent, %ld on the bus, min silence %.2f ms\n",
               r.legacy_sent, r.legacy_out, r.legacy_on_bus, r.legacy_min_gap_ns / 1e6);
        CHECK(r.ok);
        CHECK(r.legacy_sent > 10);
        CHECK_EQ(r.busy, 0);
        CHECK(r.legacy_out >= r.legacy_sent - 2);  // every frame answered (the last ones may be in flight)
        CHECK(r.legacy_on_bus * 3 >= r.legacy_sent); // newer frames replace waiting ones
        CHECK(r.legacy_min_gap_ns >= 5900000); // 6 ms minus one tick
    }
    {
        Params p;
        p.devices = 8;
        Result r = run_case("bring-up: 8 devices power up together", p);
        CHECK(r.ok);
        CHECK(r.assigned_ns > 0 && r.assigned_ns < 10000000000LL);
        CHECK_EQ(r.restarts, 0);
    }
    {
        Params p;
        p.devices  = 8;
        p.presses  = 30;
        p.messages = 30;
        Result r   = run_case("everyone sends at once, clean line", p);
        CHECK(r.ok);
        CHECK_EQ(r.bad_payloads, 0);
        CHECK_EQ(r.restarts, 0);
    }
    {
        Params p;
        p.devices    = 8;
        p.presses    = 30;
        p.messages   = 30;
        p.ber_local  = 1e-4;
        p.ber_global = 1e-4;
        p.seed       = 7;
        Result r     = run_case("everyone sends at once, bit errors 1e-4 local and global", p);
        CHECK(r.ok);
        CHECK_EQ(r.bad_payloads, 0);
    }
    {
        Params p;
        p.devices      = 8;
        p.presses      = 20;
        p.messages     = 20;
        p.clock_spread = 0.04;
        p.ctrl_clock   = 0.005;
        p.seed         = 3;
        Result r       = run_case("device clocks +-4%, controller +-0.5%", p);
        CHECK(r.ok);
        p.clock_spread = 0.025;
        p.ctrl_clock   = 0.025;
        r              = run_case("all clocks +-2.5%", p);
        CHECK(r.ok);
    }
    {
        Params p;
        p.devices      = 16;
        p.messages     = 30;
        p.payload_mode = 1;
        p.ber_local    = 1e-4;
        p.seed         = 21;
        Result r       = run_case("batches of equal-length commands: packed frames", p);
        CHECK(r.ok);
        // 480 commands in well under 120 frames. Without rounds, a device whose
        // reply is still outstanding misses the shared frame and gets its own.
        CHECK(r.ctrl_frames < 16 * 30 / 4);
        CHECK_EQ(r.host_errors, 0);
    }
    {
        Params p;
        p.devices      = 16;
        p.messages     = 30;
        p.payload_mode = 2;
        p.ber_global   = 1e-4;
        p.seed         = 22;
        Result r       = run_case("batches of identical commands: multicast frames", p);
        CHECK(r.ok);
        CHECK(r.ctrl_frames < 16 * 30 / 8);
        CHECK_EQ(r.host_errors, 0);
    }
    {
        Params p;
        p.devices    = 6;
        p.presses    = 20;
        p.messages   = 20;
        p.short_from = 3000000000LL;
        p.short_to   = 5000000000LL;
        p.seed       = 11;
        Result r     = run_case("DATA shorted to 24 V for 2 s during traffic", p);
        CHECK(r.ok);
        CHECK(r.max_conduction_ns > 0 && r.max_conduction_ns <= (int64_t)(1e9 / ddbus::kTickHz * 1.05) + 4000);
    }
    {
        Params p;
        p.devices    = 6;
        p.presses    = 20;
        p.messages   = 20;
        p.stuck_from = 3000000000LL;
        p.stuck_to   = 4000000000LL;
        p.seed       = 12;
        Result r     = run_case("DATA stuck low for 1 s during traffic", p);
        CHECK(r.ok);
    }
}
