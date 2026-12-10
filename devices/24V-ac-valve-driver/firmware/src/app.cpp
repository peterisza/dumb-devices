#include "app.hpp"
#include "board.hpp"
#include "valve.hpp"
#include "led.hpp"
#include "bus_hw.hpp"
#include "hsi_trim.hpp"

#include <string.h>

static dumb_bus::DumbBus *g_bus;
static bool debug_on;
static bool status_dirty;
static uint32_t last_status_ms;
static uint32_t boot_ms;
static bool startup_sent;
static uint8_t last_valve_index;
static uint8_t last_errors;
static uint32_t last_debug_sense_ms;

static bool build_and_send_status(bool broadcast_style_delay)
{
  uint8_t data[8];
  data[0] = (uint8_t)(board::DEVICE_TYPE);
  data[1] = (uint8_t)(board::DEVICE_TYPE >> 8);
  data[2] = valve_error_bits();
  uint16_t power = 0xFFFF;
  if (valve_active_index() != 0) {
    uint16_t ma = valve_current_ma();
    power = (uint16_t)((ma + 5u) / 10u); /* 0.01 A units */
  }
  data[3] = (uint8_t)power;
  data[4] = (uint8_t)(power >> 8);
  data[5] = (uint8_t)valve_temp_c(); /* cached; temp change does not dirty status */
  data[6] = (uint8_t)board::NUM_VALVES;
  data[7] = valve_active_index();

  bool ok;
  if (broadcast_style_delay)
    ok = g_bus->send_delayed_broadcast_response(dumb_bus::MSG_STATUS, data, sizeof(data));
  else
    ok = g_bus->send(g_bus->node_id(), dumb_bus::MSG_STATUS, data, sizeof(data));

  if (!ok)
    return false;

  last_status_ms = HAL_GetTick();
  status_dirty = false;
  last_valve_index = valve_active_index();
  last_errors = valve_error_bits();
  return true;
}

static uint8_t append_u32(char *dst, uint8_t pos, uint8_t max, uint32_t v)
{
  char tmp[10];
  uint8_t n = 0;
  do {
    tmp[n++] = (char)('0' + (v % 10u));
    v /= 10u;
  } while (v != 0 && n < sizeof(tmp));
  while (n > 0 && pos < max)
    dst[pos++] = tmp[--n];
  return pos;
}

static uint8_t append_u16(char *dst, uint8_t pos, uint8_t max, uint16_t v)
{
  return append_u32(dst, pos, max, v);
}

static void send_debug_text(const char *text, uint8_t len, bool broadcast_style_delay)
{
  if (len > 50u)
    len = 50u;
  if (broadcast_style_delay)
    g_bus->send_delayed_broadcast_response(dumb_bus::MSG_DEBUG, (const uint8_t *)text, len);
  else
    g_bus->send(g_bus->node_id(), dumb_bus::MSG_DEBUG, (const uint8_t *)text, len);
}

static void send_debug_hsi_trim(bool broadcast_style_delay)
{
  char buf[50];
  uint8_t p = 0;
  const char *a = "hsi_trim=";
  while (*a && p < sizeof(buf))
    buf[p++] = *a++;
  p = append_u16(buf, p, (uint8_t)sizeof(buf), hsi_trim_value());
  const char *b = " hz=";
  while (*b && p < sizeof(buf))
    buf[p++] = *b++;
  p = append_u32(buf, p, (uint8_t)sizeof(buf), hsi_trim_last_hsi_hz());
  if (!hsi_trim_lse_ready()) {
    const char *c = " noLSE";
    while (*c && p < sizeof(buf))
      buf[p++] = *c++;
  }
  send_debug_text(buf, p, broadcast_style_delay);
}

/* e.g. "vbus=20800 raw=883 i=120 ir=98 e=00" */
static void send_debug_vbus(bool broadcast_style_delay)
{
  char buf[50];
  uint8_t p = 0;
  const char *prefix = "vbus=";
  while (*prefix && p < sizeof(buf))
    buf[p++] = *prefix++;
  p = append_u16(buf, p, (uint8_t)sizeof(buf), valve_vbus_mv());
  const char *mid = " raw=";
  while (*mid && p < sizeof(buf))
    buf[p++] = *mid++;
  p = append_u16(buf, p, (uint8_t)sizeof(buf), valve_vbus_raw());
  const char *i = " i=";
  while (*i && p < sizeof(buf))
    buf[p++] = *i++;
  p = append_u16(buf, p, (uint8_t)sizeof(buf), valve_current_ma());
  const char *ir = " ir=";
  while (*ir && p < sizeof(buf))
    buf[p++] = *ir++;
  p = append_u16(buf, p, (uint8_t)sizeof(buf), valve_current_raw());
  const char *err = " e=";
  while (*err && p < sizeof(buf))
    buf[p++] = *err++;
  const uint8_t bits = valve_error_bits();
  static const char hex[] = "0123456789abcdef";
  if (p < sizeof(buf))
    buf[p++] = hex[(bits >> 4) & 0x0fu];
  if (p < sizeof(buf))
    buf[p++] = hex[bits & 0x0fu];
  send_debug_text(buf, p, broadcast_style_delay);
}

void app_init(dumb_bus::DumbBus *bus)
{
  g_bus = bus;
  debug_on = false;
  status_dirty = false;
  boot_ms = HAL_GetTick();
  last_status_ms = boot_ms;
  startup_sent = false;
  last_valve_index = 0;
  last_errors = 0;
  last_debug_sense_ms = 0;
}

void app_on_frame(uint32_t addr, uint8_t type, const uint8_t *data, uint8_t data_len)
{
  const bool broadcast = (addr == dumb_bus::ADDR_BROADCAST);

  if (type == dumb_bus::CMD_GET_STATUS) {
    if (!build_and_send_status(broadcast))
      status_dirty = true;
    return;
  }

  if (type == dumb_bus::CMD_RESET) {
    valve_clear_faults();
    bus_hw_clear_24v_short();
    led_set_mode(valve_has_fault() ? LED_FAULT : LED_IDLE);
    if (!build_and_send_status(broadcast))
      status_dirty = true;
    return;
  }

  if (type == dumb_bus::CMD_DEBUG_SWITCH) {
    if (data_len >= 1) {
      debug_on = data[0] != 0;
      if (debug_on)
        send_debug_vbus(broadcast);
    }
    return;
  }

  if (type == 0x80) { /* set output */
    uint8_t idx = (data_len >= 1) ? data[0] : 0;
    (void)valve_set(idx, HAL_GetTick());
    /* One status when bus is free — avoid send() during RX/TX race. */
    status_dirty = true;
    if (valve_has_fault())
      led_set_mode(LED_FAULT);
    else if (valve_active_index() != 0)
      led_set_mode(LED_ACTIVE);
    else
      led_set_mode(LED_IDLE);
    return;
  }
}

void app_poll(uint32_t now_ms)
{
  if (valve_active_index() != last_valve_index || valve_error_bits() != last_errors)
    status_dirty = true;

  if (!startup_sent && (now_ms - boot_ms) >= board::STATUS_STARTUP_MS) {
    startup_sent = true;
    build_and_send_status(false);
  }

  if (status_dirty && !g_bus->busy()) {
    if (!build_and_send_status(false))
      status_dirty = true; /* still in flight; retry next poll */
  }

  if ((now_ms - last_status_ms) >= board::STATUS_PERIOD_MS && !g_bus->busy())
    build_and_send_status(false);

  if (debug_on && !g_bus->busy()) {
    if ((now_ms - last_debug_sense_ms) >= 1000u) {
      last_debug_sense_ms = now_ms;
      send_debug_vbus(false); /* includes i= / ir= */
    }
    if (hsi_trim_take_measurement())
      send_debug_hsi_trim(false);
  }

  if (valve_has_fault() || bus_hw_fault_24v_short())
    led_set_mode(LED_FAULT);
  else if (valve_active_index() != 0)
    led_set_mode(LED_ACTIVE);
  else
    led_set_mode(LED_IDLE);
}
