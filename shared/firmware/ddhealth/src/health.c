/*
 * health.c - see include/ddhealth/health.h.
 *
 * Register sequence as in Puya's PY32F002B HAL (py32f002b_hal_adc.c, used by
 * devices/24V-ac-valve-driver/firmware): ADC clock PCLK/2, 12 bit, sampling
 * 239.5 cycles, ADCAL with the ADC disabled; per conversion: one channel in
 * CHSELR, internal path (TSEN / VREFEN) on with a settling delay, ADEN,
 * ADSTART, wait for EOC, read DR, then stop and disable again. Temperature
 * from the factory calibration words TS_CAL1 (30 C) and TS_CAL2 (85 C),
 * taken at VDD = 3.3 V, as in that firmware's board.hpp.
 */
#include "ddhealth/health.h"

#define REG(a)        (*(volatile uint32_t *)(a))
#define RCC_APBENR2   REG(0x40021040UL)
#define ADC_ISR       REG(0x40012400UL)
#define ADC_CR        REG(0x40012408UL)
#define ADC_CFGR1     REG(0x4001240CUL)
#define ADC_CFGR2     REG(0x40012410UL)
#define ADC_SMPR      REG(0x40012414UL)
#define ADC_CHSELR    REG(0x40012428UL)
#define ADC_DR        REG(0x40012440UL)
#define ADC_CCR       REG(0x40012708UL)

#define RCC_ADCEN     (1UL << 20)
#define CR_ADEN       (1UL << 0)
#define CR_ADDIS      (1UL << 1)
#define CR_ADSTART    (1UL << 2)
#define CR_ADSTP      (1UL << 4)
#define CR_ADCAL      (1UL << 31)
#define ISR_EOC       (1UL << 2)
#define ISR_EOS       (1UL << 3)
#define ISR_OVR       (1UL << 4)
#define CFGR2_CKMODE  (0xFUL << 28)
#define CKMODE_PCLK_2 (1UL << 28)
#define SMPR_239_5    (7UL)
#define CCR_VREFEN    (1UL << 22)
#define CCR_TSEN      (1UL << 23)

#define TS_CAL1       (*(volatile const uint16_t *)0x1FFF0114UL) /* 30 C at 3.3 V */
#define TS_CAL2       (*(volatile const uint16_t *)0x1FFF0118UL) /* 85 C at 3.3 V */
#define VREFINT_MV    1200U
#define TIMEOUT       20000U /* polling loops; one conversion takes about 25 us */

/* The Cortex-M0+ has no divide instruction and the apps link without libgcc. */
static uint32_t udiv(uint32_t n, uint32_t d)
{
    uint32_t q = 0, r = 0;
    if (d == 0U) return 0xFFFFFFFFUL;
    for (int i = 31; i >= 0; i--) {
        r = (r << 1) | ((n >> i) & 1U);
        if (r >= d) {
            r -= d;
            q |= 1UL << i;
        }
    }
    return q;
}

/* Signed division, rounded to the nearest integer. */
static int32_t sdiv_round(int32_t n, int32_t d)
{
    int neg = (n < 0) != (d < 0);
    uint32_t un = (uint32_t)(n < 0 ? -n : n);
    uint32_t ud = (uint32_t)(d < 0 ? -d : d);
    uint32_t q = udiv(un + (ud >> 1), ud);
    return neg ? -(int32_t)q : (int32_t)q;
}

static void spin(uint32_t n)
{
    while (n--) __asm volatile("nop");
}

static void adc_stop(void)
{
    uint32_t t;
    if (ADC_CR & CR_ADSTART) {
        ADC_CR |= CR_ADSTP;
        for (t = 0; (ADC_CR & CR_ADSTART) && t < TIMEOUT; t++) {}
    }
    if (ADC_CR & CR_ADEN) {
        ADC_CR |= CR_ADDIS;
        for (t = 0; (ADC_CR & CR_ADEN) && t < TIMEOUT; t++) {}
    }
}

void ddh_init(void)
{
    uint32_t t;
    RCC_APBENR2 |= RCC_ADCEN;
    adc_stop();
    ADC_CFGR1  = 0;                                          /* 12 bit, right aligned, single, software start */
    ADC_CFGR2  = (ADC_CFGR2 & ~CFGR2_CKMODE) | CKMODE_PCLK_2; /* 12 MHz */
    ADC_SMPR   = SMPR_239_5;
    ADC_CHSELR = 0;
    ADC_CCR   &= ~(CCR_TSEN | CCR_VREFEN);
    ADC_CR    |= CR_ADCAL;
    for (t = 0; (ADC_CR & CR_ADCAL) && t < TIMEOUT; t++) {}
}

uint16_t ddh_read(uint8_t channel)
{
    uint32_t t, v = DDH_ADC_FAIL;
    int internal = channel == DDH_ADC_TEMP || channel == DDH_ADC_VREFINT;

    adc_stop();
    ADC_CHSELR = 1UL << channel;
    if (internal) {
        ADC_CCR |= channel == DDH_ADC_TEMP ? CCR_TSEN : CCR_VREFEN;
        spin(600); /* sensor and reference settling, about 50 us at 24 MHz */
    }
    ADC_CR |= CR_ADEN;
    spin(40);
    ADC_ISR = ISR_EOC | ISR_EOS | ISR_OVR; /* write 1 to clear */
    ADC_CR |= CR_ADSTART;
    for (t = 0; !(ADC_ISR & ISR_EOC) && t < TIMEOUT; t++) {}
    if (ADC_ISR & ISR_EOC) v = ADC_DR & 0x0FFFU;
    adc_stop();
    if (internal) ADC_CCR &= ~(CCR_TSEN | CCR_VREFEN);
    return (uint16_t)v;
}

uint16_t ddh_vdd_mv(void)
{
    uint16_t raw = ddh_read(DDH_ADC_VREFINT);
    if (raw == DDH_ADC_FAIL || raw < 200U) return 0; /* below 200 counts VDD would be over 24 V: not a real reading */
    return (uint16_t)udiv(VREFINT_MV * 4095U, raw);
}

int8_t ddh_temp_c(void)
{
    uint16_t cal1 = TS_CAL1, cal2 = TS_CAL2;
    if (cal1 == 0U || cal2 == 0U || cal1 == 0xFFFFU || cal2 == 0xFFFFU || cal1 == cal2) return (int8_t)0x80;
    uint16_t vdd = ddh_vdd_mv();
    uint16_t ts  = ddh_read(DDH_ADC_TEMP);
    if (vdd == 0U || ts == DDH_ADC_FAIL) return (int8_t)0x80;
    int32_t ts33 = (int32_t)udiv((uint32_t)ts * vdd, 3300U); /* as if measured at 3.3 V */
    int32_t t    = 30 + sdiv_round((ts33 - (int32_t)cal1) * 55, (int32_t)cal2 - (int32_t)cal1);
    if (t < -127) t = -127;
    if (t > 127) t = 127;
    return (int8_t)t;
}

int ddh_ratio_ok(uint8_t channel, uint32_t num, uint32_t den, uint16_t *raw)
{
    uint16_t a = ddh_read(channel), b = ddh_read(channel), c = ddh_read(channel), med;
    if (a > b) { uint16_t x = a; a = b; b = x; }
    if (b > c) { uint16_t x = b; b = c; c = x; }
    if (a > b) { uint16_t x = a; a = b; b = x; }
    med = b;
    if (raw) *raw = med;
    if (med == DDH_ADC_FAIL) return 0;
    uint32_t expect = udiv(num * 4095U, den);
    uint32_t tol    = udiv(expect, 10U);
    if (tol < 8U) tol = 8U;
    uint32_t diff = med > expect ? med - expect : expect - med;
    return diff <= tol;
}

void ddh_monitor_init(ddh_monitor_t *m)
{
    m->temp_c       = (int8_t)0x80;
    m->vdd_mv       = 0;
    m->high_temp    = 0;
    m->overtemp     = 0;
    m->overvoltage  = 0;
    m->undervoltage = 0;
    m->uv_clear_at  = 0;
    m->n            = 0;
    m->i            = 0;
    m->next_ms      = 0;
    m->started      = 0;
    for (int k = 0; k < 4; k++) m->hist[k] = 0;
}

void ddh_monitor_poll(ddh_monitor_t *m, uint32_t now)
{
    if (m->started && (int32_t)(now - m->next_ms) < 0) return;
    m->started = 1;
    m->next_ms = now + DDH_SAMPLE_MS;

    uint16_t vdd = ddh_vdd_mv();
    m->vdd_mv = vdd;
    if (vdd) {
        if (vdd > DDH_VDD_HIGH_MV) m->overvoltage = 1;
        if (vdd < DDH_VDD_LOW_MV) {
            m->undervoltage = 1;
            m->uv_clear_at  = now + DDH_UV_CLEAR_MS;
        } else if (m->undervoltage && (int32_t)(now - m->uv_clear_at) >= 0) {
            m->undervoltage = 0;
        }
    }

    int8_t t = ddh_temp_c();
    if (t == (int8_t)0x80) return;
    m->hist[m->i] = t;
    m->i = (uint8_t)((m->i + 1U) & 3U);
    if (m->n < 4U) m->n++;
    int32_t sum = 0;
    for (uint8_t k = 0; k < m->n; k++) sum += m->hist[k];
    int32_t avg = sdiv_round(sum, (int32_t)m->n);
    m->temp_c = (int8_t)avg;

    if (avg >= DDH_TEMP_WARN_C) m->high_temp = 1;
    else if (avg < DDH_TEMP_WARN_CLEAR_C) m->high_temp = 0;
    if (avg >= DDH_TEMP_LATCH_C) m->overtemp = 1; /* latched: only a restart clears it */
}

uint8_t ddh_fault(const ddh_monitor_t *m)
{
    if (m->overtemp) return DDH_ERR_OVERTEMP;
    if (m->overvoltage) return DDH_ERR_OVERVOLTAGE;
    return 0;
}

uint8_t ddh_warning(const ddh_monitor_t *m)
{
    if (m->high_temp) return DDH_ERR_HIGH_TEMP;
    if (m->undervoltage) return DDH_ERR_UNDERVOLTAGE;
    return 0;
}

int ddh_reset_allowed(const ddh_monitor_t *m)
{
    if (!m->overtemp) return 1;
    return m->temp_c != (int8_t)0x80 && m->temp_c < DDH_TEMP_RESET_MAX_C;
}
