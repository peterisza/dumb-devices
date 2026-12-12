# 18 W LED driver firmware

Bare-metal firmware for the `18W-led-driver` board (slug `led-driver-18w`),
U8 = PY32F002BF15P6TR (Cortex-M0+, 24 KB flash, 3 KB RAM). The design intent
is in `../hardware-documentation.pdf`; register details were checked
against the PY32F002B Reference Manual V1.0 and datasheet V0.3.

| App | Source | What it does |
| --- | --- | --- |
| `blink` | `src/blink.c` | Blinks LED4 (PB5) about 0.6 s on / off. Touches no other GPIO. |
| `protection` | `src/protection.c` | Arms the comparator + TIM1-break protection. Default build leaves the lamp rail **off** and both channels at 0 %. |
| `bus` | `src/bus.cpp`, `src/lamp.c` | The driver on the bus: lamp output with its protections, light and channel commands. See "Bus app" below. |

Clock: the internal oscillator (HSI) selects 24 MHz at power-on, but with a
generic trim; on this board it measured ~26.9 MHz (PWM at 1.4 kHz instead
of 1250 Hz). `protection` copies the chip's factory 24 MHz calibration from
`0x1FFF0100` into `RCC_ICSCR` at start-up, as RM 8.6.2 requires. `blink`
does not, so its period is a little shorter than planned. No crystal (LSE)
code yet.

## Build

Needs `arm-none-eabi-gcc` (`brew install arm-none-eabi-gcc`).

```bash
make                         # both apps, STAGE=0
make STAGE=1                 # protection bring-up stage, see below
make USE_IWDG=1              # also start the independent watchdog
```

Each `STAGE` / `USE_IWDG` combination builds into its own folder
(`build/stage0-iwdg0/`, ...), so a binary from another stage is never reused.

## Flash (verified on this board)

One-time setup:

1. Put the WCH-LinkE in ARM/DAP mode. On macOS the ModeS button did not work;
   [`wlink`](https://github.com/ch32-rs/wlink) did: `wlink mode-switch --dap`.
   The mode is stored in the adapter (USB ID `1a86:8012` = DAP, `1a86:8010` = RISC-V).
2. `pipx install pyocd` and `pyocd pack install PY32F002Bx5` (Puya.PY32F0xx_DFP).
3. Wire J1: 1 GND, 2 SWDIO, 3 5V, 4 SWCLK, 5 NRST. A reversed connector swaps
   GND/NRST and SWDIO/SWCLK while 5 V still lands on pin 3: the symptom is
   "SWD No ACK".

Then:

```bash
make flash APP=protection            # STAGE=0 by default
make flash APP=blink
```

## Bus app

The driver on the bus: the shared ddbus device stack (`shared/firmware/ddbus`)
and the lamp output with its protections (`src/lamp.c`, the start-up order and
supervision verified with `protection.c`, which stays as the bring-up tool).

- **Commands** (product, with or without R):
  - `0x80` set light, constant brightness: brightness (0-255, perceptual),
    colour mix (0 = warmest, 255 = coldest), fade time (x 100 ms). The light
    output does not change with the mix: at 255 the two channels share one
    period (mix 128: about 50 % + 50 %).
  - `0x81` set channels: cold level, warm level (0-255 each), fade time.
    Independent; both may be at 100 %.
  - `0x82` set light, relative brightness: brightness, mix, fade time as for
    `0x80`, but 255 is the brightest the lamp can do at that mix: one channel
    at 100 % at either end, both at 100 % at mix 128. Moving the mix at full
    brightness therefore changes the light output (up to 2x).
  - `0x83` set one output: output (0 = OUT1/cold, 1 = OUT2/warm), level
    (0-255), fade time. The other output keeps its level or its own fade, so
    the two can drive two separate lamps. Reported in the status like `0x81`
    (both outputs). Two lamps at up to 9 W each fit the 18 W rating.
  - Both channels together are limited by `LAMP_SUM_MAX` (`src/lamp.h`): 200 %
    for the test lamp (7.5 W per channel, 15 W both, inside the 18 W rating;
    15 W is about 0.63 A, below the 1.18 A of COMP1). For a lamp whose single
    channel can use the whole 18 W, build with `-DLAMP_SUM_MAX=19200`: one
    channel at a time, as the hardware document assumes.
  - Levels follow the gamma 2.2 curve above the lamp floor. `0x80` and
    `0x82` fade brightness (on the gamma curve) and mix (linearly) and work
    out the two channels every ms, so a colour change keeps the light output
    and the colour moves evenly; from dark the mix jumps to its new value.
    Fading the two channels on the gamma curve each would dip to about 44 %
    halfway between the two whites. `0x81` fades each channel on its own.
    A fade starting after a different command picks up from what the lamp
    shows at that moment. "All outputs off" switches both channels off.
- **Status:** the common fields, then the last command (`0x80`/`0x81`/`0x82`; `0x83` shows as `0x81`) and its
  two values. Error code: lamp faults first (`0x01` overcurrent, `0x81` while
  retrying, `0x07` internal, `0x0A` self-test, `0x05` overtemperature, `0x04`
  overvoltage), then the DATA line warnings (`0x06`, `0x08`), then high
  temperature `0x09` and undervoltage `0x03`.

  **Health (shared/firmware/ddhealth).** The status carries the chip temperature
  (1 °C). From 65 °C the device reports `0x09` (high temperature, cleared below
  60 °C); at 75 °C it latches `0x05` (overtemperature) and switches its outputs
  off. A reset command clears that latch only below 50 °C (until then it is
  ignored); a power cycle always does. The 5 V rail is checked once per second
  from VREFINT: below 4.5 V `0x03` (sticky warning), above 5.6 V `0x04`
  (latched). The first check runs at start-up, before the output can come on.

  **Threshold self-test.** At start-up, after C23 has charged and before the
  break is routed, the ADC checks the two protection dividers: PB1 (R16/(R15+R16),
  about 48 counts) and PA3 (R18/(R17+R18), about 142 counts), each within 10 %
  or 8 counts. A missing, wrong or badly soldered resistor there would move the
  overcurrent limit without anything noticing, so a failed check latches `0x0A`
  (self-test failed) and the lamp never switches on. The readings are kept in
  `g_lamp.selftest_limit` and `g_lamp.selftest_adaptive` for debugging.

  **Self-tests for soldering faults**. None of them
  switches the rail or an output on; the lamp stays dark throughout.
  - eFuse: SHDN is still low, so the TPS26600 must hold FLT low (shutdown entry
    delay 10 µs). FLT high means an open FLT pin, or an eFuse that is on
    although SHDN is low (open SHDN pin). Skipped when VDD is below 4 V (the
    board runs from the debugger only and the eFuse has no supply).
  - Break chain: after TIM1 is set up with the break routed (outputs at 0 %,
    rail off), PB0 drives the SENSE net high for 1 ms (2.3 mA into R43). Both
    comparators must report overcurrent and the break must clear MOE. Then
    50 ms for C23 to recharge, and both comparators must be healthy again.
    This catches an open SENSE, ADAPTIVE or limit pin, a comparator input
    bridged to a neighbour, and a dead break path.
  - SENSE zero: the ADC reading of SENSE with no current (at most 40 counts),
    kept as the reference for the check below.

  Each failure latches `0x0A`; `g_lamp.selftest_step` says which test (1
  thresholds, 2 break chain, 3 eFuse FLT, 4 SENSE zero). The pins are locked
  after these tests. Start-up takes 51 ms longer.

  **Current with both outputs off.** From 20 ms after both outputs went to 0 %,
  the shunt is read every 500 ms. Three readings in a row more than 15 counts
  (about 370 mA) above the start-up zero latch `0x01` (cause 7) and switch the
  eFuse off: a FET conducts without a gate signal (open or floating gate,
  drain-source short), or an output is shorted to ground. `g_lamp.sense_zero`
  and `g_lamp.sense_off` hold the readings.

  An open gate is not tested at start-up: charging the gate to time it would
  switch the FET on for a moment, and a charged C2 could flash the lamp.
- **Faults:** a TIM1 break (COMP2) switches the outputs and the rail off;
  retries after 1 s, 10 s, 30 s and 1 min; still failing after that, it
  latches until reset. A retry that holds for 1 s clears the error; the
  schedule starts over only after 1 min without a fault, so a fault that keeps
  coming back latches instead of blinking. A changed setting that cannot be
  locked latches as an internal error.
- **eFuse FLT** is not an overcurrent signal: the TPS26600 pulls FLT low for
  undervoltage, overvoltage and reverse current too, and recovers from them
  by itself. Reverse blocking starts 10 mV below the rail and ends only 96 mV
  above it, so the other drivers' PWM ripple on the bus keeps a lightly loaded
  driver blocked (seen at one spot of a cable: drivers tripped while switched
  off, and at low brightness). A lamp overcurrent trips the break long before
  the eFuse limits. So FLT is ignored while both outputs are off; with an
  output on, FLT continuously low for 2 s (an edge interrupt on its rising edge
  restarts the count) is a fault with the retry schedule above: the double
  fault (break path dead and a lamp short), where only the eFuse limits.
  Diagnostics in `g_lamp`: `flt_glitches` (episodes < 5 ms), `supply_events`
  (>= 5 ms), `flt_chopped` (ended between two checks), `flt_max_ms` (longest).
- **Rail:** on once the protection is armed (FETs at 0 %), as in stage 1.
- **Tick:** SysTick at 20 kHz while the bus is busy, 1 kHz (ms clock only)
  once the port has nothing to do; the USART1 receive interrupt (IRQ 27) or a
  frame to send switches back. The main loop sleeps (WFI) between interrupts;
  TIM1 keeps the lamp running in sleep.
- Pins: PA5 TX_INV (high pulls DATA low), PA6 TX_OFF (open-drain: low while
  released for the fast turn-off, released while sending a 0), PA7 USART1 RX
  (AF3); lamp pins as in `protection.c`.
- Device ID: FNV-1a 64 of the 16 bytes at `UID_BASE` (0x1FFF0000, from Puya's
  CMSIS header). Vendor ID: a random placeholder in `bus.cpp`.

| LED4 | Meaning |
| --- | --- |
| solid | lamp fault latched |
| 5 Hz | lamp retrying after a fault |
| 1 Hz | DATA line warning (shorted to 24 V or stuck low) |
| fast | unassigned, advertising |
| short flash every 2 s | assigned, all well |

```bash
make flash APP=bus
make ISR_PROBE=1 flash APP=bus   # LED4 high while the tick interrupt runs (scope)
```

The bus app runs behind the bootloader (`shared/firmware/ddboot`, settings in
`src/boot_config.h`): it is linked at `0x08000C00`, and `make flash APP=bus`
flashes `bus-full.hex` (bootloader + app + image record). Flashing `bus.hex`
alone would leave a board that does not start: the bootloader would be
missing or would find no image record. `bus.bin` is the update image for the
bus:
`python3 shared/firmware/ddbus/tools/host_tool.py update <bus.bin> all --product 0x0001`.
From firmware 6 on, RAM starts at `0x20000004`, so `g_lamp` and the other
variables are 4 bytes higher than before (look them up with `arm-none-eabi-nm`).

With the controller on USB:
`python3 shared/firmware/ddbus/tools/host_tool.py light all 128 128 10`
(half brightness, mixed, 1 s fade) or `channels all 255 0`.

On the board (2026-11-16, with the test lamp): armed and assigned; from the
Mac through the controller, `light all 64 128 0` gave 561 + 556 counts (5.8 %),
`channels all 128 0 10` faded cold to 4,383 counts (22.8 %) over 1 s with warm
fading out, every command answered with its status; no faults. Faults:
shorting R18 (COMP2 trip) and a hard short on the output (at 1.7 % duty) both
tripped the break; the driver reported `0x81`, re-armed after 1 s once the
short was gone, reported `0x01`, then `0x00` 1 s later, all seen on the Mac
through the controller. The tick
drops to 1 kHz on a quiet bus. Worst tick interrupt 486 cycles = 20 µs.

Before the lamp output: advertised, assigned
and answered commands; tick interrupt 111 cycles = 4.6 µs on average (9 % of
the CPU) with the 20 kHz tick always on, 479 cycles at worst (`g_isr_avg` /
`g_isr_max`, readable with `pyocd cmd` while it runs).

Before using two or more boards, read the unique ID once and check it is not
all 0xFF or identical on both:
`pyocd cmd -t py32f002bx5 -c "read8 0x1FFF0000 16"`.

## Protection app

Follows "Firmware requirements -> Start-up order" from the hardware document:

| Step | What the code does |
| --- | --- |
| 1 | PA1 (PWR_EN) driven low: lamp rail off. PB4 (eFuse FLT) input with pull-up. PB5 LED on. |
| 2 | LSE start and HSI trim loop **skipped**, as agreed for the bench build. The factory 24 MHz HSI calibration is loaded instead (first thing in `main`). |
| 3 | Comparator clock = PCLK, COMP2 filter 1.0 us (FLTCNT 23), then COMP1 + COMP2 enabled. Mux 0 = board wiring: COMP1 + PB1 / - PB0, COMP2 + PA3 / - PA4. |
| 4 | PB3 = COMP1_OUT (AF4, open-drain). PA0 = TIM1_CH1 (AF2), PB2 = TIM1_CH3 (AF3). PA0/PA3/PA4 and PB0..PB3 locked with LCKR. |
| 5 | Wait 50 ms so C23 (adaptive limit) charges. |
| 6 | SYSCFG_CFGR2.COMP2_BRK_TIM1 = 1. COMP1 not routed; LOCKUP_LOCK stays 0. |
| 7 | TIM1 1250 Hz, both channels PWM mode 1 at 0 %, idle low; then the first and only BDTR write: BKE=1, BKP=0, AOE=0, OSSI=1, LOCK=3. |
| 8 | MOE set; the hardware refuses it while COMP2 reports a fault. Read back. |
| 9 | Stage-dependent, see below. |
| 10 | Main loop re-reads the HSI trim, clocks, comparator, filter, SYSCFG, BDTR and lock state; any change forces the safe state (MOE off, PWR_EN low). |

### Differences from the document (please review)

- **Comparator clock is PCLK, not LSC.** The document asks for `COMPxSEL = LSC`
  and a ~1 us COMP2 filter. The filter (and the output latch) runs on that
  same clock, and LSC is ~32 kHz, so one filter count is >= 30 us; with LSE
  skipped, LSC would also mean LSI or no clock at all. PCLK gives exactly the
  documented 1 us. Trade-off: with PCLK the comparator output path depends on
  the 24 MHz oscillator; LSC would keep working if the HSI failed, but cannot
  meet the 1 us / 2-4 us targets.
- **Clock select before filter.** RM 8.6.16 says the comparator clock must be
  chosen before FLTEN; the document lists the filter first. The code does
  clock -> filter -> enable, which satisfies both RM notes.
- **TIM1 channel set-up before BDTR.** LOCK level 3 freezes OCxM, OCxPE, CCxP
  and OISx, so channel modes are fixed at start-up. Both channels use PWM mode 1
  now; the phase-shifted dimming ("channel 2 starts where channel 1 ends")
  will need channel 3's mode chosen in this code before LOCK.
- **No option bytes, IWDG off by default.** Option bytes (IWDG_SW, IWDG_STOP,
  BOR) are persistent and would also apply to the blink and debug builds.
  This part has no IWDG debug-freeze, so a running watchdog resets the chip
  whenever pyOCD holds it halted. `USE_IWDG=1` starts it in software (~2 s);
  it is refreshed only while the step-10 read-back passes.
- **Breaks latch off.** After a break this build also drops PWR_EN and stays
  off until reset. The document's retry-with-back-off comes later.

### Bring-up stages

| `STAGE` | Rail (PWR_EN) | Channel 1 (PA0) | Channel 2 (PB2) |
| --- | --- | --- | --- |
| 0 (default) | off | 0 % | 0 % |
| 1 | on after arming | 0 % | 0 % |
| 2 | on after arming | 100 % (set before PWR_EN, so the eFuse ramp soft-starts the lamp) | 0 % |
| 3 | on after arming | `DUTY1` % at 1250 Hz | `DUTY2` % (`DUTY1 + DUTY2 <= 100`) |
| 4 | on after arming | fade demo (below) | fade demo |
| 5 | on after arming | live, set over SWD (starts at 240 counts, 1.25 %) | live (starts at 0) |
| 6 | on after arming | fade off <-> `DUTY1` %, 1 s each way | same, up to `DUTY2` % |

Stage 6 example: `make flash STAGE=6 DUTY1=10` fades cold white from off up
to 10 % in 1 s and back down in 1 s, repeating, on the same gamma +
floor-offset curve as stage 4. At start-up the firmware finds the highest
gamma level that stays at or below the target (10 % -> level 334 of 1000,
1915 counts) and spreads the steps evenly with an integer accumulator, so
the fade is even in perceived brightness. It builds into
`build/stage6-ch1_<DUTY1>-ch2_<DUTY2>-iwdg<0|1>/`.

Stage 4 repeats every 4 s: 1 s fade in to warm white (channel 2), 1 s
cross-fade to cold white (channel 1), 1 s fade out, 1 s off. The fades use
gamma 2.2 from a 1001-entry table (`include/gamma22.h`, one step per ms,
generator command in the header). The cross-fade is linear in duty with
cold + warm = 100 %, so the total light stays constant and only the colour
moves (gamma on each channel would dip to ~44 % mid-way).

The fades skip the lamp's dead zone: level 0 is truly off, and levels above
it spread the gamma curve over `LAMP_FLOOR_*`..19 200 counts, so the first
step above zero sits at the threshold. The lamp now appears 25 ms into a
fade instead of 132 ms. The scale factor is a compile-time Q16 constant, so
the run-time cost is one multiply and a shift.

### Measured lamp floor (test lamp, cold channel, stage 5)

Room dark, 1250 Hz:

| Counts | Pulse | Duty | Light |
| --- | --- | --- | --- |
| 200 | 8.3 us | 1.04 % | off |
| 210 | 8.75 us | 1.09 % | off |
| 220 | 9.2 us | 1.15 % | barely visible |
| 240 | 10.0 us | 1.25 % | visible in the dark only |
| 255 | 10.6 us | 1.33 % | very faint |
| 270 | 11.25 us | 1.41 % | very faint |
| 300 | 12.5 us | 1.56 % | clearly on |

So `LAMP_FLOOR_COLD` = 215. The warm channel is not measured yet and uses
the same value. The ~9 us threshold matches the gate network's turn-on time
(~3.5 us delay + ~7.4 us ramp), which suggests the FET edges, rather than
the lamp's driver chip, set the floor; a scope on OUT1 at 220 vs 300 counts
would confirm. A lower PWM frequency for dim levels would lower the floor
in duty terms.

Example: `make flash STAGE=3 DUTY1=10 DUTY2=10`. Stage 3 builds into
`build/stage3-ch1_<DUTY1>-ch2_<DUTY2>-iwdg<0|1>/`.

PWM layout: channel 1 (PA0, cold white on the test lamp) is on at the
**start** of each 800 us period (TIM1_CH1, PWM mode 1); channel 2 (PB2, warm
white) is on at the **end** (TIM1_CH3, PWM mode 2). With DUTY1 + DUTY2 <= 100
the channels never conduct together, as the hardware document requires (this
is protection.c; the bus app allows overlap up to `LAMP_SUM_MAX`), and
the two pulses join across the period boundary. In PWM mode 2, CCR3 = 19200
is off and CCR3 = 0 is fully on; the code only writes CCR1/CCR3 through
`ch1_set()` / `ch2_set()`, which take on-time in counts. Duty changes go
through `mix_set()`, which refuses (fault 7) any request where the two
on-times add up to more than one period, and writes the decreasing channel
first so the sum stays within one period between the two register writes.

One duty count is 41.7 ns (19 200 counts per period, about 14.2 bits);
below roughly 1-2 % the FET no longer switches fully within a pulse.

Stage 5 takes its duty from `g_duty_cmd` = `(warm << 16) | cold`, in counts
(19 200 = 100 %), written over SWD while the firmware runs and the
protection stays armed. One word holds both channels, so a change is atomic.
Requests above 100 % or with cold + warm > 100 % are reverted and counted in
`g_duty_rejected`.

```bash
arm-none-eabi-nm build/stage5-iwdg0/protection.elf | grep g_duty_cmd
pyocd cmd -t py32f002bx5 -O connect_mode=attach -c "write32 <address> 0x000000F0"  # cold 240
pyocd cmd -t py32f002bx5 -O connect_mode=attach -c "write32 <address> 0x00F00000"  # warm 240
```

### Status

LED4: **solid** = initialising or fault, **1 Hz** = armed and healthy,
**5 Hz** = TIM1 break tripped.

`g_status` in RAM holds the details. Its address changes between stages and
builds (stage 4 adds variables in front of it), so always look it up for the
build you flashed. Read it without halting the chip (pyOCD halts on connect
by default):

```bash
arm-none-eabi-nm build/stage0-iwdg0/protection.elf | grep g_status
pyocd cmd -t py32f002bx5 -O connect_mode=attach -c "read32 <address> 52"
```

The length is in bytes (13 words). Words in order: `magic` (0x50524F54),
`stage`, `state` (0 init, 1 armed, 2 break, 3 fault), `fault` (1/2 GPIO
lock, 3 BDTR read-back, 4 MOE refused, 5 integrity, 6 eFuse FLT, 7 duties
would overlap),
`comp1_out`, `comp2_out` (1 = healthy), `bdtr`, `pwr_en`, `flt_low`,
`breaks`, `ms`, `ccr1` (channel 1 compare value, 19 200 = 100 %), `ccr3`
(channel 2 compare value, PWM mode 2: 19 200 = off, 0 = 100 %).

Expected in stage 0: state 1, fault 0, both comparator outputs 1, `bdtr`
0x9700 (MOE + BKE + OSSI + LOCK 3), `pwr_en` 0. `flt_low` = 1 is normal
while the rail is off: the eFuse holds FLT low in shutdown.

### First-board checks still open

From the document's open items, before trusting the protection with a lamp:

- Break polarity: with COMP2 healthy MOE sets (stage 0 shows this); the
  refuse-while-faulted case still needs a deliberate test.
- Hard short at the terminals with the break armed: expect the cut within
  2-4 us (scope SENSE and a gate).
- eFuse ramp time, FLT after a break, breaker retry period.
