// App "bus": the 18 W LED driver on the bus.
//
// Runs the ddbus device stack (shared/firmware/ddbus) and the lamp output
// with its protections (src/lamp.c, from the verified protection.c set-up).
//
// Product commands (bus-protocol.md, section 11 encodings):
//   0x80 Set light     brightness (1), colour mix (1, 0 = warmest), fade (1, x 100 ms)
//   0x81 Set channels  cold level (1), warm level (1), fade (1, x 100 ms):
//                      each channel on its own; together they cannot exceed
//                      one PWM period, so warm is cut back if they would
// Levels are perceptual (0 = off, 255 = full, gamma 2.2 above the lamp floor).
// Status, product part: last command (0x80 or 0x81) and its two values.
// Error code: the lamp's faults (overcurrent 0x01, retrying with bit 7;
// internal 0x07), then the DATA line warnings (0x06, 0x08).
//
//   LED4 (PB5)  solid: lamp fault latched; 5 Hz: lamp retrying after a fault;
//               1 Hz: DATA line warning; fast: unassigned; otherwise a short
//               flash every 2 s
//
// Pins: PA5 TX_INV (high = DATA pulled low), PA6 TX_OFF (open-drain, low =
// fast turn-off of Q6, released while sending a 0), PA7 RX = USART1 RX (AF3).
// Lamp pins: see lamp.c.
//
// Tick: SysTick at 20 kHz while the bus is busy; at 1 kHz (only the ms
// clock) once the port says it has nothing to do. The USART1 receive
// interrupt or a frame to send switches it back. The main loop sleeps (WFI)
// between interrupts; TIM1 keeps running the lamp in sleep.
//
// make APP=bus ISR_PROBE=1: LED4 is high while the tick interrupt runs (and no
// longer shows the state), to measure the interrupt's CPU time on a scope.
#include "ddbus/device.h"

extern "C" {
#include "py32f002b.h"
}
#include "boot_config.h"
#include "ddboot/handoff.h"
#include "ddhealth/health.h"
#include "lamp.h"

using namespace ddbus;

namespace {

constexpr uint32_t kSysclkHz = 24000000UL;

constexpr uint32_t kTxInv = 1UL << 5; // PA5
constexpr uint32_t kTxOff = 1UL << 6; // PA6
constexpr uint32_t kRxPin = 7;        // PA7
constexpr uint32_t kLed   = 1UL << 5; // PB5

constexpr uint8_t kCmdLight    = 0x80;
constexpr uint8_t kCmdChannels = 0x81;
constexpr uint8_t kCmdRelative = 0x82;
constexpr uint8_t kCmdOutput   = 0x83;

const uint8_t kVendorId[8] = DDBOOT_VENDOR_ID; // identity shared with the bootloader: boot_config.h

inline void irq_off() { __asm volatile("cpsid i" ::: "memory"); }
inline void irq_on() { __asm volatile("cpsie i" ::: "memory"); }

} // namespace

// Bus objects (plain structs, set up by init(): the start-up code runs no constructors).
RxFrame  g_rx[2];
TxSlot   g_tx[1];
Port     g_port;
Device   g_dev;
Identity g_id;
uint8_t  g_status[7]; // error code, supply current (2), temperature, last command, 2 values
ddh_monitor_t g_health; // supply voltage, chip temperature, overtemperature latch
volatile uint32_t g_ms;
uint8_t  g_ms_div;
volatile uint8_t g_fast; // 1 = 20 kHz bus tick, 0 = 1 kHz ms clock only

// Tick interrupt time in CPU cycles (24 MHz), from the SysTick reload to the
// end of the handler, latency included. Average over the last 65536 ticks.
volatile uint16_t g_isr_max;
volatile uint16_t g_isr_avg;
uint32_t g_isr_sum;
uint16_t g_isr_n;

#ifndef ISR_PROBE
#define ISR_PROBE 0
#endif

// ---------------------------------------------------------------- tick

static void tick_fast(void) { // with interrupts off
    SYST->LOAD = kSysclkHz / kTickHz - 1;
    SYST->VAL  = 0;
    g_ms_div   = 0;
    g_fast     = 1;
    USART1->CR1 &= ~USART_CR1_RXNEIE; // the tick polls the UART again
}

static void tick_quiet(void) { // with interrupts off
    g_fast     = 0;
    SYST->LOAD = kSysclkHz / 1000 - 1;
    SYST->VAL  = 0;
    USART1->CR1 |= USART_CR1_RXNEIE; // fires at once if a byte is already waiting
}

extern "C" void SysTick_Handler(void) {
    if (!g_fast) {
        g_ms = g_ms + 1;
        return;
    }
    if (ISR_PROBE) GPIOB->BSRR = kLed;
    bool     line = (GPIOA->IDR >> kRxPin) & 1;
    uint32_t sr   = USART1->SR;
    int      rx   = -1;
    bool     fe   = false;
    if (sr & USART_SR_RXNE) {
        fe = (sr & USART_SR_FE) != 0;
        rx = (int)(USART1->DR & 0xFF); // reading SR then DR clears RXNE, FE and ORE
    }
    if (g_port.tick(line, rx, fe))
        GPIOA->BSRR = kTxInv | kTxOff;         // TX_INV high, TX_OFF released: pull DATA low
    else
        GPIOA->BSRR = (kTxInv | kTxOff) << 16; // TX_INV low, TX_OFF low: fast release

    if (++g_ms_div == kTicksPerMs) {
        g_ms_div = 0;
        g_ms     = g_ms + 1;
    }

    uint16_t c = (uint16_t)(SYST->LOAD - SYST->VAL); // cycles since this tick started
    if (c > g_isr_max) g_isr_max = c;
    g_isr_sum += c;
    if (++g_isr_n == 0) { // every 65536 ticks
        g_isr_avg = (uint16_t)(g_isr_sum >> 16);
        g_isr_sum = 0;
    }
    if (ISR_PROBE) GPIOB->BSRR = kLed << 16;
}

// A byte arrived while the tick was slow: a frame is under way.
extern "C" void USART1_IRQHandler(void) {
    if (!g_fast) {
        g_port.wake_from_rx();
        tick_fast(); // leaves the byte in DR for the tick
    }
    USART1->CR1 &= ~USART_CR1_RXNEIE;
}

// ---------------------------------------------------------------- lamp levels and fades

static uint32_t udiv(uint32_t n, uint32_t d) { // shift-subtract: no division instruction on the M0+
    uint32_t q = 0, r = 0;
    for (int i = 31; i >= 0; i--) {
        r = (r << 1) | ((n >> i) & 1);
        if (r >= d) {
            r -= d;
            q |= 1UL << i;
        }
    }
    return q;
}

// Perceptual level 0..255 -> gamma table level 0..LAMP_LEVELS.
static uint32_t gamma_level(uint8_t level) {
    uint32_t i = ((uint32_t)level * 1004U) >> 8;
    return i > LAMP_LEVELS ? LAMP_LEVELS : i;
}

// The light is described by two coordinates that fade linearly, Q16:
//   channels mode: cold level, warm level (gamma levels, 0..LAMP_LEVELS);
//   light / relative modes: brightness level and mix (0..255).
// Fading brightness and mix (not the two channels) keeps a colour change at
// constant light output: two channels faded on the gamma curve each would
// dip to about 44 % halfway between the two whites.
enum : uint8_t { kModeChannels = 0, kModeLight, kModeRelative };

struct Fade {
    uint32_t pos;    // Q16
    uint32_t target; // Q16
    uint32_t step;   // Q16 per ms
    uint8_t  down;
    uint32_t left;   // ms
};
Fade    g_fade[2];
uint8_t g_mode;  // kMode*
uint8_t g_dirty; // output needs writing

static void fade_start(Fade& f, uint32_t from, uint32_t to, uint32_t ms) {
    f.pos    = from;
    f.target = to;
    if (!ms || to == from) {
        f.pos  = to;
        f.left = 0;
        return;
    }
    f.down = to < from;
    f.step = udiv(f.down ? from - to : to - from, ms);
    f.left = ms;
}

static uint32_t max_u(uint32_t a, uint32_t b) { return a > b ? a : b; }

// Coordinates -> on-times, counts. mix8 is the mix in Q8 (0..65280).
static void light_counts(uint8_t mode, uint32_t level, uint32_t mix8, uint32_t& cold, uint32_t& warm) {
    uint32_t full = lamp_level_counts(level, 0);
    if (mode == kModeLight) { // constant: the two share the on-time
        cold = udiv(full * mix8, 65280);
        warm = full - cold;
    } else { // relative: full level on the channel nearer the middle
        cold = (full * mix8) >> 15;                // full at mix 128
        warm = udiv(full * (65280U - mix8), 32512); // full at mix 128 counting down from 255
        if (cold > full) cold = full;
        if (warm > full) warm = full;
    }
    if (cold < lamp_level_counts(1, 0)) cold = 0; // below the lamp floor: off
    if (warm < lamp_level_counts(1, 1)) warm = 0;
}

static void output(void) {
    uint32_t cold, warm;
    if (g_mode == kModeChannels) {
        cold = lamp_level_counts(g_fade[0].pos >> 16, 0);
        warm = lamp_level_counts(g_fade[1].pos >> 16, 1);
    } else {
        light_counts(g_mode, g_fade[0].pos >> 16, g_fade[1].pos >> 8, cold, warm);
    }
    lamp_set(cold, warm);
}

static void fade_step(void) { // once per ms
    for (int i = 0; i < 2; i++) {
        Fade& f = g_fade[i];
        if (!f.left) continue;
        f.pos = f.down ? f.pos - f.step : f.pos + f.step;
        if (--f.left == 0) f.pos = f.target;
        g_dirty = 1;
    }
    if (g_dirty) {
        g_dirty = 0;
        output();
    }
}

// Starts a fade to (a, b) in the given mode, from what the lamp shows now.
// Within the same mode the fade continues from its current position; from
// another mode the present output is converted into this mode's coordinates.
static void fade_to(uint8_t mode, uint32_t a, uint32_t b, uint8_t fade) {
    uint32_t a0 = g_fade[0].pos, b0 = g_fade[1].pos;
    if (mode != g_mode) {
        uint32_t cold = g_lamp.cold, warm = g_lamp.warm;
        b0            = b;
        if (mode == kModeChannels) {
            a0 = lamp_counts_level(cold, 0) << 16;
            b0 = lamp_counts_level(warm, 1) << 16;
        } else if (mode == kModeLight) {
            uint32_t total = cold + warm;
            a0             = lamp_counts_level(total, 0) << 16;
            if (total) b0 = udiv(cold * 65280U, total) << 8;
        } else {
            uint32_t full = max_u(cold, warm);
            a0            = lamp_counts_level(full, 0) << 16;
            if (full) b0 = (cold >= warm ? 65280U - udiv(warm * 32512U, full) : udiv(cold << 15, full)) << 8;
        }
    }
    if (mode != kModeChannels && !(a0 >> 16)) b0 = b; // dark: the mix jumps
    g_mode = mode;
    uint32_t ms = (uint32_t)fade * 100U;
    fade_start(g_fade[0], a0, a, ms);
    fade_start(g_fade[1], b0, b, ms);
    g_dirty = 1;
}

// Constant brightness: the light output does not change with the mix.
static void set_light(uint8_t brightness, uint8_t mix, uint8_t fade) {
    fade_to(kModeLight, gamma_level(brightness) << 16, (uint32_t)mix << 16, fade);
    g_status[4] = kCmdLight;
    g_status[5] = brightness;
    g_status[6] = mix;
}

// Brightness relative to what the lamp can do at this colour: 255 is the
// brightest at every mix; at mix 128 both channels are at the full level.
static void set_relative(uint8_t brightness, uint8_t mix, uint8_t fade) {
    fade_to(kModeRelative, gamma_level(brightness) << 16, (uint32_t)mix << 16, fade);
    g_status[4] = kCmdRelative;
    g_status[5] = brightness;
    g_status[6] = mix;
}

static void set_channels(uint8_t cold, uint8_t warm, uint8_t fade) {
    uint32_t c = lamp_level_counts(gamma_level(cold), 0);
    uint32_t w = lamp_level_counts(gamma_level(warm), 1);
    if (c + w > LAMP_SUM_MAX) w = LAMP_SUM_MAX - c; // warm gives way
    fade_to(kModeChannels, lamp_counts_level(c, 0) << 16, lamp_counts_level(w, 1) << 16, fade);
    g_status[4] = kCmdChannels;
    g_status[5] = cold;
    g_status[6] = warm;
}

// Gamma level -> the nearest perceptual value 0..255 (inverse of gamma_level).
static uint8_t level_byte(uint32_t level) {
    uint32_t v = udiv(level * 256U + 502U, 1004U);
    return v > 255U ? 255U : (uint8_t)v;
}

// One output on its own, for two separate lamps: the other output keeps what
// it shows (or its own fade). After a light or relative command, both outputs
// first take over what the lamp shows at that moment.
static void set_output(uint8_t ch, uint8_t value, uint8_t fade) {
    if (ch > 1) return;
    if (g_mode != kModeChannels) {
        fade_start(g_fade[0], 0, lamp_counts_level(g_lamp.cold, 0) << 16, 0);
        fade_start(g_fade[1], 0, lamp_counts_level(g_lamp.warm, 1) << 16, 0);
        g_status[5] = level_byte(g_fade[0].pos >> 16);
        g_status[6] = level_byte(g_fade[1].pos >> 16);
        g_mode      = kModeChannels;
    }
    fade_start(g_fade[ch], g_fade[ch].pos, gamma_level(value) << 16, (uint32_t)fade * 100U);
    g_dirty         = 1;
    g_status[4]     = kCmdChannels; // reported like 0x81: both outputs
    g_status[5 + ch] = value;
}

// ---------------------------------------------------------------- set-up

static void clock_init(void) {
    // Factory 24 MHz HSI calibration. The LSE trim loop that keeps the HSI
    // within the bus's +-1 % over temperature comes later.
    uint32_t cal = *(volatile const uint32_t*)HSI_24MHZ_CAL_ADDR & RCC_ICSCR_HSI_MASK;
    if ((cal & RCC_ICSCR_HSI_FS_Msk) == RCC_ICSCR_HSI_FS_24MHZ)
        RCC->ICSCR = (RCC->ICSCR & ~RCC_ICSCR_HSI_MASK) | cal;
}

static void bus_pins_init(void) {
    RCC->IOPENR |= RCC_IOPENR_GPIOAEN | RCC_IOPENR_GPIOBEN;
    RCC->APBENR2 |= RCC_APBENR2_USART1EN;

    GPIOA->BSRR = (kTxInv | kTxOff) << 16; // bus released
    GPIOA->OTYPER |= kTxOff;               // TX_OFF open-drain
    GPIOA->MODER = (GPIOA->MODER & ~((3UL << 10) | (3UL << 12) | (3UL << 14))) | (GPIO_MODE_OUTPUT << 10) |
                   (GPIO_MODE_OUTPUT << 12) | (GPIO_MODE_AF << 14);
    GPIOA->AFR[0] = (GPIOA->AFR[0] & ~(0xFUL << 28)) | (3UL << 28); // PA7 = USART1_RX (AF3)

    GPIOB->BSRR  = kLed;                                            // on while starting
    GPIOB->MODER = (GPIOB->MODER & ~(3UL << 10)) | (GPIO_MODE_OUTPUT << 10);

    USART1->BRR = kSysclkHz / kBaud;           // 2400: USARTDIV 150.0
    USART1->CR1 = USART_CR1_UE | USART_CR1_RE; // receive only; TX is bit-banged
}

static void delay_ms(uint32_t ms) {
    uint32_t start = g_ms;
    while ((uint32_t)(g_ms - start) < ms) {}
}

static void led(bool on) {
    if (!ISR_PROBE) GPIOB->BSRR = on ? kLed : (kLed << 16);
}

int main(void) {
    clock_init();
    bus_pins_init();

    device_id_from_uid((const uint8_t*)UID_BASE, 16, g_id.device_id);
    for (int i = 0; i < 8; i++) g_id.vendor_id[i] = kVendorId[i];
    g_id.product_id = DDBOOT_PRODUCT_ID;
    g_id.hw_version = DDBOOT_HW_VERSION;
    g_id.fw_version = 7;
    g_id.name       = "18W LED driver";
    g_id.name_len   = 14;

    g_status[0] = 0;    // no error
    g_status[1] = 0xFF; // supply current: n/a (not measured yet)
    g_status[2] = 0xFF;
    g_status[3] = 0x80; // chip temperature, filled in by the health monitor
    g_status[4] = kCmdLight;
    g_status[5] = 0;    // off
    g_status[6] = 0;

    PortConfig c = {&kDefaultTiming, seed_from_id(g_id.device_id), g_rx, 2, g_tx, 1};
    g_port.init(c);

    // The tick runs from here on (the lamp start-up waits on the ms clock).
    g_fast     = 1;
    SYST->LOAD = kSysclkHz / kTickHz - 1;
    SYST->VAL  = 0;
    SYST->CTRL = SYST_CTRL_CLKSOURCE | (1UL << 1) /* TICKINT */ | SYST_CTRL_ENABLE;
    NVIC_ISER  = 1UL << USART1_IRQn;

    // ADC, then a first temperature and supply sample: a board that starts hot
    // or with a wrong supply latches before the output can come on.
    ddh_init();
    ddh_monitor_init(&g_health);
    ddh_monitor_poll(&g_health, g_ms);
    lamp_init(delay_ms, g_ms);
    if (ddh_fault(&g_health)) lamp_latch(ddh_fault(&g_health));
    g_dev.init(&g_port, &g_id, g_status, sizeof g_status, g_ms);

    uint32_t last_ms = g_ms;
    for (;;) {
        uint32_t now = g_ms;

        // Once per ms: fades and lamp supervision.
        while (last_ms != now) {
            last_ms++;
            fade_step();
            lamp_supervise(last_ms);
        }

        link::Message m;
        DeviceEvent   e = g_dev.poll(now, m);
        if (e == kDevCommand) {
            if (m.type == kCmdLight && m.len >= 3) set_light(m.data[0], m.data[1], m.data[2]);
            if (m.type == kCmdChannels && m.len >= 3) set_channels(m.data[0], m.data[1], m.data[2]);
            if (m.type == kCmdRelative && m.len >= 3) set_relative(m.data[0], m.data[1], m.data[2]);
            if (m.type == kCmdOutput && m.len >= 3) set_output(m.data[0], m.data[1], m.data[2]);
        } else if (e == kDevAllOff) {
            set_channels(0, 0, 0);
        } else if (e == kDevReset) {
            // An overtemperature latch survives the reset command until the chip is below 50 C.
            if (ddh_reset_allowed(&g_health)) SCB_AIRCR = SCB_AIRCR_SYSRESET;
        } else if (e == kDevEnterUpdate) { // the bootloader takes over; the restart switches the lamp off
            ddboot_request_update();
            SCB_AIRCR = SCB_AIRCR_SYSRESET;
        }

        // Temperature and supply, once per second. A health fault (overtemperature,
        // overvoltage) latches the lamp off.
        ddh_monitor_poll(&g_health, now);
        g_status[3] = (uint8_t)g_health.temp_c; // a measured value: no status by itself
        if (ddh_fault(&g_health) && g_lamp.state != LAMP_LATCHED) lamp_latch(ddh_fault(&g_health));

        // Error code: the lamp's (including latched health faults) first, then the
        // DATA line warnings, then the health warnings (high temperature,
        // undervoltage). Every change the controller did not cause is reported.
        uint8_t err = g_lamp.error ? g_lamp.error : g_dev.warning ? g_dev.warning : ddh_warning(&g_health);
        if (err != g_status[0]) {
            g_status[0] = err;
            g_dev.state_changed();
        }

        // Tick speed: slow while the port has nothing to do, fast otherwise.
        irq_off();
        if (g_fast && !g_port.needs_ticks())
            tick_quiet();
        else if (!g_fast && g_port.mac.busy())
            tick_fast();
        irq_on();

        if (g_lamp.state == LAMP_LATCHED)
            led(true);
        else if (g_lamp.state == LAMP_RETRYING)
            led(now & 128);
        else if (g_dev.warning)
            led(now & 512);
        else if (g_dev.addr < 0)
            led(now & 64);
        else
            led((now & 2047) < 30);

        __asm volatile("wfi"); // sleep until the next interrupt; TIM1 keeps running
    }
}
