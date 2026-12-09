// contacts.h - what the two dry contacts should do, without the hardware.
//
// Commands (README.md): 0x80 set (closed contacts need a refresh within their
// timeout), 0x81 pulse, 0x82 sequence. tick() runs the timers once per call;
// `closed` is what the photorelays must show. Plain struct with init(): the
// PY32 start-up code runs no constructors. Host-tested in test/.
#pragma once
#include <stdint.h>

enum : uint8_t { kK1 = 1, kK2 = 2 };                                    // bits of `closed`
enum : uint8_t { kIdle = 0, kPulse = 1, kSequence = 2 };                 // activity
enum : uint8_t { kOpen = 0, kClose = 1, kUnchanged = 2 };               // 0x80 values
constexpr uint8_t kDefaultTimeoutS = 60;

struct Contacts {
    uint8_t  closed;        // bit 0 = K1, bit 1 = K2: what the outputs show
    uint8_t  held;          // contacts closed by 0x80 (each with its own timeout)
    uint8_t  act;           // contacts closed by the running pulse or sequence
    uint8_t  activity;      // kIdle / kPulse / kSequence
    uint8_t  timeouts;      // refresh timeouts so far (wraps): an event counter for the status
    uint8_t  step;          // sequence: 1 before, 2 pulse, 3 after
    uint8_t  first;         // sequence: the contact closed around the pulse (0 = K1, 1 = K2)
    uint16_t pulse_ms, after_ms;
    uint32_t at;            // end of the current pulse or sequence step
    uint32_t hold_until[2]; // end of each held contact's refresh timeout

    void init() {
        closed = held = act = 0;
        activity = kIdle;
        timeouts = step = first = 0;
        pulse_ms = after_ms = 0;
        at = hold_until[0] = hold_until[1] = 0;
    }

    // 0x80: stops a running pulse or sequence (its contacts open), then sets
    // each contact. Closing (re)starts that contact's timeout; 0 = 60 s.
    void set(uint8_t k1, uint8_t k2, uint8_t timeout_s, uint32_t now) {
        stop();
        uint32_t t = (uint32_t)(timeout_s ? timeout_s : kDefaultTimeoutS) * 1000U;
        const uint8_t v[2] = {k1, k2};
        for (uint8_t i = 0; i < 2; i++) {
            uint8_t bit = (uint8_t)(1U << i);
            if (v[i] == kOpen) {
                held = (uint8_t)(held & ~bit);
            } else if (v[i] == kClose) {
                held          = (uint8_t)(held | bit);
                hold_until[i] = now + t;
            }
        }
        update();
    }

    // 0x81: closes one contact (0 = K1, 1 = K2) for ms, then opens it. The
    // other contact is unchanged. Replaces a running pulse or sequence.
    void pulse(uint8_t contact, uint16_t ms, uint32_t now) {
        if (contact > 1) return;
        stop();
        uint8_t bit = (uint8_t)(1U << contact);
        held        = (uint8_t)(held & ~bit); // ends open
        act         = bit;
        activity    = kPulse;
        at          = now + ms;
        update();
    }

    // 0x82: closes `first` (0 = K1, 1 = K2), waits before_ms, closes the other
    // one for pulse_ms, waits after_ms, opens `first`. Both end open.
    void sequence(uint8_t first_contact, uint16_t before_ms, uint16_t pulse_len, uint16_t after_len, uint32_t now) {
        if (first_contact > 1) return;
        stop();
        held     = 0;
        first    = first_contact;
        pulse_ms = pulse_len;
        after_ms = after_len;
        act      = (uint8_t)(1U << first);
        activity = kSequence;
        step     = 1;
        at       = now + before_ms;
        update();
    }

    // All outputs off (also on a reset or a lost address).
    void all_off() {
        stop();
        held = 0;
        update();
    }

    // Call with the current time (ms) at least once per ms. True when a
    // refresh timeout opened a contact: report it (unsolicited status).
    bool tick(uint32_t now) {
        bool expired = false;
        for (uint8_t i = 0; i < 2; i++) {
            uint8_t bit = (uint8_t)(1U << i);
            if ((held & bit) && due(now, hold_until[i])) {
                held = (uint8_t)(held & ~bit);
                timeouts++;
                expired = true;
            }
        }
        while (activity != kIdle && due(now, at)) { // zero-length steps follow at once
            if (activity == kPulse || step == 3) {
                stop();
            } else if (step == 1) {
                act  = (uint8_t)(kK1 | kK2);
                step = 2;
                at += pulse_ms;
            } else {
                act  = (uint8_t)(1U << first);
                step = 3;
                at += after_ms;
            }
        }
        update();
        return expired;
    }

    void stop() {
        act      = 0;
        activity = kIdle;
        step     = 0;
    }
    void update() { closed = (uint8_t)(held | act); }
    static bool due(uint32_t now, uint32_t t) { return (int32_t)(now - t) >= 0; }
};
