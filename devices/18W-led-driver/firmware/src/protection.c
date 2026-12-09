/*
 * protection.c - Protection set-up firmware for the 18 W LED driver
 *                (devices/18W-led-driver, U8 = PY32F002B).
 *
 * Follows "Firmware requirements -> Start-up order" in
 * hardware-documentation.pdf, with these deliberate differences:
 *
 *   - Step 2 (LSE start + HSI trim loop) is skipped for this bench build.
 *     Instead the chip's factory 24 MHz HSI calibration (0x1FFF0100) is
 *     copied into RCC_ICSCR first thing, as RM 8.6.2 requires: the power-on
 *     trim is a generic default that ran this board ~12 % fast (26.9 MHz,
 *     PWM 1.4 kHz). HSIDIV resets to /1, so SYSCLK = PCLK = 24 MHz.
 *   - The comparator clock is PCLK, not LSC. The doc asks for LSC and for a
 *     ~1 us COMP2 filter, but the filter is clocked by that same clock and
 *     LSC is ~32 kHz (>= 30 us per count). PCLK = 24 MHz with FLTCNT = 23
 *     gives the documented ~1 us. RM 8.6.16 also requires the clock to be
 *     chosen before FLTEN, so the order is clock -> filter -> enable.
 *   - TIM1 channel modes are set before the first TIM1_BDTR write, because
 *     LOCK level 3 freezes OCxM / OCxPE / CCxP / OISx (RM 15.4.18).
 *   - Option bytes are not programmed, and the IWDG is off unless built with
 *     USE_IWDG=1 (this part has no IWDG debug-freeze, so a running watchdog
 *     resets the chip whenever the debugger holds it halted). The step-10
 *     read-back still runs every loop and forces the safe state on mismatch.
 *
 * BRINGUP_STAGE (set with `make STAGE=n`):
 *   0  protection armed, both channels 0 %, PWR_EN low: lamp rail stays OFF
 *   1  as 0, then PWR_EN high: rail on, both FETs off (lamp stays dark)
 *   2  as 1, but channel 1 (PA0) at 100 % duty before PWR_EN rises
 *   3  as 2, but channel 1 at CH1_DUTY_PCT % and channel 2 at CH2_DUTY_PCT %
 *      (`make STAGE=3 DUTY1=n DUTY2=m`, n + m <= 100), 1250 Hz
 *   4  fade demo, repeating every 4 s: 1 s gamma-2.2 fade in to warm white,
 *      1 s cross-fade warm -> cold (linear mix, total light constant), 1 s
 *      gamma fade out, 1 s off. Starts with both channels at 0 %. The fades
 *      run from the lamp's floor (LAMP_FLOOR_*, measured 215 counts) to
 *      100 %; level 0 is truly off.
 *   5  live duty from the debugger: g_duty_cmd = (warm << 16) | cold, in
 *      counts (19200 = 100 %). Starts at cold = 240 counts (1.25 %), warm 0.
 *      Invalid requests are reverted and counted in g_duty_rejected.
 *   6  low-range fade: each channel fades from off up to CH1_DUTY_PCT /
 *      CH2_DUTY_PCT in 1 s and back down in 1 s, repeating, on the same
 *      gamma-2.2 + floor-offset curve as stage 4 (`make STAGE=6 DUTY1=10`:
 *      cold white 0 % <-> 10 %).
 *
 * PWM layout (doc: only one channel conducts at a time): channel 1 (PA0,
 * TIM1_CH1) uses PWM mode 1 and is on at the START of each period; channel 2
 * (PB2, TIM1_CH3) uses PWM mode 2 and is on at the END of the period. With
 * dA + dB <= 100 % they never overlap and the two pulses join across the
 * period boundary. LOCK level 3 freezes these modes at start-up.
 * Default is 0. Nothing is energised in the default build.
 *
 * Pins used (all others are left at their reset state, analog):
 *   PA0 PWM1      TIM1_CH1, AF2           PB0 SENSE      COMP1 -, analog
 *   PA1 PWR_EN    output, eFuse SHDN      PB1 1A_LIMIT   COMP1 +, analog
 *   PA3 ADAPTIVE  COMP2 +, analog         PB2 PWM2       TIM1_CH3, AF3
 *   PA4 SENSE     COMP2 -, analog         PB3 OVER_1A_N  COMP1_OUT, AF4 open-drain
 *                                         PB4 EFUSE_FLT  input, pull-up
 *                                         PB5 LED        output (status)
 *   Not touched: PA2/PB6 (SWD), PA5/PA6/PA7 (bus), PB7/PC1 (crystal), PC0.
 *
 * Status LED (LED4): solid = initialising or fault, 1 Hz blink = armed and
 * healthy, 5 Hz blink = TIM1 break tripped. Details are in g_status, which
 * a debugger can read (see README).
 */
#include "py32f002b.h"
#include "gamma22.h"

#ifndef BRINGUP_STAGE
#define BRINGUP_STAGE 0
#endif
#ifndef USE_IWDG
#define USE_IWDG 0
#endif
#ifndef CH1_DUTY_PCT
#define CH1_DUTY_PCT 10
#endif
#ifndef CH2_DUTY_PCT
#define CH2_DUTY_PCT 0
#endif
#if BRINGUP_STAGE < 0 || BRINGUP_STAGE > 6
#error "BRINGUP_STAGE must be 0..6"
#endif
#if CH1_DUTY_PCT < 0 || CH1_DUTY_PCT > 100
#error "CH1_DUTY_PCT must be 0..100"
#endif
#if CH2_DUTY_PCT < 0 || CH2_DUTY_PCT > 100
#error "CH2_DUTY_PCT must be 0..100"
#endif
#if CH1_DUTY_PCT + CH2_DUTY_PCT > 100
#error "CH1_DUTY_PCT + CH2_DUTY_PCT must be <= 100 (channels must not overlap)"
#endif

#define SYSCLK_HZ       24000000UL
#define PWM_HZ          1250UL
#define TIM1_ARR_VAL    ((SYSCLK_HZ / PWM_HZ) - 1UL)   /* 19199 */
#define PWM_PERIOD      (TIM1_ARR_VAL + 1UL)           /* 19200 counts */
#define DUTY_FULL       PWM_PERIOD                     /* on for the whole period */
#define DUTY_CH1_PWM    ((PWM_PERIOD * CH1_DUTY_PCT) / 100UL)  /* stage 3, counts */
#define DUTY_CH2_PWM    ((PWM_PERIOD * CH2_DUTY_PCT) / 100UL)  /* stage 3, counts */

/* Stage 4 fade demo. One table step per ms, so each fade is 1000 ms. */
#define FADE_MS         GAMMA22_STEPS
/* Cross-fade split without a runtime divide (Cortex-M0+ has none):
 * counts = (ms * MIX_SCALE) >> 16 with MIX_SCALE = ceil(19200/1000 * 65536),
 * giving 0 at 0 ms, 9600 at 500 ms and 19200 at 1000 ms. */
#define MIX_SCALE       1258292UL
_Static_assert(((FADE_MS * MIX_SCALE) >> 16) == PWM_PERIOD, "MIX_SCALE end point");
_Static_assert(((500UL * MIX_SCALE) >> 16) == PWM_PERIOD / 2UL, "MIX_SCALE mid point");

/* Lamp floor: the on-time below which the lamp gives no light. Measured on
 * the cold channel with stage 5 in a dark room: 210 counts off, 220 barely
 * visible. The warm channel is not measured yet and uses the same value. */
#ifndef LAMP_FLOOR_COLD
#define LAMP_FLOOR_COLD 215UL
#endif
#ifndef LAMP_FLOOR_WARM
#define LAMP_FLOOR_WARM 215UL
#endif
_Static_assert(LAMP_FLOOR_COLD < PWM_PERIOD / 4UL, "cold floor implausibly high");
_Static_assert(LAMP_FLOOR_WARM < PWM_PERIOD / 4UL, "warm floor implausibly high");
/* (PWM_PERIOD - floor) / PWM_PERIOD in Q16, computed by the compiler. */
#define FLOOR_SCALE(f)  (((PWM_PERIOD - (f)) << 16) / PWM_PERIOD)

/* COMP2 filter: response (FLTCNT + 1) / PCLK = 24 / 24 MHz = 1.0 us. */
#define COMP2_FLTCNT    23UL

#define C23_CHARGE_MS   50U   /* doc: >= 40 ms (5 tau) before the break is routed */
#define FLT_SETTLE_MS   50U   /* ignore FLT while the eFuse ramps (~10 ms) */

#define PIN(n)          (1UL << (n))
#define PWR_EN_PIN      1U    /* PA1 */
#define LED_PIN         5U    /* PB5 */
#define FLT_PIN         4U    /* PB4 */

#define GPIOA_LOCK_MASK (PIN(0) | PIN(3) | PIN(4))           /* PWM1, COMP2 in */
#define GPIOB_LOCK_MASK (PIN(0) | PIN(1) | PIN(2) | PIN(3))  /* COMP1 in, PWM2, COMP1 out */

/* Expected values of the settings that cannot be locked (step 10). */
#define APBENR2_REQUIRED (RCC_APBENR2_SYSCFGEN | RCC_APBENR2_TIM1EN | \
                          RCC_APBENR2_COMP1EN | RCC_APBENR2_COMP2EN)
#define COMP1_CSR_EXPECT (COMP_CSR_EN)
#define COMP2_CSR_EXPECT (COMP_CSR_EN)
#define COMP1_FR_EXPECT  (0UL)
#define COMP2_FR_EXPECT  ((COMP2_FLTCNT << COMP_FR_FLTCNT_Pos) | COMP_FR_FLTEN)
#define CFGR2_EXPECT     (SYSCFG_CFGR2_COMP2_BRK_TIM1)
#define BDTR_EXPECT      (TIM_BDTR_BKE | TIM_BDTR_OSSI | TIM_BDTR_LOCK_3)

enum { ST_INIT = 0, ST_ARMED = 1, ST_BREAK = 2, ST_FAULT = 3 };
enum {
    F_NONE = 0,
    F_LOCK_GPIOA = 1,     /* GPIOA lock sequence did not take */
    F_LOCK_GPIOB = 2,     /* GPIOB lock sequence did not take */
    F_BDTR = 3,           /* TIM1_BDTR read-back differs from what was written */
    F_MOE_REFUSED = 4,    /* MOE did not set: COMP2 reports a fault */
    F_INTEGRITY = 5,      /* a step-10 read-back changed after arming */
    F_EFUSE = 6,          /* eFuse FLT low while the rail is on */
    F_DUTY = 7            /* requested duties would overlap (sum > 100 %) */
};

/* Readable with a debugger: `arm-none-eabi-nm build/protection.elf | grep g_status`. */
typedef struct {
    uint32_t magic;          /* 0x50524F54 ("PROT") once main() runs */
    uint32_t stage;          /* BRINGUP_STAGE compiled in */
    uint32_t state;          /* ST_* */
    uint32_t fault;          /* F_* */
    uint32_t comp1_out;      /* 1 = healthy (below 1.18 A) */
    uint32_t comp2_out;      /* 1 = healthy (below the adaptive limit) */
    uint32_t bdtr;           /* TIM1_BDTR after the MOE attempt */
    uint32_t pwr_en;         /* 1 = lamp rail enabled */
    uint32_t flt_low;        /* 1 = FLT reads low (normal while the rail is off) */
    uint32_t breaks;         /* break events seen */
    uint32_t ms;             /* uptime, ms */
    uint32_t ccr1;           /* channel 1 compare value, 19200 = 100 % */
    uint32_t ccr3;           /* channel 2 compare value, PWM mode 2: 19200 = OFF, 0 = 100 % */
} status_t;

volatile status_t g_status;

#if BRINGUP_STAGE == 5
/* Stage 5: written over SWD while running, e.g.
 *   pyocd cmd -t py32f002bx5 -O connect_mode=attach -c "write32 <addr> 0x000000F0"
 * (address from nm). One word for both channels, so a change is atomic. */
#define STAGE5_START_COLD 240UL   /* ~1.25 %, estimated clean-switching floor */
volatile uint32_t g_duty_cmd;      /* (warm << 16) | cold, counts */
volatile uint32_t g_duty_rejected; /* requests over 100 % or overlapping */
#endif

static uint32_t g_ms;
static uint32_t g_flt_watch_from_ms;
static uint32_t g_hsi_cal;        /* ICSCR[15:0] as loaded at start-up */

/* Copy the factory 24 MHz HSI calibration into RCC_ICSCR[15:0], keeping the
 * LSI trim in [31:16]. Skipped if the stored word does not select 24 MHz
 * (for example erased flash), so a bad word cannot detune the clock. */
static void hsi_load_factory_trim(void)
{
    uint32_t cal = *(volatile const uint32_t *)HSI_24MHZ_CAL_ADDR & RCC_ICSCR_HSI_MASK;

    if ((cal & RCC_ICSCR_HSI_FS_Msk) == RCC_ICSCR_HSI_FS_24MHZ) {
        RCC->ICSCR = (RCC->ICSCR & ~RCC_ICSCR_HSI_MASK) | cal;
    }
    g_hsi_cal = RCC->ICSCR & RCC_ICSCR_HSI_MASK;
}

/* ---- small helpers --------------------------------------------------- */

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
    /* pins 0..7 only (AFRL); AFSEL is 3 bits, bit 3 of each nibble reserved */
    p->AFR[0] = (p->AFR[0] & ~(0xFUL << (pin * 4U))) | ((af & 7UL) << (pin * 4U));
}

static int gpio_lock(GPIO_TypeDef *p, uint32_t mask)
{
    /* RM 9.4.8: write 1, write 0, write 1, read, read; word access only */
    p->LCKR = GPIO_LCKR_LCKK | mask;
    p->LCKR = mask;
    p->LCKR = GPIO_LCKR_LCKK | mask;
    (void)p->LCKR;
    return (p->LCKR & (GPIO_LCKR_LCKK | 0xFFFFUL)) == (GPIO_LCKR_LCKK | mask);
}

/* Channel duty in counts (0 = off, PWM_PERIOD = fully on). Always use these:
 * channel 2 runs in PWM mode 2, where CCR3 = 0 means fully ON. */
static void ch1_set(uint32_t counts)
{
    TIM1->CCR1 = counts;                 /* mode 1: on while CNT < CCR1 */
}

static void ch2_set(uint32_t counts)
{
    TIM1->CCR3 = PWM_PERIOD - counts;    /* mode 2: on while CNT >= CCR3 */
}

#if BRINGUP_STAGE >= 2   /* stages 0 and 1 never set a duty */
static void enter_safe(uint32_t fault);

static uint32_t g_cold;   /* channel 1 on-time last written, counts */
static uint32_t g_warm;   /* channel 2 on-time last written, counts */

/* Set both channels (channel 1 = cold, channel 2 = warm on the test lamp).
 * The doc requires cold + warm <= one period. Writing the channel that is
 * not increasing first keeps that true even if a timer update event lands
 * between the two register writes. Refuses (and goes safe) if violated. */
static void mix_set(uint32_t cold, uint32_t warm)
{
    if (cold > PWM_PERIOD || warm > PWM_PERIOD || cold + warm > PWM_PERIOD) {
        enter_safe(F_DUTY);
        return;
    }
    if (warm <= g_warm) {
        ch2_set(warm);
        ch1_set(cold);
    } else {
        ch1_set(cold);
        ch2_set(warm);
    }
    g_cold = cold;
    g_warm = warm;
}
#endif

static void pwr_en_set(int on)
{
    if (on) {
        GPIOA->BSRR = PIN(PWR_EN_PIN);
    } else {
        GPIOA->BRR = PIN(PWR_EN_PIN);
    }
    g_status.pwr_en = on ? 1U : 0U;
}

static void led_set(int on)
{
    if (on) {
        GPIOB->BSRR = PIN(LED_PIN);
    } else {
        GPIOB->BRR = PIN(LED_PIN);
    }
}

static void systick_init(void)
{
    SYST->LOAD = (SYSCLK_HZ / 1000UL) - 1UL;   /* 1 ms */
    SYST->VAL = 0;
    SYST->CTRL = SYST_CTRL_CLKSOURCE | SYST_CTRL_ENABLE;   /* polled, no IRQ */
}

/* Only call before the main loop: reading CTRL clears COUNTFLAG. */
static void delay_ms(uint32_t ms)
{
    while (ms != 0U) {
        if (SYST->CTRL & SYST_CTRL_COUNTFLAG) {
            ms--;
            g_ms++;
        }
    }
}

static void delay_short(void)
{
    /* a few microseconds at 24 MHz; only for FLT debouncing */
    for (volatile uint32_t i = 0; i < 20U; i++) {
    }
}

/* FLT is open-drain and noisy around breaker events: act only on 3 low reads. */
static int efuse_flt_low_debounced(void)
{
    for (unsigned i = 0; i < 3U; i++) {
        if (GPIOB->IDR & PIN(FLT_PIN)) {
            return 0;
        }
        delay_short();
    }
    return 1;
}

static void enter_safe(uint32_t fault)
{
    TIM1->BDTR &= ~TIM_BDTR_MOE;   /* OSSI = 1: outputs actively driven to idle (low) */
    pwr_en_set(0);                 /* eFuse off: lamp rail off */
    if (g_status.fault == F_NONE) {
        g_status.fault = fault;    /* keep the first cause */
    }
    g_status.state = ST_FAULT;
}

/* Step 10: settings that cannot be locked in hardware. */
static int integrity_ok(void)
{
    if ((RCC->ICSCR & RCC_ICSCR_HSI_MASK) != g_hsi_cal) return 0;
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

#if BRINGUP_STAGE == 4 || BRINGUP_STAGE == 6
/* Brightness level i (0..FADE_MS) to on-time in counts. Level 0 is truly
 * off; levels above it spread the gamma curve over floor..PWM_PERIOD, so the
 * first step above zero sits at the lamp's threshold, not in its dead zone.
 * The top level is exactly PWM_PERIOD. */
static uint32_t level_counts(uint32_t i, uint32_t floor_counts, uint32_t scale)
{
    if (i == 0U) {
        return 0U;
    }
    if (i >= GAMMA22_STEPS) {
        return PWM_PERIOD;
    }
    return floor_counts + (((uint32_t)GAMMA22[i] * scale) >> 16);
}
#endif

#if BRINGUP_STAGE == 4
/* One step per millisecond through a 4 s cycle. */
static void demo_step(void)
{
    static uint32_t t;   /* 0 .. 4 * FADE_MS - 1 */
    uint32_t cold = 0, warm = 0, mix;

    if (t < FADE_MS) {                       /* 0-1 s: fade in to warm */
        warm = level_counts(t, LAMP_FLOOR_WARM, FLOOR_SCALE(LAMP_FLOOR_WARM));
    } else if (t < 2U * FADE_MS) {           /* 1-2 s: cross-fade to cold */
        mix = ((t - FADE_MS) * MIX_SCALE) >> 16;
        cold = mix;
        warm = PWM_PERIOD - mix;             /* total light stays at 100 % */
    } else if (t < 3U * FADE_MS) {           /* 2-3 s: fade out cold */
        cold = level_counts(3U * FADE_MS - t, LAMP_FLOOR_COLD, FLOOR_SCALE(LAMP_FLOOR_COLD));
    }                                        /* 3-4 s: both off */
    mix_set(cold, warm);

    t++;
    if (t >= 4U * FADE_MS) {
        t = 0;
    }
}
#endif

#if BRINGUP_STAGE == 6
#define SCALE_COLD FLOOR_SCALE(LAMP_FLOOR_COLD)
#define SCALE_WARM FLOOR_SCALE(LAMP_FLOOR_WARM)

static uint32_t g_top_cold;   /* top brightness level of the fade, 0..FADE_MS */
static uint32_t g_top_warm;

/* Highest level whose on-time does not exceed `target` counts (0 = off). */
static uint32_t level_for_counts(uint32_t target, uint32_t floor_counts, uint32_t scale)
{
    uint32_t i = 0;

    if (target == 0U) {
        return 0U;
    }
    while (i < GAMMA22_STEPS && level_counts(i + 1U, floor_counts, scale) <= target) {
        i++;
    }
    return i;
}

/* Advance a level by top/FADE_MS per ms without dividing: the accumulator
 * hands out exactly `top` steps over FADE_MS calls. */
static uint32_t ramp(uint32_t *acc, uint32_t top)
{
    uint32_t steps = 0;

    *acc += top;
    while (*acc >= FADE_MS) {
        *acc -= FADE_MS;
        steps++;
    }
    return steps;
}

/* Called once per ms: 1 s up from off to the top level, 1 s back down. */
static void fade_tick(void)
{
    static uint32_t ms, acc_c, acc_w, lv_c, lv_w;
    static uint32_t down;

    if (!down) {
        lv_c += ramp(&acc_c, g_top_cold);
        lv_w += ramp(&acc_w, g_top_warm);
    } else {
        lv_c -= ramp(&acc_c, g_top_cold);
        lv_w -= ramp(&acc_w, g_top_warm);
    }
    if (++ms >= FADE_MS) {          /* end of a ramp: snap to the exact end */
        ms = 0;
        acc_c = 0;
        acc_w = 0;
        down ^= 1U;
        lv_c = down ? g_top_cold : 0U;
        lv_w = down ? g_top_warm : 0U;
    }
    mix_set(level_counts(lv_c, LAMP_FLOOR_COLD, SCALE_COLD),
            level_counts(lv_w, LAMP_FLOOR_WARM, SCALE_WARM));
}
#endif

#if USE_IWDG
static void iwdg_start(void)
{
    IWDG->KR = IWDG_KEY_START;      /* also starts the LSI */
    IWDG->KR = IWDG_KEY_ACCESS;
    IWDG->PR = 3UL;                 /* LSI / 32, about 1 ms per count */
    IWDG->RLR = 2000UL;             /* about 2 s */
    while (IWDG->SR != 0U) {
    }
    IWDG->KR = IWDG_KEY_REFRESH;
}
#endif

static void led_update(void)
{
    static uint32_t next_ms;
    static uint32_t on;
    uint32_t half;

    if (g_status.state == ST_INIT || g_status.state == ST_FAULT) {
        led_set(1);
        return;
    }
    half = (g_status.state == ST_BREAK) ? 100U : 500U;
    if ((int32_t)(g_ms - next_ms) >= 0) {
        next_ms = g_ms + half;
        on ^= 1U;
        led_set((int)on);
    }
}

/* ---- start-up --------------------------------------------------------- */

int main(void)
{
    g_status.magic = 0x50524F54UL;
    g_status.stage = BRINGUP_STAGE;
    g_status.state = ST_INIT;

    /* Clock first: every timing below (SysTick, PWM, comparator filter)
     * assumes the 24 MHz the factory calibration gives. */
    hsi_load_factory_trim();

    /* Step 1: keep PWR_EN (PA1) low so the lamp rail stays off. R22 already
     * holds SHDN low in reset; drive it low actively from here on. Enable the
     * FLT pull-up early, and use the LED for status. */
    RCC->IOPENR |= RCC_IOPENR_GPIOAEN | RCC_IOPENR_GPIOBEN;
    GPIOA->BRR = PIN(PWR_EN_PIN);
    gpio_mode(GPIOA, PWR_EN_PIN, GPIO_MODE_OUTPUT);
    gpio_pull(GPIOB, FLT_PIN, GPIO_PULL_UP);
    gpio_mode(GPIOB, FLT_PIN, GPIO_MODE_INPUT);
    GPIOB->BSRR = PIN(LED_PIN);
    gpio_mode(GPIOB, LED_PIN, GPIO_MODE_OUTPUT);
    systick_init();

    /* Step 2 (LSE + HSI trim) skipped for the bench build. */

    /* Step 3: comparators. Clock first (PCLK), then the COMP2 filter while
     * the comparator is disabled, then enable. Mux = 0 selects the board's
     * pins: COMP1 + PB1 (1A_LIMIT) / - PB0 (SENSE), COMP2 + PA3 (ADAPTIVE)
     * / - PA4 (SENSE). Polarity not inverted: output high = healthy. */
    RCC->APBENR2 |= APBENR2_REQUIRED;
    gpio_mode(GPIOB, 0, GPIO_MODE_ANALOG);
    gpio_mode(GPIOB, 1, GPIO_MODE_ANALOG);
    gpio_mode(GPIOA, 3, GPIO_MODE_ANALOG);
    gpio_mode(GPIOA, 4, GPIO_MODE_ANALOG);
    RCC->CCIPR &= ~(RCC_CCIPR_COMP1SEL | RCC_CCIPR_COMP2SEL);
    COMP1->CSR = 0;
    COMP2->CSR = 0;
    COMP1->FR = COMP1_FR_EXPECT;   /* COMP1 unfiltered: C23 + R42 is the filter */
    COMP2->FR = COMP2_FR_EXPECT;
    COMP1->CSR = COMP1_CSR_EXPECT;
    COMP2->CSR = COMP2_CSR_EXPECT;

    /* Step 4: PB3 = COMP1_OUT, AF4 open-drain (drains ADAPTIVE_LIMIT via R42
     * while I > 1.18 A). PWM pins to their TIM1 alternate functions: TIM1 is
     * still disabled, so they float and R13/R14 (200k) hold the gates low.
     * Then lock the comparator pins and both PWM pins until reset. */
    GPIOB->OTYPER |= PIN(3);
    gpio_af(GPIOB, 3, 4);
    gpio_mode(GPIOB, 3, GPIO_MODE_AF);
    gpio_af(GPIOA, 0, 2);          /* PA0 = TIM1_CH1 */
    gpio_mode(GPIOA, 0, GPIO_MODE_AF);
    gpio_af(GPIOB, 2, 3);          /* PB2 = TIM1_CH3 */
    gpio_mode(GPIOB, 2, GPIO_MODE_AF);
    if (!gpio_lock(GPIOA, GPIOA_LOCK_MASK)) enter_safe(F_LOCK_GPIOA);
    if (!gpio_lock(GPIOB, GPIOB_LOCK_MASK)) enter_safe(F_LOCK_GPIOB);

    /* Step 5: let C23 (adaptive limit) charge, so COMP2 starts at 3.47 A. */
    delay_ms(C23_CHARGE_MS);

    /* Step 6: COMP2 output -> TIM1 break. COMP1 is not routed to the break,
     * and LOCKUP_LOCK stays 0 (doc: it could mask a comparator trip). */
    SYSCFG->CFGR2 = CFGR2_EXPECT;

    /* Step 7: TIM1 at 1250 Hz, both channels PWM mode 1 at 0 %, idle low.
     * These bits are frozen by LOCK level 3, so they go in first. Then the
     * single first write to BDTR: break enabled, active low, no automatic
     * output enable, off-state driven in idle, LOCK level 3. */
    TIM1->CR1 = 0;
    TIM1->PSC = 0;
    TIM1->ARR = TIM1_ARR_VAL;
    ch1_set(0);
    ch2_set(0);
    TIM1->CCMR1 = TIM_CCMR_OCM_PWM1 | TIM_CCMR_OCPE;   /* channel 1: start of period */
    TIM1->CCMR2 = TIM_CCMR_OCM_PWM2 | TIM_CCMR_OCPE;   /* channel 3: end of period */
    TIM1->CR2 = 0;                 /* OIS1 = OIS3 = 0: idle = low = FET off */
    TIM1->CCER = 0;                /* CC1P = CC3P = 0: active high */
    TIM1->CR1 = TIM_CR1_ARPE;
    TIM1->EGR = TIM_EGR_UG;        /* load PSC / ARR / CCR preloads */
    TIM1->SR = 0;
    TIM1->CCER = TIM_CCER_CC1E | TIM_CCER_CC3E;
    TIM1->CR1 = TIM_CR1_ARPE | TIM_CR1_CEN;
    TIM1->BDTR = BDTR_EXPECT;
    if ((TIM1->BDTR & 0xFF00UL) != BDTR_EXPECT) enter_safe(F_BDTR);

    /* Step 8: set MOE. Hardware refuses it while COMP2 reports a fault. */
    g_status.comp1_out = (COMP1->CSR & COMP_CSR_OUT) ? 1U : 0U;
    g_status.comp2_out = (COMP2->CSR & COMP_CSR_OUT) ? 1U : 0U;
    if (g_status.state == ST_INIT) {
        TIM1->SR = 0;
        TIM1->BDTR |= TIM_BDTR_MOE;
        delay_ms(2);
        g_status.bdtr = TIM1->BDTR;
        if (g_status.bdtr & TIM_BDTR_MOE) {
            g_status.state = ST_ARMED;
        } else {
            enter_safe(F_MOE_REFUSED);
        }
    }

    /* Step 9: FETs to their target state, then raise PWR_EN so the eFuse
     * ramp (~10 ms) soft-starts the lamp's own capacitance. */
    if (g_status.state == ST_ARMED) {
#if BRINGUP_STAGE == 2
        mix_set(DUTY_FULL, 0);     /* channel 1 fully on, channel 2 off */
#elif BRINGUP_STAGE == 3
        mix_set(DUTY_CH1_PWM, DUTY_CH2_PWM);
#elif BRINGUP_STAGE == 5
        g_duty_cmd = STAGE5_START_COLD;    /* warm 0 */
        mix_set(STAGE5_START_COLD, 0);
#elif BRINGUP_STAGE == 6
        g_top_cold = level_for_counts(DUTY_CH1_PWM, LAMP_FLOOR_COLD, SCALE_COLD);
        g_top_warm = level_for_counts(DUTY_CH2_PWM, LAMP_FLOOR_WARM, SCALE_WARM);
#endif                             /* stages 4 and 6 start at 0 / 0 */
#if BRINGUP_STAGE >= 2
        delay_ms(2);               /* > one PWM period: preload applied */
#endif
#if BRINGUP_STAGE >= 1
        pwr_en_set(1);
        g_flt_watch_from_ms = g_ms + FLT_SETTLE_MS;
#endif
    }

#if USE_IWDG
    iwdg_start();
#endif

    /* Step 10: supervise. */
    for (;;) {
        int ticked = 0;
        if (SYST->CTRL & SYST_CTRL_COUNTFLAG) {
            g_ms++;
            ticked = 1;
        }
        (void)ticked;
        g_status.ms = g_ms;
        g_status.comp1_out = (COMP1->CSR & COMP_CSR_OUT) ? 1U : 0U;
        g_status.comp2_out = (COMP2->CSR & COMP_CSR_OUT) ? 1U : 0U;
        g_status.flt_low = (GPIOB->IDR & PIN(FLT_PIN)) ? 0U : 1U;
        g_status.ccr1 = TIM1->CCR1;
        g_status.ccr3 = TIM1->CCR3;

        if (!integrity_ok()) {
            enter_safe(F_INTEGRITY);
        }

        if (g_status.state == ST_ARMED) {
            if ((TIM1->SR & TIM_SR_BIF) || !(TIM1->BDTR & TIM_BDTR_MOE)) {
                /* Break tripped: hardware already cut both gates. This bench
                 * build latches off (no retry) and also drops the rail. */
                g_status.breaks++;
                g_status.bdtr = TIM1->BDTR;
                pwr_en_set(0);
                g_status.state = ST_BREAK;
            } else if (g_status.pwr_en &&
                       (int32_t)(g_ms - g_flt_watch_from_ms) >= 0 &&
                       efuse_flt_low_debounced()) {
                enter_safe(F_EFUSE);
            }
#if BRINGUP_STAGE == 4
            else if (ticked) {
                demo_step();     /* only while armed and healthy */
            }
#elif BRINGUP_STAGE == 5
            else if (ticked) {   /* apply a new debugger request once per ms */
                uint32_t cmd = g_duty_cmd;
                uint32_t c = cmd & 0xFFFFUL;
                uint32_t w = cmd >> 16;
                if (c != g_cold || w != g_warm) {
                    if (c <= PWM_PERIOD && w <= PWM_PERIOD && c + w <= PWM_PERIOD) {
                        mix_set(c, w);
                    } else {
                        g_duty_rejected++;
                        g_duty_cmd = (g_warm << 16) | g_cold;   /* revert */
                    }
                }
            }
#elif BRINGUP_STAGE == 6
            else if (ticked) {
                fade_tick();     /* only while armed and healthy */
            }
#endif
        }

#if USE_IWDG
        if (integrity_ok()) {
            IWDG->KR = IWDG_KEY_REFRESH;
        }
#endif
        led_update();
    }
}
