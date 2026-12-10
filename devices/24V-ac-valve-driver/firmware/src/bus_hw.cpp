#include "bus_hw.hpp"
#include "board.hpp"

#include "py32f002b_hal.h"

/*
 * TX_INV (PB5): GPIO high turns FET on → bus pulled to 0V.
 * Idle bus = high. UART start bit on wire = low → TX_INV high.
 * Bit-bang at 10 kHz (1 tick / bit @ 10000 baud).
 */

/* Temporary: skip bit-level collision / 24V-short echo checks (scope debug). */
#ifndef BUS_HW_SKIP_TX_ECHO_CHECK
#define BUS_HW_SKIP_TX_ECHO_CHECK 1
#endif

static dumb_bus::DumbBus *g_bus;
static TIM_HandleTypeDef htim14;
static UART_HandleTypeDef huart1;

static volatile bool tx_active;
static const uint8_t *tx_data;
static uint8_t tx_len;
static uint8_t tx_index;
static uint8_t tx_byte;
static uint8_t tx_bit_phase; /* 0=start, 1..8=data LSB first, 9=stop */
static bool fault_24v_short;
static bool fault_0v_short;
static uint32_t bus_low_since_ms;
static bool bus_low_tracking;
static uint8_t prng;
static bool drove_low;

static void tx_release(void)
{
  HAL_GPIO_WritePin(board::tx_port(), board::tx_pin(), GPIO_PIN_RESET);
}

static void tx_drive_low(void)
{
  HAL_GPIO_WritePin(board::tx_port(), board::tx_pin(), GPIO_PIN_SET);
}

static bool bus_is_high(void)
{
  return HAL_GPIO_ReadPin(board::rx_port(), board::rx_pin()) == GPIO_PIN_SET;
}

static void tx_finish(bool ok)
{
  tx_active = false;
  tx_release();
  __HAL_TIM_DISABLE_IT(&htim14, TIM_IT_UPDATE);
  HAL_TIM_Base_Stop_IT(&htim14);
  /* Flush any echo still sitting in the UART. */
  while (__HAL_UART_GET_FLAG(&huart1, UART_FLAG_RXNE))
    (void)huart1.Instance->DR;
  if (__HAL_UART_GET_FLAG(&huart1, UART_FLAG_ORE)) {
    __HAL_UART_CLEAR_FLAG(&huart1, UART_FLAG_ORE);
    (void)huart1.Instance->DR;
  }
  if (g_bus)
    g_bus->on_tx_result(ok);
}

static void platform_transmit(const uint8_t *data, uint8_t len)
{
#if !BUS_HW_SKIP_TX_ECHO_CHECK
  if (fault_24v_short || len == 0) {
#else
  if (len == 0) {
#endif
    if (g_bus)
      g_bus->on_tx_result(false);
    return;
  }
  tx_data = data;
  tx_len = len;
  tx_index = 0;
  tx_bit_phase = 0;
  tx_byte = data[0];
  drove_low = false;
  tx_active = true;
  __HAL_TIM_SET_COUNTER(&htim14, 0);
  __HAL_TIM_CLEAR_FLAG(&htim14, TIM_FLAG_UPDATE);
  HAL_TIM_Base_Start_IT(&htim14);
}

extern "C" void bus_hw_tim14_irq(void)
{
  if (__HAL_TIM_GET_FLAG(&htim14, TIM_FLAG_UPDATE) == RESET)
    return;
  __HAL_TIM_CLEAR_IT(&htim14, TIM_IT_UPDATE);
  if (!tx_active)
    return;

  bool want_low = false;
  if (tx_bit_phase == 0)
    want_low = true; /* start */
  else if (tx_bit_phase <= 8)
    want_low = ((tx_byte >> (tx_bit_phase - 1)) & 1u) == 0u;
  else
    want_low = false; /* stop = release */

#if !BUS_HW_SKIP_TX_ECHO_CHECK
  const bool high = bus_is_high();

  /* Before releasing (sending '1'): if line already low → collision. */
  if (!want_low && !high) {
    tx_finish(false);
    return;
  }

  /* Before/while driving low: if we already drove low last tick and line
     is still high → short to 24V. */
  if (want_low && drove_low && high) {
    fault_24v_short = true;
    drove_low = false;
    tx_finish(false);
    return;
  }
#else
  (void)drove_low;
#endif

  if (want_low) {
    tx_drive_low();
    drove_low = true;
  } else {
    tx_release();
    drove_low = false;
  }

  tx_bit_phase++;
  if (tx_bit_phase > 9) {
    drove_low = false;
    tx_index++;
    if (tx_index >= tx_len) {
      tx_finish(true);
      return;
    }
    tx_byte = tx_data[tx_index];
    tx_bit_phase = 0;
  }
}

extern "C" void bus_hw_usart_irq(void)
{
  if (__HAL_UART_GET_FLAG(&huart1, UART_FLAG_RXNE)) {
    uint8_t b = (uint8_t)(huart1.Instance->DR & 0xFFu);
    /* Ignore bus echo / garbage while we are bit-banging TX. */
    if (g_bus && !tx_active)
      g_bus->on_rx_byte(b);
  }
  if (__HAL_UART_GET_FLAG(&huart1, UART_FLAG_ORE)) {
    __HAL_UART_CLEAR_FLAG(&huart1, UART_FLAG_ORE);
    (void)huart1.Instance->DR;
  }
}

static void hw_transmit_cb(const uint8_t *data, uint8_t len)
{
  platform_transmit(data, len);
}

void bus_hw_init(dumb_bus::DumbBus *bus)
{
  g_bus = bus;
  prng = (uint8_t)(board::read_uid32() & 0xFFu);
  if (prng == 0)
    prng = 0xA5u;
  fault_24v_short = false;
  fault_0v_short = false;
  bus_low_tracking = false;
  tx_active = false;
  tx_release();

  __HAL_RCC_GPIOA_CLK_ENABLE();
  __HAL_RCC_GPIOB_CLK_ENABLE();
  __HAL_RCC_USART1_CLK_ENABLE();
  __HAL_RCC_TIM14_CLK_ENABLE();

  GPIO_InitTypeDef gpio = {0};

  /* TX_INV output, idle released */
  gpio.Pin = board::tx_pin();
  gpio.Mode = GPIO_MODE_OUTPUT_PP;
  gpio.Pull = GPIO_NOPULL;
  gpio.Speed = GPIO_SPEED_FREQ_HIGH;
  HAL_GPIO_Init(board::tx_port(), &gpio);
  tx_release();

  /* RX = PA2 AF1 USART_RX */
  gpio.Pin = board::rx_pin();
  gpio.Mode = GPIO_MODE_AF_PP;
  gpio.Pull = GPIO_PULLUP;
  gpio.Speed = GPIO_SPEED_FREQ_HIGH;
  gpio.Alternate = GPIO_AF1_USART1;
  HAL_GPIO_Init(board::rx_port(), &gpio);

  huart1.Instance = USART1;
  huart1.Init.BaudRate = 10000;
  huart1.Init.WordLength = UART_WORDLENGTH_8B;
  huart1.Init.StopBits = UART_STOPBITS_1;
  huart1.Init.Parity = UART_PARITY_NONE;
  huart1.Init.Mode = UART_MODE_RX;
  huart1.Init.HwFlowCtl = UART_HWCONTROL_NONE;
  huart1.Init.OverSampling = UART_OVERSAMPLING_16;
  HAL_UART_Init(&huart1);
  __HAL_UART_ENABLE_IT(&huart1, UART_IT_RXNE);
  HAL_NVIC_SetPriority(USART1_IRQn, 1, 0);
  HAL_NVIC_EnableIRQ(USART1_IRQn);

  /* TIM14 @ 10 kHz */
  htim14.Instance = TIM14;
  htim14.Init.Prescaler = (SystemCoreClock / 1000000u) - 1u; /* 1 MHz */
  htim14.Init.CounterMode = TIM_COUNTERMODE_UP;
  htim14.Init.Period = 100u - 1u; /* 10 kHz */
  htim14.Init.ClockDivision = TIM_CLOCKDIVISION_DIV1;
  htim14.Init.AutoReloadPreload = TIM_AUTORELOAD_PRELOAD_DISABLE;
  HAL_TIM_Base_Init(&htim14);
  HAL_NVIC_SetPriority(TIM14_IRQn, 0, 0);
  HAL_NVIC_EnableIRQ(TIM14_IRQn);
}

void bus_hw_poll(void)
{
  const uint32_t now = HAL_GetTick();
  const bool high = bus_is_high();

  if (!high) {
    if (!bus_low_tracking) {
      bus_low_tracking = true;
      bus_low_since_ms = now;
    } else if (!tx_active && (now - bus_low_since_ms) >= board::BUS_LOW_FAULT_MS) {
#if !BUS_HW_SKIP_TX_ECHO_CHECK
      fault_0v_short = true;
#endif
    }
  } else {
    bus_low_tracking = false;
    if (fault_0v_short)
      fault_0v_short = false;
  }
}

bool bus_hw_can_transmit(void)
{
#if BUS_HW_SKIP_TX_ECHO_CHECK
  return !tx_active;
#else
  return !fault_24v_short && !fault_0v_short && !tx_active;
#endif
}

bool bus_hw_fault_24v_short(void) { return fault_24v_short; }
bool bus_hw_fault_0v_short(void) { return fault_0v_short; }
void bus_hw_clear_24v_short(void) { fault_24v_short = false; }

/* Expose platform callbacks helpers used by main/app */
namespace bus_hw_cb {
void transmit(const uint8_t *data, uint8_t len) { hw_transmit_cb(data, len); }
bool can_transmit(void) { return bus_hw_can_transmit(); }
uint8_t random8(void)
{
  prng = (uint8_t)(prng * 37u + 17u);
  return prng;
}
} /* namespace bus_hw_cb */
