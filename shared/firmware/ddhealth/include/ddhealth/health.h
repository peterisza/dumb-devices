/*
 * ddhealth - board health on the PY32F002B: supply voltage, chip
 * temperature with the overtemperature latch, and analog self-tests.
 *
 * Plain C, no HAL, no libgcc (no divisions by variables, no 64-bit maths),
 * so it links into the -nostdlib bus apps. Uses only the ADC: the internal
 * temperature sensor (channel 8), VREFINT (channel 9, about 1.2 V) and, for
 * the self-tests, external channels (PB1 = 0, PA3 = 1, PA4 = 2, PA6 = 3,
 * PA7 = 4, PB0 = 7). The ADC reference is VDD.
 *
 * Temperature (bus-protocol.md, error codes):
 *   - warning 0x09 "High temperature" at 65 C, cleared below 60 C;
 *   - fault 0x05 "Overtemperature" at 75 C, latched: the product switches
 *     its outputs off. A reset command clears it only below 50 C
 *     (ddh_reset_allowed); a power cycle always does.
 * Supply (VDD, the 5 V rail):
 *   - below 4.5 V: warning 0x03 "Undervoltage", sticky (cleared after 60 s
 *     above the limit);
 *   - above 5.6 V: fault 0x04 "Overvoltage", latched.
 * The chip temperature is the board temperature near the microcontroller
 * plus its small self-heating. Accuracy: factory two-point calibration
 * (30 C and 85 C), a few degrees.
 */
#ifndef DDHEALTH_H
#define DDHEALTH_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#ifndef DDH_TEMP_WARN_C
#define DDH_TEMP_WARN_C        65
#endif
#ifndef DDH_TEMP_WARN_CLEAR_C
#define DDH_TEMP_WARN_CLEAR_C  60
#endif
#ifndef DDH_TEMP_LATCH_C
#define DDH_TEMP_LATCH_C       75
#endif
#ifndef DDH_TEMP_RESET_MAX_C
#define DDH_TEMP_RESET_MAX_C   50
#endif
#ifndef DDH_VDD_LOW_MV
#define DDH_VDD_LOW_MV         4500U
#endif
#ifndef DDH_VDD_HIGH_MV
#define DDH_VDD_HIGH_MV        5600U
#endif
#define DDH_SAMPLE_MS          1000U  /* one temperature and VDD sample per second */
#define DDH_UV_CLEAR_MS        60000U /* sticky undervoltage clears after this long */

#define DDH_ERR_UNDERVOLTAGE   0x03U
#define DDH_ERR_OVERVOLTAGE    0x04U
#define DDH_ERR_OVERTEMP       0x05U
#define DDH_ERR_HIGH_TEMP      0x09U
#define DDH_ERR_SELF_TEST      0x0AU

#define DDH_ADC_PB1            0U
#define DDH_ADC_PA3            1U
#define DDH_ADC_PA4            2U
#define DDH_ADC_PA6            3U
#define DDH_ADC_PA7            4U
#define DDH_ADC_PB0            7U
#define DDH_ADC_TEMP           8U
#define DDH_ADC_VREFINT        9U
#define DDH_ADC_FAIL           0xFFFFU

typedef struct {
    int8_t   temp_c;       /* averaged chip temperature, 0x80 = n/a (status byte) */
    uint16_t vdd_mv;       /* last VDD, 0 = n/a */
    uint8_t  high_temp;    /* warning 0x09 active */
    uint8_t  overtemp;     /* fault 0x05, latched */
    uint8_t  overvoltage;  /* fault 0x04, latched */
    uint8_t  undervoltage; /* warning 0x03, sticky */
    uint32_t uv_clear_at;
    uint32_t next_ms;
    int16_t  hist[4];      /* last four temperature samples, for the average */
    uint8_t  n, i;         /* samples in hist (up to 4), next slot */
    uint8_t  started;      /* first sample taken */
} ddh_monitor_t;

/* ADC clock and calibration. Call once at start-up, before anything else uses the ADC. */
void ddh_init(void);

/* One conversion (239.5 ADC cycles of sampling), 0..4095, DDH_ADC_FAIL on a timeout. */
uint16_t ddh_read(uint8_t channel);

/* VDD in mV from VREFINT (0 = could not measure). */
uint16_t ddh_vdd_mv(void);

/* Chip temperature in C, 0x80 if not available. */
int8_t ddh_temp_c(void);

/* Analog self-test: is the pin on `channel` at num/den of VDD? Takes the median of
 * three readings and allows 10 % or 8 counts, whichever is larger. Returns 1 if it is;
 * the reading goes to *raw if raw is not 0. */
int ddh_ratio_ok(uint8_t channel, uint32_t num, uint32_t den, uint16_t *raw);

/* Call often (every loop is fine): samples once per DDH_SAMPLE_MS. The first call
 * samples at once, so a board that starts hot latches before its outputs come on. */
void ddh_monitor_init(ddh_monitor_t *m);
void ddh_monitor_poll(ddh_monitor_t *m, uint32_t now_ms);

/* The fault code to report (0x05, 0x04 or 0) and the warning code (0x09, 0x03 or 0). */
uint8_t ddh_fault(const ddh_monitor_t *m);
uint8_t ddh_warning(const ddh_monitor_t *m);

/* A reset command may restart the device: not while overtemperature is latched
 * and the chip is still at DDH_TEMP_RESET_MAX_C or above. */
int ddh_reset_allowed(const ddh_monitor_t *m);

#ifdef __cplusplus
}
#endif

#endif
