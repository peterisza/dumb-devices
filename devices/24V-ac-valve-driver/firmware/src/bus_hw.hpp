#pragma once

#include "dumb_bus.hpp"

void bus_hw_init(dumb_bus::DumbBus *bus);
void bus_hw_poll(void);

/* Line fault flags (sticky 24V-short until reset; 0V-short clears on idle). */
bool bus_hw_can_transmit(void);
bool bus_hw_fault_24v_short(void);
bool bus_hw_fault_0v_short(void);
void bus_hw_clear_24v_short(void);

extern "C" void bus_hw_tim14_irq(void);
extern "C" void bus_hw_usart_irq(void);

namespace bus_hw_cb {
void transmit(const uint8_t *data, uint8_t len);
bool can_transmit(void);
uint8_t random8(void);
}
