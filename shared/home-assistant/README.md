# Home Assistant integration

`custom_components/dumb_devices`: the bus controller on USB (bus-protocol.md,
Appendix A) and the devices behind it. Supported: the 18 W LED driver as a
light with brightness, colour temperature (2000-6000 K) and transitions, the
8 W LED driver and the contact relay (see below).

- **Set-up:** Settings > Devices & services > Add integration > Dumb Devices,
  then choose the controller's serial port (it is listed first).
- **Options:** brightness constant across colour temperatures (command `0x80`,
  default) or the brightest possible at each colour temperature (`0x82`);
  default transition (0.5 s), used when an action gives none, such as the
  dashboard slider and toggle. An automation's own `transition` always wins.
- **Two separate lamps:** drivers chosen under "Two separate lamps" in the
  options appear as two dimmable lights, "Output 1" (OUT1) and "Output 2"
  (OUT2), each set with command `0x83` on its own (up to 9 W per lamp).
  The other drivers stay one tunable-white lamp.
- **Faults, on every device:** a latched fault (the device switched its
  outputs off and gave up retrying, for example after a lasting short) raises
  a Repairs issue: Settings > Repairs, with a badge on Settings, titled with
  the device's name and the fault, and a "Reset now" fix that sends the reset
  command (`0x04`). The outputs start off after the reset, as after any
  restart. The issue goes away by itself when the fault clears. A fault the
  device recovers from by retrying raises nothing. A fault counts as latched
  when its code stays for 2.5 s (a retry reports it for 1 s, then clears it
  or trips again).
  Each device also has diagnostic entities (on its device page, not on the
  automatic dashboard): "Problem" (on while it reports any error code),
  "Error" (the code in words: "Overcurrent, retrying", "Overcurrent
  (latched)", "DATA line stuck low"...) and a "Reset" button. The log gets a
  warning when a fault starts and when it latches, and a note when it clears.
- **8 W LED driver** (product 0x0003, devices/8W-led-driver): one dimmable
  light with transitions (command `0x80`: brightness, fade). Several level
  changes for one driver in one action fold into the last one.
- **Contact relay** (product 0x0002, devices/0V-contact-driver): per contact
  a switch and a "Pulse contact" button.
  - The switch holds the contact closed while it is on: the integration
    repeats the command every third of the refresh timeout (option, 60 s). If
    Home Assistant or the controller stops, the contact opens by itself after
    the timeout; a timeout seen while on is logged, and the switch goes off.
    After a restart, a contact that is still closed is taken over.
  - The button closes the contact for the pulse length (option, 0.5 s): gate
    and garage door openers, door buzzers, push-button inputs.
  - "Advanced pulse 1 → 2" and "Advanced pulse 2 → 1" buttons run the
    sequence in either direction, with the times from the options (1 s
    before, 0.5 s pulse, 1 s after).
  - Actions on the switches: `dumb_devices.pulse` (duration) and
    `dumb_devices.sequence` (this contact closes, the other one pulses
    between "before" and "after").
  - A garage door or gate as a cover with open/closed states needs a position
    sensor; combine it with the pulse button in a template cover.
- **Legacy garden lights** (bus-protocol.md, section 12): added by hand with
  "Add legacy garden light" on the integration: name, bus line and light ID
  (the `LAMP_ADDRESS` its firmware was built with). Each is an RGBW light with
  16 steps per colour; brightness scales its colour values. The lights only
  receive, so the state shown is what was last sent: it is restored and sent
  again when Home Assistant starts. One frame carries every legacy light on a
  line (lights with lower IDs that are not set up get "off"); changes within
  10 ms share a frame.
- **Owns the port:** while Home Assistant runs, `host_tool.py` cannot use the
  controller (two readers would split the messages).
- **Batches:** everything one Home Assistant action triggers (a scene, an
  area, a group, "all on") goes out as one batch: it waits 5 ms after the
  action's last command, at most 25 ms. The controller groups a batch into
  shared frames. Commands for one device in a batch are merged: both outputs
  of a two-lamp driver into one "channels" command, both contacts of a contact
  relay into one "set", so no device needs a second message (the controller
  sends a device its next message only after the reply to the previous one).
  The debug log shows each batch with its size before and after merging.
- **Layout:** `protocol.py` (framing, message layouts, kelvin <-> mix),
  `controller.py` (the serial connection, plain asyncio) and `legacy.py` (the
  legacy lights' table per line) have no Home Assistant imports; `__init__.py`, `config_flow.py` and `light.py` are the glue.

## Development on a Mac

Home Assistant Core in a virtual environment sees the controller's
`/dev/cu.usbmodem*` port directly:

    python3 -m venv ~/homeassistant/venv
    ~/homeassistant/venv/bin/pip install homeassistant
    mkdir -p ~/homeassistant/config/custom_components
    ln -s "$PWD/custom_components/dumb_devices" ~/homeassistant/config/custom_components/
    ~/homeassistant/venv/bin/hass -c ~/homeassistant/config

If Home Assistant fails to build `pymicro-vad` or `pyspeex-noise` with
`'cstddef' file not found`, the Command Line Tools' C++ header folder is
broken; install them with the SDK's headers:

    CPLUS_INCLUDE_PATH="$(xcrun --show-sdk-path)/usr/include/c++/v1" \
      ~/homeassistant/venv/bin/pip install pymicro-vad==1.0.1 pyspeex-noise==1.0.2
