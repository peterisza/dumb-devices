# ddbus: design

**Status: working draft, not final.** This records what was agreed before the implementation started and what the implementation and the simulator showed since. If the implementation shows a clearly simpler or better way, we discuss it and update this document instead of sticking to the plan. Points waiting for a decision are in section 10.

The protocol itself is specified in [`bus-protocol.md`](../../../bus-protocol.md). This document only covers how the code is built.

```
make test     unit tests (1 and 2 ticks per bit) and simulator scenarios
make check    PY32 size and no-static-data checks, RISC-V build of everything
make sim      build/ddbus-sim, e.g.: build/ddbus-sim devices=32 presses=100 messages=100 ber=1e-4
make report   332 simulator runs (about a minute), build/report/report.html
```

Firmware using it (bring-up apps; on 2026-11-16 one 18 W driver was assigned by the controller and followed its commands):
- `devices/18W-led-driver/firmware/src/bus.cpp` (app `bus`): device stack on the PY32F002B, SysTick tick, lamp rail off.
- `archive/test-bus-controller/firmware/bus/`: controller stack on both lines of the CH32X033, TIM3 tick, test script in place of the USB host.

## 1. Goals and constraints

- **One library for every node.** The same code runs in the devices (PY32F002B, Cortex-M0+), in the bus controller (CH32X033, RV32IMAC, one instance per bus line) and on a computer, where the simulator runs many instances side by side.
- **Plain C++.** No heap, no standard library, no exceptions, no RTTI, no virtual functions, no templates. Only `<stdint.h>` and `<stddef.h>`.
- **No hidden state.** All state lives in objects owned by the caller. There is no mutable global or static data in the library (checked by `make check`), so any number of instances work.
- **No constructors needed.** The PY32 start-up code does not run C++ constructors. Every object is a plain struct that is set up with an `init()` call.
- **No runtime library calls on the device.** The LED firmware links without libc or libgcc. The library avoids division, 64-bit arithmetic, `memcpy` and `memset`. GCC can still turn code into such calls, so firmware that links without libgcc must compile the ddbus sources with **`-fno-jump-tables -fno-tree-loop-distribute-patterns`** (as `make check` does; the check fails the link otherwise).
- **Small enough to leave room.** Budget for the device side (PHY, MAC, link, device protocol) on the PY32F002B (24 KB flash, 3 KB RAM): **at most 4 KB of flash and 400 bytes of RAM**, including buffers. `make check` measures it and fails when over.

## 2. Layers

```
 main loop  ┌───────────────────────────────────────────────────────────────┐
            │ Protocol   device.h / controller.h   assign, identify, status, │
            │                                      acks, polling, messages  │
            ├───────────────────────────────────────────────────────────────┤
            │ Link       link.h  (stateless functions) length, CRC, address  │
            │                                      filter, packed entries,  │
            │                                      building frames          │
 ═══════════╪═══════════ RX/TX buffers: the only ISR ↔ main boundary ═══════╡
 tick ISR   │ MAC        mac.h    access waits, backoff, retries, TX slots,  │
            │                     RX buffers, DATA short retry schedule      │
            ├───────────────────────────────────────────────────────────────┤
            │ PHY        phy.h    bit timing, line sampling, collision, short│
            │                     and stuck-low detection, idle, frame end   │
            └───────────────────────────────────────────────────────────────┘
```

- **PHY** knows bits and the line. It does not know what a frame means.
- **MAC** decides when to send and what happens after a collision. It does not look inside frames.
- **Link** is stateless: it checks and builds frames. Its functions take everything as arguments, so they serve any number of instances.
- **Protocol** is the device or controller behaviour of the spec.

`Port` (in `port.h`) holds one PHY and one MAC and has the tick function the ISR calls. A device has one `Port`, the controller one per bus line, the simulator one per simulated node.

## 3. Timing and execution

- **Tick:** 2 ticks per bit (20 kHz at 10,000 baud). `DDBUS_TICKS_PER_BIT` can be set to 1 (10 kHz). With 2, a sent bit is checked in its middle; with 1, at its end. Both pass all tests.
- **One ISR context.** The tick ISR reads the DATA pin, polls the UART, calls `Port::tick()` and writes the transmit pin. Nothing else calls into the PHY or MAC from an interrupt.
- **Ticks stop when nothing happens.** `Port::needs_ticks()` is false once the bus has been idle for `quiet` (60 ms) and nothing is queued. The port may then stop the timer and enable the UART receive interrupt; that interrupt only restarts the timer and calls `Port::wake_from_rx()`. `tx_commit()` also restarts the timer. `quiet` must be longer than every idle time a layer waits for (30 ms ack window, 50 ms controller yield gap), because idle stops counting while the ticks are stopped.
- **Idle is measured on the pin,** never from UART bytes.
- **End of a reply stream:** the PHY counts every time the bus has been idle for 30 ms (`Port::stream_ends()`). The main loop compares counts instead of reading the idle time, so a late main loop cannot miss the moment; an unsolicited frame may start right after it.
- **Time in the protocol layers** is a millisecond counter passed in by the application (`poll(now_ms)`).
- **ISR ↔ main loop:** single-producer, single-consumer indices and slot states. Each field has exactly one writer. A compiler barrier orders the writes. The main loop bumps `Mac::kick` on every commit or cancel, so the ISR only looks at the slots when something changed.

Port pattern on an MCU:

```cpp
void TIMx_IRQHandler() {
    bool line = DATA_RX_HIGH();
    int  rx   = UART_RXNE() ? UART_DR() : -1;
    bool fe   = rx >= 0 && UART_FE();
    DATA_TX(port.tick(line, rx, fe));
    if (!port.needs_ticks()) { timer_stop(); uart_rx_irq_enable(); }
}
```

## 4. Buffers

- **RX:** a ring of caller-provided `RxFrame` slots (64 bytes + length + flags). A ring of n slots holds n - 1 unread frames. Devices use 2, so the main loop must call `poll()` before the next frame ends (at least every 3 ms while the bus is busy). The controller uses 4.
- **TX:** caller-provided `TxSlot`s. The main loop builds the frame in place, then commits it with an access class (controller, reply, unsolicited) and a tag. The MAC sends the most urgent ready slot first, in commit order within a class. A slot ends as DONE or FAILED and the main loop frees it. Devices use 1 slot, the controller 4.
- **Line faults** are reported as counters (short to 24 V, stuck low) plus the current line state, so no event queue is needed.

## 5. Device protocol layer

- The application owns the status bytes after the status number (error code, supply current, temperature, product data) and updates them at any time.
- `state_changed()` marks a change of the reported state that the controller did not cause (button press, fault). The application does not call it for changes a command caused. The device increments the status number and sends an unsolicited status with R until the controller acks it (3 response attempts). A status waiting for the bus is withdrawn and rebuilt when the state changes again, and dropped when an ack for it arrives.
- `poll(now_ms)` handles everything the protocol defines (identify, assign, get status, ack, reset, all outputs off, replies, advertising) and returns what the application must act on: a product command, reset, all outputs off, debug on/off, or a changed line warning (0x06 / 0x08, sticky for 60 s).
- A reply to a frame with R is built on the next `poll()` call, after the application has applied the command, so it carries the new state. A due reply withdraws a waiting unsolicited frame and goes first.

## 6. Controller protocol layer

`ControllerLine` runs one bus line **without rounds** (bus-protocol.md section 9, "Sending"): a frame goes out whenever a TX slot is free and something is waiting; everything ready at that moment is grouped. A device has at most one message waiting for its reply; its next one becomes ready as soon as the reply arrives. A reply is missing once the port has counted a 30 ms idle gap after the frame went out (`stream_ends()`, recorded when the TX slot is done); that message alone is sent again, up to 3 attempts. Identify scans and assign frames still wait for a 30 ms idle gap after each (many devices answer them). An earlier version ran in rounds (burst, then the reply stream until 30 ms idle, then the next burst, one message per device per round): it delayed every command that arrived during a round by up to ~100 ms, and the second message for a device by a whole round. Measured in the simulator on a quiet bus: 32 identical commands reach every lamp within 16.6 ms; three commands in a row to 32 lamps within 163 ms (was 678 ms).

- **Grouping:** the messages ready at the same moment are grouped into frames. The oldest unsent message leads; messages of the same type and length join it, as a multicast frame when at least two payloads are identical, otherwise as a packed frame, up to 59 bytes of data. Types that may not be grouped (identify, assign, debug, ack) and payloads over 55 bytes go unicast. 20,000 random rounds in `test_grouping.cpp` check that every device decodes exactly its own message; on random mixes a frame carries 2.2 messages on average, a batch of equal-length commands to 32 devices takes 3 frames, identical commands 1.
- **Batches:** a message can be held until the rest of its batch arrives (`submit(..., held)` and `release()`), so the whole batch is grouped.
- **Address management:** identify scans at start, repeated until one finds no new device (at least 2). Advertisers get addresses up to 6 per frame; the address is reserved until the device replies from it. If that reply is lost, the controller asks the new address with a unicast identify (3 attempts) before giving the address away again. The last advertisement of every device is kept for the device list.
- **Acks** for unsolicited statuses go out at once, before anything else.
- **Status polling:** every device about once per `poll_period_ms` (5 minutes); no reply after 3 attempts = "device missing".
- **Yielding:** the controller sends whenever it has something. Once the bus has been in use for 200 ms without a 50 ms idle gap, it starts no new frames: it waits for 50 ms of idle bus (longer than the first wait of an unsolicited frame, 30 + 16 ms), so pending device statuses get the bus, but for at most 200 ms, so a stream of unsolicited frames cannot starve the controller. Without yielding, a long series of messages delayed button presses by 8 s on average; with it, a press under continuous traffic to 16 devices arrives after 126 ms on average (373 ms at most), and after 22 ms on a quiet bus.
- **Events** go to an optional sink as they happen (the host layer uses it), so a burst of results never overflows the event queue.

### Host link (`host.h`)

`Host` sits on top of the `ControllerLine`s: bytes from the USB serial port in, bytes out. COBS frames with a CRC-16 (Appendix A of the spec), batch table (8 open batches; a batch is held until its last message; every message gets one result, then "batch done"), "busy" when a line has no room, device list sent in pieces as the output buffer allows, events turned into host messages. `tools/host_tool.py` is the matching Mac side (standard library only); its framing is cross-checked against the C code. In the simulator the host drives the controller only through these bytes.

## 7. Simulator

- **Event-driven,** with integer nanosecond timestamps. Every node has its own clock error, ISR jitter, UART receiver model (3-sample majority at the bit centre, framing errors, overrun) and its own `Port` running the real library code. Devices power up at random times within 200 ms.
- **Line model:** *digital* (quick mode): wired-AND of the transmitter outputs, seen by each receiver after a fall delay (16 µs) and a rise delay (8 µs), from the 1 V/µs edges and the 7.5–7.9 V thresholds of the controller. *Electrical* mode (board profiles calibrated against the ngspice simulations): planned.
- **Faults and noise:** DATA shorted to 24 V, stuck low, bit errors seen by one receiver or by all.
- **Traffic:** every device presses its button N times (counted through the status counter) and receives M commands with R; the host sends unanswered commands again. A run passes when every press has been counted and every command has been received by its device and answered, with no corrupted payload accepted.
- **Speed:** 32 devices with 100 presses and 100 commands each and bit errors: about 300 s simulated in 10 s.

## 8. Tests

| Level | What | Command |
| --- | --- | --- |
| Unit | Link (CRC, frames, address filter, every bit flip caught), PHY (bit timing, collision, short, stuck, echo), MAC (waits, backoff, retries, priority, buffers, short schedule), device protocol, controller basics | `make test` |
| Simulator | Bring-up, everyone sending at once (clean and with 1e-4 bit errors), clock tolerances, DATA shorted to 24 V and stuck low during traffic | `make test` |
| Size | Device stack built for the PY32 with no libraries: flash and RAM use, no static data, no runtime library calls; everything also built for RISC-V | `make check` |

## 9. Measured so far

- **Device stack on the PY32F002B:** 3.4 KB of flash (14 % of 24 KB) and 331 B of RAM (11 % of 3 KB) including all buffers.
- **Tick interrupt cost, measured on the boards (2026-11-16)** with the tick timer's own counter (latency included), with one 18 W driver and the controller's 2 s test script:

  | | First build | With the quiet-bus fast path (and RAM code on the controller) |
  | --- | --- | --- |
  | 18 W driver (PY32F002B, 24 MHz) | 209 cycles = 8.7 µs average (17 %), worst 490 | 111 cycles = 4.6 µs average (9 %), worst 479 |
  | Controller, both lines (CH32X033, 48 MHz) | 785 cycles = 16.4 µs average (33 %), worst 1,491 | 395 cycles = 8.2 µs average (16 %), worst 1,267 |

  The fast path in `Port::tick` covers ticks on a quiet line with nothing to send; the simulator gives identical results with and without it (`make test` checks this). The controller places its tick code in RAM through `DDBUS_TICK_CODE`. Not done yet: stopping the device's tick while the bus is quiet.
- **Short to 24 V:** at most one tick of conduction per attempt (52 µs with a slow clock). The PHY checks the line on every tick while it pulls it low; checking only once per bit allowed up to 82 µs when the short started in a run of 0 bits.
- **Noise taken for a short:** a noise pulse that makes the line look high while a node pulls it low looks like a short. The MAC retries the first sighting at once with the normal access timing and enters the 1 s schedule only on a second short in a row.
- **End of a short:** a clean frame from another node ends the short wait (found on hardware: after a 15 s short, the driver's own wait kept it from answering for 11 s after the controller's retry had gone through). If every node hit the short at the same moment, their waits stay in step and the line comes back only with the next scheduled retry, up to 30 s (60 s later on) after the short ends; the simulator shows both cases.
- **Clock tolerance:** the spec requires ±1 % on every node (the simulator default). Only the clock difference between each device and the controller matters (devices ignore each other's frames). The limit is about 4.5 %: with the controller at ±0.5 % devices may be off by ±4 %; with both at ±2.5 % everything passes; ±3 % on both fails in some runs.
- **Bring-up:** 32 devices powered up together are all assigned after 8–10 s.

## 10. Open points

1. Random wait: redraw or keep made no difference in 10 runs each; the code redraws.
2. Byte-level collision check: keep. Without it, frames damaged by noise are only caught by the response retries, which is slower.
3. Ticks per bit: keep 2. 1 tick per bit gives about twice the collisions.
4. Fault flags instead of a single error code (protocol question, undecided).
5. Electrical line model, VCD output, the LSE trim on the PY32 and the USB start-of-frame trim on the controller, Home Assistant integration.
