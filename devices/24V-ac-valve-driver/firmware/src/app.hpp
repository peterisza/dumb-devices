#pragma once

#include "dumb_bus.hpp"

void app_init(dumb_bus::DumbBus *bus);
void app_poll(uint32_t now_ms);
void app_on_frame(uint32_t addr, uint8_t type, const uint8_t *data, uint8_t data_len);
