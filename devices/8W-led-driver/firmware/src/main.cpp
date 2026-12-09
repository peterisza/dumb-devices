// The 8 W LED driver on the bus: one PWM output (Q7 on PA0) for a single-
// colour lamp or LED strip.
//
// Runs the ddbus device stack (shared/firmware/ddbus) and the output with
// its protections (src/lamp.c), behind the bus bootloader
// (shared/firmware/ddboot; identity and pins in src/boot_config.h).
//
// Product command (bus-protocol.md, section 11 encodings):
//   0x80 Set level   brightness (1, perceptual: 0 = off, 255 = full), fade (1, x 100 ms)
// Status, product part: last command (0x80) and its brightness.
// Error code: the lamp's faults (overcurrent 0x01, retrying with bit 7;
// internal 0x07; threshold self-test 0x0A; overtemperature 0x05 and
// overvoltage 0x04 from the health monitor, all latched), then the DATA line
// warnings (0x06, 0x08), then high temperature (0x09) and undervoltage (0x03).
// Temperature in the status: the chip's (shared/firmware/ddhealth).
//
//   LED4 (PA1)  solid: lamp fault latched; 5 Hz: lamp retrying after a fault;
//               1 Hz: DATA line warning; fast: unassigned; otherwise a short
//               flash every 2 s
//
// Pins: PB4 TX_INV (high = DATA pulled low), PB2 TX_OFF (open-drain, low =
// fast turn-off of Q6, released while sending a 0), PA7 RX = USART1 RX (AF3).
// Lamp pins: see lamp.c.
//
// Tick: SysTick at 20 kHz while the bus is busy, 1 kHz (ms clock only) when
// the port has nothing to do; the USART1 receive interrupt switches it back.
// The main loop sleeps (WFI) between interrupts; TIM1 keeps running the lamp.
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

constexpr uint32_t kTxInv = 1UL << DDBOOT_TX_INV; // PB4
constexpr uint32_t kTxOff = 1UL << DDBOOT_TX_OFF; // PB2
constexpr uint32_t kRxPin = 7;                    // PA7
constexpr uint32_t kLed   = 1UL << DDBOOT_LED;    // PA1

constexpr uint8_t kCmdLevel = 0x80;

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
uint8_t  g_status[6]; // error code, supply current (2), temperature, last command, brightness
ddh_monitor_t g_health; // supply voltage, chip temperature, overtemperature latch
volatile uint32_t g_ms;
uint8_t  g_ms_div;
volatile uint8_t g_fast; // 1 = 20 kHz bus tick, 0 = 1 kHz ms clock only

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
    if (ISR_PROBE) GPIOA->BSRR = kLed;
    bool     line = (GPIOA->IDR >> kRxPin) & 1;
    uint32_t sr   = USART1->SR;
    int      rx   = -1;
    bool     fe   = false;
    if (sr & USART_SR_RXNE) {
        fe = (sr & USART_SR_FE) != 0;
        rx = (int)(USART1->DR & 0xFF); // reading SR then DR clears RXNE, FE and ORE
    }
    if (g_port.tick(line, rx, fe))
        GPIOB->BSRR = kTxInv | kTxOff;         // TX_INV high, TX_OFF released: pull DATA low
    else
        GPIOB->BSRR = (kTxInv | kTxOff) << 16; // TX_INV low, TX_OFF low: fast release

    if (++g_ms_div == kTicksPerMs) {
        g_ms_div = 0;
        g_ms     = g_ms + 1;
    }
    if (ISR_PROBE) GPIOA->BSRR = kLed << 16;
}

// A byte arrived while the tick was slow: a frame is under way.
extern "C" void USART1_IRQHandler(void) {
    if (!g_fast) {
        g_port.wake_from_rx();
        tick_fast(); // leaves the byte in DR for the tick
    }
    USART1->CR1 &= ~USART_CR1_RXNEIE;
}

// ---------------------------------------------------------------- level and fade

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

// The fade runs on the gamma level (Q16), so it looks even to the eye.
struct Fade {
    uint32_t pos;    // Q16
    uint32_t target; // Q16
    uint32_t step;   // Q16 per ms
    uint8_t  down;
    uint32_t left;   // ms
};
Fade    g_fade;
uint8_t g_dirty; // output needs writing

static void fade_step(void) { // once per ms
    if (g_fade.left) {
        g_fade.pos = g_fade.down ? g_fade.pos - g_fade.step : g_fade.pos + g_fade.step;
        if (--g_fade.left == 0) g_fade.pos = g_fade.target;
        g_dirty = 1;
    }
    if (g_dirty) {
        g_dirty = 0;
        lamp_set(lamp_level_counts(g_fade.pos >> 16));
    }
}

// From where the fade is now (a new command during a fade continues from its position).
static void set_level(uint8_t brightness, uint8_t fade) {
    uint32_t from = g_fade.pos, to = gamma_level(brightness) << 16, ms = (uint32_t)fade * 100U;
    g_fade.target = to;
    if (!ms || to == from) {
        g_fade.pos  = to;
        g_fade.left = 0;
    } else {
        g_fade.down = to < from;
        g_fade.step = udiv(g_fade.down ? from - to : to - from, ms);
        g_fade.left = ms;
    }
    g_dirty     = 1;
    g_status[4] = kCmdLevel;
    g_status[5] = brightness;
}

// ---------------------------------------------------------------- set-up

static void clock_init(void) {
    // Factory 24 MHz HSI calibration (Y1 is not used yet).
    uint32_t cal = *(volatile const uint32_t*)HSI_24MHZ_CAL_ADDR & RCC_ICSCR_HSI_MASK;
    if ((cal & RCC_ICSCR_HSI_FS_Msk) == RCC_ICSCR_HSI_FS_24MHZ)
        RCC->ICSCR = (RCC->ICSCR & ~RCC_ICSCR_HSI_MASK) | cal;
}

static void bus_pins_init(void) {
    RCC->IOPENR |= RCC_IOPENR_GPIOAEN | RCC_IOPENR_GPIOBEN;
    RCC->APBENR2 |= RCC_APBENR2_USART1EN;

    GPIOB->BSRR = (kTxInv | kTxOff) << 16; // bus released
    GPIOB->OTYPER |= kTxOff;               // TX_OFF open-drain
    GPIOB->MODER = (GPIOB->MODER & ~((3UL << (2 * DDBOOT_TX_INV)) | (3UL << (2 * DDBOOT_TX_OFF)))) |
                   (GPIO_MODE_OUTPUT << (2 * DDBOOT_TX_INV)) | (GPIO_MODE_OUTPUT << (2 * DDBOOT_TX_OFF));
    GPIOA->MODER  = (GPIOA->MODER & ~(3UL << 14)) | (GPIO_MODE_AF << 14);
    GPIOA->AFR[0] = (GPIOA->AFR[0] & ~(0xFUL << 28)) | (3UL << 28); // PA7 = USART1_RX (AF3)

    GPIOA->BSRR  = kLed; // on while starting
    GPIOA->MODER = (GPIOA->MODER & ~(3UL << (2 * DDBOOT_LED))) | (GPIO_MODE_OUTPUT << (2 * DDBOOT_LED));

    USART1->BRR = kSysclkHz / kBaud;           // 2400: USARTDIV 150.0
    USART1->CR1 = USART_CR1_UE | USART_CR1_RE; // receive only; TX is bit-banged
}

static void delay_ms(uint32_t ms) {
    uint32_t start = g_ms;
    while ((uint32_t)(g_ms - start) < ms) {}
}

static void led(bool on) {
    if (!ISR_PROBE) GPIOA->BSRR = on ? kLed : (kLed << 16);
}

int main(void) {
    clock_init();
    bus_pins_init();

    device_id_from_uid((const uint8_t*)UID_BASE, 16, g_id.device_id);
    for (int i = 0; i < 8; i++) g_id.vendor_id[i] = kVendorId[i];
    g_id.product_id = DDBOOT_PRODUCT_ID;
    g_id.hw_version = DDBOOT_HW_VERSION;
    g_id.fw_version = 2;
    g_id.name       = "8W LED driver";
    g_id.name_len   = 13;

    g_status[0] = 0;    // no error
    g_status[1] = 0xFF; // supply current: n/a (not measured)
    g_status[2] = 0xFF;
    g_status[3] = 0x80; // chip temperature, filled in by the health monitor
    g_status[4] = kCmdLevel;
    g_status[5] = 0;    // off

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

        // Once per ms: fade and lamp supervision.
        while (last_ms != now) {
            last_ms++;
            fade_step();
            lamp_supervise(last_ms);
        }

        link::Message m;
        DeviceEvent   e = g_dev.poll(now, m);
        if (e == kDevCommand) {
            if (m.type == kCmdLevel && m.len >= 2) set_level(m.data[0], m.data[1]);
        } else if (e == kDevAllOff) {
            set_level(0, 0);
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
