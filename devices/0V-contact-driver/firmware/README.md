# 0 V (dry) contact driver firmware

Two isolated dry contacts, K1 and K2 (TLP175A photorelays U3 and U5), on the
Dumb Devices bus. U8 = PY32F002B. The bus side is the shared ddbus device
stack (`shared/firmware/ddbus`); the contact logic is `src/contacts.h`, which
has no hardware access and is tested on the host (`make test`).

Typical loads: 24 V dry-contact inputs such as a gate opener or a boiler
(DC, 30 V at most; see `../simulation/README.md` for the limits).

## Commands

Product messages to the device (bus-protocol.md, section 5), with or without
R. Times are little-endian.

| Type | Name | Data |
| --- | --- | --- |
| `0x80` | Set contacts | K1 (1), K2 (1), timeout (1) |
| `0x81` | Pulse | contact (1), length (2, ms) |
| `0x82` | Sequence | first contact (1), before (2, ms), pulse (2, ms), after (2, ms) |

Contacts are numbered 0 = K1, 1 = K2.

**`0x80` Set contacts.** K1 and K2 are each 0 = open, 1 = closed, 2 =
unchanged. The timeout is in seconds (1–255; 0 = 60 s). A contact closed by
this command opens by itself when no further `0x80` closing it arrives within
its timeout: the refresh timeout of bus-protocol.md, section 8. The host
repeats the command well within the timeout (for example every timeout / 3),
so one lost frame does not open the contact, and a stopped host does. Each
contact has its own timer; "unchanged" leaves the other contact and its timer
alone. A running pulse or sequence stops first (its contacts open).

**`0x81` Pulse.** Closes the contact for the length (1 ms to 65.5 s), then
opens it. The other contact is unchanged. A contact held closed by `0x80`
ends the pulse open, without a timeout report. Replaces a running pulse or
sequence.

**`0x82` Sequence.** Closes the first contact, waits "before", closes the
other contact for "pulse", opens it, waits "after", then opens the first
contact. Each time is 0 to 65.5 s. Both contacts end open. Replaces a running
pulse or sequence, and releases contacts held by `0x80`.

Pulses and sequences need no refresh: they end by themselves. **All outputs
off**, a reset and a lost address open both contacts and stop everything.

## Status

The common fields (bus-protocol.md, section 6), then:

| Field | Size | Description |
| --- | --- | --- |
| Contacts | 1 | bit 0 = K1 closed, bit 1 = K2 closed |
| Activity | 1 | 0 = none, 1 = pulse running, 2 = sequence running |
| Refresh timeouts | 1 | Counter (wraps): contacts opened because no refresh came |

Supply current is not measured (`0xFFFF`). The error code carries the latched
health faults (`0x05` overtemperature, `0x04` overvoltage: both contacts open
and commands are ignored until reset), then the DATA line warnings (`0x06`,
`0x08`), then high temperature `0x09` and undervoltage `0x03`.

**Health (shared/firmware/ddhealth).** The status carries the chip temperature
(1 °C). From 65 °C the device reports `0x09` (high temperature, cleared below
60 °C); at 75 °C it latches `0x05` (overtemperature) and switches its outputs
off. A reset command clears that latch only below 50 °C (until then it is
ignored); a power cycle always does. The 5 V rail is checked once per second
from VREFINT: below 4.5 V `0x03` (sticky warning), above 5.6 V `0x04`
(latched). The first check runs at start-up, before the output can come on.

The device sends an unsolicited status when a refresh timeout opens a contact
and when the error code changes. The ends of pulses and sequences are not
reported: they follow from the command.

## Indicator LED (LED4, PB0)

Off whenever a contact is closed: the board runs from a few mA (the 5 V
regulator is fed through about 2.5 kΩ from the bus). With both contacts open,
short 20 ms flashes: 4 per second while unassigned, 1 per second with a DATA
line warning, 1 every 2 s otherwise. On while starting.

## Pins

| Pin | Net | Use |
| --- | --- | --- |
| PA4 | OUT1 | photorelay LED string, K1 end (via R36 680 Ω) |
| PA5 | OUTM | middle of the string (via R26 1.2 kΩ) |
| PA6 | OUT2 | photorelay LED string, K2 end (via R25 680 Ω) |
| PB2 | TX_INV | high = DATA pulled low (Q7) |
| PB1 | TX_OFF | open-drain; low = fast turn-off of Q7, released while sending a 0 |
| PA7 | RX | USART1 RX (AF3), 10,000 baud |
| PB0 | LED | LED4, active high |

The two photorelay LEDs are in series: OUT2 → U5 (K2) → M → U3 (K1) → OUT1,
with OUTM on M. The pin not used for a state is an input, so the other LED is
neither lit nor reverse biased:

| Contacts | OUT2 (PA6) | OUTM (PA5) | OUT1 (PA4) | LED current (estimate) |
| --- | --- | --- | --- | --- |
| both open | low | low | low | 0 |
| K1 | input | high | low | about 2.0 mA (R26 + R36) |
| K2 | high | low | input | about 2.0 mA (R25 + R26) |
| both | high | input | low | about 1.8 mA, one current through both LEDs |

After a reset all three pins are inputs: both contacts open.

**To check on hardware:** the LED currents above are estimates (5 V, about
1.3 V per LED). They must stay above the TLP175A's maximum trigger current
(IFT in its datasheet) with margin, over temperature.

## Build, flash, test

    make            # build/isrprobe0/contact.elf / .hex / .bin, contact-full.hex
    make flash      # contact-full.hex: pyOCD + WCH-LinkE in DAP mode (wlink mode-switch --dap)
    make test       # contact logic on the host

The application runs behind the bootloader (`shared/firmware/ddboot`, settings
in `src/boot_config.h`), linked at `0x08000C00`. `contact-full.hex` holds
bootloader + application + image record; flash that one over SWD, not
`contact.hex`. `contact.bin` is the update image for the bus:
`python3 shared/firmware/ddbus/tools/host_tool.py update <contact.bin> all --product 0x0002`.

Size: 5.4 KB flash, 0.9 KB RAM (of 24 KB / 3 KB). Device ID: FNV-1a of the
MCU's unique ID, as on the LED driver. Product ID 0x0002 and the vendor ID are
placeholders. The device advertises itself as "Contact relay".
