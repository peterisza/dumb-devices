#pragma once

#include <stdint.h>
#include <stdbool.h>

void hsi_trim_init(void);
void hsi_trim_poll(uint32_t now_ms);

bool hsi_trim_lse_ready(void);
uint16_t hsi_trim_value(void);       /* RCC ICSCR HSI_TRIM field */
uint32_t hsi_trim_last_hsi_hz(void); /* measured HSI Hz over last LSE window */

/* Sticky: true after a completed LSE-window measurement; cleared when read. */
bool hsi_trim_take_measurement(void);
