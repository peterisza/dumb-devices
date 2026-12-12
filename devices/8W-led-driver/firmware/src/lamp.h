/*
 * lamp.h - the 8 W driver's single output with its protections, for the bus
 * app (src/main.cpp).
 *
 * The same comparator and break set-up as the 18 W driver
 * (devices/18W-led-driver/firmware/src/lamp.c, verified there): COMP1 at
 * about 400 mA (R15 47k / R16 2k, 0.5 ohm shunt R48 || R49) drives PB3 and
 * pulls the adaptive limit (PA3: R17 33k / R18 3.6k, C23 2.2 uF) down from
 * about 0.98 A to about 375 mA; COMP2 compares the shunt (PA4) with that
 * limit and cuts the output through the TIM1 break within microseconds.
 * Behind it, Q1 pulls NRST if the shunt voltage reaches about 0.6 V (a short
 * with the break dead). There is no eFuse; F3 (0.75 A) feeds LED+.
 *
 * On top, the overcurrent retry of bus-protocol.md ("Fault handling"): after
 * a break the output goes off and is tried again after 1 s, 10 s, 30 s and
 * 1 min; a fault still present after the last retry latches until reset. A
 * retry clears the error after 1 s without a new fault; the schedule starts
 * over after 1 min without one. Settings that cannot be locked are read back
 * every call; a mismatch latches as an internal error.
 */
#ifndef LAMP_H
#define LAMP_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define LAMP_PERIOD   19200U /* TIM1 counts per PWM period (1250 Hz at 24 MHz) */
#define LAMP_LEVELS   1000U  /* gamma table steps: level 0 = off, 1000 = 100 % */

enum { LAMP_INIT = 0, LAMP_ARMED, LAMP_RETRYING, LAMP_LATCHED };

typedef struct {
    uint8_t  state;   /* LAMP_* */
    uint8_t  error;   /* bus error code: 0, 0x01 overcurrent, 0x07 internal; bit 7 = retrying */
    uint8_t  retries; /* retries used for the current fault */
    uint8_t  cause;   /* last cause: 1 break (COMP2), 3 MOE refused, 4 integrity, 5 self-test, 6 external, 7 current with the output off */
    uint16_t breaks;  /* faults seen since start */
    uint16_t duty;    /* on-time last written, counts */
    uint16_t selftest_limit;    /* start-up ADC reading of PB1 (400 mA limit divider) */
    uint16_t selftest_adaptive; /* start-up ADC reading of PA3 (adaptive limit divider) */
    uint8_t  selftest_step;     /* failed start-up self-test: 0 none, 1 thresholds, 2 break chain, 4 SENSE zero */
    uint16_t sense_zero;        /* start-up ADC reading of SENSE (PB0) with no current */
    uint16_t sense_off;         /* last SENSE reading with the output off */
} lamp_status_t;

extern volatile lamp_status_t g_lamp;

/* Comparators, the threshold self-test (ddh_init must have run), break
 * routing, TIM1 with LOCK 3, the break chain self-test, pin locks, then MOE.
 * No self-test switches the output on. delay_ms must work (the tick is
 * running). The output starts at 0 %. */
void lamp_init(void (*delay_ms)(uint32_t ms), uint32_t now_ms);

/* Switches the output off for good (until reset) with this bus error code,
 * for faults found outside the lamp code (overtemperature, overvoltage). */
void lamp_latch(uint8_t error);

/* Sets the on-time in counts (clamped to LAMP_PERIOD). Kept while a fault
 * holds the output off; it comes back with a successful retry. */
void lamp_set(uint32_t counts);

/* Call often (at least every ms): faults, retries, integrity read-back. */
void lamp_supervise(uint32_t now_ms);

/* Gamma level (0..LAMP_LEVELS) to on-time in counts, above the lamp floor,
 * and the inverse (highest level not above). */
uint32_t lamp_level_counts(uint32_t level);
uint32_t lamp_counts_level(uint32_t counts);

#ifdef __cplusplus
}
#endif

#endif
