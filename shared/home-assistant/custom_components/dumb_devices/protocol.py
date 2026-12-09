"""Host link of the Dumb Devices bus controller (bus-protocol.md, Appendix A).

Framing and message layouts only; no Home Assistant imports, so this file can
be tested on its own (see test_protocol.py next to the integration).
"""

from __future__ import annotations

from dataclasses import dataclass

# Host -> controller
BATCH_MESSAGE = 0x01
BROADCAST = 0x02
GET_DEVICE_LIST = 0x03
RESCAN = 0x04
GET_INFO = 0x05
LEGACY_FRAME = 0x06  # id (2), line (1), legacy lighting frame (section 12)
# Controller -> host
RESULT = 0x81
BATCH_DONE = 0x82
DEVICE_MESSAGE = 0x83
DEVICE_APPEARED = 0x84
DEVICE_RESTARTED = 0x85
DEVICE_MISSING = 0x86
LINE_PROBLEM = 0x87
CONTROLLER_INFO = 0x88
DEVICE_LIST_DONE = 0x89

MSG_MAX = 96  # message before encoding (type + fields), without the CRC

RES_REPLY, RES_NO_REPLY, RES_SENT, RES_UNKNOWN, RES_BUSY = 0, 1, 2, 3, 4
RESULT_NAMES = {0: "reply", 1: "no reply", 2: "sent", 3: "unknown device", 4: "busy"}
PROBLEMS = {0: "ok", 1: "DATA shorted to 24 V", 2: "DATA stuck low", 3: "line full"}

R_FLAG = 0x40  # message type bit: reply requested
TYPE_STATUS = 0x00
TYPE_RESET = 0x04  # restarts the device: faults cleared, outputs off (no reply)

# Error code in the status (bus-protocol.md section 6): bit 7 = retrying.
ERROR_NAMES = {
    0x01: "Overcurrent",
    0x02: "Open load",
    0x03: "Undervoltage",
    0x04: "Overvoltage",
    0x05: "Overtemperature",
    0x06: "DATA line shorted to 24 V",
    0x07: "Internal error",
    0x08: "DATA line stuck low",
    0x09: "High temperature",
    0x0A: "Self-test failed",
}


# Faults that switch the outputs off. Without bit 7 such a code means the
# device has given up (latched), or, for overcurrent, that a retry is in its
# first second: only a code that stays tells them apart.
LATCHING = (0x01, 0x04, 0x05, 0x0A)


def error_text(code: int, latched: bool = False) -> str:
    """The error code in words: "OK", "Overcurrent, retrying", "Overcurrent (latched)"..."""
    if not code:
        return "OK"
    base = code & 0x7F
    name = ERROR_NAMES.get(base, f"Product error 0x{base:02x}" if base >= 0x40 else f"Error 0x{base:02x}")
    if code & 0x80:
        return f"{name}, retrying"
    if latched:
        return f"{name} (latched)"
    return name

# 18 W LED driver (product 0x0001)
PRODUCT_LED_DRIVER = 0x0001
CMD_LIGHT = 0x80     # brightness, mix, fade: constant brightness across the mix
CMD_CHANNELS = 0x81  # cold, warm, fade
CMD_RELATIVE = 0x82  # brightness, mix, fade: brightness relative to the maximum at that mix
CMD_OUTPUT = 0x83    # output (0, 1), level, fade: one output on its own (status shows it as CMD_CHANNELS)

# 8 W LED driver (product 0x0003; devices/8W-led-driver/firmware/README.md)
PRODUCT_LED_DRIVER_8W = 0x0003
CMD_LEVEL = 0x80  # brightness, fade


# Contact relay (product 0x0002; devices/0V-contact-driver/firmware/README.md)
PRODUCT_CONTACT_RELAY = 0x0002
RELAY_SET = 0x80       # K1, K2 (0 open, 1 closed, 2 unchanged), refresh timeout (s, 0 = 60)
RELAY_PULSE = 0x81     # contact (0, 1), length (2, ms)
RELAY_SEQUENCE = 0x82  # first contact, before (2), pulse (2), after (2), ms
RELAY_OPEN, RELAY_CLOSE, RELAY_UNCHANGED = 0, 1, 2
RELAY_MAX_MS = 65535


def relay_set(contact: int, closed: bool, timeout_s: int) -> bytes:
    """Sets one contact, leaves the other unchanged."""
    v = [RELAY_UNCHANGED, RELAY_UNCHANGED]
    v[contact] = RELAY_CLOSE if closed else RELAY_OPEN
    return bytes([v[0], v[1], max(0, min(255, timeout_s))])


def relay_pulse(contact: int, ms: int) -> bytes:
    return bytes([contact]) + max(1, min(RELAY_MAX_MS, ms)).to_bytes(2, "little")


def relay_sequence(first: int, before_ms: int, pulse_ms: int, after_ms: int) -> bytes:
    return bytes([first]) + b"".join(max(0, min(RELAY_MAX_MS, t)).to_bytes(2, "little") for t in (before_ms, pulse_ms, after_ms))


def merge_commands(product: int | None, cmds: list[tuple[int, bytes]]) -> tuple[int, bytes] | None:
    """One command doing what cmds (for one device, in order) do, or None.

    LED driver: per-output commands (CMD_OUTPUT) with the same fade fold into
    one per-output command, or one CMD_CHANNELS when both outputs are set.
    8 W LED driver: level commands fold into the last one.
    Contact relay: RELAY_SET commands with the same timeout fold into one.
    Anything else is left alone (None)."""
    if not cmds:
        return None
    r = cmds[0][0] & R_FLAG
    if any(m & R_FLAG != r for m, _ in cmds):
        return None
    types = {m & ~R_FLAG for m, _ in cmds}
    if product == PRODUCT_LED_DRIVER and types == {CMD_OUTPUT}:
        if any(len(d) < 3 for _, d in cmds) or len({d[2] for _, d in cmds}) != 1:
            return None
        level: dict[int, int] = {}
        for _, d in cmds:
            if d[0] > 1:
                return None
            level[d[0]] = d[1]
        fade = cmds[0][1][2]
        if len(level) == 2:
            return CMD_CHANNELS | r, bytes([level[0], level[1], fade])
        (out, v), = level.items()
        return CMD_OUTPUT | r, bytes([out, v, fade])
    if product == PRODUCT_LED_DRIVER_8W and types == {CMD_LEVEL}:
        return cmds[-1]
    if product == PRODUCT_CONTACT_RELAY and types == {RELAY_SET}:
        if any(len(d) < 3 for _, d in cmds) or len({d[2] for _, d in cmds}) != 1:
            return None
        k = [RELAY_UNCHANGED, RELAY_UNCHANGED]
        for _, d in cmds:
            for i in (0, 1):
                if d[i] != RELAY_UNCHANGED:
                    k[i] = d[i]
        return RELAY_SET | r, bytes([k[0], k[1], cmds[0][1][2]])
    return None


def crc16(data: bytes) -> int:
    """CRC-16/CCITT-FALSE, as on the bus."""
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return crc


def cobs_encode(data: bytes) -> bytes:
    out = bytearray([0])
    code_at, code = 0, 1
    for b in data:
        if b == 0:
            out[code_at] = code
            code_at, code = len(out), 1
            out.append(0)
        else:
            out.append(b)
            code += 1
            if code == 0xFF:
                out[code_at] = code
                code_at, code = len(out), 1
                out.append(0)
    out[code_at] = code
    return bytes(out)


def cobs_decode(data: bytes) -> bytes | None:
    out, i = bytearray(), 0
    while i < len(data):
        code = data[i]
        i += 1
        if code == 0 or i + code - 1 > len(data):
            return None
        out += data[i : i + code - 1]
        i += code - 1
        if code != 0xFF and i < len(data):
            out.append(0)
    return bytes(out)


def crc8_atm(data: bytes) -> int:
    """CRC-8/ATM: polynomial 0x07, initial value 0, not reflected (legacy lighting frames)."""
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


LEGACY_MAX_LIGHTS = 29  # fills the 64-byte frame
LEGACY_MAX_FADE_MS = 32767


def legacy_frame(lights: list[tuple[int, int, int, int]], brightness: int = 255, fade_ms: int = 0) -> bytes:
    """Legacy lighting frame (bus-protocol.md, section 12). lights[i] = (r, g, b, w), 0-15,
    for light ID i; brightness scales all of them; fade in ms."""
    f = bytearray([len(lights) - 1])
    for r, g, b, w in lights:
        f += bytes([(r & 15) | (g & 15) << 4, (b & 15) | (w & 15) << 4])
    f += max(0, min(fade_ms, LEGACY_MAX_FADE_MS)).to_bytes(2, "big") + bytes([brightness & 0xFF])
    return bytes(f) + bytes([crc8_atm(f)])


def frame(msg: bytes) -> bytes:
    """One message as sent on the serial link."""
    raw = bytes(msg) + crc16(msg).to_bytes(2, "little")
    return cobs_encode(raw) + b"\x00"


class Deframer:
    """Splits the received byte stream into checked messages."""

    def __init__(self) -> None:
        self.buf = bytearray()
        self.bad = 0

    def feed(self, data: bytes) -> list[bytes]:
        self.buf += data
        out = []
        while True:
            i = self.buf.find(0)
            if i < 0:
                break
            chunk = bytes(self.buf[:i])
            del self.buf[: i + 1]
            if not chunk:
                continue
            raw = cobs_decode(chunk)
            if not raw or len(raw) < 3 or crc16(raw[:-2]) != int.from_bytes(raw[-2:], "little"):
                self.bad += 1
                continue
            out.append(raw[:-2])
        if len(self.buf) > 4 * MSG_MAX:  # no terminator in sight: garbage
            self.buf.clear()
            self.bad += 1
        return out


def batch_message(batch_id: int, index: int, last: bool, device_id: bytes, mtype: int, data: bytes) -> bytes:
    return (
        bytes([BATCH_MESSAGE])
        + (batch_id & 0xFFFF).to_bytes(2, "little")
        + bytes([index, 1 if last else 0])
        + device_id
        + bytes([mtype])
        + data
    )


@dataclass
class Advertisement:
    """Advertisement data (bus-protocol.md section 6) as reported in "device appeared"."""

    protocol: int
    vendor: bytes
    product: int
    hw: int
    fw: int
    error: int
    name: str


def parse_advertisement(a: bytes) -> Advertisement | None:
    if len(a) < 23:
        return None
    return Advertisement(
        protocol=a[0],
        vendor=bytes(a[9:17]),
        product=int.from_bytes(a[17:19], "little"),
        hw=a[19],
        fw=int.from_bytes(a[20:22], "little"),
        error=a[22],
        name=a[23:].decode("utf-8", "replace"),
    )


@dataclass
class ControllerInfo:
    protocol: int
    vendor: bytes
    product: int
    hw: int
    fw: int
    lines: int
    tx_dropped: int = 0  # since the controller started: messages it could not hand over
    tx_stalls: int = 0   # ... times its USB sending stalled for over a second


def parse_controller_info(m: bytes) -> ControllerInfo | None:
    if len(m) < 16 or m[0] != CONTROLLER_INFO:
        return None
    diag = (int.from_bytes(m[16:18], "little"), int.from_bytes(m[18:20], "little")) if len(m) >= 20 else (0, 0)
    return ControllerInfo(m[1], bytes(m[2:10]), int.from_bytes(m[10:12], "little"), m[12],
                          int.from_bytes(m[13:15], "little"), m[15], *diag)


@dataclass
class DriverStatus:
    """Status of the 18 W LED driver: status number, error, then its product fields."""

    number: int
    error: int
    command: int  # last light command: CMD_LIGHT, CMD_CHANNELS or CMD_RELATIVE
    a: int        # brightness (light, relative) or cold (channels)
    b: int        # mix (light, relative) or warm (channels)


def parse_driver_status(data: bytes) -> DriverStatus | None:
    # number, error, supply current (2), temperature, last command, 2 values
    if len(data) < 8:
        return None
    return DriverStatus(data[0], data[1], data[5], data[6], data[7])


@dataclass
class DimmerStatus:
    """Status of the 8 W LED driver."""

    number: int
    error: int
    command: int     # last command: CMD_LEVEL
    brightness: int  # 0 = off


def parse_dimmer_status(data: bytes) -> DimmerStatus | None:
    # number, error, supply current (2), temperature, last command, brightness
    if len(data) < 7:
        return None
    return DimmerStatus(data[0], data[1], data[5], data[6])


@dataclass
class RelayStatus:
    number: int
    error: int
    contacts: int  # bit 0 = K1 closed, bit 1 = K2 closed
    activity: int  # 0 none, 1 pulse, 2 sequence
    timeouts: int  # refresh timeouts so far (wraps)


def parse_relay_status(data: bytes) -> RelayStatus | None:
    # number, error, supply current (2), temperature, contacts, activity, timeouts
    if len(data) < 8:
        return None
    return RelayStatus(data[0], data[1], data[5], data[6], data[7])


# Colour temperature: mix 0 = warm channel only, 255 = cold channel only.
# Linear in mired, which is close to how the two whites blend.
def kelvin_to_mix(kelvin: int, warm_k: int, cold_k: int) -> int:
    kelvin = min(max(kelvin, warm_k), cold_k)
    w, c, k = 1e6 / warm_k, 1e6 / cold_k, 1e6 / kelvin
    return round(255 * (w - k) / (w - c))


def mix_to_kelvin(mix: int, warm_k: int, cold_k: int) -> int:
    w, c = 1e6 / warm_k, 1e6 / cold_k
    return round(1e6 / (w - (w - c) * mix / 255))
