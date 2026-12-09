#include "check.h"
#include "ddbus/phy.h"

using namespace ddbus;

// Sends a frame with an ideal loopback line (no other sender) and records the
// output level of every tick. Byte check off: no UART here.
static int send_loopback(Phy& p, const uint8_t* d, uint8_t n, uint8_t* levels, int max) {
    p.start_tx(d, n);
    int ticks = 0;
    levels[ticks++] = p.out_low;
    while (p.tx_busy() && ticks < max) {
        bool     line = !p.out_low;
        PhyEvent e    = p.tick(line, -1, false);
        if (e.flags & (kEvTxCollision | kEvTxShort)) return -1;
        if (e.flags & kEvTxDone) break;
        levels[ticks++] = p.out_low;
    }
    return ticks;
}

void test_phy() {
    Timing t     = kDefaultTiming;
    t.byte_check = 0;
    Phy p;
    p.init(&t);

    // Bit pattern: start bit, 8 data bits LSB first, stop bit, each kTicksPerBit ticks.
    uint8_t data[2] = {0x35, 0xC1};
    uint8_t lv[200];
    int     n = send_loopback(p, data, 2, lv, 200);
    CHECK_EQ(n, 2 * 10 * kTicksPerBit);
    for (int byte = 0; byte < 2; byte++)
        for (int bit = 0; bit < 10; bit++) {
            int expect_low = bit == 0 ? 1 : bit == 9 ? 0 : !((data[byte] >> (bit - 1)) & 1);
            for (int s = 0; s < kTicksPerBit; s++) CHECK_EQ(lv[(byte * 10 + bit) * kTicksPerBit + s], expect_low);
        }
    CHECK(!p.out_low);

    // Collision: another sender pulls low while we send a 1 (first data bit of 0x01... bit0=1).
    p.init(&t);
    uint8_t one = 0x01;
    p.start_tx(&one, 1);
    PhyEvent e;
    // start bit: loopback
    for (int s = 0; s < kTicksPerBit; s++) {
        e = p.tick(!p.out_low, -1, false);
    }
    CHECK_EQ(p.out_low, 0); // now sending data bit 0 = 1
    e = p.tick(false, -1, false); // but the line is low
    CHECK(e.flags & kEvTxCollision);
    CHECK_EQ(p.out_low, 0);
    CHECK(!p.tx_busy());

    // Short to 24 V: we send the start bit (0) but the line stays high.
    p.init(&t);
    p.start_tx(&one, 1);
    CHECK_EQ(p.out_low, 1);
    e = p.tick(true, -1, false); // first check point
    CHECK(e.flags & kEvTxShort);
    CHECK_EQ(p.out_low, 0); // released after one tick: 50 us at 2 ticks per bit

    // Short starting in the middle of a run of 0 bits: released on the very next
    // tick, whatever the tick's position in the bit.
    for (int start = 1; start < 9 * kTicksPerBit; start++) { // 9 low bits: start + eight 0s
        p.init(&t);
        uint8_t zero = 0x00;
        p.start_tx(&zero, 1);
        for (int k = 0; k < start; k++) p.tick(!p.out_low, -1, false);
        CHECK_EQ(p.out_low, 1); // still in the 0 bits
        e = p.tick(true, -1, false);
        CHECK(e.flags & kEvTxShort);
        CHECK_EQ(p.out_low, 0);
    }

    // Idle counting and end of frame after exactly t.eof idle ticks.
    p.init(&t);
    e = p.tick(false, -1, false);
    CHECK_EQ(p.idle, 0);
    int fe_at = -1;
    for (int i = 1; i <= t.eof + 5; i++) {
        e = p.tick(true, -1, false);
        if (e.flags & kEvFrameEnd) fe_at = i;
    }
    CHECK_EQ(fe_at, t.eof);

    // Stuck low after exactly t.stuck_low low ticks; line ok when high again.
    p.init(&t);
    int stuck_at = -1;
    for (int i = 1; i <= t.stuck_low + 10; i++) {
        e = p.tick(false, -1, false);
        if (e.flags & kEvStuckLow) stuck_at = i;
    }
    CHECK_EQ(stuck_at, t.stuck_low);
    e = p.tick(true, -1, false);
    CHECK(e.flags & kEvLineOk);

    // Byte check: a wrong echo is a collision; the right echo completes the frame.
    Timing tb = kDefaultTiming;
    p.init(&tb);
    uint8_t two[2] = {0x55, 0xAA};
    p.start_tx(two, 2);
    int  guard = 0;
    bool done = false, coll = false;
    while (p.tx_busy() && guard++ < 200) {
        int rx = -1;
        // deliver the echo of byte 0 once byte 1 has started
        if (p.tx_idx == 1 && p.echo_count == 0 && p.tx_bit == 1) rx = 0x55;
        if (p.tx_state == 2 && p.echo_count == 1) rx = 0xAA;
        e = p.tick(!p.out_low, rx, false);
        done |= (e.flags & kEvTxDone) != 0;
        coll |= (e.flags & kEvTxCollision) != 0;
    }
    CHECK(done);
    CHECK(!coll);

    p.init(&tb);
    p.start_tx(two, 2);
    guard = 0;
    coll  = false;
    while (p.tx_busy() && guard++ < 200) {
        int rx = (p.tx_idx == 1 && p.echo_count == 0 && p.tx_bit == 1) ? 0x54 : -1;
        e      = p.tick(!p.out_low, rx, false);
        coll |= (e.flags & kEvTxCollision) != 0;
    }
    CHECK(coll);

    // Missing echo: collision after the echo timeout.
    p.init(&tb);
    p.start_tx(two, 1);
    guard = 0;
    coll  = false;
    done  = false;
    while (p.tx_busy() && guard++ < 200) {
        e = p.tick(!p.out_low, -1, false);
        coll |= (e.flags & kEvTxCollision) != 0;
        done |= (e.flags & kEvTxDone) != 0;
    }
    CHECK(coll);
    CHECK(!done);
}
