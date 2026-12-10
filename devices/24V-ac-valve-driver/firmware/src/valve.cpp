#include "valve.hpp"
#include "board.hpp"
#include "py32f002b_hal.h"

static ADC_HandleTypeDef hadc;
static TIM_HandleTypeDef htim1;

static uint8_t active_index; /* 0 = off, 1..4 */
static uint8_t error_bits;
static uint32_t active_since_ms;
static uint32_t last_cmd_ms;
static bool polarity;
static uint16_t current_ma;
static uint16_t current_raw;
static uint16_t vbus_mv;
static uint16_t vbus_raw;
static uint32_t last_vbus_ms;
static int8_t temp_c; /* 0x80 = n/a until first successful sample */
static uint32_t last_temp_ms;
static bool blanking;
static uint32_t blank_until_ms;
static bool sense_low_tracking;
static uint32_t sense_low_since_ms;

/* Current sense: free-running 1 kHz sample clock, MA over ~one AC period. */
static uint16_t i_ma_buf[board::CURRENT_MA_WINDOW];
static uint8_t i_ma_i;
static uint8_t i_ma_n;
static uint32_t last_i_ms;

static void all_outputs_coast(void)
{
  for (uint8_t i = 0; i < board::NUM_VALVES; i++) {
    const board::ValvePins &p = board::valve_pins(i);
    HAL_GPIO_WritePin(p.in1_port, p.in1_pin, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(p.in2_port, p.in2_pin, GPIO_PIN_RESET);
  }
}

static void drive_active_polarity(void)
{
  all_outputs_coast();
  if (active_index == 0)
    return;
  const board::ValvePins &p = board::valve_pins((uint8_t)(active_index - 1u));
  if (polarity) {
    HAL_GPIO_WritePin(p.in1_port, p.in1_pin, GPIO_PIN_SET);
    HAL_GPIO_WritePin(p.in2_port, p.in2_pin, GPIO_PIN_RESET);
  } else {
    HAL_GPIO_WritePin(p.in1_port, p.in1_pin, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(p.in2_port, p.in2_pin, GPIO_PIN_SET);
  }
}

static void adc_disable_internal_paths(void)
{
  ADC_ChannelConfTypeDef cfg = {0};
  cfg.Rank = ADC_RANK_NONE;
  cfg.Channel = ADC_CHANNEL_TEMPSENSOR;
  (void)HAL_ADC_ConfigChannel(&hadc, &cfg);
  cfg.Channel = ADC_CHANNEL_VREFINT;
  (void)HAL_ADC_ConfigChannel(&hadc, &cfg);
  CLEAR_BIT(ADC->CCR, ADC_CCR_TSEN | ADC_CCR_VREFEN);
}

static uint16_t adc_read_channel(uint32_t channel)
{
  ADC_ChannelConfTypeDef cfg = {0};
  /* PY32F002B: disable ADC before channel switch */
  HAL_ADC_Stop(&hadc);

  /* ConfigChannel ORs into CHSELR; clear so scan does not convert a previous
     channel first (e.g. CURRENT≈0 returned as VBUS). */
  hadc.Instance->CHSELR = 0;

  cfg.Channel = channel;
  cfg.Rank = ADC_RANK_CHANNEL_NUMBER;
  cfg.SamplingTime = ADC_SAMPLETIME_239CYCLES_5;
  if (HAL_ADC_ConfigChannel(&hadc, &cfg) != HAL_OK)
    return 0;

  if (HAL_ADC_Start(&hadc) != HAL_OK)
    return 0;
  if (HAL_ADC_PollForConversion(&hadc, 10) != HAL_OK)
    return 0;
  uint16_t v = (uint16_t)HAL_ADC_GetValue(&hadc);
  HAL_ADC_Stop(&hadc);

  if (channel == board::ADC_CH_TEMP || channel == board::ADC_CH_VREFINT)
    adc_disable_internal_paths();

  return v;
}

static void clear_current_sense(void)
{
  i_ma_i = 0;
  i_ma_n = 0;
  current_ma = 0;
  current_raw = 0;
}

static void set_fault(uint8_t bits)
{
  error_bits = (uint8_t)(error_bits | bits | ERR_BIT_ERROR);
  active_index = 0;
  clear_current_sense();
  all_outputs_coast();
  HAL_TIM_Base_Stop_IT(&htim1);
}

void valve_init(void)
{
  active_index = 0;
  error_bits = 0;
  polarity = false;
  current_ma = 0;
  current_raw = 0;
  vbus_mv = 0;
  last_vbus_ms = 0;
  temp_c = (int8_t)0x80;
  last_temp_ms = 0;
  i_ma_i = 0;
  i_ma_n = 0;
  last_i_ms = 0;
  blanking = false;
  blank_until_ms = 0;
  sense_low_tracking = false;

  __HAL_RCC_GPIOA_CLK_ENABLE();
  __HAL_RCC_GPIOB_CLK_ENABLE();
  __HAL_RCC_ADC_CLK_ENABLE();
  __HAL_RCC_TIM1_CLK_ENABLE();

  GPIO_InitTypeDef gpio = {0};
  gpio.Mode = GPIO_MODE_OUTPUT_PP;
  gpio.Pull = GPIO_NOPULL;
  gpio.Speed = GPIO_SPEED_FREQ_HIGH;

  for (uint8_t i = 0; i < board::NUM_VALVES; i++) {
    const board::ValvePins &p = board::valve_pins(i);
    gpio.Pin = p.in1_pin;
    HAL_GPIO_Init(p.in1_port, &gpio);
    gpio.Pin = p.in2_pin;
    HAL_GPIO_Init(p.in2_port, &gpio);
  }
  all_outputs_coast();

  /* OUTPUT_SENSE input */
  gpio.Pin = board::out_sense_pin();
  gpio.Mode = GPIO_MODE_INPUT;
  gpio.Pull = GPIO_PULLDOWN;
  HAL_GPIO_Init(board::out_sense_port(), &gpio);

  /* ADC analog pins PB0, PB1 */
  gpio.Pin = GPIO_PIN_0 | GPIO_PIN_1;
  gpio.Mode = GPIO_MODE_ANALOG;
  gpio.Pull = GPIO_NOPULL;
  HAL_GPIO_Init(GPIOB, &gpio);

  hadc.Instance = ADC1;
  hadc.Init.ClockPrescaler = ADC_CLOCK_SYNC_PCLK_DIV2;
  hadc.Init.Resolution = ADC_RESOLUTION_12B;
  hadc.Init.DataAlign = ADC_DATAALIGN_RIGHT;
  hadc.Init.ScanConvMode = ADC_SCAN_DIRECTION_FORWARD;
  hadc.Init.EOCSelection = ADC_EOC_SINGLE_CONV;
  hadc.Init.LowPowerAutoWait = DISABLE;
  hadc.Init.ContinuousConvMode = DISABLE;
  hadc.Init.DiscontinuousConvMode = DISABLE;
  hadc.Init.ExternalTrigConv = ADC_SOFTWARE_START;
  hadc.Init.ExternalTrigConvEdge = ADC_EXTERNALTRIGCONVEDGE_NONE;
  hadc.Init.Overrun = ADC_OVR_DATA_OVERWRITTEN;
  hadc.Init.SamplingTimeCommon = ADC_SAMPLETIME_239CYCLES_5;
  HAL_ADC_Init(&hadc);
  HAL_ADC_Calibration_Start(&hadc);

  /* TIM1 update @ 120 Hz for polarity */
  htim1.Instance = TIM1;
  htim1.Init.Prescaler = (SystemCoreClock / 10000u) - 1u; /* 10 kHz */
  htim1.Init.CounterMode = TIM_COUNTERMODE_UP;
  htim1.Init.Period = (10000u / board::VALVE_POLARITY_HZ) - 1u;
  htim1.Init.ClockDivision = TIM_CLOCKDIVISION_DIV1;
  htim1.Init.RepetitionCounter = 0;
  htim1.Init.AutoReloadPreload = TIM_AUTORELOAD_PRELOAD_DISABLE;
  HAL_TIM_Base_Init(&htim1);
  HAL_NVIC_SetPriority(TIM1_BRK_UP_TRG_COM_IRQn, 2, 0);
  HAL_NVIC_EnableIRQ(TIM1_BRK_UP_TRG_COM_IRQn);
}

extern "C" void valve_tim1_irq(void)
{
  if (__HAL_TIM_GET_FLAG(&htim1, TIM_FLAG_UPDATE) == RESET)
    return;
  __HAL_TIM_CLEAR_IT(&htim1, TIM_IT_UPDATE);

  if (active_index == 0)
    return;

  polarity = !polarity;
  drive_active_polarity();
  blanking = true;
  blank_until_ms = HAL_GetTick() + board::OUTPUT_SENSE_BLANK_MS;
  sense_low_tracking = false;
}

void valve_poll(uint32_t now_ms)
{
  /* Auto-off after timeout from last set */
  if (active_index != 0 && (now_ms - last_cmd_ms) >= board::VALVE_TIMEOUT_MS) {
    active_index = 0;
    clear_current_sense();
    all_outputs_coast();
    HAL_TIM_Base_Stop_IT(&htim1);
  }

  /* OUTPUT_SENSE: HIGH while a driver output is at 24V; LOW = current limit.
     Blank after edges; require sustained LOW (not a single sample / startup). */
  if (blanking && (int32_t)(now_ms - blank_until_ms) >= 0)
    blanking = false;

  if (active_index != 0 && !blanking) {
    if (HAL_GPIO_ReadPin(board::out_sense_port(), board::out_sense_pin()) ==
        GPIO_PIN_RESET) {
      if (!sense_low_tracking) {
        sense_low_tracking = true;
        sense_low_since_ms = now_ms;
      } else if ((now_ms - sense_low_since_ms) >= board::OUTPUT_SENSE_FAULT_MS) {
        set_fault(ERR_BIT_OVERCURRENT);
      }
    } else {
      sense_low_tracking = false;
    }
  } else {
    sense_low_tracking = false;
  }

  if (active_index != 0 &&
      (now_ms - last_i_ms) >= board::CURRENT_SAMPLE_MS) {
    last_i_ms = now_ms;
    current_raw = adc_read_channel(board::ADC_CH_CURRENT);
    const uint16_t sample = board::adc_to_current_ma(current_raw);
    i_ma_buf[i_ma_i] = sample;
    i_ma_i = (uint8_t)((i_ma_i + 1u) % board::CURRENT_MA_WINDOW);
    if (i_ma_n < board::CURRENT_MA_WINDOW)
      i_ma_n++;

    uint32_t sum = 0;
    for (uint8_t i = 0; i < i_ma_n; i++)
      sum += i_ma_buf[i];
    current_ma = (uint16_t)(sum / i_ma_n);

    if (i_ma_n >= board::CURRENT_MA_WINDOW &&
        (now_ms - active_since_ms) >= board::CURRENT_SETTLE_MS) {
      if (current_ma > board::CURRENT_OVER_MA)
        set_fault(ERR_BIT_OVERCURRENT);
      /* No undercurrent fault: low-power solenoids draw well under 100 mA. */
    }
  }

  if ((now_ms - last_vbus_ms) >= 20u) {
    last_vbus_ms = now_ms;
    const uint16_t raw_v = adc_read_channel(board::ADC_CH_VBUS);
    vbus_raw = raw_v;
    vbus_mv = board::adc_to_vbus_mv(raw_v);
    if (active_index != 0 && vbus_mv < board::VBUS_UNDER_MV)
      set_fault(ERR_BIT_UNDERVOLTAGE);
  }

  /* Junction temp only while idle — TS/VREFINT mux must not run during I-sense. */
  if (active_index == 0 &&
      (last_temp_ms == 0u || (now_ms - last_temp_ms) >= board::TEMP_POLL_MS)) {
    last_temp_ms = now_ms == 0u ? 1u : now_ms;
    const uint16_t raw_ts = adc_read_channel(board::ADC_CH_TEMP);
    const uint16_t raw_vref = adc_read_channel(board::ADC_CH_VREFINT);
    temp_c = board::adc_to_temp_c(raw_ts, raw_vref);
  }
}

bool valve_set(uint8_t index_1based, uint32_t now_ms)
{
  if (error_bits != 0)
    return false;

  if (index_1based > board::NUM_VALVES)
    return false;

  if (index_1based > 0 && vbus_mv < board::VBUS_UNDER_MV) {
    set_fault(ERR_BIT_UNDERVOLTAGE);
    return false;
  }

  last_cmd_ms = now_ms;
  active_index = index_1based;
  clear_current_sense();
  last_i_ms = now_ms; /* next sample on following ms tick */

  if (active_index == 0) {
    all_outputs_coast();
    HAL_TIM_Base_Stop_IT(&htim1);
    return true;
  }

  active_since_ms = now_ms;
  polarity = false;
  drive_active_polarity();
  /* Sense is pulldown — blank until outputs settle (same as polarity edge). */
  blanking = true;
  blank_until_ms = now_ms + board::OUTPUT_SENSE_BLANK_MS;
  sense_low_tracking = false;
  __HAL_TIM_SET_COUNTER(&htim1, 0);
  __HAL_TIM_CLEAR_FLAG(&htim1, TIM_FLAG_UPDATE);
  HAL_TIM_Base_Start_IT(&htim1);
  return true;
}

void valve_clear_faults(void)
{
  error_bits = 0;
}

uint8_t valve_active_index(void) { return active_index; }
uint8_t valve_error_bits(void) { return error_bits; }
uint16_t valve_current_ma(void) { return current_ma; }
uint16_t valve_current_raw(void) { return current_raw; }
uint16_t valve_vbus_mv(void) { return vbus_mv; }
uint16_t valve_vbus_raw(void) { return vbus_raw; }
int8_t valve_temp_c(void) { return temp_c; }
bool valve_has_fault(void) { return error_bits != 0; }
