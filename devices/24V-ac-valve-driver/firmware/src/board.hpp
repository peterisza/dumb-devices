#pragma once

#include "py32f002b_hal.h"
#include <stdint.h>

namespace board {

enum {
  DEVICE_TYPE = 0x0001,
  NUM_VALVES = 4,
  VALVE_TIMEOUT_MS = 4u * 60u * 1000u,
  STATUS_STARTUP_MS = 10u * 1000u,
  STATUS_PERIOD_MS = 5u * 60u * 1000u,
  VALVE_POLARITY_HZ = 120,
  /* Free-running I-sense: 1 sample/ms (~8/half @ 120 Hz), MA ≈ one 60 Hz period. */
  CURRENT_SAMPLE_MS = 1,
  CURRENT_MA_WINDOW = 17,
  CURRENT_SETTLE_MS = 500,
  CURRENT_OVER_MA = 500,
  VBUS_UNDER_MV = 19000,
  TEMP_POLL_MS = 30u * 1000u, /* internal junction temp; does not dirty status */
  BUS_LOW_FAULT_MS = 10,
  OUTPUT_SENSE_BLANK_MS = 1,   /* ignore sense after polarity / turn-on edge */
  OUTPUT_SENSE_FAULT_MS = 4    /* sustained LOW before overcurrent fault */
};

/* Factory TS cal @ 3.3 V — PY32F002B addresses (not the F0x 0x1FFF0Fxx map). */
inline const uint16_t *ts_cal1_addr() { return (const uint16_t *)0x1FFF0114u; }
inline const uint16_t *ts_cal2_addr() { return (const uint16_t *)0x1FFF0118u; }

/* Anti-parallel LED between PA7 (LED1) and PB4 (LED2). */
inline GPIO_TypeDef *led_a_port() { return GPIOA; }
inline uint16_t led_a_pin() { return GPIO_PIN_7; }
inline GPIO_TypeDef *led_b_port() { return GPIOB; }
inline uint16_t led_b_pin() { return GPIO_PIN_4; }

/* Bus */
inline GPIO_TypeDef *tx_port() { return GPIOB; }
inline uint16_t tx_pin() { return GPIO_PIN_5; } /* TX_INV: high = pull bus low */
inline GPIO_TypeDef *rx_port() { return GPIOA; }
inline uint16_t rx_pin() { return GPIO_PIN_2; }

/* OUTPUT_SENSE */
inline GPIO_TypeDef *out_sense_port() { return GPIOB; }
inline uint16_t out_sense_pin() { return GPIO_PIN_6; }

struct ValvePins {
  GPIO_TypeDef *in1_port;
  uint16_t in1_pin;
  GPIO_TypeDef *in2_port;
  uint16_t in2_pin;
};

inline const ValvePins &valve_pins(uint8_t index_0based)
{
  static const ValvePins table[NUM_VALVES] = {
    { GPIOB, GPIO_PIN_3, GPIOB, GPIO_PIN_2 }, /* 1: PB3/PB2 */
    { GPIOA, GPIO_PIN_0, GPIOA, GPIO_PIN_1 }, /* 2: PA0/PA1 */
    { GPIOA, GPIO_PIN_3, GPIOA, GPIO_PIN_4 }, /* 3: PA3/PA4 */
    { GPIOA, GPIO_PIN_5, GPIOA, GPIO_PIN_6 }, /* 4: PA5/PA6 */
  };
  return table[index_0based];
}

/* ADC: PB1=CURRENT_SENSE=ADC_IN0, PB0=VBUS_SENSE=ADC_IN7 */
enum {
  ADC_CH_CURRENT = ADC_CHANNEL_0,
  ADC_CH_VBUS = ADC_CHANNEL_7,
  ADC_CH_TEMP = ADC_CHANNEL_TEMPSENSOR,
  ADC_CH_VREFINT = ADC_CHANNEL_VREFINT
};

/* Convert TS + VREFINT raw samples to °C (int8). Returns 0x80 if unavailable. */
inline int8_t adc_to_temp_c(uint16_t ts_raw, uint16_t vrefint_raw)
{
  const uint16_t cal1 = *ts_cal1_addr();
  const uint16_t cal2 = *ts_cal2_addr();
  if (vrefint_raw == 0 || cal1 == 0 || cal2 == 0 || cal1 == cal2)
    return (int8_t)0x80;

  /* VREFINT ≈ 1.2 V → estimate VDDA, then scale TS to 3.3 V cal conditions. */
  const uint32_t vdda_mv = (1200u * 4095u) / vrefint_raw;
  const int32_t ts_at_3300 =
      (int32_t)(((uint32_t)ts_raw * vdda_mv) / 3300u);
  int32_t t_c = ((ts_at_3300 - (int32_t)cal1) * 55) / ((int32_t)cal2 - (int32_t)cal1) + 30;
  if (t_c < -127)
    t_c = -127;
  if (t_c > 127)
    t_c = 127;
  return (int8_t)t_c;
}

/*
 * CURRENT: RISENSE=0.1Ω, AT8236 ~10x → V = I * 1.0
 * ADC full-scale ≈ VDD 5V, 12-bit.
 */
inline uint16_t adc_to_current_ma(uint16_t raw)
{
  /* mA = raw * 5000 / 4095  (since 1V ↔ 1A) */
  return (uint16_t)(((uint32_t)raw * 5000u) / 4095u);
}

/* VBUS divider 150k / 8.2k → Vsense = Vbus * 8.2/158.2 */
inline uint16_t adc_to_vbus_mv(uint16_t raw)
{
  const uint32_t vs_mv = ((uint32_t)raw * 5000u) / 4095u;
  return (uint16_t)((vs_mv * 1582u) / 82u);
}

inline uint32_t read_uid32()
{
  const uint32_t *uid = (const uint32_t *)UID_BASE;
  return uid[0] ^ uid[1] ^ uid[2] ^ uid[3];
}

} /* namespace board */
