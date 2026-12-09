// ddbus: common constants, timing parameters and small helpers.
//
// Plain C++: no heap, no standard library, no virtual functions, no templates,
// no static mutable data. See DESIGN.md.
#pragma once

#include <stddef.h>
#include <stdint.h>

#ifndef DDBUS_TICKS_PER_BIT
#define DDBUS_TICKS_PER_BIT 2
#endif

// Marks the functions the tick interrupt runs (PHY and MAC). Empty by default;
// a port can place them in RAM, e.g. on a core that runs slowly from flash:
//   -D'DDBUS_TICK_CODE=__attribute__((section(".data.ddbus_tick")))'
#ifndef DDBUS_TICK_CODE
#define DDBUS_TICK_CODE
#endif

namespace ddbus {

constexpr uint8_t  kMaxFrame    = 64;                  // bytes, whole frame
constexpr uint8_t  kTicksPerBit = DDBUS_TICKS_PER_BIT; // 1 or 2
constexpr uint32_t kBaud        = 10000;
constexpr uint32_t kTickHz      = kBaud * kTicksPerBit;
constexpr uint32_t kTicksPerMs  = kTickHz / 1000;

static_assert(kTicksPerBit == 1 || kTicksPerBit == 2, "DDBUS_TICKS_PER_BIT must be 1 or 2");

// Milliseconds to ticks.
constexpr uint32_t ms(uint32_t v) { return v * kTicksPerMs; }

// Access class of a frame (bus-protocol.md, section 3).
enum Access : uint8_t {
    kAccessController  = 0, // 3 ms idle, no random part
    kAccessReply       = 1, // 6 ms + 0-16 ms, after a collision 0-20 ms
    kAccessUnsolicited = 2, // 30 ms + 0-16 ms, quick retries, then doubling
    kAccessLegacy      = 3, // controller, legacy lighting frame: 6 ms idle before and after
};

// Legacy lighting frames (bus-protocol.md, section 12): controller only.
#ifndef DDBUS_LEGACY
#define DDBUS_LEGACY 0
#endif

// All timing parameters, in ticks. kDefaultTiming holds the values of the
// spec; the simulator passes its own copies to sweep them.
struct Timing {
    uint16_t eof;                 // receiver: idle this long ends a frame (2 ms)
    uint16_t ctrl_min;            // controller: minimum idle before sending (3 ms)
    uint16_t reply_min;           // 6 ms
    uint16_t reply_rand;          // 16 ms
    uint16_t reply_retry_rand;    // 20 ms, after a collision
    uint16_t unsol_min;           // 30 ms
    uint16_t unsol_rand;          // 16 ms
    uint8_t  unsol_quick_retries; // retries with the base range before doubling (5)
    uint8_t  unsol_max_doublings; // 16 ms << 5 = 512 ms
    uint8_t  max_attempts;        // collision attempts per frame (10)
    uint8_t  echo_timeout;        // ticks to wait for the last echo byte after the stop bit
    uint16_t stuck_low;           // line low this long = stuck low (10 ms)
    uint16_t quiet;               // idle this long with nothing to do: ticks may stop (60 ms).
                                  // Must exceed every idle time a layer waits for (30 ms ack
                                  // window, 50 ms controller yield gap), since idle stops counting
                                  // while the ticks are stopped.
    uint32_t short_retry[4];      // after a short to 24 V: 1 s, 10 s, 30 s, then 60 s repeating
    uint8_t  byte_check;          // 1 = compare echoed bytes with sent bytes
    uint8_t  keep_random;         // 1 = keep the drawn random wait after deferring, 0 = redraw
    uint16_t legacy_gap;          // idle before and after a legacy frame (6 ms). The lights
                                  // end a frame after 3-4 ms without a byte, counted from the
                                  // last byte, which can end 0.9 ms after the last edge.
};

extern const Timing kDefaultTiming;

// Compiler barrier for publishing data between the tick ISR and the main loop
// (single core: ordering of compiler-generated accesses is all that matters).
inline void barrier() { __asm__ volatile("" ::: "memory"); }

// xorshift32. The state lives in the caller's object.
inline uint32_t rng_next(uint32_t& s) {
    uint32_t x = s;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    s = x;
    return x;
}

// Uniform-ish value in [0, range], without division.
inline uint32_t rng_range(uint32_t& s, uint32_t range) {
    return ((rng_next(s) >> 16) * (range + 1)) >> 16;
}

} // namespace ddbus
