"""Constants of the Dumb Devices integration."""

DOMAIN = "dumb_devices"

CONF_PORT = "port"
CONF_BRIGHTNESS_MODE = "brightness_mode"
CONF_DEFAULT_TRANSITION = "default_transition"  # s, used when Home Assistant sends none
DEFAULT_TRANSITION = 0.5
CONF_CONTACT_TIMEOUT = "contact_timeout"  # s: a closed contact relay switch opens without refresh
DEFAULT_CONTACT_TIMEOUT = 60
CONF_PULSE_LENGTH = "pulse_length"  # s: the pulse buttons of contact relays
DEFAULT_PULSE_LENGTH = 0.5
# "Advanced pulse" buttons of contact relays (one per direction): the first
# contact closes, waits "before", the other contact pulses, waits "after",
# then the first one opens.
CONF_SEQ_BEFORE = "sequence_before"  # s
CONF_SEQ_PULSE = "sequence_pulse"  # s
CONF_SEQ_AFTER = "sequence_after"  # s
DEFAULT_SEQ = {CONF_SEQ_BEFORE: 1.0, CONF_SEQ_PULSE: 0.5, CONF_SEQ_AFTER: 1.0}
CONF_SPLIT_OUTPUTS = "split_outputs"  # device IDs (hex) of drivers that run two separate lamps
MODE_CONSTANT = "constant"  # 0x80: light output does not change with the colour temperature
MODE_RELATIVE = "relative"  # 0x82: brightness relative to the maximum at that colour temperature

# Test lamp (datasheet): 2000 K warm channel, 6000 K cold channel.
WARM_KELVIN = 2000
COLD_KELVIN = 6000

SUBENTRY_LEGACY = "legacy_light"  # a legacy garden light: name, line, light ID
CONF_LINE = "line"  # 1 or 2
CONF_LIGHT_ID = "light_id"  # 0-28: its position in the legacy frame

USB_VID = 0x1209
USB_PID = 0xD035

RECONNECT_DELAY = 5  # s
LATCH_SECONDS = 2.5  # a latching error code that stays this long: the device has given up (a retry clears or trips within 1 s)
