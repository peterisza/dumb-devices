# Firmware module layout

```
lib/dumb_bus/dumb_bus.hpp   Portable header-only bus protocol (CRC, frames, TX retry policy)
src/board.hpp               Pin map, device constants, ADC scaling
src/bus_hw.cpp/.hpp         PY32 UART RX + 10 kHz bit-bang TX + idle/EOF + line faults
src/hsi_trim.cpp/.hpp       LSE vs HSI measurement → HSI trim (separate file as required)
src/led.cpp/.hpp            Anti-parallel green/red indicator
src/valve.cpp/.hpp          4× AT8236, 120 Hz polarity, CURRENT/VBUS/OUTPUT sense, faults
src/app.cpp/.hpp            Command handlers, status scheduling, ties bus ↔ valve/led
src/main.cpp                Init + main loop
```

Data flow: UART RX IRQ → `DumbBus::on_rx_byte` → EOF (1 ms idle) → CRC/length check → `app` handler → optional `DumbBus::send` → `bus_hw` bit-bang TX with collision detect.
