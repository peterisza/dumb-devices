# 8 W LED driver firmware

U8 = PY32F002BF15P6TR (Cortex-M0+, 24 KB flash, 3 KB RAM). One PWM output
(Q7, HL2310A) for a single-colour lamp or LED strip, on the bus with the
ddbus device stack, behind the bus bootloader (`shared/firmware/ddboot`).
Derived from the 18 W driver's bus app (`devices/18W-led-driver/firmware`):
the same comparator and break protection, one channel, no eFuse.

**Not tested on an 8 W board yet.**

## Command and status

| Type | Command | Data |
| --- | --- | --- |
| `0x80` | Set level | Brightness (1: 0 = off, 1–255 perceptual), fade (1: × 100 ms) |

The fade runs on the perceptual level (gamma 2.2 above the lamp floor), so it
looks even. A new command during a fade continues from where the fade is.
All outputs off (`0x05`) switches the lamp off at once.

Status, product part: last command (`0x80`) and its brightness. Error code:
latched and retried faults first (overcurrent `0x01` with bit 7 while
retrying, internal `0x07`, self-test `0x0A`, overtemperature `0x05`,
overvoltage `0x04`), then the DATA line warnings (`0x06`, `0x08`), then high
temperature `0x09` and undervoltage `0x03`. Supply current: n/a.

**Health (shared/firmware/ddhealth).** The status carries the chip temperature
(1 °C). From 65 °C the device reports `0x09` (high temperature, cleared below
60 °C); at 75 °C it latches `0x05` (overtemperature) and switches its outputs
off. A reset command clears that latch only below 50 °C (until then it is
ignored); a power cycle always does. The 5 V rail is checked once per second
from VREFINT: below 4.5 V `0x03` (sticky warning), above 5.6 V `0x04`
(latched). The first check runs at start-up, before the output can come on.

**Threshold self-test.** At start-up, after C23 has charged and before the
break is routed, the ADC checks the two protection dividers: PB1 (R16/(R15+R16),
about 167 counts) and PA3 (R18/(R17+R18), about 402 counts), each within 10 %
or 8 counts. A missing, wrong or badly soldered resistor there would move the
overcurrent limit without anything noticing, so a failed check latches `0x0A`
(self-test failed) and the lamp never switches on. The readings are kept in
`g_lamp.selftest_limit` and `g_lamp.selftest_adaptive` for debugging.

**Self-tests for soldering faults**. Neither switches
the output on; the lamp stays dark throughout.

- Break chain: after TIM1 is set up with the break routed (output at 0 %), PB0
  drives the SENSE net high for 1 ms (1.1 mA into R43). Both comparators must
  report overcurrent and the break must clear MOE. Then 50 ms for C23 to
  recharge, and both comparators must be healthy again. This catches an open
  SENSE, ADAPTIVE or limit pin, a comparator input bridged to a neighbour, and
  a dead break path.
- SENSE zero: the ADC reading of SENSE with no current (at most 40 counts),
  kept as the reference for the check below.

Each failure latches `0x0A`; `g_lamp.selftest_step` says which test (1
thresholds, 2 break chain, 4 SENSE zero). The pins are locked after these
tests. Start-up takes 51 ms longer.

**Current with the output off.** From 20 ms after the output went to 0 %, the
shunt is read every 500 ms. Three readings in a row more than 20 counts (about
50 mA) above the start-up zero latch `0x01` (cause 7): a FET conducts without a
gate signal (open or floating gate, drain-source short), or the output is
shorted to ground. This board has no switch in front of the lamp, so the
firmware can only report it; the supply fuse and the overtemperature latch
remain the protection. `g_lamp.sense_zero` and `g_lamp.sense_off` hold the
readings.

An open gate is not tested at start-up: charging the gate to time it would
switch the FET on for a moment and flash the lamp.

Identity: vendor ID as the other devices (placeholder), product ID `0x0003`
(placeholder), hardware version 1, firmware 2, name "8W LED driver"
(`src/boot_config.h`).

## Protection

| Layer | Where | Acts |
| --- | --- | --- |
| COMP1 | PB0 shunt vs PB1 (R15 47k / R16 2k: 0.204 V = 408 mA on 0.5 Ω) | Its output PB3 pulls the adaptive limit down while the current is above about 400 mA |
| COMP2 + TIM1 break | PA4 shunt vs PA3 adaptive limit (R17 33k / R18 3.6k: about 0.98 A, falling to about 375 mA with PB3 low; C23 2.2 µF) | Cuts the gate within microseconds; the firmware retries after 1 s, 10 s, 30 s, 1 min, then latches |
| Q1 latch | Shunt top through R33 / C17 to NRST | Resets the MCU on a short if the break did not act (double fault) |
| F3 | 0.75 A on LED+ | Opens if LED+ is shorted to 0 V |

The register set-up is the 18 W driver's (verified there); the thresholds are
this board's resistor values, not measured here. `LAMP_FLOOR` (the shortest
on-time that still lights) is the 18 W test lamp's value until it is measured
on an 8 W lamp.

## LED4 (PA1)

| LED4 | Meaning |
| --- | --- |
| solid | lamp fault latched |
| 5 Hz | lamp retrying after a fault |
| 1 Hz | DATA line warning (shorted to 24 V or stuck low) |
| fast | unassigned, advertising |
| short flash every 2 s | assigned, all well |

In the bootloader (update mode): blinking every 0.7 s, flickering while an image comes in.

## Pins

PA0 PWM (TIM1 CH1), PA3 / PA4 COMP2, PB0 / PB1 COMP1, PB3 COMP1 out, PA1 LED,
PB4 TX_INV, PB2 TX_OFF, PA7 RX (USART1). Y1 is not used yet.

## Build, flash, update

    make            # build/isrprobe0/led.elf / .hex / .bin, led-full.hex
    make flash      # led-full.hex: pyOCD + WCH-LinkE in DAP mode (wlink mode-switch --dap)

`led-full.hex` holds bootloader + application + image record; flash that one
over SWD (or with the browser flasher), not `led.hex`. `led.bin` is the
update image for the bus:
`python3 shared/firmware/ddbus/tools/host_tool.py update <led.bin> all --product 0x0003`.

With the controller on USB: `host_tool.py send <device> 0x80 8010 --r` (half
brightness, 1.6 s fade).
