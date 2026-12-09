// ddbus MAC: who may send when (bus-protocol.md, section 3).
//
// Runs in the tick ISR after the PHY. Collects received bytes into frames,
// picks the next frame to send, waits for the idle time of its access class
// (plus the random part), handles collisions and the retry schedule after a
// short to 24 V. Does not look inside frames.
//
// Main loop side: builds frames in TX slots and reads received frames. Each
// shared field has exactly one writer (see the comments).
#pragma once

#include "config.h"
#include "phy.h"

namespace ddbus {

// RX frame flags
enum : uint8_t {
    kRxFramingError = 0x01, // a byte had a framing error
    kRxTooLong      = 0x02, // more than kMaxFrame bytes arrived
};

struct RxFrame {
    uint8_t len;
    uint8_t flags;
    uint8_t data[kMaxFrame];
};

// TX slot states
enum : uint8_t {
    kTxFree    = 0, // main loop may fill it
    kTxReady   = 1, // committed, waiting for the bus (main -> ISR)
    kTxSending = 2, // on the bus
    kTxDone    = 3, // sent (ISR -> main)
    kTxFailed  = 4, // gave up after max_attempts collisions (ISR -> main)
};

struct TxSlot {
    volatile uint8_t state;
    volatile uint8_t cancel; // main sets 1 to withdraw a ready slot
    uint8_t access;          // Access
    uint8_t tag;             // free for the caller
    uint8_t len;
    uint8_t attempts;        // collisions so far
    uint8_t order;           // commit order
    uint8_t data[kMaxFrame];
};

// Line state
enum : uint8_t { kLineOk = 0, kLineShorted = 1, kLineStuckLow = 2 };

struct MacStats {
    uint16_t tx_ok;
    uint16_t tx_failed;
    uint16_t collisions;
    uint16_t rx_frames;
    uint16_t rx_overruns;
    uint16_t own_frames; // own echoes, not delivered
    uint16_t short_suspects; // first short sightings, retried at once (noise or a real short)
};

struct Mac {
    const Timing* t;
    RxFrame* rx;
    TxSlot*  tx;
    uint8_t  rx_count;
    uint8_t  tx_count;
    volatile uint8_t rx_w; // ISR: slot being filled
    volatile uint8_t rx_r; // main: oldest unread slot
    uint8_t  order_next;   // main
    int8_t   cur;          // ISR: slot being waited for or sent, -1 = none
    uint8_t  own_ok;       // ISR: own frame sent fine in the current frame
    uint8_t  short_step;   // ISR: position in the short retry schedule
    uint8_t  short_suspect; // ISR: the last attempt saw a short; one more confirms it
#if DDBUS_LEGACY
    uint8_t  legacy_after;  // ISR: the last own frame was a legacy frame: wait legacy_gap
#endif
    volatile uint8_t line; // ISR: kLineOk / kLineShorted / kLineStuckLow
    volatile uint8_t kick; // main: incremented on every commit or cancel
    uint8_t  kick_seen;    // ISR: last kick handled
    uint16_t wait;         // ISR: idle ticks required before sending cur
    uint32_t hold;         // ISR: ticks before the next attempt after a short
    uint32_t rng;
    volatile uint16_t short_count; // ISR: shorts to 24 V detected
    volatile uint16_t stuck_count; // ISR: stuck-low periods detected
    MacStats stats;

    void init(const Timing* timing, uint32_t seed, RxFrame* rx_slots, uint8_t rx_n,
              TxSlot* tx_slots, uint8_t tx_n);

    // ISR side. Returns the slot to start sending now, or 0.
    TxSlot* tick(PhyEvent e, uint16_t idle, bool phy_busy);

    bool busy() const; // something queued, being sent, or a fault state to watch

    // Main loop side
    TxSlot* tx_free_slot();
    void    tx_commit(TxSlot* s, uint8_t len, uint8_t access, uint8_t tag);
    void    tx_release(TxSlot* s) { s->state = kTxFree; }
    void    tx_cancel(TxSlot* s) {
        s->cancel = 1;
        barrier();
        kick = (uint8_t)(kick + 1); // volatile: no ++ (deprecated in C++20)
    }
    const RxFrame* rx_peek() const;
    void    rx_release();

    // internal (public for tests)
    void     draw_wait();
    void     pick();
    void     events(PhyEvent e);
};

} // namespace ddbus
