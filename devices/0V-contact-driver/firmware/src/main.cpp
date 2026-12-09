// The 0 V (dry) contact driver on the bus: two isolated contacts K1, K2
// (TLP175A photorelays U3, U5). Commands and status: README.md.
//
// Runs the ddbus device stack (shared/firmware/ddbus) and src/contacts.h.
//
// Photorelay LEDs: OUT2 (PA6) -> R25 -> U5 (K2) -> M -> U3 (K1) -> R36 ->
// OUT1 (PA4), with OUTM (PA5) -> R26 -> M. One contact uses OUTM against one
// end; both run in series on one current (OUT2 high, OUT1 low, OUTM off). The
// unused pin is an input, so the other LED is neither lit nor reverse biased.
// After reset all three are inputs: both contacts open.
//
// Bus pins: PB2 TX_INV (high = DATA pulled low), PB1 TX_OFF (open-drain, low
// = fast turn-off of Q7, released while sending a 0), PA7 RX = USART1 RX (AF3).
//
// LED4 (PB0): off while a contact is closed (power budget). Otherwise short
// flashes: 4 per second unassigned, 1 per second with a DATA line warning,
// 1 every 2 s when all is well.
//
// Tick: SysTick at 20 kHz while the bus is busy, 1 kHz (ms clock only) when
// the port has nothing to do; the USART1 receive interrupt switches it back.
// The main loop sleeps (WFI) between interrupts.
#include "ddbus/device.h"

extern "C" {
#include "py32f002b.h"
}
#include "boot_config.h"
#include "contacts.h"
#include "ddboot/handoff.h"
#include "ddhealth/health.h"

using namespace ddbus;

namespace {

constexpr uint32_t kSysclkHz = 24000000UL;

constexpr uint32_t kTxOff = 1UL << 1; // PB1
constexpr uint32_t kTxInv = 1UL << 2; // PB2
constexpr uint32_t kLed   = 1UL << 0; // PB0
constexpr uint32_t kRxPin = 7;        // PA7
constexpr uint32_t kOut1  = 1UL << 4; // PA4
constexpr uint32_t kOutM  = 1UL << 5; // PA5
constexpr uint32_t kOut2  = 1UL << 6; // PA6

constexpr uint8_t kCmdSet      = 0x80;
constexpr uint8_t kCmdPulse    = 0x81;
constexpr uint8_t kCmdSequence = 0x82;

const uint8_t kVendorId[8] = DDBOOT_VENDOR_ID; // identity shared with the bootloader: boot_config.h

inline void irq_off() { __asm volatile("cpsid i" ::: "memory"); }
inline void irq_on() { __asm volatile("cpsie i" ::: "memory"); }

inline uint16_t u16(const uint8_t* p) { return (uint16_t)(p[0] | (p[1] << 8)); }

} // namespace

// Bus objects (plain structs, set up by init(): the start-up code runs no constructors).
RxFrame  g_rx[2];
TxSlot   g_tx[1];
Port     g_port;
Device   g_dev;
Identity g_id;
Contacts g_contacts;
ddh_monitor_t g_health; // supply voltage, chip temperature, overtemperature latch
uint8_t  g_status[7]; // error code, supply current (2), temperature, contacts, activity, timeouts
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
        GPIOB->BSRR = kTxInv | kTxOff;         // TX_INV high, TX_OFF released: pull DATA low
    else
        GPIOB->BSRR = (kTxInv | kTxOff) << 16; // TX_INV low, TX_OFF low: fast release

    if (++g_ms_div == kTicksPerMs) {
        g_ms_div = 0;
        g_ms     = g_ms + 1;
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

// ---------------------------------------------------------------- contacts

// Photorelay LED pins for a contact state (bit 0 = K1, bit 1 = K2).
static void drive(uint8_t closed) {
    uint32_t hi = 0, lo = 0;
    if (closed == kK1) {
        hi = kOutM, lo = kOut1; // OUTM -> M -> U3 -> OUT1; OUT2 off
    } else if (closed == kK2) {
        hi = kOut2, lo = kOutM; // OUT2 -> U5 -> M -> OUTM; OUT1 off
    } else if (closed == (kK1 | kK2)) {
        hi = kOut2, lo = kOut1; // OUT2 -> U5 -> M -> U3 -> OUT1; OUTM off
    } else {
        lo = kOut1 | kOutM | kOut2; // all low: no current anywhere
    }
    GPIOA->BSRR = hi | (lo << 16);
    uint32_t moder = GPIOA->MODER & ~((3UL << 8) | (3UL << 10) | (3UL << 12)); // PA4-PA6 inputs
    for (uint8_t pin = 4; pin <= 6; pin++)
        if ((hi | lo) & (1UL << pin)) moder |= GPIO_MODE_OUTPUT << (pin * 2);
    GPIOA->MODER = moder; // one write: the old pattern changes to the new one at once
}

// ---------------------------------------------------------------- set-up

static void clock_init(void) {
    // Factory 24 MHz HSI calibration.
    uint32_t cal = *(volatile const uint32_t*)HSI_24MHZ_CAL_ADDR & RCC_ICSCR_HSI_MASK;
    if ((cal & RCC_ICSCR_HSI_FS_Msk) == RCC_ICSCR_HSI_FS_24MHZ)
        RCC->ICSCR = (RCC->ICSCR & ~RCC_ICSCR_HSI_MASK) | cal;
}

static void pins_init(void) {
    RCC->IOPENR |= RCC_IOPENR_GPIOAEN | RCC_IOPENR_GPIOBEN;
    RCC->APBENR2 |= RCC_APBENR2_USART1EN;

    drive(0);

    GPIOB->BSRR = ((kTxInv | kTxOff) << 16) | kLed; // bus released, LED on while starting
    GPIOB->OTYPER |= kTxOff;                         // TX_OFF open-drain
    GPIOB->MODER = (GPIOB->MODER & ~((3UL << 0) | (3UL << 2) | (3UL << 4))) | (GPIO_MODE_OUTPUT << 0) |
                   (GPIO_MODE_OUTPUT << 2) | (GPIO_MODE_OUTPUT << 4);
    GPIOA->MODER  = (GPIOA->MODER & ~(3UL << 14)) | (GPIO_MODE_AF << 14);
    GPIOA->AFR[0] = (GPIOA->AFR[0] & ~(0xFUL << 28)) | (3UL << 28); // PA7 = USART1_RX (AF3)

    USART1->BRR = kSysclkHz / kBaud;           // 2400: USARTDIV 150.0
    USART1->CR1 = USART_CR1_UE | USART_CR1_RE; // receive only; TX is bit-banged
}

static void led(bool on) {
    if (!ISR_PROBE) GPIOB->BSRR = on ? kLed : (kLed << 16);
}

static void command(const link::Message& m, uint32_t now) {
    const uint8_t* d = m.data;
    if (ddh_fault(&g_health)) return; // overtemperature or overvoltage latched: contacts stay open
    if (m.type == kCmdSet && m.len >= 3) g_contacts.set(d[0], d[1], d[2], now);
    if (m.type == kCmdPulse && m.len >= 3) g_contacts.pulse(d[0], u16(d + 1), now);
    if (m.type == kCmdSequence && m.len >= 7) g_contacts.sequence(d[0], u16(d + 1), u16(d + 3), u16(d + 5), now);
}

int main(void) {
    clock_init();
    pins_init();
    g_contacts.init();

    device_id_from_uid((const uint8_t*)UID_BASE, 16, g_id.device_id);
    for (int i = 0; i < 8; i++) g_id.vendor_id[i] = kVendorId[i];
    g_id.product_id = DDBOOT_PRODUCT_ID;
    g_id.hw_version = DDBOOT_HW_VERSION;
    g_id.fw_version = 4;
    g_id.name       = "Contact relay";
    g_id.name_len   = 13;

    g_status[0] = 0;    // no error
    g_status[1] = 0xFF; // supply current: n/a
    g_status[2] = 0xFF;
    g_status[3] = 0x80; // chip temperature, filled in by the health monitor
    g_status[4] = 0;    // contacts
    g_status[5] = kIdle;
    g_status[6] = 0;    // refresh timeouts

    PortConfig c = {&kDefaultTiming, seed_from_id(g_id.device_id), g_rx, 2, g_tx, 1};
    g_port.init(c);

    g_fast     = 1;
    SYST->LOAD = kSysclkHz / kTickHz - 1;
    SYST->VAL  = 0;
    SYST->CTRL = SYST_CTRL_CLKSOURCE | (1UL << 1) /* TICKINT */ | SYST_CTRL_ENABLE;
    NVIC_ISER  = 1UL << USART1_IRQn;

    ddh_init();
    ddh_monitor_init(&g_health);
    ddh_monitor_poll(&g_health, g_ms);

    g_dev.init(&g_port, &g_id, g_status, sizeof g_status, g_ms);

    uint32_t last_ms = g_ms;
    uint8_t  shown   = 0;
    for (;;) {
        uint32_t now = g_ms;

        bool expired = false;
        while (last_ms != now) { // timers once per ms
            last_ms++;
            expired |= g_contacts.tick(last_ms);
        }

        link::Message m;
        DeviceEvent   e = g_dev.poll(now, m);
        if (e == kDevCommand)
            command(m, now);
        else if (e == kDevAllOff)
            g_contacts.all_off();
        else if (e == kDevReset) {
            // An overtemperature latch survives the reset command until the chip is below 50 C.
            if (ddh_reset_allowed(&g_health)) SCB_AIRCR = SCB_AIRCR_SYSRESET;
        }
        else if (e == kDevEnterUpdate) { // the bootloader takes over; the restart opens the contacts
            ddboot_request_update();
            SCB_AIRCR = SCB_AIRCR_SYSRESET;
        }

        // Temperature and supply, once per second. A health fault opens both
        // contacts and keeps them open (commands are ignored) until reset.
        ddh_monitor_poll(&g_health, now);
        g_status[3] = (uint8_t)g_health.temp_c; // a measured value: no status by itself
        if (ddh_fault(&g_health) && g_contacts.closed) g_contacts.all_off();

        if (g_contacts.closed != shown) {
            shown = g_contacts.closed;
            drive(shown);
        }
        g_status[4] = g_contacts.closed;
        g_status[5] = g_contacts.activity;
        g_status[6] = g_contacts.timeouts;
        // Error code: health faults (latched), then the DATA line warnings, then
        // the health warnings (high temperature, undervoltage).
        uint8_t err = ddh_fault(&g_health) ? ddh_fault(&g_health)
                    : g_dev.warning        ? g_dev.warning
                                           : ddh_warning(&g_health);
        if (err != g_status[0]) {
            g_status[0] = err;
            expired     = true;
        }
        if (expired) g_dev.state_changed(); // a timeout or a line warning: not caused by a frame

        irq_off();
        if (g_fast && !g_port.needs_ticks())
            tick_quiet();
        else if (!g_fast && g_port.mac.busy())
            tick_fast();
        irq_on();

        if (shown)
            led(false); // power budget: never with a contact closed
        else if (g_dev.addr < 0)
            led((now & 255) < 20);
        else if (g_dev.warning)
            led((now & 1023) < 20);
        else
            led((now & 2047) < 20);

        __asm volatile("wfi");
    }
}
