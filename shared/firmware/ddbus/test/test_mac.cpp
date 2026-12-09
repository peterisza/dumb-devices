#include "check.h"
#include "ddbus/mac.h"

using namespace ddbus;

struct MacRig {
    Timing  t;
    RxFrame rx[3];
    TxSlot  tx[2];
    Mac     mac;
    void    init(uint32_t seed) {
        t = kDefaultTiming;
        mac.init(&t, seed, rx, 3, tx, 2);
    }
    TxSlot* commit(uint8_t access, uint8_t tag, uint8_t len = 5) {
        TxSlot* s = mac.tx_free_slot();
        for (uint8_t i = 0; i < len; i++) s->data[i] = (uint8_t)(tag + i);
        mac.tx_commit(s, len, access, tag);
        return s;
    }
    // Ticks of idle bus until the MAC starts a frame (idle counted from 1).
    int ticks_to_start(int max = 20000) {
        PhyEvent none = {0, 0};
        for (int i = 1; i <= max; i++)
            if (mac.tick(none, (uint16_t)i, false)) return i;
        return -1;
    }
};

static PhyEvent ev(uint8_t flags, uint8_t byte = 0) {
    PhyEvent e = {flags, byte};
    return e;
}

void test_mac() {
    MacRig r;

    // Controller access: exactly 3 ms of idle.
    r.init(1);
    r.commit(kAccessController, 1);
    CHECK_EQ(r.ticks_to_start(), (int)ms(3));

    // Reply and unsolicited: minimum plus 0-16 ms, over many seeds.
    int rmin = 1 << 30, rmax = 0, umin = 1 << 30, umax = 0;
    for (uint32_t seed = 1; seed < 400; seed++) {
        r.init(seed);
        r.commit(kAccessReply, 1);
        int a = r.ticks_to_start();
        rmin  = a < rmin ? a : rmin;
        rmax  = a > rmax ? a : rmax;
        r.init(seed * 7919);
        r.commit(kAccessUnsolicited, 1);
        int b = r.ticks_to_start();
        umin  = b < umin ? b : umin;
        umax  = b > umax ? b : umax;
    }
    CHECK(rmin >= (int)ms(6) && rmin < (int)ms(7));
    CHECK(rmax <= (int)ms(22) && rmax > (int)ms(21));
    CHECK(umin >= (int)ms(30) && umin < (int)ms(31));
    CHECK(umax <= (int)ms(46) && umax > (int)ms(45));

    // Collisions: unsolicited keeps 0-16 ms for 5 retries, then doubles; fails after 10.
    r.init(5);
    TxSlot* s       = r.commit(kAccessUnsolicited, 1);
    int     maxwait[11] = {0};
    for (int attempt = 0; attempt < 10; attempt++) {
        for (int k = 0; k < 60; k++) { // sample the wait several times per attempt
            r.mac.draw_wait();
            if (r.mac.wait > maxwait[attempt]) maxwait[attempt] = r.mac.wait;
        }
        CHECK(r.ticks_to_start() > 0);
        CHECK_EQ(s->state, kTxSending);
        r.mac.tick(ev(kEvTxCollision), 0, false);
        if (attempt < 9) {
            CHECK_EQ(s->state, kTxReady);
        }
    }
    CHECK_EQ(s->state, kTxFailed);
    CHECK_EQ(r.mac.stats.collisions, 10);
    for (int a = 0; a <= 5; a++) CHECK(maxwait[a] <= (int)ms(46));
    CHECK(maxwait[6] > (int)ms(46) && maxwait[6] <= (int)ms(62));
    CHECK(maxwait[9] > (int)ms(158) && maxwait[9] <= (int)ms(286));

    // Priority: a reply committed after an unsolicited frame goes first.
    r.init(9);
    r.commit(kAccessUnsolicited, 1);
    r.commit(kAccessReply, 2);
    PhyEvent none = {0, 0};
    TxSlot*  first = 0;
    for (int i = 1; i < 2000 && !first; i++) first = r.mac.tick(none, (uint16_t)i, false);
    CHECK(first && first->tag == 2);

    // Busy bus restarts the wait.
    r.init(3);
    r.commit(kAccessController, 1);
    for (int i = 1; i < (int)ms(3) - 1; i++) CHECK(!r.mac.tick(none, (uint16_t)i, false));
    CHECK(!r.mac.tick(none, 0, false)); // line low again
    CHECK_EQ(r.ticks_to_start(), (int)ms(3));

    // RX: bytes form a frame, delivered at frame end.
    r.init(1);
    r.mac.tick(ev(kEvByte, 0x41), 0, false);
    r.mac.tick(ev(kEvByte, 0x42), 0, false);
    CHECK(r.mac.rx_peek() == 0);
    r.mac.tick(ev(kEvFrameEnd), 40, false);
    const RxFrame* f = r.mac.rx_peek();
    CHECK(f != 0);
    if (f) {
        CHECK_EQ(f->len, 2);
        CHECK_EQ(f->data[1], 0x42);
    }
    r.mac.rx_release();
    CHECK(r.mac.rx_peek() == 0);

    // Own frame is not delivered.
    r.init(1);
    s = r.commit(kAccessController, 1);
    CHECK(r.ticks_to_start() > 0);
    r.mac.tick(ev(kEvByte, 1), 0, true);
    r.mac.tick(ev(kEvTxDone), 1, false);
    CHECK_EQ(s->state, kTxDone);
    r.mac.tick(ev(kEvFrameEnd), 40, false);
    CHECK(r.mac.rx_peek() == 0);
    CHECK_EQ(r.mac.stats.own_frames, 1);

    // Overrun: 3 slots hold 2 unread frames; the third is dropped.
    r.init(1);
    for (int k = 0; k < 3; k++) {
        r.mac.tick(ev(kEvByte, (uint8_t)k), 0, false);
        r.mac.tick(ev(kEvFrameEnd), 40, false);
    }
    CHECK_EQ(r.mac.stats.rx_frames, 2);
    CHECK_EQ(r.mac.stats.rx_overruns, 1);

    // Short to 24 V: the first sighting is retried at once (noise can look like a
    // short); a second one confirms it: hold 1 s, then 10 s; ok after success.
    r.init(1);
    s = r.commit(kAccessController, 1);
    CHECK(r.ticks_to_start() > 0);
    r.mac.tick(ev(kEvTxShort), 0, false);
    CHECK_EQ(r.mac.line, kLineOk);
    CHECK_EQ(r.mac.short_count, 0);
    CHECK_EQ(r.mac.stats.short_suspects, 1);
    CHECK_EQ(s->state, kTxReady);
    CHECK_EQ(r.ticks_to_start(), (int)ms(3)); // normal access timing
    r.mac.tick(ev(kEvTxShort), 0, false);
    CHECK_EQ(r.mac.line, kLineShorted);
    CHECK_EQ(r.mac.short_count, 1);
    CHECK_EQ(s->state, kTxReady);
    int t1 = r.ticks_to_start(30 * (int)kTickHz);
    CHECK(t1 >= (int)ms(1000) - 2 && t1 <= (int)ms(1000) + 2);
    r.mac.tick(ev(kEvTxShort), 0, false);
    int t2 = r.ticks_to_start(30 * (int)kTickHz);
    CHECK(t2 >= (int)ms(10000) - 2 && t2 <= (int)ms(10000) + 2);
    r.mac.tick(ev(kEvTxDone), 1, false);
    CHECK_EQ(r.mac.line, kLineOk);

    // A clean frame from another node ends the short wait: the line can be
    // pulled low, so it is not shorted any more. A frame with a framing error
    // does not. The retry schedule keeps its position until our frame goes through.
    r.init(1);
    s = r.commit(kAccessController, 1);
    CHECK(r.ticks_to_start() > 0);
    r.mac.tick(ev(kEvTxShort), 0, false);
    CHECK(r.ticks_to_start() > 0);
    r.mac.tick(ev(kEvTxShort), 0, false);
    CHECK_EQ(r.mac.line, kLineShorted);
    for (int i = 0; i < 100; i++) r.mac.tick(none, 0, true);
    r.mac.tick(ev(kEvByte | kEvByteError, 0x55), 0, true);
    r.mac.tick(ev(kEvFrameEnd), 40, false);
    CHECK(r.mac.hold > 0); // noise: still waiting
    r.mac.rx_release();
    r.mac.tick(ev(kEvByte, 0x55), 0, true);
    r.mac.tick(ev(kEvByte, 0xAA), 0, true);
    r.mac.tick(ev(kEvFrameEnd), 40, false);
    CHECK_EQ(r.mac.hold, 0u);
    CHECK_EQ(r.mac.line, kLineShorted);
    CHECK_EQ(r.ticks_to_start(), (int)ms(3)); // normal access timing
    r.mac.tick(ev(kEvTxShort), 0, false);     // shorted again: next step is 10 s
    int t3 = r.ticks_to_start(30 * (int)kTickHz);
    CHECK(t3 >= (int)ms(10000) - 2 && t3 <= (int)ms(10000) + 2);
    r.mac.tick(ev(kEvTxDone), 1, false);
    CHECK_EQ(r.mac.line, kLineOk);

    // A short sighting followed by a frame that goes through: just noise.
    r.init(1);
    s = r.commit(kAccessController, 1);
    CHECK(r.ticks_to_start() > 0);
    r.mac.tick(ev(kEvTxShort), 0, false);
    CHECK(r.ticks_to_start() > 0);
    r.mac.tick(ev(kEvTxDone), 1, false);
    CHECK_EQ(s->state, kTxDone);
    CHECK_EQ(r.mac.line, kLineOk);
    CHECK_EQ(r.mac.short_count, 0);

    // Cancel a ready slot.
    r.init(1);
    s = r.commit(kAccessUnsolicited, 1);
    r.mac.tick(none, 5, false);
    r.mac.tx_cancel(s);
    r.mac.tick(none, 6, false);
    CHECK_EQ(s->state, kTxFree);
    CHECK(!r.mac.busy());
}
