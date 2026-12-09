# Dumb Devices bus protocol: frame layer (draft)

## 1. Frame format

All frames have the same structure in both directions. Byte order: little-endian everywhere, including the bitmap and the CRC. This is the native byte order of the ARM and RISC-V microcontrollers and of the host. Maximum frame length: 64 bytes. A receiver detects the end of a frame after **2 ms** of idle bus. Senders leave at least **3 ms** of idle bus between frames; the 1 ms margin covers the clock tolerances of the sender and the receivers. Inside a frame the line is never high for longer than 0.9 ms (a `0xFF` byte).

| Section | Size | Description |
| --- | --- | --- |
| Frame length + 64 | 1 | Total frame length in bytes, + 64. Values below 64 mark a legacy lighting frame |
| Address field | 1 | Direction and addressing mode (section 2) |
| Message type | 1 | Bit 7: 0 = standard, 1 = product-specific. Bit 6: R, reply required (section 3). Bits 0–5: the message type. Defined separately per direction |
| Bitmap | 4 | Only in packed and multicast frames. `uint32`, bit n = short address n |
| Message data | 0–59 | 0–55 with a bitmap |
| CRC-16 | 2 | CRC-16/CCITT-FALSE (poly `0x1021`, init `0xFFFF`, no reflection, xorout 0) over all preceding bytes of the frame, from the length field to the end of the data |

On end of frame, the receiver checks that the length field matches the received byte count and that the CRC is correct. If more than 64 bytes arrive, the receiver stops buffering and rejects the frame at end of frame.

## 2. Address field

| Value | Direction | Meaning |
| --- | --- | --- |
| `0x00–0x1F` | Forward (controller → device) | Unicast to short address 0–31 |
| `0x7C` | Forward | Packed: bitmap + one entry per selected device |
| `0x7D` | Forward | Multicast: bitmap + one shared payload |
| `0x7F` | Forward | Broadcast to all devices, including unassigned ones |
| `0x80–0x9F` | Backward (device → controller) | From short address 0–31 |
| `0xFE` | Backward | From an unassigned device |
| others | | Reserved |

Bit 7 set = backward frame. Devices ignore all backward frames.

### Packed frames

- All entries share the message type and have the same size.
- Entry size = data length ÷ number of set bits in the bitmap. If it does not divide evenly, the frame is invalid.
- Entries are in ascending short address order. A device finds its entry by counting the set bits below its own bit.
- The device processes its entry exactly like a unicast command with that payload. The controller builds each entry for its target device, so devices of different products can share a packed frame as long as the message type and the entry size match.

### Multicast frames

Every device whose bit is set processes the shared payload like a unicast command.

### Who obeys what

| Device state | Unicast | Packed / multicast | Broadcast |
| --- | --- | --- | --- |
| Assigned | If the address matches | If its bit is set | Yes |
| Unassigned | No | No | Yes |

## 3. Bus access and timing

The line runs at 10,000 baud, 8N1. The controller and the devices follow the same rules for transmitting, collision detection and DATA line faults; only their access timing differs.

Every node's bit timing must be within **±1 %** of 10,000 baud. (In simulation the bus still works with up to about 4.5 % difference between a device and the controller; devices never need to decode each other's frames, so only that difference matters.)

### Transmitter and receiver

- **Levels:** idle = high (24 V, pulled up by the controller's 20 mA current source). A sender pulls the line low with its transistor. On the bus, logic 1 = high and logic 0 = low, as in a normal UART. With several senders the line behaves as a wired-AND: a 0 always wins.
- **Idle:** the bus is idle while the DATA line stays high; any low level seen on the line makes it busy. Idle time is measured on the line, not from received bytes: the UART reports a byte only about 1 ms after its start bit, and collisions or faults can cause low pulses that never become a byte.
- **Receiver:** hardware UART, always active, also while the device is sending.
- **Transmitter:** bit-banged from a timer with two ticks per bit (20 kHz at 10,000 baud). The first tick sets the output for the bit, the second tick, in the middle of the bit (50 µs), checks the line. While the sender pulls the line low, it also checks for a short to 24 V on every tick.

### Collision detection

- **Bit level:** in the middle of every bit it sends, the device compares the line with its own bit. If it is sending a 1 but the line is low, another device is sending: collision.
- **Byte level:** after every byte, the device compares the byte received by its UART with the byte it sent. A difference is a collision.
- **After a collision,** the device releases the line immediately, waits for the end of the frame, and retries with backoff (below).

Because a 0 always wins, a device that is not affected by the collision keeps sending and its frame arrives intact, as long as the senders started in the same bit time. The byte-level check catches the cases where the start times were offset.

### Bus access

- **Controller access:** the controller sends after 3 ms of idle bus (the minimum gap between frames). During a burst, it keeps its inter-frame gaps at 4 ms at most. After a collision, it waits for the end of the frame and sends again, still after 3 ms of idle bus.
- **Device access:** a device sends a frame only after the bus has been continuously idle for a minimum time plus a random time. If the bus becomes busy while it waits, it starts waiting again from the beginning.

| Sender | Minimum idle time | Random time | After a collision |
| --- | --- | --- | --- |
| Controller | 3 ms | – | Same |
| Device, reply (to a frame with the R flag) | 6 ms | 0–16 ms | 0–20 ms, never more |
| Device, unsolicited (everything else) | 30 ms | 0–16 ms | 0–16 ms for the first 5 retries, then doubled after each further collision (0–32, 0–64 … up to 0–512 ms) |

Because devices always wait longer than the controller, the controller gets priority and its bursts are never interrupted. Replies get priority over unsolicited frames. A reply is always sent within 26 ms of idle bus, and an unsolicited frame never before 30 ms, so the two cannot be confused.

- **Random times:** each device draws its random times from a generator seeded with its device ID, so no two devices follow the same random sequence and keep colliding.
- **Limits:** see the retry rules in section 7.

### Replies and reply streams

The R flag (bit 6 of the message type) marks frames that need a reply. It works the same in every addressing mode and for every message type, so neither side needs to understand a message to know whether a reply is due.

- **Forward frame with R:** every targeted device replies: with an advertisement for identify and assign, with a status for all other messages.
- **Backward frame with R:** an unsolicited status. The controller replies with an ack (section 7).
- **Without R:** no reply.

**Reply stream:** the replies to one frame, or to a burst of frames, follow each other with gaps under 30 ms. Each device waiting to reply restarts its wait whenever another frame starts, so the replies queue up one after another. When the bus has been idle for 30 ms, the stream is over. A target that has not replied by then is missing.

### DATA line faults

**DATA shorted to 24 V**

- **Detection:** on any tick while the sender pulls the line low, the line is high.
- **Immediate action:** the device releases the line at once, so its transistor conducts into the short for at most one tick (50 µs). (The fault simulations assume this limit; 100 µs also passed.)
- **Confirmation:** noise can look like a short, so the first sighting is retried at once, with the normal access timing. Only when that attempt also sees a short does the device count it as a fault. A frame that goes through, or a collision, clears the first sighting.
- **While the fault lasts:** the device keeps receiving and keeps its outputs. It tries to send again after 1 s, 10 s and 30 s, then every 60 s. Each attempt is again limited to 50 µs, far too little energy to trip the PTC on the DATA line. A clean frame received from another node ends the wait at once (the line can be pulled low again, so it is no longer shorted): the next attempt follows with the normal access timing, and the schedule keeps its position until a frame of its own goes through. Without this, a device whose wait runs out of step with the controller's stays silent, and misses its replies, for up to a minute after the short is gone.
- **Afterwards:** when a frame goes through again, the device reports error code `0x06` as a sticky warning.

**DATA stuck low** (shorted to 0 V, broken DATA wire, or the controller is off)

- **Detection:** the line is low for more than 10 ms. The longest valid low time in a frame is 0.9 ms (a start bit and eight 0 data bits).
- **While the fault lasts:** the device cannot send or receive, and keeps its outputs.
- **Afterwards:** when the line is high again, the device reports error code `0x08` as a sticky warning.

## 4. Identities

| Identity | Size | Source | Unique within |
| --- | --- | --- | --- |
| Short address | 5 bits (0–31) | Assigned by the controller, volatile | One bus line |
| Device ID | 8 bytes | Hash of the MCU's 128-bit unique ID (hash TBD), recalculated at every start | Practically global |
| Vendor ID | 8 bytes | Random, generated once by each maker. 0 is invalid | Practically global |
| Product ID | 2 bytes | Assigned by the vendor | The vendor |
| Hardware version | 1 byte | Board revision, assigned by the vendor | – |
| Firmware version | 2 bytes | Assigned by the vendor, must not decrease | – |

- Same vendor ID + product ID = backwards compatible. An incompatible change needs a new product ID.
- Home Assistant identity: vendor ID + product ID + device ID.
- At most 32 devices per bus line.

## 5. Forward messages (controller → device)

| Type | Name | Addressing | Data |
| --- | --- | --- | --- |
| `0x00` | Get status | Any, always with R | none |
| `0x01` | Identify | Broadcast or unicast, always with R | none |
| `0x02` | Assign addresses | Broadcast, always with R | Bitmap (4) + device IDs (8 each, up to 6) |
| `0x03` | Reserved | | |
| `0x04` | Reset | Any | none |
| `0x05` | All outputs off | Any | none |
| `0x06` | Debug on/off | Unicast | 1 byte: 0 = off, >0 = on |
| `0x07` | Ack | Unicast | Status number (1) |
| `0x08` | Enter update mode | Any; R only with unicast | Vendor ID (8), product ID (2), hardware version (1) (section 13) |
| `0x09` | Firmware data | Broadcast, never with R | Image chunk (section 13) |
| `0x80–0xBF` | Product commands | Unicast, packed, multicast | Defined per product |

Values with bit 6 set are the same types with the R flag (for example get status is sent as `0x40`). Devices ignore message types they do not know.

**`0x01` Identify:** every device replies with an advertisement: assigned devices from their own address, unassigned devices from `0xFE`. Unassigned devices keep their advertising schedule: the reply already tells the controller that they exist.

**`0x02` Assign addresses:** bitmap, then one device ID per set bit, in ascending address order. The data length must be exactly 4 + 8 × the number of set bits, otherwise the frame is invalid. A device that receives it:
1. If its device ID is in the list: takes that short address (even if it had another one) and replies with an advertisement from the new address.
2. If its current address is in the bitmap but with a different device ID: drops its address, switches its outputs off and starts advertising from `0xFE`, exactly as after a restart.

**`0x04` Reset:** restarts the device: faults cleared, outputs off, short address lost, the device starts advertising.

**`0x05` All outputs off:** all outputs to their safe state. Unassigned devices obey it too.

**`0x08` Enter update mode:** a device whose vendor ID, product ID and hardware version all match restarts into its bootloader (section 13); others ignore it. With R (unicast only), the device first sends its status as the reply, then restarts.

**`0x09` Firmware data:** only bootloaders act on it; applications ignore it.

## 6. Backward messages (device → controller)

| Type | Name | Sent from | Data |
| --- | --- | --- | --- |
| `0x00` | Status | Own address | See below |
| `0x01` | Advertisement | `0xFE` or own address | See below |
| `0x02` | Debug | Own address | 0–59 bytes, device-specific, can be text |
| `0x80–0xBF` | Product messages | Own address | Defined per product. Never with R: not acknowledged and not sent again. Anything the host must not miss goes into the status (section 7) |

### `0x00` Status

| Section | Size | Description |
| --- | --- | --- |
| Status number | 1 | Increases by one (wrapping from 255 to 0) whenever the reported state changes: the error code, an output state, a counter or another product state field. Measured values (supply current, temperature and similar) do not count. The ack carries it back (section 7) |
| Error code | 1 | See below |
| Supply current | 2 | In mA, `0xFFFF` = n/a |
| Internal temperature | 1 | `int8_t`, 1 °C, `0x80` = n/a |
| Product-specific data | 0–54 | Including event counters (section 7). May only grow by appending fields. The controller ignores trailing bytes it does not know |

Sent:
- as the reply to every frame with the R flag (except identify and assign), even if nothing changed,
- unsolicited, with the R flag, whenever the reported state changes for a reason other than a frame from the controller (for example a button press or a fault). The controller knows what it commanded; if it wants a confirmation, it sets the R flag. Measured values alone never trigger a status. The controller acks it (section 7).

Devices send no periodic status: the controller polls every device (section 9).

### Error code

| Bits | Meaning |
| --- | --- |
| 7 | 1 = retrying: the device has switched its outputs off and will try again automatically (see Fault handling) |
| 0–6 | Error code, see below |

| Code | Meaning | Type |
| --- | --- | --- |
| `0x00` | No error | |
| `0x01` | Overcurrent / short circuit | Fault: retried, then latched |
| `0x02` | Undercurrent / open load | Warning: outputs stay on |
| `0x03` | Undervoltage | Warning: outputs stay on, sticky (see Fault handling) |
| `0x04` | Overvoltage | Fault: latched |
| `0x05` | Overtemperature | Fault: latched, never retried |
| `0x06` | DATA line shorted to 24 V | Warning: sticky (see DATA line faults) |
| `0x07` | Internal error (e.g. watchdog reset) | Warning: reported once |
| `0x08` | DATA line stuck low | Warning: sticky (see DATA line faults) |
| `0x09` | High temperature | Warning: the chip temperature is at 65 °C or above; clears below 60 °C |
| `0x0A` | Self-test failed | Fault: latched. A start-up hardware check failed (for example a protection threshold out of tolerance); the outputs never come on |
| `0x0B–0x3F` | Reserved for standard codes | |
| `0x40–0x7F` | Product-specific | Defined per product |

### Fault handling

- **Latched faults** switch the outputs off until a reset command or a power cycle.
- **Overtemperature** latches at 75 °C chip temperature (warning `0x09` from 65 °C). A reset command clears it only once the chip is below 50 °C; until then the device ignores the reset command. A power cycle always clears it (the device latches again at once if it is still at 75 °C).
- **Overcurrent** is retried automatically: the outputs are switched off, then switched on again after 1 s, 10 s, 30 s and 1 min. During the waits, bit 7 of the error code is set. If the fault is still present after the last retry, it latches. A successful retry clears the error.
- **Warnings** are reported but do not change the outputs. They clear by themselves when the condition is gone.
- **Sticky warnings** (undervoltage, DATA line faults) are reported as soon as the condition occurs, or as soon as the device can send again, and cleared only after the condition has been gone for at least 60 s. A dipping supply therefore causes at most one report and one clear per minute.
- If several conditions are active, faults take priority over warnings. Among faults, the device reports the first one that latched; the others are reported after it is cleared.
- Every change of the error code triggers a status message, so the host sees every fault event, including ones that a retry cleared.

### `0x01` Advertisement

| Section | Size | Description |
| --- | --- | --- |
| Protocol version | 1 | Version of this frame layer. This document: 1 |
| Device ID | 8 | |
| Vendor ID | 8 | |
| Product ID | 2 | |
| Hardware version | 1 | |
| Firmware version | 2 | |
| Error code | 1 | As in the status |
| Product name | 0–24 | UTF-8, the rest of the frame, e.g. "8W LED PWM" |

| Situation | Sent from | Timing |
| --- | --- | --- |
| Unassigned | `0xFE` | First after a random 0.5–3 s, then with backoff 1, 2, 4 … 60 s until assigned |
| Reply to identify | Own address, or `0xFE` if unassigned | Reply access |
| Reply to an assignment | New address | Reply access |

## 7. Commands and statuses

### Idempotent commands

Product commands carry absolute values (for example "level 70 %"), never relative ones (such as "toggle" or "+10 %"). A command that is received twice therefore does no harm, which makes retries safe.

### State, not events

Devices report what happens as state, not as events. Everything a device must tell the host on its own is in its status, which it sends unsolicited, with the R flag, whenever the reported state changes (section 6).

- **Counters:** things that happen rather than change a level, for example a button press or detected motion, are counted in 1-byte counters in the product-specific part of the status. A counter starts at 0 when the device starts and wraps from 255 to 0. The host takes the difference from the last value it saw, modulo 256, so a lost status loses no presses. Only 256 or more events between two delivered statuses would be miscounted, and the system would be broken long before that.
- **Starting point:** the host resets its stored counter values when the device restarts. After its own start, or after the controller's start, the host takes the first status it sees from each device as the starting point, without counting events.
- **Ack:** the controller acks every unsolicited status with an ack (`0x07`) carrying its status number. The status counts as delivered only if the ack carries the current status number. If the status has changed in the meantime, the device sends the new one.
- **Repeats:** if no matching ack arrives within 30 ms of idle bus, the device sends the status again as an unsolicited frame (see the retry rules below). A repeat carries the same status number and the same reported state, but its measured values (supply current, temperature and similar) may be newer. A status describes state, so receiving it twice does no harm.

### Retry rules

There are two independent kinds of retry, for the devices and the controller alike:

| Kind | When | Limit |
| --- | --- | --- |
| Collision retry | The frame could not be sent because of a collision | 10 attempts to get the frame onto the bus, with the backoff of section 3. After that, the frame counts as not sent |
| Response retry | A frame with the R flag was sent, but no reply (or ack) arrived | 3 attempts in total. After that, the controller reports "no reply" to the host; a device stops sending that status, and its next change or the controller's next poll brings the host up to date |

Each response attempt may use its own collision retries. A retry never changes the content of the frame, except that a repeated status may carry newer measured values.

The DATA line faults (section 3) and advertising while unassigned (section 6) are not retries but states with their own schedules; they never give up.

## 8. Device states

| State | Entered by | Outputs | Address |
| --- | --- | --- | --- |
| Unassigned | Power-up, reset, or its address was assigned to another device | Off | None, advertising |
| Assigned | Assign | Commanded | 0–31 |
| Update mode | Enter update mode, or an application that is missing or damaged (section 13) | Reset state (off) | None, silent |

In addition, the DATA line fault states (section 3) can occur in either state:

| Fault state | Sending | Receiving | Outputs | Leaves the state |
| --- | --- | --- | --- | --- |
| DATA shorted to 24 V | Only the retry attempts: after 1 s, 10 s, 30 s, then every 60 s | Yes | Unchanged | When a frame goes through; then reports `0x06` as a sticky warning |
| DATA stuck low | No | No | Unchanged | When the line is high again; then reports `0x08` as a sticky warning |

### Refresh timeout

Products whose outputs must not stay on without supervision (for example valves) define a refresh timeout in their own specification. If no command arrives for that output within the timeout, the device switches it to its safe state. The host re-sends the current commands to such devices well within the timeout, so a single lost frame does not trigger it. Because the refresh comes from the host, the outputs also go to their safe state if the host itself stops working.

Products without this risk (for example lights) keep their outputs unchanged when the bus or the controller is lost.

## 9. Bus controller behaviour

The bus controller serves one or more bus lines. It handles everything related to timing and addressing, and knows nothing about the meaning of product messages.

### Address management

The controller starts with no knowledge of the short addresses. On each line:

1. Broadcast identify and collect the reply stream: advertisements from assigned addresses and from `0xFE`.
2. Repeat step 1 until a reply stream brings no new device, and at least twice in total, before assigning any address. A device whose advertisement was lost would otherwise have its address given to another device.
3. If two device IDs claim the same address, assign one of them to a free address (the assign frame also tells every other device to give up that address).
4. Assign all `0xFE` advertisers to free addresses, up to 6 per frame. Advertisements that arrive later are assigned as they come.
5. A device counts as assigned only when its reply arrives from the new address. If the reply does not arrive, the controller keeps the address reserved and sends a unicast identify to it next, with the usual response retries: the device may have taken the address and only its reply was lost, in which case it no longer advertises. If the device answers, it counts as assigned. If nobody answers, the device did not get the assignment; it is still advertising, is assigned again, and the address is free again. After the device counts as assigned, the controller asks for its status to learn its output state.
6. If the line is full (32 devices), further devices stay unassigned and the controller reports the problem to the host.

Devices keep their addresses and outputs throughout, so a controller restart causes no visible change.

A device that advertises from `0xFE` has restarted (power-up, reset or brownout) or has lost its address to another device; either way its outputs are off. The controller assigns it again and reports the restart to the host.

Short addresses never leave the controller. Towards the host, devices are identified only by their device ID.

### Sending, batches and retries

The controller sends without rounds: whenever something is waiting, a frame goes out as soon as the bus has been idle for the controller access time (3 ms, section 3). Like every sender, it never starts a frame while another frame is on the bus. Beyond those 3 ms it does not wait: not for replies to other messages, and not for a longer quiet period such as the 30 ms end of a reply stream.

- **Grouping:** everything waiting at the moment a frame is built is grouped: identical payloads of one type into a multicast frame, equal-length payloads of one type into packed frames (up to 59 data bytes), the rest unicast. A batch from the host is released as a whole (when its last message arrives), so a scene goes out as one burst of frames.
- **One open message per device:** a device has at most one message with the R flag waiting for its reply. Its next message goes out as soon as that reply arrives, without waiting for anything else. (A device sends one reply at a time, and a reply is its status, not an acknowledgement of a particular frame: with two open messages, a lost first frame would go unnoticed.) Messages for the same device are sent in the order they appear in the batch. The host merges messages for one device where the product allows it, so a scene needs no second message to any device.
- **A missing reply** is noticed once the bus has been idle for 30 ms after the message's frame (a reply starts within the reply access window: 6 ms + 0–16 ms, 0–20 ms after a collision). The message alone is then sent again; after the response retries (section 7) it is reported as "no reply".
- **Results:** the result of every message goes to the host as soon as it is known; then the batch is reported as done.
- **Yielding:** once the controller has kept the bus busy for 200 ms without a 50 ms idle gap, it starts no new frames until the bus has been idle for 50 ms, so devices with unsolicited statuses get the bus, but for at most 200 ms. A single command or a scene never gets near that.
- **Load limit (EMC):** the bus is busy (DATA not idle, whoever sends) for at most 60 % of any 160 ms, that is 96 ms. The controller measures the busy time on the line and starts a new frame of its own (command, poll, firmware-update frame) only when the busy time of the last 160 ms plus the new frame stays within 96 ms; otherwise it waits. Replies are never delayed, but they count toward the load, so the controller paces what triggers them. One frame of any length fits (64 ms at most). Reason: the data line emission study (`shared/simulation/data-line-emission/`) stays within the EN 55032 class B average limit up to about 60 % load (1.5 dB margin on the worst board) and is up to 3 dB over with continuous traffic; 160 ms is the averaging time of the band B measuring receiver.
- **Timing at 10,000 baud** (one byte per ms): a command to one lamp reaches it about 10 ms after the controller has it; the same command to 32 lamps (one multicast frame) about 15 ms; 32 different 3-byte commands (two packed frames) about 65 ms for the first 18 lamps and 120 ms for the rest. Commands that follow for the same device go as soon as its reply arrives (about 20–35 ms each).
- **Scans and assignment** (start-up, rescan, new devices) are the exception: an identify or assign frame is answered by many devices, so the controller waits for 30 ms of idle bus after it before the next one.

Lines are served in parallel.

### Unsolicited statuses

The controller acks unsolicited statuses on the bus itself, immediately, and forwards them to the host. A status repeated because its ack was lost may reach the host twice; it describes state, so this does no harm.

### Status polling

The controller polls every assigned device with get status, one device at a time and spread out evenly, so that every device is polled about every 5 minutes. The polls are fitted between batches. The replies are forwarded to the host like unsolicited statuses. If a device does not reply after the response retries (section 7), the controller reports it to the host as missing. The next status from that device shows that it is back.

### Line monitoring

The controller applies the DATA line fault rules (section 3) to its own transmissions and watches each line for a stuck-low DATA line. It reports line problems and their recovery to the host.

## 10. Communication between the bus controller and the host

This section defines the messages and their fields, independently of the physical link. How they are encoded on a specific link is defined in an appendix (Appendix A: USB).

### Host → controller

| Message | Fields | Description |
| --- | --- | --- |
| Send batch | Batch ID (2), then for each message: device ID (8), message type (1, including the R flag), data (0–59) | The controller sends the messages and reports the results (below) |
| Broadcast | Message type (1), data (0–59) | Sent to all devices on all lines, without a reply (for example all outputs off) |
| Get device list | – | The controller reports every assigned device with "device appeared" |
| Rescan | – | The controller runs the address management sequence again on all lines |
| Get controller info | – | The controller reports its identity and number of lines |
| Broadcast with result | ID (2), message type (1), data (0–59) | Like broadcast, but answered with a result once the frame has gone out on every line, so the host can pace a long series of frames (firmware data, section 13). One more may wait behind it in the controller, so the next frame follows without a round trip to the host; beyond that the answer is busy |

### Controller → host

| Message | Fields | Description |
| --- | --- | --- |
| Message result | Batch ID (2), index in the batch (1), result (1), then for a reply: message type (1), data | Result: reply, no reply (after the retries), sent (no reply requested) or unknown device (the device ID is not on any line) |
| Batch done | Batch ID (2) | All messages of the batch have been handled |
| Device message | Device ID (8), message type (1), data | Unsolicited statuses, statuses from the controller's polls, debug and product messages |
| Device missing | Device ID (8) | The device did not reply to a status poll, even after the response retries |
| Device appeared | Device ID (8), line (1), the advertisement data (protocol version, vendor ID, product ID, versions, error code, product name) | A device has been assigned, or in reply to get device list |
| Device restarted | Device ID (8) | The device has restarted or lost its address: its outputs are off |
| Line problem | Line (1), problem (1) | DATA shorted to 24 V, DATA stuck low, line full, or cleared |
| Controller info | Protocol version (1), vendor ID (8), product ID (2), hardware version (1), firmware version (2), number of lines (1) | In reply to get controller info |

The line number is for diagnostics only; the host never addresses devices by line. The controller reports a device as missing when it misses a status poll; the next status from that device shows that it is back. A message that gets no reply is another sign that a device may be gone.

## 11. Common encodings for lighting products

| Field | Size | Encoding |
| --- | --- | --- |
| Brightness level | 1 | 0 = off, 1–255 = perceptual (logarithmic) level, mapped by the device to its PWM |
| Colour mix | 1 | 0 = warmest, 255 = coldest, mixed by the device |
| Fade time | 1 | 0–255 × 100 ms (0–25.5 s). Longer fades are done by the host as a series of steps |

Colour lights with animations may use their own, product-specific formats.

## 12. Legacy lighting frames

If the first byte is below 64, the frame is a legacy lighting frame, kept for compatibility with older garden lights (the converted Temu lights, `temu-garden-lights-hack`, `lights-firmware/main.c`). Only the controller sends it; devices ignore it. The communications library can leave it out with a macro.

The lights only receive. Each one has a fixed position in the frame, its light ID (0–28), set when its firmware is built (`make program LAMP_ADDRESS=<id>`). One frame sets every light on the line at once.

| Section | Size | Description |
| --- | --- | --- |
| Number of lights − 1 | 1 | 0–28 (1–29 lights). 29 lights fill the 64-byte frame limit |
| RGBW values | Number of lights × 2 | Per light: byte 0 = R (bits 3–0), G (bits 7–4); byte 1 = B (bits 3–0), W (bits 7–4). 0–15 each, perceptual (the light applies a gamma curve) |
| Fade time | 2 | Big-endian, ms. 0–2 = at once; at most 32,767 (the light reads it as a signed number) |
| Brightness | 1 | Scales every light in the frame; perceptual (the light squares it) |
| CRC-8 | 1 | CRC-8/ATM: polynomial 0x07, initial value 0, not reflected, no final XOR, over all bytes before it |

- **Frame end:** a light takes a frame as complete after 3–4 ms without a byte (4 ticks of its 1 ms timer), longer than the 2 ms of this protocol. Anything closer merges into one buffer and fails its CRC. So the controller sends a legacy frame only after at least 5 ms of idle bus, and waits at least 5 ms after it before its next frame. Devices reply only to frames addressed to them, so nothing answers a legacy frame.
- **Other frames:** the lights also receive every normal frame; its first byte (64 + length) is never a legacy value, so they ignore it.
- **State:** a light keeps the last values it received and starts dark after power-up. The firmware also accepts a packed form (first byte 32–63, 2 bits per colour); the controller does not use it.

## 13. Firmware update

Devices can be updated over the bus. Each device has a small **bootloader** that only receives: it never sends, so it needs no bus access logic, no address and no replies. The host sends the image as a stream of broadcast frames and repeats it until every device it updates has come back with the new firmware version.

### Flash layout

| Area | Contents | Written by |
| --- | --- | --- |
| Bootloader | At the start of flash, so it runs after every reset. Never updated over the bus | Programming adapter only; write-protected where the MCU allows it |
| Application | The image, linked to run from this address | The bootloader |
| Image record | The last flash page: magic `0x31424444` (4), image length in chunks (2), `0xFFFF` (2), CRC-32 (4), CRC-32 inverted (4), the rest `0xFF` | The bootloader, only after the whole image has been checked |

The image is the plain application binary, padded with `0xFF` to a multiple of 32 bytes. It needs no header: the bootloader writes the record itself.

PY32F002B (24 KB flash, 128-byte pages that are only programmed whole): bootloader `0x08000000–0x08000BFF` (3 KB, about 2.4 KB used), application from `0x08000C00` (the vector table, moved there with VTOR) up to `0x08005F7F` (21,376 bytes, 668 chunks), image record `0x08005F80`. The application leaves the first RAM word free; writing `0x50554444` there before a restart requests update mode (`shared/firmware/ddboot/include/ddboot/handoff.h`).

### Starting

After every reset the bootloader decides:

1. **Update requested** (the application restarted it after enter update mode): update mode, with a 5-minute timeout if the application is intact.
2. **Application intact** (a valid record, and the CRC-32 over the application area matches it): start the application.
3. **Otherwise** (no application, an update was interrupted, or the flash is damaged): update mode, without a timeout.

How the application hands the request to the bootloader is up to the product (for example a value in RAM that survives the reset).

### Update mode

- **Outputs:** the bootloader leaves every pin in its reset state, so the outputs are off. Every product's hardware must keep its outputs off in that state.
- **Pins:** besides the receiver, it drives only the transmitter (released, as when the application does not send) and the indicator LED: blinking every 0.7 s while waiting, flickering with every chunk while collecting.
- **Receiving:** it accepts only broadcast firmware data frames with a valid CRC-16 whose vendor ID, product ID and hardware version match its own. Everything else is ignored, including identify and get status, so the controller reports the device as missing.
- **Image:** the image length and CRC-32 in each frame name the image. The first matching frame of an image:
  - that is already installed: the device starts the application at once (sending the same image again is harmless);
  - that is new: the device erases the image record and the application area, then collects the chunks.

  A frame of a different image starts over with that image; the host sends one image at a time per product and hardware version.
- **Collecting:** chunks are accepted in any order and duplicates are ignored. A flash page is written once all its chunks have arrived. A frame with a receive error (framing or overrun) is not dropped for it: its CRC-16 decides, as in the applications. While the flash is erased or written, the PY32F002B's CPU stops, even when it runs from RAM: a page write costs under 1 ms, the erase at the start of a new image about 55 ms. Frames that arrive meanwhile are lost and come again in the next pass. After a restart in the middle, the device starts the image over.
- **Complete:** once every chunk is in, the bootloader checks the CRC-32 over the written application area. If it matches, it writes the image record and starts the application. If not, it erases again and collects the image from the next pass.
- **Timeout:** only after enter update mode: if no matching frame arrives within 5 minutes, the device starts its old application again. Once a new image has started, there is no timeout: the old application has been erased.

The application starts as after a power-up: outputs off, advertising from `0xFE` with the new firmware version.

### Firmware data frame

Message type `0x09`, broadcast, 51 bytes of data (a 56-byte frame):

| Section | Size | Description |
| --- | --- | --- |
| Vendor ID | 8 | Of the product the image is for |
| Product ID | 2 | |
| Hardware version | 1 | Must match exactly: an image for several board revisions is sent once per revision |
| Image length | 2 | In 32-byte chunks |
| Image CRC-32 | 4 | CRC-32/ISO-HDLC (the zlib CRC-32: polynomial `0x04C11DB7` reflected, initial value and final XOR `0xFFFFFFFF`) over the whole padded image |
| Chunk number | 2 | 0 to image length − 1. The chunk goes to application address + 32 × chunk number |
| Data | 32 | The chunk |

Chunks are 32 bytes because a frame cannot carry a whole 128-byte page and the PY32 programs only whole pages: four frames make a page.

### Host procedure

1. Send enter update mode: broadcast to update every device of that product and hardware version, or unicast (with R) to selected devices.
2. Wait 1 s, then send the image as firmware data frames in chunk order, with "broadcast with result" (section 10). Send the first frame of each pass alone and leave 100 ms after it (the devices may be erasing), then keep two frames waiting at the controller so that the bus stays busy.
3. After each pass, check which of the devices have come back (device restarted, then the advertisement with the new firmware version). Send further passes until all of them are back, or until a pass limit, and report the rest.
4. Restore the outputs of the updated devices, as after any restart.

A device whose application is broken stays silent in update mode until it gets its image. The host sees it only as missing, if it knew it at all; sending the image for its product brings it back.

The controller treats firmware data like any other broadcast, so its yielding rule (section 9) applies: devices with unsolicited statuses and devices that have finished and advertise get the bus between every few frames. Lines are served in parallel.

### Timing

At 10,000 baud a frame takes 56 ms. With the 3 ms gaps and the 50 ms yield after every 200 ms of sending, about 4 frames go out every 283 ms, so 32 bytes take about 71 ms:

| Product | Image | Frames | One pass |
| --- | --- | --- | --- |
| 18 W LED driver | 9,484 bytes | 297 | about 21 s |
| Contact relay | 5,528 bytes | 173 | about 12 s |

Every device of the product on every line is updated in the same pass. One pass is usually enough; each lost frame costs another pass for the devices that missed it.

### Safety

There is no signature: anyone who can send on the bus can install firmware. The bus is wired inside the building, so this is the same trust as the bus commands themselves. The CRC-32 guards against transmission errors and interrupted updates, not against an attacker.

## Appendix A: USB

The controller is a USB full-speed device of class CDC ACM (a virtual serial port; the baud rate setting is ignored). The host messages of section 10 travel as a byte stream in both directions.

### Framing

- Each message is `type (1) + fields + CRC-16 (2)`, the CRC as in section 1 (CRC-16/CCITT-FALSE, little-endian) over the type and the fields.
- The message is COBS-encoded and followed by a `0x00` byte. A receiver that loses sync drops bytes up to the next `0x00`; a message with a bad CRC is dropped.
- At most 96 bytes per message before encoding.

### Messages

Multi-byte numbers are little-endian. The message types:

| Type | Direction | Message | Fields |
| --- | --- | --- | --- |
| `0x01` | Host → controller | Batch message | Batch ID (2), index (1), flags (1: bit 0 = last message of the batch), device ID (8), message type (1, including the R flag), data (0–59) |
| `0x02` | Host → controller | Broadcast | Message type (1), data (0–59) |
| `0x03` | Host → controller | Get device list | – |
| `0x04` | Host → controller | Rescan | – |
| `0x05` | Host → controller | Get controller info | – |
| `0x06` | Host → controller | Legacy frame | ID (2), line (1), the complete legacy frame with its CRC-8 (section 12). Answered with a result (2 = sent, 3 = bad line or frame) and "batch done" under that ID, like a one-message batch. A newer frame replaces one still waiting, which is then reported as sent |
| `0x07` | Host → controller | Broadcast with result | ID (2), message type (1), data (0–59). Answered with a result (2 = sent; 4 = busy: one is going out and one is waiting already) and "batch done" under that ID once the frame has gone out on every line |
| `0x81` | Controller → host | Message result | Batch ID (2), index (1), result (1), then for a reply: message type (1), data |
| `0x82` | Controller → host | Batch done | Batch ID (2) |
| `0x83` | Controller → host | Device message | Device ID (8), message type (1, including the R flag), data |
| `0x84` | Controller → host | Device appeared | Device ID (8), line (1), advertisement data (as in section 6, from the protocol version on) |
| `0x85` | Controller → host | Device restarted | Device ID (8) |
| `0x86` | Controller → host | Device missing | Device ID (8) |
| `0x87` | Controller → host | Line problem | Line (1), problem (1): 0 = cleared, 1 = DATA shorted to 24 V, 2 = DATA stuck low, 3 = line full |
| `0x88` | Controller → host | Controller info | As in section 10, then diagnostics since start: messages dropped because the host did not read (2), times sending to the host stalled for over a second (2) |
| `0x89` | Controller → host | Device list done | – |

Results: 0 = reply, 1 = no reply, 2 = sent (no reply requested), 3 = unknown device, 4 = busy (the controller had no room for the message; send it again in a later batch).

A batch is sent as a series of batch messages with the same batch ID and indices counting from 0; the controller starts on it when the message with the last flag arrives, so it can group the whole batch into packed and multicast frames. Every message gets exactly one result; "batch done" follows the last result. The host should keep at most a few batches open at a time.

## Open items

1. Hash for the device ID (e.g. FNV-1a 64-bit), to verify on real PY32 unique IDs.
2. Access timing (2 ms end-of-frame detection, 3 ms gap, 6 ms, 30 ms and the random ranges): confirm with timing tests.
3. Whether unicast identify is needed.
4. Firmware update: the PY32F002B write protection for the bootloader (option bytes), and the boot delay of the CRC-32 check.
5. Firmware update: a firmware file format that carries the vendor ID, product ID, hardware version and firmware version with the image.
6. The controller's frames: the first byte often reaches the PY32 receivers with a framing error although its value is right (seen in the bootloader's counters, 2026-11-29). Check the controller's first stop bit on a scope.
