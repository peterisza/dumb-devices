# ddboot: firmware updates over the bus

A receive-only bootloader for the PY32F002B devices (18 W LED driver, contact
relay), as specified in [`bus-protocol.md`](../../../bus-protocol.md) section 13.
It never sends: it waits for broadcast firmware data frames for its own
vendor ID, product ID and hardware version, collects the image into flash in
any order over as many passes as it takes, checks the CRC-32 and starts the
new application.

| File | What |
| --- | --- |
| `include/ddboot/loader.h`, `src/loader.cpp` | The core: frame check, chunks to 128-byte pages, image record, CRC-32. Portable, tested on the host |
| `src/py32f002b.cpp` | The PY32F002B side: boot decision, jump to the application, bus receiver and flash routines (from RAM), timeout, LED |
| `src/startup.s`, `linker/py32f002b-boot.ld` | Start-up and layout of the bootloader (3 KB at `0x08000000`) |
| `linker/py32f002b-app.ld` | Linker script for applications behind it (`0x08000C00`, RAM from `0x20000004`) |
| `include/ddboot/handoff.h` | Layout constants and `ddboot_request_update()` for the applications |
| `tools/image.py` | Update image (padding, CRC-32), firmware data frames, and the full SWD image with the record |
| `tools/state.py` | Reads the bootloader's counters and collection state over SWD while it waits |
| `test/test_loader.cpp` | Host tests: lossy and shuffled passes, image changes, a bad page write, an interrupted update |

## Use

Each device keeps its settings in `src/boot_config.h` (identity, transmitter
and LED pins) and builds its bootloader with `make boot`; `make` there also
writes the full image (`bus-full.hex`, `contact-full.hex`) that `make flash`
puts on a board over SWD.

Over the bus, with the controller on USB:

```bash
python3 shared/firmware/ddbus/tools/host_tool.py update devices/18W-led-driver/firmware/build/stage0-iwdg0/bus.bin all --product 0x0001
```

For one device, give its ID instead of `all`. Devices stuck in update mode
(their application is broken, so they are silent) take the image without a
device list: `update <app.bin> --product 0x0001 --hw 1 --vendor e6caab0d305eb184`.

## Measured on the 18 W LED driver (2026-11-29)

- One pass of 297 frames takes 21.2 s. The device was back on the new image
  after one pass, five times in a row (two different builds back and forth).
- The installed image again: back about 1 s after the first frame, nothing erased.
- Interrupted after about 100 frames and reset: stays in update mode, silent,
  and takes the image from the image-only form (`--vendor`).
- Flash erase 3.93 ms per page or sector; the CPU stops meanwhile, even from
  RAM, so the receiver loses those bytes.
- The controller's frames often arrive with a framing error on the first
  byte while the byte itself is right (probably a short first stop bit), so
  receive errors do not drop a frame: the CRC-16 decides.

**With a debugger attached, check reset vector catch.** pyOCD can leave
DEMCR.VC_CORERESET set (`0xE000EDFC` reads `0x01000001`); a system reset does
not clear it, only a power cycle does. Then every restart (into the
bootloader, after an update, after the timeout) halts the CPU at the reset
vector: the device goes silent and receives nothing until the next debugger
connection lets it go. That looked like an update that never starts, or a
bootloader that is always freshly started. Clear it with
`pyocd cmd -t py32f002bx5 -O connect_mode=attach -c "write32 0xE000EDFC 0"`.
Without a debugger this cannot happen.

Read the bootloader's counters over SWD while it waits (LinkE in DAP mode):
`python3 shared/firmware/ddboot/tools/state.py devices/18W-led-driver/firmware/build/boot/boot.elf`

## Flash and RAM

| Area | PY32F002B |
| --- | --- |
| Bootloader | `0x08000000-0x08000BFF`, about 2.4 KB used |
| Application | `0x08000C00-0x08005F7F`, 21,376 bytes |
| Image record | `0x08005F80`, one page |
| Handoff word | `0x20000000` (`0x50554444` = update requested) |
| Bootloader RAM | about 2.3 KB: 8 page buffers, the receive buffers, the RAM code, the stack |

```bash
make test
make CONFIG=<device>/src/boot_config.h INC=<device>/include OUT=<dir>
```

## Not done yet

- Write protection of the bootloader area (PY32 option bytes).
- The boot delay of the CRC-32 check (about 20 ms for 9 KB, estimated, not measured).
- A firmware file format that carries the identity and firmware version with the image.
- Update support in the Home Assistant integration.
