// Host test of src/contacts.h: make test
#include <stdio.h>

#include "../src/contacts.h"

static int g_fail, g_pass;
#define CHECK(c)                                                       \
    do {                                                               \
        if (c) {                                                       \
            g_pass++;                                                  \
        } else {                                                       \
            g_fail++;                                                  \
            printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c);        \
        }                                                              \
    } while (0)

// Runs the timers from `from` to `to` (exclusive), 1 ms steps; returns the
// number of reported timeouts.
static int run(Contacts& c, uint32_t from, uint32_t to) {
    int n = 0;
    for (uint32_t t = from; t < to; t++) n += c.tick(t);
    return n;
}

int main() {
    Contacts c;

    // Set with a refresh timeout: open after it, reported once, counted.
    c.init();
    c.set(kClose, kUnchanged, 2, 0);
    CHECK(c.closed == kK1);
    CHECK(run(c, 0, 1999) == 0 && c.closed == kK1);
    CHECK(run(c, 1999, 2001) == 1 && c.closed == 0);
    CHECK(c.timeouts == 1);

    // A refresh before the timeout keeps it closed; each contact has its own timer.
    c.init();
    c.set(kClose, kClose, 2, 0);
    run(c, 0, 1500);
    c.set(kUnchanged, kClose, 2, 1500); // refreshes K2 only
    CHECK(run(c, 1500, 2001) == 1 && c.closed == kK2);
    CHECK(run(c, 2001, 3501) == 1 && c.closed == 0);
    CHECK(c.timeouts == 2);

    // Timeout 0 = 60 s; open needs no timer.
    c.init();
    c.set(kClose, kOpen, 0, 100);
    CHECK(run(c, 100, 60099) == 0 && c.closed == kK1);
    CHECK(run(c, 60099, 60101) == 1 && c.closed == 0);

    // Pulse: closed for exactly its length, the other contact unchanged.
    c.init();
    c.set(kUnchanged, kClose, 10, 0);
    c.pulse(0, 300, 0);
    CHECK(c.closed == (kK1 | kK2) && c.activity == kPulse);
    run(c, 0, 300);
    CHECK(c.closed == (kK1 | kK2));
    c.tick(300);
    CHECK(c.closed == kK2 && c.activity == kIdle);

    // A pulse on a held contact ends with it open (no later timeout report).
    c.init();
    c.set(kClose, kOpen, 5, 0);
    c.pulse(0, 100, 10);
    CHECK(run(c, 10, 10000) == 0 && c.closed == 0 && c.timeouts == 0);

    // Sequence: first closes, then the other for the pulse, then first opens.
    c.init();
    c.sequence(1, 500, 200, 300, 0); // K2 first, K1 pulsed
    CHECK(c.closed == kK2 && c.activity == kSequence);
    run(c, 0, 500);
    CHECK(c.closed == kK2);
    c.tick(500);
    CHECK(c.closed == (kK1 | kK2));
    run(c, 501, 700);
    CHECK(c.closed == (kK1 | kK2));
    c.tick(700);
    CHECK(c.closed == kK2);
    run(c, 701, 1000);
    CHECK(c.closed == kK2);
    c.tick(1000);
    CHECK(c.closed == 0 && c.activity == kIdle);

    // Zero-length steps run through at once.
    c.init();
    c.sequence(0, 0, 0, 0, 50);
    c.tick(50);
    CHECK(c.closed == 0 && c.activity == kIdle);

    // A new command replaces a running sequence; all off stops everything.
    c.init();
    c.sequence(0, 1000, 1000, 1000, 0);
    run(c, 0, 1200); // in the pulse: both closed
    CHECK(c.closed == (kK1 | kK2));
    c.pulse(1, 100, 1200);
    CHECK(c.closed == kK2 && c.activity == kPulse);
    c.set(kClose, kUnchanged, 30, 1250); // stops the pulse: K2 opens
    CHECK(c.closed == kK1 && c.activity == kIdle);
    c.all_off();
    CHECK(c.closed == 0);
    CHECK(run(c, 1250, 40000) == 0);

    // Timer wrap-around of the ms clock.
    c.init();
    c.set(kClose, kOpen, 1, 0xFFFFFF00u);
    CHECK(run(c, 0xFFFFFF00u, 0xFFFFFF00u + 999) == 0 && c.closed == kK1);
    CHECK(c.tick(0xFFFFFF00u + 1000) && c.closed == 0);

    printf("%d checks passed, %d failed\n", g_pass, g_fail);
    return g_fail != 0;
}
