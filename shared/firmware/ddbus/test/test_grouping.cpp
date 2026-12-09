// Grouping of host messages into packed, multicast and unicast frames.
// Every frame built from what is waiting is decoded the way each of the 32 devices would
// decode it (link::rx_device), and what each device receives is compared with
// what was submitted for it.
#include "check.h"
#include "ddbus/controller.h"

#include <string.h>

using namespace ddbus;
using namespace ddbus::link;

namespace {

struct Rig {
    RxFrame        rx[4];
    TxSlot         tx[4];
    Port           port;
    ControllerLine line;
    uint8_t        id[kMaxDevices][8];

    void init() {
        PortConfig c = {&kDefaultTiming, 1, rx, 4, tx, 4};
        port.init(c);
        line.init(&port, 0, 0); // no status polling
        line.scan_count = 0xFF; // scan done
        for (uint8_t a = 0; a < kMaxDevices; a++) {
            for (uint8_t k = 0; k < 8; k++) id[a][k] = (uint8_t)(a * 31 + k * 7 + 1);
            copy(line.dev[a].id, id[a], 8);
            line.dev[a].used      = 1;
            line.dev[a].confirmed = 1;
        }
    }
};

struct Want {
    bool    used;
    uint8_t type; // with R
    uint8_t len;
    uint8_t data[kMaxData];
    int     got; // times received
};

uint32_t rnd(uint32_t& s) {
    s ^= s << 13;
    s ^= s >> 17;
    s ^= s << 5;
    return s;
}

// Nobody answered what was sent: as if the bus had then been idle for 30 ms.
void nobody_answered(Rig& r) {
    for (uint8_t i = 0; i < kCtrlMaxRequests; i++)
        if (r.line.req[i].used && r.line.req[i].sent) {
            r.line.req[i].on_bus = 1;
            r.line.req[i].gap    = (uint8_t)(r.port.stream_ends() + 1);
        }
    r.line.settle();
}

// Builds every frame of what is waiting now; checks each device's view. Returns frames.
int run_round(Rig& r, Want* want) {
    int     frames = 0;
    TxSlot  s;
    uint8_t tag;
    while (r.line.next_frame(&s, tag)) {
        frames++;
        CHECK(s.len <= kMaxFrame);
        CHECK_EQ(check(s.data, s.len), kOk);
        for (uint8_t a = 0; a < kMaxDevices; a++) {
            Message m;
            Verdict v = rx_device(s.data, s.len, (int8_t)a, m);
            if (v == kNotForUs) continue;
            CHECK_EQ(v, kOk);
            if (v != kOk) continue;
            Want& w = want[a];
            if (!w.used) {
                CHECK(!"frame for a device without a message");
                continue;
            }
            w.got++;
            CHECK_EQ(m.type | (m.reply ? kTypeR : 0), w.type);
            CHECK_EQ(m.len, w.len);
            CHECK(m.len == w.len && memcmp(m.data, w.data, w.len) == 0);
        }
    }
    for (uint8_t a = 0; a < kMaxDevices; a++)
        if (want[a].used) CHECK_EQ(want[a].got, 1);
    return frames;
}

void submit(Rig& r, Want* want, uint8_t a, uint8_t type, uint8_t len, const uint8_t* data) {
    Want& w = want[a];
    w.used  = true;
    w.type  = type;
    w.len   = len;
    w.got   = 0;
    memcpy(w.data, data, len);
    CHECK_EQ(r.line.submit(r.id[a], type, data, len, a), kSubmitOk);
}

void clear(Rig& r, Want* want) {
    for (uint8_t i = 0; i < kCtrlMaxRequests; i++) r.line.req[i].used = 0; // as if all answered
    memset(want, 0, sizeof(Want) * kMaxDevices);
}

} // namespace

void test_grouping() {
    static Rig r; // big: keep it off the stack
    Want       want[kMaxDevices];
    uint8_t    d[kMaxData];
    r.init();
    memset(want, 0, sizeof want);

    // 32 devices, the same 1-byte command with different values: one packed frame.
    for (uint8_t a = 0; a < 32; a++) {
        d[0] = (uint8_t)(a * 3);
        submit(r, want, a, 0x80 | kTypeR, 1, d);
    }
    CHECK_EQ(run_round(r, want), 1);
    clear(r, want);

    // 32 devices, identical 3-byte payloads: one multicast frame.
    d[0] = 1; d[1] = 2; d[2] = 3;
    for (uint8_t a = 0; a < 32; a++) submit(r, want, a, 0x81, 3, d);
    CHECK_EQ(run_round(r, want), 1);
    clear(r, want);

    // 32 devices, distinct 2-byte payloads: 55 / 2 = 27 entries per packed frame.
    for (uint8_t a = 0; a < 32; a++) {
        d[0] = a; d[1] = (uint8_t)~a;
        submit(r, want, a, 0x82, 2, d);
    }
    CHECK_EQ(run_round(r, want), 2);
    clear(r, want);

    // Get status with R to everyone: one multicast frame (empty payload).
    for (uint8_t a = 0; a < 32; a++) submit(r, want, a, kGetStatus | kTypeR, 0, d);
    CHECK_EQ(run_round(r, want), 1);
    clear(r, want);

    // Three types, each to a third of the devices: three frames.
    for (uint8_t a = 0; a < 30; a++) {
        d[0] = a;
        submit(r, want, a, (uint8_t)(0x80 + a % 3), 1, d);
    }
    CHECK_EQ(run_round(r, want), 3);
    clear(r, want);

    // Same type but different lengths: one packed frame per length.
    for (uint8_t a = 0; a < 20; a++) {
        memset(d, a, 4);
        submit(r, want, a, 0x83, (uint8_t)(1 + a % 4), d);
    }
    CHECK_EQ(run_round(r, want), 4);
    clear(r, want);

    // Types that may not be grouped go unicast.
    d[0] = 1;
    for (uint8_t a = 0; a < 5; a++) submit(r, want, a, kDebugOnOff | kTypeR, 1, d);
    CHECK_EQ(run_round(r, want), 5);
    clear(r, want);

    // Too long for a bitmap: unicast.
    memset(d, 7, sizeof d);
    for (uint8_t a = 0; a < 3; a++) submit(r, want, a, 0x84, 56, d);
    CHECK_EQ(run_round(r, want), 3);
    clear(r, want);

    // A single message: unicast, as before grouping existed.
    d[0] = 9;
    submit(r, want, 5, 0x80 | kTypeR, 1, d);
    CHECK_EQ(run_round(r, want), 1);
    clear(r, want);

    // Two messages for one device: the second after the reply to the first, in order.
    {
        uint8_t first = 1, second = 2;
        CHECK_EQ(r.line.submit(r.id[3], 0x80, &first, 1, 0), kSubmitOk);
        CHECK_EQ(r.line.submit(r.id[3], 0x80, &second, 1, 1), kSubmitOk);
        TxSlot  s;
        uint8_t tag;
        Message m;
        CHECK(r.line.next_frame(&s, tag));
        CHECK_EQ(rx_device(s.data, s.len, 3, m), kOk);
        CHECK_EQ(m.data[0], 1);
        CHECK(!r.line.next_frame(&s, tag));
        // the second waits until the first is answered, then goes at once
        int8_t q = -1;
        for (uint8_t i = 0; i < kCtrlMaxRequests; i++)
            if (r.line.req[i].used && r.line.req[i].sent) q = (int8_t)i;
        r.line.req[q].used = 0;
        CHECK(r.line.next_frame(&s, tag));
        CHECK_EQ(rx_device(s.data, s.len, 3, m), kOk);
        CHECK_EQ(m.data[0], 2);
        clear(r, want);
    }

    // Held messages wait for their batch.
    {
        uint8_t v = 5;
        CHECK_EQ(r.line.submit(r.id[1], 0x80, &v, 1, 0x0100, true), kSubmitOk);
        CHECK_EQ(r.line.submit(r.id[2], 0x80, &v, 1, 0x0200, true), kSubmitOk);
        TxSlot  s;
        uint8_t tag;
        CHECK(!r.line.next_frame(&s, tag));
        r.line.release(0xFF00, 0x0100); // batch 1 complete
        CHECK(r.line.next_frame(&s, tag));
        Message m;
        CHECK_EQ(rx_device(s.data, s.len, 1, m), kOk);
        CHECK_EQ(rx_device(s.data, s.len, 2, m), kNotForUs);
        CHECK(!r.line.next_frame(&s, tag));
        clear(r, want);
    }

    // Unanswered messages are grouped again when they are sent again.
    for (uint8_t a = 0; a < 10; a++) {
        d[0] = a;
        submit(r, want, a, 0x80 | kTypeR, 1, d);
    }
    CHECK_EQ(run_round(r, want), 1);
    nobody_answered(r); // attempt 1 of 3
    for (uint8_t a = 0; a < kMaxDevices; a++) want[a].got = 0;
    CHECK_EQ(run_round(r, want), 1);
    clear(r, want);

    // Random batches: random types (groupable or not, with or without R),
    // lengths and shared payloads, to random subsets of the devices.
    const uint8_t types[] = {0x80, 0x80 | kTypeR, 0x81, 0x82 | kTypeR, kGetStatus | kTypeR, kAllOff,
                             kReset, kDebugOnOff | kTypeR, 0x85};
    const uint8_t lens[]  = {0, 1, 1, 2, 3, 4, 6, 8, 13, 27, 28, 54, 55, 56, 59};
    uint32_t      seed    = 12345;
    long          frames = 0, messages = 0;
    for (int round = 0; round < 20000; round++) {
        uint8_t shared[kMaxData];
        for (uint8_t k = 0; k < kMaxData; k++) shared[k] = (uint8_t)rnd(seed);
        uint8_t ntypes = (uint8_t)(1 + rnd(seed) % 4);
        uint8_t ty[4], ln[4];
        for (uint8_t k = 0; k < ntypes; k++) {
            ty[k] = types[rnd(seed) % sizeof types];
            ln[k] = lens[rnd(seed) % sizeof lens];
        }
        uint32_t share_pct = rnd(seed) % 101;
        for (uint8_t a = 0; a < kMaxDevices; a++) {
            if (rnd(seed) % 3 == 0) continue; // this device gets nothing
            uint8_t k = (uint8_t)(rnd(seed) % ntypes);
            if (rnd(seed) % 100 < share_pct)
                memcpy(d, shared, ln[k]);
            else
                for (uint8_t i = 0; i < ln[k]; i++) d[i] = (uint8_t)rnd(seed);
            submit(r, want, a, ty[k], ln[k], d);
            messages++;
        }
        int f = run_round(r, want);
        int n = 0;
        for (uint8_t a = 0; a < kMaxDevices; a++) n += want[a].used;
        CHECK(f <= n);
        frames += f;
        clear(r, want);
        if (testcheck::failures()) break; // one report is enough
    }
    printf("grouping: %ld messages in %ld frames over 20000 random batches\n", messages, frames);
}
