// ddboot on the PY32F002B: the boot decision, the bus receiver and the flash.
//
// The product's settings come from its boot_config.h (identity, bus and LED
// pins), passed with -include by the Makefile.
//
// No interrupts. The receive loop and the flash routines run from RAM
// (.ramfunc, copied with .data at start-up). Measured on the board: this does
// not keep the CPU running while the flash is busy. The write that starts an
// erase or a page program stalls it until the operation is done (erase
// 3.9 ms, page write under one byte time), so the receiver is never polled
// meanwhile; the bytes of that time are lost and the frame comes again in the
// next pass. The host leaves 100 ms after the first frame of a pass for the
// erase (14 operations, about 55 ms). Time comes from SysTick, free-running
// at 24 MHz (24-bit, wraps every 0.70 s).
//
// Diagnostics: g_rx counts frames, receive errors and flash timing, and keeps
// the last 8 frames with receive errors (tools/state.py reads them over SWD).
#include <stdint.h>

extern "C" {
#include "py32f002b.h"
}
#include "ddboot/handoff.h"
#include "ddboot/loader.h"

#ifndef DDBOOT_PRODUCT_ID
#error "build with -include <device>/boot_config.h"
#endif
#ifndef DDBOOT_RX_PIN
#define DDBOOT_RX_PIN 7 // PA7 = USART1_RX (AF3)
#endif

#define RAMFUNC __attribute__((section(".ramfunc"), noinline, long_call))

namespace {

constexpr uint32_t kHz           = 24000000UL;
constexpr uint32_t kBaud         = 10000UL;
constexpr uint32_t kEofCycles    = kHz / 1000 * 2;           // 2 ms of idle bus ends a frame
constexpr uint32_t kWrap         = 1UL << 24;                // SysTick period, cycles
constexpr uint32_t kTimeoutWraps = 300ULL * kHz / kWrap + 1; // 5 minutes
constexpr uint32_t kAppBase      = DDBOOT_APP_BASE;
constexpr uint32_t kAppEnd       = DDBOOT_RECORD_ADDR + 0x80;
constexpr uint32_t kSector       = 0x1000;

// Flash controller (RM: FLASH registers; Puya HAL py32f002b_hal_flash.c).
struct FlashRegs {
    volatile uint32_t ACR, RESERVED1, KEYR, OPTKEYR, SR, CR;
};
#define FLASHR ((FlashRegs*)0x40022000UL)
#define FLASH_TS(off) (*(volatile uint32_t*)(0x40022000UL + (off)))
constexpr uint32_t kSrEop     = 1UL << 0;
constexpr uint32_t kSrWrpErr  = 1UL << 4;
constexpr uint32_t kSrOptvErr = 1UL << 15;
constexpr uint32_t kSrBsy     = 1UL << 16;
constexpr uint32_t kCrPg      = 1UL << 0;
constexpr uint32_t kCrPer     = 1UL << 1;
constexpr uint32_t kCrSer     = 1UL << 11;
constexpr uint32_t kCrPgStrt  = 1UL << 19;
constexpr uint32_t kCrLock    = 1UL << 31;
constexpr uint32_t kTimingAt24MHz = 0x1FFF011CUL; // factory erase/program timing for HSI 24 MHz

#define SCB_VTOR (*(volatile uint32_t*)0xE000ED08UL)

const ddboot::Identity kId = {DDBOOT_VENDOR_ID, DDBOOT_PRODUCT_ID, DDBOOT_HW_VERSION};

constexpr uint32_t kTxInv = 1UL << DDBOOT_TX_INV;
constexpr uint32_t kTxOff = 1UL << DDBOOT_TX_OFF;
constexpr uint32_t kLed   = 1UL << DDBOOT_LED;

} // namespace

// ---------------------------------------------------------------- receiver (RAM)

struct Rx {
    uint8_t  buf[2][64];
    uint8_t  len[2];
    uint8_t  bad[2];
    uint8_t  w;      // buffer being filled
    uint8_t  active; // a frame is under way
    uint8_t  ready;  // 1 + index of a complete frame, 0 = none
    uint32_t last;   // SysTick value at the last byte
    uint32_t wraps;  // SysTick wraps since start
    // Diagnostics (read over SWD): frames complete, with errors, dropped (the
    // previous one not taken yet), then what the loader made of them.
    uint16_t n_ok, n_bad, n_drop, n_ignored, n_accepted;
    uint16_t n_fe, n_ore, n_long;   // receive errors by kind
    uint32_t op_polls;              // receiver polls while the flash was busy
    uint32_t erase_max, prog_max;   // longest erase and page program, SysTick cycles
    uint16_t n_erase, n_prog;
    uint8_t  err[2], err_at[2];     // a byte with a receive error, and the first one's index
    uint8_t  log_n;                 // last 8 bad frames: length, error index, first 6 bytes
    uint8_t  log[8][8];
};
Rx g_rx;

RAMFUNC void rx_poll() {
    uint32_t now = SYST->VAL;
    if (SYST->CTRL & SYST_CTRL_COUNTFLAG) g_rx.wraps++;
    uint32_t sr = USART1->SR;
    if (sr & USART_SR_RXNE) {
        uint8_t b = (uint8_t)USART1->DR; // reading SR then DR clears RXNE, FE and ORE
        uint8_t w = g_rx.w;
        if (!g_rx.active) {
            g_rx.active = 1;
            g_rx.len[w] = 0;
            g_rx.bad[w] = 0;
            g_rx.err[w] = 0;
        }
        // A framing or overrun error does not drop the frame: the CRC-16 decides,
        // as in the applications. (The controller's first stop bit is often
        // short enough to read as a framing error, with the right byte.)
        if ((sr & (USART_SR_FE | USART_SR_ORE)) && !g_rx.err[w]) {
            g_rx.err[w]    = 1;
            g_rx.err_at[w] = g_rx.len[w];
        }
        if (sr & USART_SR_FE) g_rx.n_fe++;
        if (sr & USART_SR_ORE) g_rx.n_ore++;
        if (g_rx.len[w] < 64) {
            g_rx.buf[w][g_rx.len[w]++] = b;
        } else {
            g_rx.bad[w] = 1;
            g_rx.n_long++;
        }
        g_rx.last = now;
    } else if (g_rx.active && ((g_rx.last - now) & (kWrap - 1)) >= kEofCycles) {
        g_rx.active = 0;
        if (g_rx.err[g_rx.w]) {
            uint8_t* e = g_rx.log[g_rx.log_n++ & 7];
            e[0]       = g_rx.len[g_rx.w];
            e[1]       = g_rx.err_at[g_rx.w];
            for (uint8_t i = 0; i < 6; i++) e[2 + i] = g_rx.buf[g_rx.w][i];
        }
        if (g_rx.bad[g_rx.w]) {
            g_rx.n_bad++;
        } else if (g_rx.ready) {
            g_rx.n_drop++; // the buffer is filled again
        } else {
            g_rx.n_ok++;
            g_rx.ready = (uint8_t)(g_rx.w + 1);
            g_rx.w ^= 1;
        }
    }
}

// ---------------------------------------------------------------- flash (RAM)

// Waits for the flash; returns how long it was busy, in SysTick cycles.
RAMFUNC uint32_t flash_wait(uint32_t t0) {
    while (FLASHR->SR & kSrBsy) {
        rx_poll();
        g_rx.op_polls++;
    }
    FLASHR->SR = kSrEop | kSrWrpErr | kSrOptvErr;
    return (t0 - SYST->VAL) & (kWrap - 1);
}

RAMFUNC void erase_at(uint32_t addr, uint32_t mode) {
    FLASHR->CR |= mode;
    uint32_t t0 = SYST->VAL;
    *(volatile uint32_t*)addr = 0xFF;
    uint32_t t = flash_wait(t0);
    FLASHR->CR &= ~mode;
    if (t > g_rx.erase_max) g_rx.erase_max = t;
    g_rx.n_erase++;
}

// The record first: an interrupted erase leaves no valid application behind.
RAMFUNC void flash_erase() {
    erase_at(DDBOOT_RECORD_ADDR, kCrPer);
    uint32_t a = kAppBase;
    for (; a % kSector; a += ddboot::kPage) erase_at(a, kCrPer); // up to the first whole sector
    for (; a < kAppEnd; a += kSector) erase_at(a, kCrSer);
}

RAMFUNC void program_at(uint32_t addr, const uint32_t* w) {
    FLASHR->CR |= kCrPg;
    volatile uint32_t* dst = (volatile uint32_t*)addr;
    for (uint32_t i = 0; i < ddboot::kPage / 4; i++) {
        if (i == ddboot::kPage / 4 - 1) FLASHR->CR |= kCrPgStrt; // before the last word: starts the page write
        dst[i] = w[i];
    }
    uint32_t t = flash_wait(SYST->VAL);
    FLASHR->CR &= ~kCrPg;
    if (t > g_rx.prog_max) g_rx.prog_max = t;
    g_rx.n_prog++;
}

RAMFUNC void flash_program(uint32_t offset, const uint32_t* page) { program_at(kAppBase + offset, page); }
RAMFUNC void flash_program_record(const uint32_t* page) { program_at(DDBOOT_RECORD_ADDR, page); }

// ---------------------------------------------------------------- start-up

ddboot::Loader g_loader;

[[noreturn]] static void restart() {
    SCB_AIRCR = SCB_AIRCR_SYSRESET;
    for (;;) {}
}

[[noreturn]] static void start_app() {
    const volatile uint32_t* v = (const volatile uint32_t*)kAppBase;
    SCB_VTOR                   = kAppBase;
    uint32_t sp = v[0], pc = v[1];
    __asm volatile("msr msp, %0\n\tbx %1" : : "r"(sp), "r"(pc) : "memory");
    __builtin_unreachable();
}

static void flash_init() {
    if (FLASHR->CR & kCrLock) {
        FLASHR->KEYR = 0x45670123UL;
        FLASHR->KEYR = 0xCDEF89ABUL;
    }
    const volatile uint32_t* t = (const volatile uint32_t*)kTimingAt24MHz; // as __HAL_FLASH_TIMMING_SEQUENCE_CONFIG
    FLASH_TS(0x100) = t[0] & 0x1FF;          // TS0
    FLASH_TS(0x104) = (t[0] >> 18) & 0x3FF;  // TS1
    FLASH_TS(0x110) = (t[0] >> 9) & 0x1FF;   // TS3
    FLASH_TS(0x108) = t[1] & 0x1FF;          // TS2P
    FLASH_TS(0x10C) = (t[1] >> 16) & 0xFFF;  // TPS3
    FLASH_TS(0x114) = t[2] & 0x3FFFF;        // PERTPE
    FLASH_TS(0x118) = t[3] & 0x3FFFF;        // SMERTPE
    FLASH_TS(0x11C) = t[4] & 0xFFFF;         // PRGTPE
    FLASH_TS(0x120) = (t[4] >> 16) & 0x3FFF; // PRETPE
}

static void bus_init() {
    RCC->IOPENR |= RCC_IOPENR_GPIOAEN | RCC_IOPENR_GPIOBEN;
    RCC->APBENR2 |= RCC_APBENR2_USART1EN;

    // Never sends: TX_INV low and TX_OFF low keep DATA released, as the application does.
    DDBOOT_TX_GPIO->BSRR = (kTxInv | kTxOff) << 16;
    DDBOOT_TX_GPIO->OTYPER |= kTxOff;
    DDBOOT_TX_GPIO->MODER = (DDBOOT_TX_GPIO->MODER & ~((3UL << (2 * DDBOOT_TX_INV)) | (3UL << (2 * DDBOOT_TX_OFF)))) |
                            (GPIO_MODE_OUTPUT << (2 * DDBOOT_TX_INV)) | (GPIO_MODE_OUTPUT << (2 * DDBOOT_TX_OFF));
    DDBOOT_LED_GPIO->MODER = (DDBOOT_LED_GPIO->MODER & ~(3UL << (2 * DDBOOT_LED))) | (GPIO_MODE_OUTPUT << (2 * DDBOOT_LED));

    GPIOA->MODER = (GPIOA->MODER & ~(3UL << (2 * DDBOOT_RX_PIN))) | (GPIO_MODE_AF << (2 * DDBOOT_RX_PIN));
    GPIOA->AFR[0] = (GPIOA->AFR[0] & ~(0xFUL << (4 * DDBOOT_RX_PIN))) | (3UL << (4 * DDBOOT_RX_PIN));
    USART1->BRR = kHz / kBaud;
    USART1->CR1 = USART_CR1_UE | USART_CR1_RE;

    SYST->LOAD = kWrap - 1;
    SYST->VAL  = 0;
    SYST->CTRL = SYST_CTRL_CLKSOURCE | SYST_CTRL_ENABLE;
}

extern "C" int main() {
    // Factory 24 MHz HSI calibration, as the applications do.
    uint32_t cal = *(volatile const uint32_t*)HSI_24MHZ_CAL_ADDR & RCC_ICSCR_HSI_MASK;
    if ((cal & RCC_ICSCR_HSI_FS_Msk) == RCC_ICSCR_HSI_FS_24MHZ) RCC->ICSCR = (RCC->ICSCR & ~RCC_ICSCR_HSI_MASK) | cal;

    volatile uint32_t* handoff   = (volatile uint32_t*)DDBOOT_HANDOFF_ADDR;
    bool               requested = *handoff == DDBOOT_UPDATE_REQUEST;
    *handoff                     = 0;

    ddboot::Flash flash;
    flash.app            = (const uint8_t*)kAppBase;
    flash.app_size       = DDBOOT_APP_SIZE;
    flash.record         = (const uint8_t*)DDBOOT_RECORD_ADDR;
    flash.erase          = flash_erase;
    flash.program        = flash_program;
    flash.program_record = flash_program_record;

    bool intact = ddboot::app_intact(flash);
    if (intact && !requested) start_app(); // the usual case: nothing touched yet

    // Update mode: with the 5-minute timeout only if there is an application to go back to.
    bool timed = intact;
    bus_init();
    flash_init();
    g_loader.init(&kId, &flash, intact);

    uint8_t led = 0;
    for (;;) {
        rx_poll();
        if (g_rx.ready) {
            uint8_t        i = (uint8_t)(g_rx.ready - 1);
            ddboot::Result r = g_loader.frame(g_rx.buf[i], g_rx.len[i]);
            g_rx.ready       = 0;
            if (r == ddboot::kStartApp) restart(); // starts the new (or the same) application
            if (r == ddboot::kAccepted) {
                led ^= 1;
                g_rx.n_accepted++;
            } else {
                g_rx.n_ignored++;
            }
        }
        if (timed && !g_loader.started && g_rx.wraps >= kTimeoutWraps) restart();
        // LED: blinks at 0.7 s while waiting, flickers with every chunk.
        uint8_t on = g_loader.started ? led : (uint8_t)(g_rx.wraps & 1);
        DDBOOT_LED_GPIO->BSRR = on ? kLed : (kLed << 16);
    }
}
