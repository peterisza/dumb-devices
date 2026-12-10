#include "py32f002b_hal.h"
#include "board.hpp"
#include "dumb_bus.hpp"
#include "bus_hw.hpp"
#include "hsi_trim.hpp"
#include "led.hpp"
#include "valve.hpp"
#include "app.hpp"

static dumb_bus::DumbBus bus;

static uint32_t now_ms_cb(void)
{
  return HAL_GetTick();
}

static void on_frame_cb(uint32_t addr, uint8_t type, const uint8_t *data, uint8_t data_len)
{
  app_on_frame(addr, type, data, data_len);
}

int main(void)
{
  HAL_Init();

  led_init();
  hsi_trim_init();
  valve_init();

  dumb_bus::Callbacks cb;
  cb.transmit = bus_hw_cb::transmit;
  cb.on_frame = on_frame_cb;
  cb.now_ms = now_ms_cb;
  cb.random8 = bus_hw_cb::random8;
  cb.can_transmit = bus_hw_cb::can_transmit;

  bus.init(board::read_uid32(), cb);
  bus_hw_init(&bus);
  app_init(&bus);
  while (1) {
    const uint32_t now = HAL_GetTick();
    bus_hw_poll();
    bus.poll();
    valve_poll(now);
    hsi_trim_poll(now);
    app_poll(now);
    led_poll(now);
  }
}

extern "C" void APP_ErrorHandler(void)
{
  while (1) {
  }
}
