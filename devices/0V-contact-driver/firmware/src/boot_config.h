/*
 * Contact relay: identity and pins for the bootloader (shared/firmware/ddboot)
 * and the application (src/main.cpp). The bootloader accepts only images for
 * exactly this vendor ID, product ID and hardware version.
 */
#ifndef BOOT_CONFIG_H
#define BOOT_CONFIG_H

/* Placeholder vendor ID (bus-protocol.md section 4). */
#define DDBOOT_VENDOR_ID  {0xE6, 0xCA, 0xAB, 0x0D, 0x30, 0x5E, 0xB1, 0x84}
#define DDBOOT_PRODUCT_ID 0x0002 /* placeholder: 0 V contact driver */
#define DDBOOT_HW_VERSION 1

#define DDBOOT_TX_GPIO    GPIOB
#define DDBOOT_TX_INV     2      /* PB2: high pulls DATA low */
#define DDBOOT_TX_OFF     1      /* PB1: open-drain, low = fast turn-off */
#define DDBOOT_LED_GPIO   GPIOB
#define DDBOOT_LED        0      /* PB0 */

#endif
