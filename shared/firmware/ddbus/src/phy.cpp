#include "ddbus/phy.h"

namespace ddbus {

enum : uint8_t { kTxIdle = 0, kTxBits = 1, kTxEcho = 2 };

void Phy::init(const Timing* timing) {
    t          = timing;
    tx_data    = 0;
    tx_len     = 0;
    tx_idx     = 0;
    tx_bit     = 0;
    tx_sub     = 0;
    tx_state   = kTxIdle;
    echo_count = 0;
    echo_wait  = 0;
    out_low    = 0;
    in_frame   = 0;
    stuck      = 0;
    idle       = 0xFFFF; // assume a long idle bus at start
    low_run    = 0;
    gaps       = 0;
}

static inline uint8_t bit_value(uint8_t byte, uint8_t bit) {
    if (bit == 0) return 0; // start bit
    if (bit == 9) return 1; // stop bit
    return (uint8_t)((byte >> (bit - 1)) & 1);
}

DDBUS_TICK_CODE void Phy::start_tx(const uint8_t* data, uint8_t len) {
    tx_data    = data;
    tx_len     = len;
    tx_idx     = 0;
    tx_bit     = 0;
    tx_sub     = 0;
    echo_count = 0;
    echo_wait  = 0;
    tx_state   = kTxBits;
    out_low    = 1; // start bit
    idle       = 0;
    in_frame   = 1;
}

DDBUS_TICK_CODE PhyEvent Phy::tick(bool line_high, int rx_byte, bool rx_err) {
    PhyEvent e = {0, 0};

    // Line bookkeeping: idle, frame end, stuck low.
    if (line_high) {
        if (idle != 0xFFFF) idle++;
        if (idle == t->unsol_min) gaps = (uint8_t)(gaps + 1); // a reply stream ends here
        low_run = 0;
        if (stuck) {
            stuck = 0;
            e.flags |= kEvLineOk;
        }
        if (in_frame && idle >= t->eof) {
            in_frame = 0;
            e.flags |= kEvFrameEnd;
        }
    } else {
        idle     = 0;
        in_frame = 1;
        if (low_run != 0xFFFF) low_run++;
        if (!stuck && low_run >= t->stuck_low) {
            stuck = 1;
            e.flags |= kEvStuckLow;
        }
    }

    // Sending: check the current bit, then move on to the next one.
    if (tx_state == kTxBits) {
        tx_sub++;
        if (out_low && line_high) {
            // We have been pulling the line low since the last tick, yet it is high:
            // DATA is shorted to 24 V. Checked on every tick, not just at the bit
            // check point, so the transistor never conducts into a short for more
            // than one tick, wherever in a run of 0 bits the short starts.
            out_low  = 0;
            tx_state = kTxIdle;
            e.flags |= kEvTxShort;
        } else if (tx_sub == 1) {
            uint8_t bit = bit_value(tx_data[tx_idx], tx_bit);
            if (bit && !line_high) {
                out_low  = 0;
                tx_state = kTxIdle;
                e.flags |= kEvTxCollision;
            }
        }
        if (tx_state == kTxBits && tx_sub == kTicksPerBit) {
            tx_sub = 0;
            if (++tx_bit == 10) {
                tx_bit = 0;
                tx_idx++;
            }
            if (tx_idx == tx_len) {
                out_low   = 0;
                tx_state  = kTxEcho;
                echo_wait = 0;
            } else {
                out_low = (uint8_t)!bit_value(tx_data[tx_idx], tx_bit);
            }
        }
    }

    // Received byte: report it; while sending, compare it with the sent byte.
    if (rx_byte >= 0) {
        e.flags |= kEvByte;
        if (rx_err) e.flags |= kEvByteError;
        e.byte = (uint8_t)rx_byte;
        if (tx_state != kTxIdle && t->byte_check) {
            if (rx_err || echo_count >= tx_len || (uint8_t)rx_byte != tx_data[echo_count]) {
                out_low  = 0;
                tx_state = kTxIdle;
                e.flags |= kEvTxCollision;
            } else {
                echo_count++;
            }
        }
    }

    // All bits sent: wait for the last echo before reporting success.
    if (tx_state == kTxEcho) {
        if (!t->byte_check || echo_count >= tx_len) {
            tx_state = kTxIdle;
            e.flags |= kEvTxDone;
        } else if (++echo_wait > t->echo_timeout) {
            tx_state = kTxIdle;
            e.flags |= kEvTxCollision;
        }
    }

    return e;
}

} // namespace ddbus
