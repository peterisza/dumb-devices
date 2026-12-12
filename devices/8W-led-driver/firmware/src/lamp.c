/*
 * lamp.c - the 8 W driver's output with its protections (see lamp.h).
 *
 * Register sequence from the 18 W driver's lamp.c (verified there on the
 * board), reduced to one channel: TIM1 channel 1 on PA0 only, no eFuse, no
 * rail switch. On this board PA1 is the status LED, PB2 is TX_OFF and PB4 is
 * TX_INV, so the lamp code leaves those pins alone and does not lock them.
 */
#include "lamp.h"

#include "ddhealth/health.h"
#include "gamma22.h"
#include "py32f002b.h"

#define COMP2_FLTCNT     23UL   /* filter (FLTCNT + 1) / 24 MHz = 1.0 us */
#define C23_CHARGE_MS    50U    /* adaptive limit settles (C23 2.2 uF, about 7 ms) before the break is routed */
#define RETRY_OK_MS      1000U  /* a retry is good after this long without a fault: error cleared */
#define RETRY_CLEAN_MS   60000U /* ... and the retry schedule starts over after this long */

#ifndef LAMP_FLOOR
#define LAMP_FLOOR       215UL  /* not measured on an 8 W lamp yet: the 18 W test lamp's value */
#endif
#define FLOOR_SCALE      ((((uint32_t)LAMP_PERIOD - LAMP_FLOOR) << 16) / LAMP_PERIOD)

#define PIN(n)           (1UL << (n))
#define SENSE_PIN        0U     /* PB0, also wired to PA4 */

/* Start-up self-tests that never switch the output on:
 * the output stays at 0 % throughout.
 *   - Break chain: PB0 drives the SENSE net high (1.1 mA into R43). Both
 *     comparators must report overcurrent and the TIM1 break must clear MOE.
 *     This finds an open SENSE, ADAPTIVE or limit pin, a comparator input
 *     bridged to a neighbour and a dead break path.
 *   - SENSE zero: the shunt reading with no current, the reference for the
 *     check below.
 * In service, while the output is off: current through the shunt means a FET
 * that conducts without a gate signal (open or floating gate, drain-source
 * short) or an output shorted to ground. This board has no switch in front of
 * the lamp, so the firmware can only latch 0x01 and report it; the lamp
 * supply's fuse and the overtemperature latch stay the protection. */
#define SENSE_ZERO_MAX   40U    /* ADC counts (about 50 mV): SENSE must be near 0 V with no current */
#define OFF_SETTLE_MS    20U    /* output off this long before the shunt is checked */
#define OFF_CHECK_MS     500U   /* one shunt reading per this many ms while off: 3 hits = about 1.5 s */
#define OFF_HITS         3U     /* consecutive readings above the limit before latching */
#define OFF_COUNTS       20U    /* about 50 mA: 2 x 1 Ohm shunt, 5 V ADC reference */
#define GPIOA_LOCK_MASK  (PIN(0) | PIN(3) | PIN(4)) /* PWM, COMP2 inputs (limit, sense) */
#define GPIOB_LOCK_MASK  (PIN(0) | PIN(1) | PIN(3)) /* COMP1 inputs (sense, 400 mA limit), COMP1 out */

#define APBENR2_REQUIRED (RCC_APBENR2_SYSCFGEN | RCC_APBENR2_TIM1EN | RCC_APBENR2_COMP1EN | RCC_APBENR2_COMP2EN)
#define COMP1_CSR_EXPECT (COMP_CSR_EN)
#define COMP2_CSR_EXPECT (COMP_CSR_EN)
#define COMP1_FR_EXPECT  (0UL)
#define COMP2_FR_EXPECT  ((COMP2_FLTCNT << COMP_FR_FLTCNT_Pos) | COMP_FR_FLTEN)
#define CFGR2_EXPECT     (SYSCFG_CFGR2_COMP2_BRK_TIM1)
#define BDTR_EXPECT      (TIM_BDTR_BKE | TIM_BDTR_OSSI | TIM_BDTR_LOCK_3)

enum { CAUSE_BREAK = 1, CAUSE_MOE = 3, CAUSE_INTEGRITY = 4, CAUSE_SELF_TEST = 5, CAUSE_EXTERNAL = 6, CAUSE_OFF_CURRENT = 7 };

/* Start-up self-test of the protection thresholds (ADC, reference VDD): each
 * divider must sit at its designed fraction of VDD. A missing, wrong or badly
 * soldered resistor would move the overcurrent limit silently, so the lamp
 * then stays off and the fault latches (0x0A). */
#define LIMIT400_NUM     2000UL   /* PB1: R16 2k / (R15 47k + R16 2k) */
#define LIMIT400_DEN     49000UL
#define ADAPTIVE_NUM     3600UL   /* PA3: R18 3.6k / (R17 33k + R18 3.6k), PB3 released */
#define ADAPTIVE_DEN     36600UL

static const uint32_t k_retry_ms[4] = {1000UL, 10000UL, 30000UL, 60000UL};

volatile lamp_status_t g_lamp;

static uint32_t s_hsi_cal;
static uint32_t s_retry_at; /* next retry */
static uint32_t s_good_at;  /* a retry counts as good from this ms on */
static uint32_t s_clean_at; /* the retry schedule starts over from this ms on */
static uint32_t s_lit_at;   /* last ms the output was on */
static uint32_t s_off_next; /* next shunt reading while off */
static uint8_t  s_off_hits; /* consecutive readings above the limit */

static int due(uint32_t now, uint32_t t) { return (int32_t)(now - t) >= 0; }

static void gpio_mode(GPIO_TypeDef *p, unsigned pin, uint32_t mode)
{
    p->MODER = (p->MODER & ~(3UL << (pin * 2U))) | (mode << (pin * 2U));
}

static void gpio_af(GPIO_TypeDef *p, unsigned pin, uint32_t af)
{
    p->AFR[0] = (p->AFR[0] & ~(0xFUL << (pin * 4U))) | ((af & 7UL) << (pin * 4U));
}

static int gpio_lock(GPIO_TypeDef *p, uint32_t mask)
{
    p->LCKR = GPIO_LCKR_LCKK | mask;
    p->LCKR = mask;
    p->LCKR = GPIO_LCKR_LCKK | mask;
    (void)p->LCKR;
    return (p->LCKR & (GPIO_LCKR_LCKK | 0xFFFFUL)) == (GPIO_LCKR_LCKK | mask);
}

static int integrity_ok(void)
{
    if ((RCC->ICSCR & RCC_ICSCR_HSI_MASK) != s_hsi_cal) return 0;
    if ((RCC->APBENR2 & APBENR2_REQUIRED) != APBENR2_REQUIRED) return 0;
    if (RCC->CCIPR & (RCC_CCIPR_COMP1SEL | RCC_CCIPR_COMP2SEL)) return 0;
    if ((COMP1->CSR & COMP_CSR_CFG_MASK) != COMP1_CSR_EXPECT) return 0;
    if ((COMP2->CSR & COMP_CSR_CFG_MASK) != COMP2_CSR_EXPECT) return 0;
    if (COMP1->FR != COMP1_FR_EXPECT) return 0;
    if (COMP2->FR != COMP2_FR_EXPECT) return 0;
    if (SYSCFG->CFGR2 != CFGR2_EXPECT) return 0;
    if ((TIM1->BDTR & TIM_BDTR_CFG_MASK) != BDTR_EXPECT) return 0;
    if (!(GPIOA->LCKR & GPIO_LCKR_LCKK)) return 0;
    if (!(GPIOB->LCKR & GPIO_LCKR_LCKK)) return 0;
    return 1;
}

static void latch(uint8_t error, uint8_t cause)
{
    TIM1->BDTR &= ~TIM_BDTR_MOE; /* OSSI = 1: output driven to idle (low) */
    g_lamp.state = LAMP_LATCHED;
    g_lamp.error = error;
    g_lamp.cause = cause;
}

/* Output off; try again later, or latch after the last retry. */
static void fault(uint8_t cause, uint32_t now)
{
    TIM1->BDTR &= ~TIM_BDTR_MOE;
    g_lamp.breaks++;
    g_lamp.cause = cause;
    if (g_lamp.retries >= 4U) {
        latch(0x01, cause); /* overcurrent, latched */
        return;
    }
    g_lamp.state = LAMP_RETRYING;
    g_lamp.error = 0x81; /* overcurrent, retrying */
    s_retry_at   = now + k_retry_ms[g_lamp.retries];
}

/* MOE on. The hardware refuses MOE while COMP2 reports a fault. */
static int arm(void)
{
    TIM1->SR = 0;
    TIM1->BDTR |= TIM_BDTR_MOE;
    return (TIM1->BDTR & TIM_BDTR_MOE) != 0;
}

/* Median of three ADC readings of SENSE (PB0), DDH_ADC_FAIL on a timeout. */
static uint16_t sense_read(void)
{
    uint16_t a = ddh_read(DDH_ADC_PB0), b = ddh_read(DDH_ADC_PB0), c = ddh_read(DDH_ADC_PB0), t;
    if (a > b) { t = a; a = b; b = t; }
    if (b > c) { t = b; b = c; c = t; }
    if (a > b) { t = a; a = b; b = t; }
    return b;
}

/* Break chain self-test (see SENSE_PIN). TIM1 is set up with the break routed
 * and the output at 0 %; the GPIOs are not locked yet. */
static int break_chain_ok(void (*delay_ms)(uint32_t))
{
    int ok;

    TIM1->SR = 0;
    TIM1->BDTR |= TIM_BDTR_MOE;
    if (!(TIM1->BDTR & TIM_BDTR_MOE)) return 0;   /* COMP2 already reports a fault */
    GPIOB->BSRR = PIN(SENSE_PIN);
    gpio_mode(GPIOB, SENSE_PIN, GPIO_MODE_OUTPUT);
    delay_ms(1);
    ok = !(COMP2->CSR & COMP_CSR_OUT) && !(COMP1->CSR & COMP_CSR_OUT) &&
         (TIM1->SR & TIM_SR_BIF) && !(TIM1->BDTR & TIM_BDTR_MOE);
    GPIOB->BRR = PIN(SENSE_PIN);
    gpio_mode(GPIOB, SENSE_PIN, GPIO_MODE_ANALOG);
    TIM1->BDTR &= ~TIM_BDTR_MOE;
    delay_ms(C23_CHARGE_MS); /* COMP1 drained the adaptive limit through R42: let C23 recharge */
    ok = ok && (COMP2->CSR & COMP_CSR_OUT) && (COMP1->CSR & COMP_CSR_OUT);
    TIM1->SR = 0;
    return ok;
}

static void self_test_failed(uint8_t step)
{
    g_lamp.selftest_step = step;
    latch(DDH_ERR_SELF_TEST, CAUSE_SELF_TEST);
}

void lamp_init(void (*delay_ms)(uint32_t), uint32_t now)
{
    g_lamp.state   = LAMP_INIT;
    g_lamp.error   = 0;
    g_lamp.retries = 0;
    g_lamp.cause   = 0;
    g_lamp.breaks  = 0;
    g_lamp.duty    = 0;
    g_lamp.selftest_step = 0;
    g_lamp.sense_zero    = 0;
    g_lamp.sense_off     = 0;
    s_off_hits     = 0;
    s_hsi_cal      = RCC->ICSCR & RCC_ICSCR_HSI_MASK; /* the bus app loaded the factory trim */
    RCC->IOPENR |= RCC_IOPENR_GPIOAEN | RCC_IOPENR_GPIOBEN;

    /* Comparators: clock (PCLK), COMP2 filter, then enable. */
    RCC->APBENR2 |= APBENR2_REQUIRED;
    gpio_mode(GPIOB, 0, GPIO_MODE_ANALOG);
    gpio_mode(GPIOB, 1, GPIO_MODE_ANALOG);
    gpio_mode(GPIOA, 3, GPIO_MODE_ANALOG);
    gpio_mode(GPIOA, 4, GPIO_MODE_ANALOG);
    RCC->CCIPR &= ~(RCC_CCIPR_COMP1SEL | RCC_CCIPR_COMP2SEL);
    COMP1->CSR = 0;
    COMP2->CSR = 0;
    COMP1->FR  = COMP1_FR_EXPECT;
    COMP2->FR  = COMP2_FR_EXPECT;
    COMP1->CSR = COMP1_CSR_EXPECT;
    COMP2->CSR = COMP2_CSR_EXPECT;

    /* COMP1_OUT on PB3 (AF4, open-drain), PWM pin to TIM1. Until TIM1 drives
     * PA0, R14 holds the FET's gate low. The pins are locked after the break
     * chain self-test, which drives PB0. */
    GPIOB->OTYPER |= PIN(3);
    gpio_af(GPIOB, 3, 4);
    gpio_mode(GPIOB, 3, GPIO_MODE_AF);
    gpio_af(GPIOA, 0, 2);
    gpio_mode(GPIOA, 0, GPIO_MODE_AF);

    /* Let C23 charge, check the thresholds, then COMP2 -> TIM1 break. */
    delay_ms(C23_CHARGE_MS);
    now += C23_CHARGE_MS;
    {
        uint16_t limit_raw = 0, adaptive_raw = 0;
        int ok = ddh_ratio_ok(DDH_ADC_PB1, LIMIT400_NUM, LIMIT400_DEN, &limit_raw);
        ok = ddh_ratio_ok(DDH_ADC_PA3, ADAPTIVE_NUM, ADAPTIVE_DEN, &adaptive_raw) && ok;
        g_lamp.selftest_limit    = limit_raw;
        g_lamp.selftest_adaptive = adaptive_raw;
        if (!ok) {
            self_test_failed(1);
            return;
        }
    }
    SYSCFG->CFGR2 = CFGR2_EXPECT;

    /* TIM1 1250 Hz, channel 1 PWM mode 1 at 0 %, then the one BDTR write with LOCK 3. */
    TIM1->CR1   = 0;
    TIM1->PSC   = 0;
    TIM1->ARR   = LAMP_PERIOD - 1U;
    TIM1->CCR1  = 0;
    TIM1->CCMR1 = TIM_CCMR_OCM_PWM1 | TIM_CCMR_OCPE;
    TIM1->CR2   = 0;
    TIM1->CCER  = 0;
    TIM1->CR1   = TIM_CR1_ARPE;
    TIM1->EGR   = TIM_EGR_UG;
    TIM1->SR    = 0;
    TIM1->CCER  = TIM_CCER_CC1E;
    TIM1->CR1   = TIM_CR1_ARPE | TIM_CR1_CEN;
    TIM1->BDTR  = BDTR_EXPECT;
    if ((TIM1->BDTR & 0xFF00UL) != BDTR_EXPECT) {
        latch(0x07, CAUSE_INTEGRITY);
        return;
    }

    /* Break chain and SENSE zero self-tests (see SENSE_PIN), then lock the pins. */
    if (!break_chain_ok(delay_ms)) {
        self_test_failed(2);
        return;
    }
    now += 1U + C23_CHARGE_MS;
    g_lamp.sense_zero = sense_read();
    if (g_lamp.sense_zero > SENSE_ZERO_MAX) {
        self_test_failed(4);
        return;
    }
    if (!gpio_lock(GPIOA, GPIOA_LOCK_MASK) || !gpio_lock(GPIOB, GPIOB_LOCK_MASK)) {
        latch(0x07, CAUSE_INTEGRITY);
        return;
    }

    if (arm()) {
        g_lamp.state = LAMP_ARMED;
    } else {
        g_lamp.retries = 0;
        fault(CAUSE_MOE, now);
    }
}

void lamp_latch(uint8_t error)
{
    latch(error, CAUSE_EXTERNAL);
}

void lamp_set(uint32_t counts)
{
    if (counts > LAMP_PERIOD) counts = LAMP_PERIOD;
    TIM1->CCR1  = counts;
    g_lamp.duty = (uint16_t)counts;
}

void lamp_supervise(uint32_t now)
{
    if (g_lamp.state == LAMP_LATCHED) return;
    if (!integrity_ok()) {
        latch(0x07, CAUSE_INTEGRITY);
        return;
    }
    if (g_lamp.state == LAMP_ARMED) {
        if ((TIM1->SR & TIM_SR_BIF) || !(TIM1->BDTR & TIM_BDTR_MOE)) {
            fault(CAUSE_BREAK, now); /* the hardware already cut the gate */
            return;
        }
        if (g_lamp.duty != 0U) {
            s_lit_at   = now;
            s_off_hits = 0;
        } else if (due(now, s_lit_at + OFF_SETTLE_MS) && due(now, s_off_next)) {
            /* Output off: no current may flow through the shunt (see SENSE_PIN). */
            uint16_t v = sense_read();
            s_off_next = now + OFF_CHECK_MS;
            g_lamp.sense_off = v;
            if (v != DDH_ADC_FAIL && v > g_lamp.sense_zero + OFF_COUNTS) {
                if (++s_off_hits >= OFF_HITS) {
                    latch(0x01, CAUSE_OFF_CURRENT);
                    return;
                }
            } else {
                s_off_hits = 0;
            }
        }
        if (g_lamp.error && due(now, s_good_at)) g_lamp.error = 0;        /* the retry held */
        if (g_lamp.retries && due(now, s_clean_at)) g_lamp.retries = 0; /* a minute without faults */
    } else if (g_lamp.state == LAMP_RETRYING && due(now, s_retry_at)) {
        g_lamp.retries++;
        if (arm()) {
            g_lamp.state = LAMP_ARMED;
            s_good_at    = now + RETRY_OK_MS; /* error (bit 7 off) until then */
            s_clean_at   = now + RETRY_CLEAN_MS;
            g_lamp.error = 0x01;
        } else {
            fault(CAUSE_MOE, now);
        }
    }
}

uint32_t lamp_level_counts(uint32_t level)
{
    if (level == 0U) return 0U;
    if (level >= LAMP_LEVELS) return LAMP_PERIOD;
    return LAMP_FLOOR + (((uint32_t)GAMMA22[level] * FLOOR_SCALE) >> 16);
}

uint32_t lamp_counts_level(uint32_t counts)
{
    uint32_t lo = 0, hi = LAMP_LEVELS; /* largest level with counts(level) <= counts */
    while (lo < hi) {
        uint32_t mid = (lo + hi + 1U) >> 1;
        if (lamp_level_counts(mid) <= counts)
            lo = mid;
        else
            hi = mid - 1U;
    }
    return lo;
}
