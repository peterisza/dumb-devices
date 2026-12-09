/*
 * Blink the on-board status LED on the 18 W (18W-led-driver) board.
 *
 * Board / net mapping (from 18W-led-driver.kicad_sch + production/netlist.ipc):
 *   U8  = PY32F002BF15P6TR (Cortex-M0+, 20-pin TSSOP)
 *   Pin 10 = PB5 -> net "LED" -> LED4 anode; LED4 cathode -> R37 -> GND
 *   => LED4 is ACTIVE HIGH: PB5 = 1 lights it, PB5 = 0 turns it off.
 *
 * This firmware touches ONLY PB5. It enables the GPIOB peripheral clock and
 * read-modify-writes just PB5's bits; every other pin (including the SWD pins
 * PB6/PA2, the PWM1/PWM2 FET-gate drives, the eFuse/sense/fault lines) is left
 * in its reset state and is never written.
 *
 * The MCU runs from its reset clock (HSI); no clock tree is configured. The
 * blink period is therefore approximate (~0.5 s on / ~0.5 s off).
 */
#include "py32f002b.h"

/* Rough busy-wait. Not calibrated to a timer, so timing is approximate;
 * it only needs to produce a visible blink. 'volatile' stops the compiler
 * from optimizing the loop away. */
static void delay_approx(volatile uint32_t ticks)
{
    while (ticks--) {
        __asm volatile ("nop");
    }
}

int main(void)
{
    /* Enable the GPIOB peripheral clock (only affects GPIOB's clock gate,
     * not the configuration of any individual pin). */
    RCC->IOPENR |= RCC_IOPENR_GPIOBEN;

    /* Configure ONLY PB5 as a general-purpose push-pull output.
     * MODER is 2 bits per pin: PB5 field is bits [11:10]. 01 = output. */
    GPIOB->MODER = (GPIOB->MODER & ~(3UL << (5 * 2))) | (1UL << (5 * 2));
    /* OTYPER bit 5 = 0 selects push-pull (reset default); clear only PB5. */
    GPIOB->OTYPER &= ~(1UL << 5);

    for (;;) {
        GPIOB->BSRR = (1UL << 5);        /* PB5 = 1 -> LED4 on  */
        delay_approx(1500000U);
        GPIOB->BRR  = (1UL << 5);        /* PB5 = 0 -> LED4 off */
        delay_approx(1500000U);
    }
}
