# ddhealth

Board health for the PY32F002B bus devices: supply voltage, chip temperature
with the overtemperature latch, and analog start-up self-tests. Plain C, no
HAL, no libgcc, so it links into the `-nostdlib` bus apps. Used by the 8 W and
18 W LED drivers and the contact relay.

## What it does

| Check | How | Result |
|---|---|---|
| Chip temperature | Internal sensor (ADC channel 8), factory calibration at 30 °C and 85 °C (`0x1FFF0114`, `0x1FFF0118`), VDD from VREFINT. One sample per second, average of the last four. | Status byte "internal temperature". Warning `0x09` at 65 °C (cleared below 60 °C). Fault `0x05` at 75 °C, latched. |
| Supply (5 V rail) | VREFINT (ADC channel 9, about 1.2 V) against VDD, once per second. | Below 4.5 V: warning `0x03`, sticky (cleared after 60 s above). Above 5.6 V: fault `0x04`, latched. |
| Analog self-test | `ddh_ratio_ok()`: a pin must sit at a given fraction of VDD (median of three readings, 10 % or 8 counts). | The product decides; the LED drivers latch `0x0A` and never switch on. |

The first sample is taken at start-up, before the outputs are enabled, so a
board that starts hot or with a wrong supply never switches its load on.

**Overtemperature latch.** While latched, the product keeps its outputs off.
A reset command restarts the device only once the chip is below 50 °C
(`ddh_reset_allowed()`); until then the reset is ignored. A power cycle always
restarts it, and it latches again at once if the chip is still at 75 °C.

The thresholds are `#define`s in `include/ddhealth/health.h` and can be
overridden per product (for example the supply limits on a 3.3 V board).

## Using it

```c
ddh_init();                      // once: ADC clock and calibration
ddh_monitor_init(&g_health);
ddh_monitor_poll(&g_health, now); // first sample before the outputs come on
...
ddh_monitor_poll(&g_health, now); // every main loop pass; samples once per second
status[3] = (uint8_t)g_health.temp_c;
if (ddh_fault(&g_health)) /* switch outputs off, latched */;
```

Error code priority in the products: latched faults (the product's own and
`ddh_fault()`), then the DATA line warnings, then `ddh_warning()`.

## ADC channels (PY32F002B, TSSOP-20)

PB1 = 0, PA3 = 1, PA4 = 2, PA6 = 3, PA7 = 4, PC0 = 5, PB6 = 6, PB0 = 7,
temperature sensor = 8, VREFINT = 9. PB1 and PB0 are confirmed by the
irrigation valve driver firmware; the others are from the datasheet's pin
table.

## Not tested on hardware yet

Written 30 Nov 2026 from the Puya HAL register sequence and compile-checked
for Cortex-M0+; check the temperature and VDD readings on a board before
relying on them.
