// ddbus PHY: bits on the DATA line (bus-protocol.md, section 3).
//
// Called once per tick from the tick ISR. Sends a frame bit by bit, checks
// every sent bit (collision, short to 24 V), checks echoed bytes, measures
// idle time on the line, ends received frames after the idle time and
// detects a stuck-low line. Knows nothing about frame contents.
#pragma once

#include "config.h"

namespace ddbus {

// Event flags reported by Phy::tick(), several may be set at once.
enum : uint8_t {
    kEvByte        = 0x01, // a byte arrived from the UART (PhyEvent::byte)
    kEvByteError   = 0x02, // ... with a framing error
    kEvFrameEnd    = 0x04, // the bus has been idle for the end-of-frame time
    kEvTxDone      = 0x08, // the frame was sent and every bit and echo matched
    kEvTxCollision = 0x10, // lost the bus: sent 1 but saw 0, or a wrong echo
    kEvTxShort     = 0x20, // sent 0 but saw 1: DATA shorted to 24 V
    kEvStuckLow    = 0x40, // the line has been low for the stuck-low time
    kEvLineOk      = 0x80, // the line is high again after being stuck low
};

struct PhyEvent {
    uint8_t flags;
    uint8_t byte;
};

struct Phy {
    const Timing*  t;
    const uint8_t* tx_data;
    uint8_t  tx_len;
    uint8_t  tx_idx;      // byte being sent
    uint8_t  tx_bit;      // 0 = start, 1-8 = data (LSB first), 9 = stop
    uint8_t  tx_sub;      // tick within the bit
    uint8_t  tx_state;    // kTxIdle / kTxBits / kTxEcho
    uint8_t  echo_count;  // echoed bytes checked so far
    uint8_t  echo_wait;   // ticks waited for the last echo
    uint8_t  out_low;     // 1 = pull the line low
    uint8_t  in_frame;    // activity seen since the last frame end
    uint8_t  stuck;       // line stuck low
    uint16_t idle;        // ticks the line has been high (saturating)
    uint16_t low_run;     // ticks the line has been low (saturating)
    volatile uint8_t gaps; // counts idle periods that reached the reply-stream end (unsol_min, 30 ms)

    void init(const Timing* timing);

    // One tick: line_high = DATA line now (before this tick's output change);
    // rx_byte = byte from the UART or -1; rx_err = framing error.
    PhyEvent tick(bool line_high, int rx_byte, bool rx_err);

    // Starts sending: drives the start bit at once. Only call when idle.
    void start_tx(const uint8_t* data, uint8_t len);

    // The UART woke the port while ticks were stopped: a frame is under way.
    void wake_from_rx() {
        idle     = 0;
        in_frame = 1;
    }

    bool tx_busy() const { return tx_state != 0; }
};

} // namespace ddbus
