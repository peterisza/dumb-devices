/*
 * lamp.h - lamp output with its protections, for the bus app (src/bus.cpp).
 *
 * The start-up order and the supervision are the ones verified with
 * src/protection.c (stages 0-6); protection.c stays as the bring-up tool.
 * On top: the overcurrent retry of bus-protocol.md ("Fault handling"): after
 * a break the outputs go off and are tried again after 1 s, 10 s, 30 s and
 * 1 min; a fault still present after the last retry latches until reset. A
 * retry clears the error after 1 s without a new fault; the schedule starts
 * over only after 1 min without one, so a fault that keeps coming back
 * latches instead of blinking. eFuse FLT is ignored while both outputs are
 * off; with an output on, FLT low for 2 s continuously (an edge interrupt
 * restarts the count) is a fault.
 * Settings that cannot be locked are read back every call; a mismatch
 * latches as an internal error.
 */
#ifndef LAMP_H
#define LAMP_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define LAMP_PERIOD   19200U /* TIM1 counts per PWM period (1250 Hz at 24 MHz) */
#define LAMP_LEVELS   1000U  /* gamma table steps: level 0 = off, 1000 = 100 % */

/* Highest cold + warm on-time, counts. The test lamp is rated 7.5 W per
 * channel and 15 W with both on, inside the driver's 18 W rating, so both
 * channels may run at 100 % together (they then overlap in the middle of the
 * period). For a lamp whose single channel can use the whole 18 W, build with
 * -DLAMP_SUM_MAX=19200 (one channel at a time, as in the hardware document). */
#ifndef LAMP_SUM_MAX
#define LAMP_SUM_MAX  (2U * LAMP_PERIOD)
#endif

enum { LAMP_INIT = 0, LAMP_ARMED, LAMP_RETRYING, LAMP_LATCHED };

typedef struct {
    uint8_t  state;      /* LAMP_* */
    uint8_t  error;      /* bus error code: 0, 0x01 overcurrent, 0x07 internal; bit 7 = retrying */
    uint8_t  retries;    /* retries used for the current fault */
    uint8_t  cause;      /* last cause: 1 break (COMP2), 2 eFuse, 3 MOE refused, 4 integrity, 5 self-test, 6 external, 7 current with outputs off */
    uint16_t breaks;     /* faults seen since start */
    uint16_t cold, warm; /* on-time last written, counts */
    /* eFuse FLT episodes with an output on (diagnostics, since start): */
    uint16_t flt_glitches;  /* shorter than 5 ms */
    uint16_t supply_events; /* 5 ms or longer, ended by themselves */
    uint16_t flt_chopped;   /* ended by a rising edge between two 1 ms checks */
    uint16_t flt_max_ms;    /* the longest one, ms (a fault at 2000) */
    uint16_t selftest_limit;    /* start-up ADC reading of PB1 (1 A limit divider) */
    uint16_t selftest_adaptive; /* start-up ADC reading of PA3 (adaptive limit divider) */
    uint8_t  selftest_step;     /* failed start-up self-test: 0 none, 1 thresholds, 2 break chain, 3 eFuse FLT, 4 SENSE zero */
    uint16_t sense_zero;        /* start-up ADC reading of SENSE (PB0) with no current */
    uint16_t sense_off;         /* last SENSE reading with both outputs off */
} lamp_status_t;

extern volatile lamp_status_t g_lamp;

/* Start-up steps 1, 3-9: comparators, the threshold and eFuse self-tests
 * (ddh_init must have run), break routing, TIM1 with LOCK 3, the break chain
 * self-test, pin locks, MOE, then the rail. No self-test switches the rail or
 * an output on. delay_ms must work (the tick is running). Both channels start at 0 %. */
void lamp_init(void (*delay_ms)(uint32_t ms), uint32_t now_ms);

/* Switches the outputs and the rail off for good (until reset) with this bus
 * error code, for faults found outside the lamp code (overtemperature,
 * overvoltage). */
void lamp_latch(uint8_t error);

/* Sets the on-times in counts (cold = channel 1, warm = channel 2). Clamps
 * each to LAMP_PERIOD and cold + warm to LAMP_SUM_MAX (warm gives way). The
 * values are kept while a fault holds the outputs off and come back with a
 * successful retry. */
void lamp_set(uint32_t cold, uint32_t warm);

/* Call often (at least every ms): faults, retries, integrity read-back. */
void lamp_supervise(uint32_t now_ms);

/* Gamma level (0..LAMP_LEVELS) to on-time in counts, above the lamp floor
 * (channel 0 = cold, 1 = warm), and the inverse (highest level not above). */
uint32_t lamp_level_counts(uint32_t level, int channel);
uint32_t lamp_counts_level(uint32_t counts, int channel);

#ifdef __cplusplus
}
#endif

#endif
