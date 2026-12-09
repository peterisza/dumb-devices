/*
 * 18 W LED driver: identity and pins for the bootloader (shared/firmware/ddboot)
 * and the bus app (src/bus.cpp). The bootloader accepts only images for
 * exactly this vendor ID, product ID and hardware version.
 */
#ifndef BOOT_CONFIG_H
#define BOOT_CONFIG_H

/* Placeholder vendor ID, generated at random on 2026-11-15. Keep it or replace it
 * with your own (bus-protocol.md section 4: random, generated once per maker). */
#define DDBOOT_VENDOR_ID  {0xE6, 0xCA, 0xAB, 0x0D, 0x30, 0x5E, 0xB1, 0x84}
#define DDBOOT_PRODUCT_ID 0x0001 /* placeholder: 18 W LED driver */
#define DDBOOT_HW_VERSION 1

#define DDBOOT_TX_GPIO    GPIOA
#define DDBOOT_TX_INV     5      /* PA5: high pulls DATA low */
#define DDBOOT_TX_OFF     6      /* PA6: open-drain, low = fast turn-off */
#define DDBOOT_LED_GPIO   GPIOB
#define DDBOOT_LED        5      /* PB5 */

#endif
