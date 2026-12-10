#pragma once

#include <stdint.h>

enum LedMode {
  LED_IDLE = 0,
  LED_ACTIVE,
  LED_FAULT
};

void led_init(void);
void led_set_mode(LedMode mode);
void led_poll(uint32_t now_ms);
