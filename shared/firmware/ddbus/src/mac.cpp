#include "ddbus/mac.h"

namespace ddbus {

const Timing kDefaultTiming = {
    /* eof                 */ (uint16_t)ms(2),
    /* ctrl_min            */ (uint16_t)ms(3),
    /* reply_min           */ (uint16_t)ms(6),
    /* reply_rand          */ (uint16_t)ms(16),
    /* reply_retry_rand    */ (uint16_t)ms(20),
    /* unsol_min           */ (uint16_t)ms(30),
    /* unsol_rand          */ (uint16_t)ms(16),
    /* unsol_quick_retries */ 5,
    /* unsol_max_doublings */ 5,
    /* max_attempts        */ 10,
    /* echo_timeout        */ (uint8_t)(3 * kTicksPerBit),
    /* stuck_low           */ (uint16_t)ms(10),
    /* quiet               */ (uint16_t)ms(60),
    /* short_retry         */ {ms(1000), ms(10000), ms(30000), ms(60000)},
    /* byte_check          */ 1,
    /* keep_random         */ 0,
    /* legacy_gap          */ (uint16_t)ms(6),
};

void Mac::init(const Timing* timing, uint32_t seed, RxFrame* rx_slots, uint8_t rx_n,
               TxSlot* tx_slots, uint8_t tx_n) {
    t          = timing;
    rx         = rx_slots;
    tx         = tx_slots;
    rx_count   = rx_n;
    tx_count   = tx_n;
    rx_w       = 0;
    rx_r       = 0;
    order_next = 0;
    cur        = -1;
    own_ok     = 0;
    short_step = 0;
    short_suspect = 0;
#if DDBUS_LEGACY
    legacy_after = 0;
#endif
    line       = kLineOk;
    kick       = 0;
    kick_seen  = 0;
    wait       = 0;
    hold       = 0;
    rng        = seed ? seed : 0x9E3779B9u;
    short_count = 0;
    stuck_count = 0;
    stats.tx_ok = stats.tx_failed = stats.collisions = 0;
    stats.rx_frames = stats.rx_overruns = stats.own_frames = 0;
    stats.short_suspects = 0;
    for (uint8_t i = 0; i < rx_n; i++) {
        rx_slots[i].len   = 0;
        rx_slots[i].flags = 0;
    }
    for (uint8_t i = 0; i < tx_n; i++) {
        tx_slots[i].state  = kTxFree;
        tx_slots[i].cancel = 0;
    }
}

// Idle time required before the current slot may start.
DDBUS_TICK_CODE void Mac::draw_wait() {
    const TxSlot& s = tx[cur];
    if (s.access == kAccessController) {
        wait = t->ctrl_min;
#if DDBUS_LEGACY
    } else if (s.access == kAccessLegacy) {
        wait = t->legacy_gap;
#endif
    } else if (s.access == kAccessReply) {
        uint16_t r = s.attempts ? t->reply_retry_rand : t->reply_rand;
        wait = (uint16_t)(t->reply_min + rng_range(rng, r));
    } else {
        uint8_t shift = 0;
        if (s.attempts > t->unsol_quick_retries) {
            shift = (uint8_t)(s.attempts - t->unsol_quick_retries);
            if (shift > t->unsol_max_doublings) shift = t->unsol_max_doublings;
        }
        wait = (uint16_t)(t->unsol_min + rng_range(rng, (uint32_t)t->unsol_rand << shift));
    }
#if DDBUS_LEGACY
    if (legacy_after && wait < t->legacy_gap) wait = t->legacy_gap; // the lights need the silence
#endif
}

// Most urgent ready slot: lowest access class, then oldest commit.
DDBUS_TICK_CODE void Mac::pick() {
    int8_t best = -1;
    for (uint8_t i = 0; i < tx_count; i++) {
        if (tx[i].state != kTxReady) continue;
        if (best < 0 || tx[i].access < tx[best].access ||
            (tx[i].access == tx[best].access && (int8_t)(tx[i].order - tx[best].order) < 0))
            best = (int8_t)i;
    }
    cur = best;
    if (cur >= 0) draw_wait();
}

// Everything that happens on a tick with an event (out of the fast path).
DDBUS_TICK_CODE void Mac::events(PhyEvent e) {
    // Received bytes go into the slot being filled.
    if (e.flags & kEvByte) {
        RxFrame& f = rx[rx_w];
        if (f.len < kMaxFrame)
            f.data[f.len++] = e.byte;
        else
            f.flags |= kRxTooLong;
        if (e.flags & kEvByteError) f.flags |= kRxFramingError;
    }

    // Results of our own transmission.
    if (cur >= 0 && tx[cur].state == kTxSending) {
        TxSlot& s = tx[cur];
        if (e.flags & kEvTxDone) {
            own_ok = 1;
            stats.tx_ok++;
            if (line == kLineShorted) line = kLineOk; // a frame went through again
            short_step    = 0;
            short_suspect = 0;
#if DDBUS_LEGACY
            legacy_after = s.access == kAccessLegacy;
#endif
            barrier();
            s.state = kTxDone;
            pick();
        } else if (e.flags & kEvTxCollision) {
            stats.collisions++;
            short_suspect = 0; // the line was low: not a short
            if (++s.attempts >= t->max_attempts) {
                stats.tx_failed++;
                barrier();
                s.state = kTxFailed;
                pick();
            } else {
                s.state = kTxReady;
                draw_wait();
            }
        } else if (e.flags & kEvTxShort) {
            s.state = kTxReady; // not counted as an attempt
            if (line != kLineShorted && !short_suspect) {
                // Noise can look like a short: try again at once with the normal
                // access timing, and only a second short in a row confirms it.
                short_suspect = 1;
                stats.short_suspects++;
                draw_wait();
            } else {
                short_suspect = 0;
                line          = kLineShorted;
                short_count = (uint16_t)(short_count + 1);
                hold = t->short_retry[short_step];
                if (short_step < 3) short_step++;
            }
        }
    }

    // End of frame: deliver it, unless it was our own.
    if (e.flags & kEvFrameEnd) {
        RxFrame& f = rx[rx_w];
        if (own_ok) {
            stats.own_frames++;
            f.len   = 0;
            f.flags = 0;
        } else if (f.len) {
            // Another node pulled the line low with clean bytes, so it is not
            // shorted to 24 V (any more): end the short wait. The access timing
            // applies as usual; the line counts as ok once our frame goes through.
            if (!(f.flags & kRxFramingError)) hold = 0;
            uint8_t next = (uint8_t)(rx_w + 1);
            if (next == rx_count) next = 0;
            if (next == rx_r) {
                stats.rx_overruns++;
                f.len   = 0;
                f.flags = 0;
            } else {
                stats.rx_frames++;
                rx[next].len   = 0;
                rx[next].flags = 0;
                barrier();
                rx_w = next;
            }
        }
        own_ok = 0;
    }

    if (e.flags & kEvStuckLow) {
        line = kLineStuckLow;
        stuck_count = (uint16_t)(stuck_count + 1);
    }
    if ((e.flags & kEvLineOk) && line == kLineStuckLow) line = kLineOk;
}

DDBUS_TICK_CODE TxSlot* Mac::tick(PhyEvent e, uint16_t idle, bool phy_busy) {
    if (e.flags) events(e);
    if (hold) hold--;

    // The main loop committed or withdrew a slot.
    if (kick != kick_seen) {
        kick_seen = kick;
        for (uint8_t i = 0; i < tx_count; i++) {
            if (!tx[i].cancel) continue;
            if (tx[i].state == kTxReady) {
                tx[i].state = kTxFree;
                if (cur == (int8_t)i) cur = -1;
            }
            if (tx[i].state != kTxSending) tx[i].cancel = 0;
            else kick_seen--; // look again once it is off the bus
        }
        if (cur < 0 || tx[cur].state == kTxReady) pick(); // a new slot may be more urgent

    }

    if (cur < 0 || phy_busy) return 0;

    // A new idle period after the bus was busy: start waiting again.
    if (idle == 1 && !t->keep_random) draw_wait();

    if (hold || idle < wait || line == kLineStuckLow) return 0;
    TxSlot& s = tx[cur];
    s.state = kTxSending;
    return &s;
}

// Every ready or sending slot is cur (pick() runs whenever cur is free), so
// this needs no loop.
bool Mac::busy() const {
    return cur >= 0 || hold || line != kLineOk || kick != kick_seen;
}

TxSlot* Mac::tx_free_slot() {
    for (uint8_t i = 0; i < tx_count; i++)
        if (tx[i].state == kTxFree) return &tx[i];
    return 0;
}

void Mac::tx_commit(TxSlot* s, uint8_t len, uint8_t access, uint8_t tag) {
    s->len      = len;
    s->access   = access;
    s->tag      = tag;
    s->attempts = 0;
    s->cancel   = 0;
    s->order    = order_next++;
    barrier();
    s->state = kTxReady;
    barrier();
    kick = (uint8_t)(kick + 1);
}

const RxFrame* Mac::rx_peek() const {
    if (rx_r == rx_w) return 0;
    return &rx[rx_r];
}

void Mac::rx_release() {
    if (rx_r == rx_w) return;
    uint8_t next = (uint8_t)(rx_r + 1);
    if (next == rx_count) next = 0;
    barrier();
    rx_r = next;
}

} // namespace ddbus
