/*
 * lamp.c - lamp output with its protections (see lamp.h).
 *
 * Register sequence copied from src/protection.c, which was verified on the
 * board (stages 0-6: protection armed, both channels, forced COMP2 trip and a
 * real short both cut the output through the break). The differences from
 * protection.c: no bring-up stages, the comparators' and TIM1's clocks are
 * enabled together with USART1 (bus app), faults are retried as the bus
 * protocol asks instead of latching at once, and the timing comes from the
 * bus app's millisecond counter.
 */
#include "lamp.h"

#include "ddhealth/health.h"
#include "gamma22.h"
#include "py32f002b.h"

#define COMP2_FLTCNT     23UL  /* filter (FLTCNT + 1) / 24 MHz = 1.0 us */
#define C23_CHARGE_MS    50U   /* doc: >= 40 ms before the break is routed */
#define FLT_SETTLE_MS    50U   /* ignore FLT while the eFuse ramps (~10 ms) */
#define RETRY_OK_MS      1000U  /* a retry is good after this long without a fault: error cleared */
#define RETRY_CLEAN_MS   60000U /* ... and the retry schedule starts over after this long */
/* eFuse FLT. The TPS26600 pulls FLT low for undervoltage, overvoltage,
 * reverse current and its own overcurrent (datasheet 9.3.5.3), and recovers
 * from all of them by itself. Reverse blocking starts when the input falls
 * 10 mV below the rail and ends only 96 mV above it, so the other drivers' PWM
 * ripple on the bus keeps a lightly loaded driver blocked: a switched-off
 * driver "tripped" as soon as the other lamps were on, and at low brightness
 * any driver at one spot of a cable did. A lamp overcurrent trips the break
 * (COMP2) long before the eFuse limits (2.14 A). FLT matters only in a double
 * fault (break path dead and a lamp short): then the eFuse limits, trips
 * after 4 ms and retries every 540 ms, with FLT low throughout.
 * So: FLT is ignored while both outputs are off. While an output is on, our
 * own pulses drain the rail capacitor and end any reverse blocking within
 * tens of ms even with volts of ripple; FLT continuously low (an edge
 * interrupt on its rising edge restarts the count) for FLT_TRIP_MS is a
 * fault with the retry schedule, which switches the eFuse off for good.
 * Episodes are counted and the longest one is kept, to check the margin. */
#define FLT_TRIP_MS      2000U  /* continuously low with an output on: the eFuse holds the rail off */
#define FLT_EVENT_MS     5U     /* episodes at least this long count as supply events (diagnostics) */

#ifndef LAMP_FLOOR_COLD
#define LAMP_FLOOR_COLD  215UL /* measured on the test lamp (README) */
#endif
#ifndef LAMP_FLOOR_WARM
#define LAMP_FLOOR_WARM  215UL /* not measured yet: same as cold */
#endif
#define FLOOR_SCALE(f)   ((((uint32_t)LAMP_PERIOD - (f)) << 16) / LAMP_PERIOD)

#define PIN(n)           (1UL << (n))
#define PWR_EN_PIN       1U    /* PA1 */
#define FLT_PIN          4U    /* PB4 */
#define GPIOA_LOCK_MASK  (PIN(0) | PIN(3) | PIN(4))           /* PWM1, COMP2 in */
#define GPIOB_LOCK_MASK  (PIN(0) | PIN(1) | PIN(2) | PIN(3))  /* COMP1 in, PWM2, COMP1 out */

#define APBENR2_REQUIRED (RCC_APBENR2_SYSCFGEN | RCC_APBENR2_TIM1EN | RCC_APBENR2_COMP1EN | RCC_APBENR2_COMP2EN)
#define COMP1_CSR_EXPECT (COMP_CSR_EN)
#define COMP2_CSR_EXPECT (COMP_CSR_EN)
#define COMP1_FR_EXPECT  (0UL)
#define COMP2_FR_EXPECT  ((COMP2_FLTCNT << COMP_FR_FLTCNT_Pos) | COMP_FR_FLTEN)
#define CFGR2_EXPECT     (SYSCFG_CFGR2_COMP2_BRK_TIM1)
#define BDTR_EXPECT      (TIM_BDTR_BKE | TIM_BDTR_OSSI | TIM_BDTR_LOCK_3)

enum { CAUSE_BREAK = 1, CAUSE_EFUSE = 2, CAUSE_MOE = 3, CAUSE_INTEGRITY = 4, CAUSE_SELF_TEST = 5, CAUSE_EXTERNAL = 6 };

/* Start-up self-test of the protection thresholds (ADC, reference VDD): each
 * divider must sit at its designed fraction of VDD. A missing, wrong or badly
 * soldered resistor would move the overcurrent limit silently, so the lamp
 * then stays off and the fault latches (0x0A). */
#define LIMIT1A_NUM      560UL    /* PB1: R16 560 / (R15 47k + R16 560) */
#define LIMIT1A_DEN      47560UL
#define ADAPTIVE_NUM     3600UL   /* PA3: R18 3.6k / (R17 100k + R18 3.6k), PB3 released */
#define ADAPTIVE_DEN     103600UL

static const uint32_t k_retry_ms[4] = {1000UL, 10000UL, 30000UL, 60000UL};

volatile lamp_status_t g_lamp;

static uint32_t s_hsi_cal;
static uint32_t s_flt_from;   /* FLT is watched from this ms on */
static uint32_t s_retry_at;   /* next retry */
static uint32_t s_good_at;    /* a retry counts as good from this ms on */
static uint32_t s_clean_at;   /* the retry schedule starts over from this ms on */
static uint8_t  s_pwr;
static uint16_t s_flt_low;    /* ms FLT has been low without going high */
static volatile uint8_t s_flt_rose; /* FLT went high since the last check (EXTI) */

/* EXTI line 4 = PB4 (FLT), rising edge. */
#define EXTI_BASE        0x40021800UL /* PY32F002Bxx.svd */
#define EXTI_RTSR        (*(volatile uint32_t *)(EXTI_BASE + 0x00U))
#define EXTI_PR          (*(volatile uint32_t *)(EXTI_BASE + 0x0CU))
#define EXTI_EXTICR2     (*(volatile uint32_t *)(EXTI_BASE + 0x64U))
#define EXTI_IMR         (*(volatile uint32_t *)(EXTI_BASE + 0x80U))
#define EXTI4_15_IRQn    7U

/* An FLT episode (FLT low with an output on) ended: count it. */
static void flt_episode_end(void)
{
    if (s_flt_low >= FLT_EVENT_MS)
        g_lamp.supply_events++;
    else if (s_flt_low)
        g_lamp.flt_glitches++;
    s_flt_low = 0;
}

void EXTI4_15_IRQHandler(void)
{
    EXTI_PR    = PIN(FLT_PIN); /* write 1 to clear */
    s_flt_rose = 1;
}

static int due(uint32_t now, uint32_t t) { return (int32_t)(now - t) >= 0; }

static void gpio_mode(GPIO_TypeDef *p, unsigned pin, uint32_t mode)
{
    p->MODER = (p->MODER & ~(3UL << (pin * 2U))) | (mode << (pin * 2U));
}

static void gpio_pull(GPIO_TypeDef *p, unsigned pin, uint32_t pull)
{
    p->PUPDR = (p->PUPDR & ~(3UL << (pin * 2U))) | (pull << (pin * 2U));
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

static void pwr_en(int on, uint32_t now)
{
    if (on) {
        GPIOA->BSRR = PIN(PWR_EN_PIN);
        s_flt_from  = now + FLT_SETTLE_MS;
        s_flt_low   = 0;
    } else {
        GPIOA->BRR = PIN(PWR_EN_PIN);
    }
    s_pwr = on ? 1U : 0U;
}

/* Channel 2 runs in PWM mode 2, where CCR3 = 0 means fully on. Writing the
 * channel that is not increasing first keeps cold + warm <= LAMP_SUM_MAX even
 * if an update event lands between the two writes. */
static void write_duty(uint32_t cold, uint32_t warm)
{
    if (warm <= g_lamp.warm) {
        TIM1->CCR3 = LAMP_PERIOD - warm;
        TIM1->CCR1 = cold;
    } else {
        TIM1->CCR1 = cold;
        TIM1->CCR3 = LAMP_PERIOD - warm;
    }
    g_lamp.cold = (uint16_t)cold;
    g_lamp.warm = (uint16_t)warm;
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

static void latch(uint8_t error, uint8_t cause, uint32_t now)
{
    TIM1->BDTR &= ~TIM_BDTR_MOE; /* OSSI = 1: outputs driven to idle (low) */
    pwr_en(0, now);
    g_lamp.state = LAMP_LATCHED;
    g_lamp.error = error;
    g_lamp.cause = cause;
}

/* Outputs off; try again later, or latch after the last retry. */
static void fault(uint8_t cause, uint32_t now)
{
    TIM1->BDTR &= ~TIM_BDTR_MOE;
    pwr_en(0, now);
    g_lamp.breaks++;
    g_lamp.cause = cause;
    if (g_lamp.retries >= 4U) {
        latch(0x01, cause, now); /* overcurrent, latched */
        return;
    }
    g_lamp.state = LAMP_RETRYING;
    g_lamp.error = 0x81;         /* overcurrent, retrying */
    s_retry_at   = now + k_retry_ms[g_lamp.retries];
}

/* MOE on, then the rail. The hardware refuses MOE while COMP2 reports a fault. */
static int arm(uint32_t now)
{
    TIM1->SR = 0;
    TIM1->BDTR |= TIM_BDTR_MOE;
    if (!(TIM1->BDTR & TIM_BDTR_MOE)) return 0;
    pwr_en(1, now);
    return 1;
}

void lamp_init(void (*delay_ms)(uint32_t), uint32_t now)
{
    g_lamp.state   = LAMP_INIT;
    g_lamp.error   = 0;
    g_lamp.retries = 0;
    g_lamp.cause   = 0;
    g_lamp.breaks  = 0;
    g_lamp.flt_glitches = 0;
    g_lamp.supply_events = 0;
    g_lamp.flt_chopped  = 0;
    g_lamp.flt_max_ms   = 0;
    g_lamp.cold    = 0;
    g_lamp.warm    = 0;
    s_hsi_cal      = RCC->ICSCR & RCC_ICSCR_HSI_MASK; /* the bus app loaded the factory trim */

    /* Step 1: rail off, FLT pull-up. */
    RCC->IOPENR |= RCC_IOPENR_GPIOAEN | RCC_IOPENR_GPIOBEN;
    GPIOA->BRR = PIN(PWR_EN_PIN);
    gpio_mode(GPIOA, PWR_EN_PIN, GPIO_MODE_OUTPUT);
    gpio_pull(GPIOB, FLT_PIN, GPIO_PULL_UP);
    gpio_mode(GPIOB, FLT_PIN, GPIO_MODE_INPUT);
    EXTI_EXTICR2 = (EXTI_EXTICR2 & ~3UL) | 1UL; /* line 4 from port B */
    EXTI_RTSR |= PIN(FLT_PIN);                  /* rising edge: FLT released */
    EXTI_PR    = PIN(FLT_PIN);
    EXTI_IMR |= PIN(FLT_PIN);
    NVIC_ISER  = 1UL << EXTI4_15_IRQn;
    s_pwr = 0;

    /* Step 3: comparators: clock (PCLK), COMP2 filter, then enable. */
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

    /* Step 4: COMP1_OUT on PB3 (AF4, open-drain), PWM pins to TIM1, lock. */
    GPIOB->OTYPER |= PIN(3);
    gpio_af(GPIOB, 3, 4);
    gpio_mode(GPIOB, 3, GPIO_MODE_AF);
    gpio_af(GPIOA, 0, 2);
    gpio_mode(GPIOA, 0, GPIO_MODE_AF);
    gpio_af(GPIOB, 2, 3);
    gpio_mode(GPIOB, 2, GPIO_MODE_AF);
    if (!gpio_lock(GPIOA, GPIOA_LOCK_MASK) || !gpio_lock(GPIOB, GPIOB_LOCK_MASK)) {
        latch(0x07, CAUSE_INTEGRITY, now);
        return;
    }

    /* Step 5: let C23 charge, then check the thresholds (see LIMIT1A_NUM). */
    delay_ms(C23_CHARGE_MS);
    now += C23_CHARGE_MS; /* the rail switches on after this: FLT is watched 50 ms after that */
    {
        uint16_t limit_raw = 0, adaptive_raw = 0;
        int ok = ddh_ratio_ok(DDH_ADC_PB1, LIMIT1A_NUM, LIMIT1A_DEN, &limit_raw);
        ok = ddh_ratio_ok(DDH_ADC_PA3, ADAPTIVE_NUM, ADAPTIVE_DEN, &adaptive_raw) && ok;
        g_lamp.selftest_limit    = limit_raw;
        g_lamp.selftest_adaptive = adaptive_raw;
        if (!ok) {
            latch(DDH_ERR_SELF_TEST, CAUSE_SELF_TEST, now);
            return;
        }
    }

    /* Step 6: COMP2 -> TIM1 break. */
    SYSCFG->CFGR2 = CFGR2_EXPECT;

    /* Step 7: TIM1 1250 Hz, channel 1 PWM mode 1 (start of period), channel 2
     * PWM mode 2 (end of period), both 0 %, then the one BDTR write with LOCK 3. */
    TIM1->CR1   = 0;
    TIM1->PSC   = 0;
    TIM1->ARR   = LAMP_PERIOD - 1U;
    TIM1->CCR1  = 0;
    TIM1->CCR3  = LAMP_PERIOD;
    TIM1->CCMR1 = TIM_CCMR_OCM_PWM1 | TIM_CCMR_OCPE;
    TIM1->CCMR2 = TIM_CCMR_OCM_PWM2 | TIM_CCMR_OCPE;
    TIM1->CR2   = 0;
    TIM1->CCER  = 0;
    TIM1->CR1   = TIM_CR1_ARPE;
    TIM1->EGR   = TIM_EGR_UG;
    TIM1->SR    = 0;
    TIM1->CCER  = TIM_CCER_CC1E | TIM_CCER_CC3E;
    TIM1->CR1   = TIM_CR1_ARPE | TIM_CR1_CEN;
    TIM1->BDTR  = BDTR_EXPECT;
    if ((TIM1->BDTR & 0xFF00UL) != BDTR_EXPECT) {
        latch(0x07, CAUSE_INTEGRITY, now);
        return;
    }

    /* Steps 8-9: MOE, then the rail (FETs are at 0 %). */
    if (arm(now)) {
        g_lamp.state = LAMP_ARMED;
    } else {
        g_lamp.retries = 0;
        fault(CAUSE_MOE, now);
    }
}

void lamp_latch(uint8_t error)
{
    latch(error, CAUSE_EXTERNAL, 0);
}

void lamp_set(uint32_t cold, uint32_t warm)
{
    if (cold > LAMP_PERIOD) cold = LAMP_PERIOD;
    if (warm > LAMP_PERIOD) warm = LAMP_PERIOD;
    if (cold + warm > LAMP_SUM_MAX) warm = LAMP_SUM_MAX - cold;
    write_duty(cold, warm);
}

void lamp_supervise(uint32_t now)
{
    if (g_lamp.state == LAMP_LATCHED) return;
    if (!integrity_ok()) {
        latch(0x07, CAUSE_INTEGRITY, now);
        return;
    }
    if (g_lamp.state == LAMP_ARMED) {
        if ((TIM1->SR & TIM_SR_BIF) || !(TIM1->BDTR & TIM_BDTR_MOE)) {
            fault(CAUSE_BREAK, now); /* hardware already cut both gates */
            return;
        }
        int lit = g_lamp.cold != 0U || g_lamp.warm != 0U;
        if (s_pwr && lit && due(now, s_flt_from) && !(GPIOB->IDR & PIN(FLT_PIN))) {
            if (s_flt_rose) { /* it went high in between: that episode is over */
                s_flt_rose = 0;
                if (s_flt_low) g_lamp.flt_chopped++;
                flt_episode_end();
            }
            if (s_flt_low < 0xFFFFU) s_flt_low++;
            if (s_flt_low > g_lamp.flt_max_ms) g_lamp.flt_max_ms = s_flt_low;
            if (s_flt_low >= FLT_TRIP_MS) {
                s_flt_low = 0;
                fault(CAUSE_EFUSE, now);
                return;
            }
        } else {
            flt_episode_end();
            s_flt_rose = 0;
        }
        if (g_lamp.error && due(now, s_good_at)) g_lamp.error = 0;          /* the retry held */
        if (g_lamp.retries && due(now, s_clean_at)) g_lamp.retries = 0;   /* a minute without faults */
    } else if (g_lamp.state == LAMP_RETRYING && due(now, s_retry_at)) {
        g_lamp.retries++;
        if (arm(now)) {
            g_lamp.state = LAMP_ARMED;
            s_good_at    = now + RETRY_OK_MS; /* error (bit 7 off) until then */
            s_clean_at   = now + RETRY_CLEAN_MS;
            g_lamp.error = 0x01;
        } else {
            fault(CAUSE_MOE, now);
        }
    }
}

uint32_t lamp_level_counts(uint32_t level, int channel)
{
    uint32_t floor_counts = channel ? LAMP_FLOOR_WARM : LAMP_FLOOR_COLD;
    uint32_t scale        = channel ? FLOOR_SCALE(LAMP_FLOOR_WARM) : FLOOR_SCALE(LAMP_FLOOR_COLD);
    if (level == 0U) return 0U;
    if (level >= LAMP_LEVELS) return LAMP_PERIOD;
    return floor_counts + (((uint32_t)GAMMA22[level] * scale) >> 16);
}

uint32_t lamp_counts_level(uint32_t counts, int channel)
{
    uint32_t lo = 0, hi = LAMP_LEVELS; /* largest level with counts(level) <= counts */
    while (lo < hi) {
        uint32_t mid = (lo + hi + 1U) >> 1;
        if (lamp_level_counts(mid, channel) <= counts)
            lo = mid;
        else
            hi = mid - 1U;
    }
    return lo;
}
