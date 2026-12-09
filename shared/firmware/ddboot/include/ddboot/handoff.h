/*
 * ddboot handoff: how an application asks the bootloader for update mode
 * (bus-protocol.md section 13, "enter update mode").
 *
 * The application writes DDBOOT_UPDATE_REQUEST into the first RAM word and
 * restarts. RAM keeps its content over a system reset, and neither the
 * bootloader nor the applications place anything there (their linker scripts
 * start RAM at 0x20000004). The bootloader clears the word when it reads it.
 * C and C++.
 */
#ifndef DDBOOT_HANDOFF_H
#define DDBOOT_HANDOFF_H

#include <stdint.h>

#define DDBOOT_HANDOFF_ADDR   0x20000000UL
#define DDBOOT_UPDATE_REQUEST 0x50554444UL /* "DDUP" */

/* PY32F002B layout (24 KB flash, 128-byte pages): see bus-protocol.md section 13. */
#define DDBOOT_APP_BASE       0x08000C00UL /* after the 3 KB bootloader; vector table here (VTOR) */
#define DDBOOT_APP_SIZE       0x00005380UL /* 21,376 bytes = 668 chunks = 167 pages */
#define DDBOOT_RECORD_ADDR    0x08005F80UL /* the last page: image length and CRC-32 */

/* Asks for update mode; restart right after it (SCB AIRCR SYSRESETREQ). */
static inline void ddboot_request_update(void) {
    *(volatile uint32_t *)DDBOOT_HANDOFF_ADDR = DDBOOT_UPDATE_REQUEST;
}

#endif
