#include "hsi_trim.hpp"
#include "py32f002b_hal.h"

/*
 * LSE (32.768 kHz crystal) clocks LPTIM. Each LPTIM ARR match ≈ 1 s of LSE.
 * Between matches we count HSI cycles (SysTick-based) and nudge HSI_TRIM so
 * that count ≈ HSI_VALUE (24 MHz).
 */

enum {
  LSE_WINDOW_TICKS = 32768u, /* 1.000 s @ 32768 Hz; LPTIM ARR = ticks - 1 */
  /* Ignore error inside ±0.05% before trimming. */
  HSI_DEADBAND_CYCLES = HSI_VALUE / 2000u
};

static LPTIM_HandleTypeDef hlptim;
static bool lse_ready;
static volatile bool have_prev;
static volatile uint32_t prev_hsi_cycles;
static volatile uint32_t last_hsi_hz;
static volatile bool measurement_pending;
static volatile uint16_t pending_trim_delta; /* 0=none, 1=inc, 2=dec — applied in poll */

static uint32_t hsi_cycles_now(void)
{
  uint32_t ms1, ms2, val, load;
  do {
    ms1 = HAL_GetTick();
    val = SysTick->VAL;
    ms2 = HAL_GetTick();
  } while (ms1 != ms2);
  load = SysTick->LOAD;
  return ms1 * (HSI_VALUE / 1000u) + (load - val);
}

static uint16_t read_hsi_trim(void)
{
  return (uint16_t)(READ_BIT(RCC->ICSCR, RCC_ICSCR_HSI_TRIM) >> RCC_ICSCR_HSI_TRIM_Pos);
}

static void write_hsi_trim(uint16_t trim)
{
  if (trim > 0x1FFFu)
    trim = 0x1FFFu;
  MODIFY_REG(RCC->ICSCR, RCC_ICSCR_HSI_TRIM, ((uint32_t)trim << RCC_ICSCR_HSI_TRIM_Pos));
}

extern "C" void HAL_LPTIM_AutoReloadMatchCallback(LPTIM_HandleTypeDef *hlptim_cb)
{
  (void)hlptim_cb;
  const uint32_t now = hsi_cycles_now();
  if (have_prev) {
    const uint32_t delta = now - prev_hsi_cycles;
    last_hsi_hz = delta; /* window is 1.000 s of LSE */
    measurement_pending = true;

    /* Higher HSI_TRIM → higher HSI frequency (typical for this family). */
    if (delta > HSI_VALUE + HSI_DEADBAND_CYCLES)
      pending_trim_delta = 2; /* decrease */
    else if (delta + HSI_DEADBAND_CYCLES < HSI_VALUE)
      pending_trim_delta = 1; /* increase */
    else
      pending_trim_delta = 0;
  }
  prev_hsi_cycles = now;
  have_prev = true;
}

extern "C" void LPTIM1_IRQHandler(void)
{
  HAL_LPTIM_IRQHandler(&hlptim);
}

void hsi_trim_init(void)
{
  lse_ready = false;
  have_prev = false;
  last_hsi_hz = 0;
  measurement_pending = false;
  pending_trim_delta = 0;

  __HAL_RCC_PWR_CLK_ENABLE();

  RCC_OscInitTypeDef osc = {0};
  osc.OscillatorType = RCC_OSCILLATORTYPE_LSE;
  osc.LSEState = RCC_LSE_ON;
  osc.LSEDriver = RCC_LSEDRIVE_MEDIUM;
  if (HAL_RCC_OscConfig(&osc) != HAL_OK)
    return;

  RCC_PeriphCLKInitTypeDef periph = {0};
  periph.PeriphClockSelection = RCC_PERIPHCLK_LPTIM;
  periph.LptimClockSelection = RCC_LPTIMCLKSOURCE_LSE;
  if (HAL_RCCEx_PeriphCLKConfig(&periph) != HAL_OK)
    return;

  __HAL_RCC_LPTIM_CLK_ENABLE();

  hlptim.Instance = LPTIM1;
  hlptim.Init.Prescaler = LPTIM_PRESCALER_DIV1;
  hlptim.Init.UpdateMode = LPTIM_UPDATE_IMMEDIATE;
  if (HAL_LPTIM_Init(&hlptim) != HAL_OK)
    return;

  HAL_NVIC_SetPriority(LPTIM1_IRQn, 3, 0);
  HAL_NVIC_EnableIRQ(LPTIM1_IRQn);

  prev_hsi_cycles = hsi_cycles_now();
  have_prev = true;

  if (HAL_LPTIM_SetContinue_Start_IT(&hlptim, LSE_WINDOW_TICKS - 1u) != HAL_OK)
    return;

  lse_ready = true;
}

void hsi_trim_poll(uint32_t now_ms)
{
  (void)now_ms;
  if (!lse_ready)
    return;

  __disable_irq();
  const uint16_t adj = pending_trim_delta;
  pending_trim_delta = 0;
  __enable_irq();
  if (adj == 0)
    return;

  uint16_t trim = read_hsi_trim();
  if (adj == 1 && trim < 0x1FFFu)
    write_hsi_trim((uint16_t)(trim + 1u));
  else if (adj == 2 && trim > 0u)
    write_hsi_trim((uint16_t)(trim - 1u));
}

bool hsi_trim_lse_ready(void) { return lse_ready; }

uint16_t hsi_trim_value(void) { return read_hsi_trim(); }

uint32_t hsi_trim_last_hsi_hz(void) { return last_hsi_hz; }

bool hsi_trim_take_measurement(void)
{
  __disable_irq();
  const bool ready = measurement_pending;
  measurement_pending = false;
  __enable_irq();
  return ready;
}
