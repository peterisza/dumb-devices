#include "led.hpp"
#include "board.hpp"
#include "py32f002b_hal.h"

static LedMode mode = LED_IDLE;
static uint32_t last_toggle_ms;
static bool phase;

static void drive_red(void)
{
  /* PA7 high, PB4 low */
  HAL_GPIO_WritePin(board::led_a_port(), board::led_a_pin(), GPIO_PIN_SET);
  HAL_GPIO_WritePin(board::led_b_port(), board::led_b_pin(), GPIO_PIN_RESET);
}

static void drive_green(void)
{
  HAL_GPIO_WritePin(board::led_a_port(), board::led_a_pin(), GPIO_PIN_RESET);
  HAL_GPIO_WritePin(board::led_b_port(), board::led_b_pin(), GPIO_PIN_SET);
}

static void drive_off(void)
{
  HAL_GPIO_WritePin(board::led_a_port(), board::led_a_pin(), GPIO_PIN_RESET);
  HAL_GPIO_WritePin(board::led_b_port(), board::led_b_pin(), GPIO_PIN_RESET);
}

void led_init(void)
{
  __HAL_RCC_GPIOA_CLK_ENABLE();
  __HAL_RCC_GPIOB_CLK_ENABLE();
  GPIO_InitTypeDef gpio = {0};
  gpio.Mode = GPIO_MODE_OUTPUT_PP;
  gpio.Pull = GPIO_NOPULL;
  gpio.Speed = GPIO_SPEED_FREQ_LOW;
  gpio.Pin = board::led_a_pin();
  HAL_GPIO_Init(board::led_a_port(), &gpio);
  gpio.Pin = board::led_b_pin();
  HAL_GPIO_Init(board::led_b_port(), &gpio);
  mode = LED_IDLE;
  phase = false;
  drive_green();
}

void led_set_mode(LedMode m)
{
  if (mode == m)
    return;
  mode = m;
  phase = false;
  last_toggle_ms = 0;
  if (mode == LED_IDLE)
    drive_green();
  else if (mode == LED_FAULT)
    drive_red();
  else
    drive_green();
}

void led_poll(uint32_t now_ms)
{
  if (mode == LED_IDLE) {
    drive_green();
    return;
  }
  if ((now_ms - last_toggle_ms) < 250u)
    return;
  last_toggle_ms = now_ms;
  phase = !phase;
  if (mode == LED_ACTIVE) {
    if (phase)
      drive_green();
    else
      drive_off();
  } else { /* FAULT */
    if (phase)
      drive_red();
    else
      drive_off();
  }
}
