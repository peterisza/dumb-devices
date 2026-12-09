// ddbus Port: one bus line = one PHY + one MAC.
//
// A device has one Port, the controller one per bus line, the simulator one
// per simulated node. tick() is the only function the tick ISR calls.
#pragma once

#include "mac.h"
#include "phy.h"

namespace ddbus {

struct PortConfig {
    const Timing* timing; // kDefaultTiming unless experimenting
    uint32_t seed;        // random seed, e.g. from the device ID (never the same on two nodes)
    RxFrame* rx;          // at least 2
    uint8_t  rx_count;
    TxSlot*  tx;          // at least 1
    uint8_t  tx_count;
};

struct Port {
    Phy phy;
    Mac mac;

    void init(const PortConfig& c) {
        phy.init(c.timing);
        mac.init(c.timing, c.seed, c.rx, c.rx_count, c.tx, c.tx_count);
    }

    // Tick ISR: line_high = DATA line level, rx_byte = UART byte or -1,
    // rx_err = framing error. Returns 1 = pull the line low until the next tick.
    bool tick(bool line_high, int rx_byte, bool rx_err) {
        // Fast path for the common tick: the line is high and has been since the
        // last frame ended, no byte arrived, and nothing is being sent, waiting
        // or held. Then only the idle count moves; the full path below would do
        // exactly the same, at several times the cost.
#ifndef DDBUS_NO_FAST_PATH // the simulator builds without it once to check both give the same result
        if (line_high && rx_byte < 0 && !(phy.tx_state | phy.in_frame | phy.stuck) && mac.cur < 0 &&
            !mac.hold && mac.kick == mac.kick_seen) {
            uint16_t i = phy.idle;
            if (i != 0xFFFF) {
                phy.idle = ++i;
                if (i == mac.t->unsol_min) phy.gaps = (uint8_t)(phy.gaps + 1);
            }
            return false;
        }
#endif
        PhyEvent e = phy.tick(line_high, rx_byte, rx_err);
        TxSlot*  s = mac.tick(e, phy.idle, phy.tx_busy());
        if (s) phy.start_tx(s->data, s->len);
        return phy.out_low != 0;
    }

    // False once the bus has been quiet for a while and nothing is queued:
    // the port may stop the tick until the UART receives a byte (then call
    // wake_from_rx()) or a frame is committed.
    bool needs_ticks() const {
        return phy.tx_busy() || phy.in_frame || phy.idle < mac.t->quiet || mac.busy();
    }

    void wake_from_rx() { phy.wake_from_rx(); }

    // Main loop helpers
    uint16_t idle_ticks() const { return phy.idle; }
    // Changes every time the bus has been idle for 30 ms (end of a reply stream),
    // so a main loop that looks late still sees it.
    uint8_t  stream_ends() const { return phy.gaps; }
    uint8_t  line_state() const { return mac.line; }
};

} // namespace ddbus
