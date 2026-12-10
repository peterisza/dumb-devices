#pragma once

#include <stdint.h>
#include <stdbool.h>

enum {
  ERR_BIT_ERROR = (1u << 0),
  ERR_BIT_OVERCURRENT = (1u << 1),
  ERR_BIT_UNDERCURRENT = (1u << 2),
  ERR_BIT_UNDERVOLTAGE = (1u << 3),
  ERR_BIT_OVERTEMP = (1u << 4)
};

void valve_init(void);
void valve_poll(uint32_t now_ms);

/* 0 = all off, 1..N = valve index. Returns false if rejected (fault). */
bool valve_set(uint8_t index_1based, uint32_t now_ms);
void valve_clear_faults(void);

uint8_t valve_active_index(void); /* 0 = off */
uint8_t valve_error_bits(void);
uint16_t valve_current_ma(void);
uint16_t valve_current_raw(void); /* last ADC counts for CURRENT */
uint16_t valve_vbus_mv(void);
uint16_t valve_vbus_raw(void); /* last ADC counts for VBUS */
int8_t valve_temp_c(void);     /* cached junction °C; 0x80 = n/a */
bool valve_has_fault(void);

extern "C" void valve_tim1_irq(void);
