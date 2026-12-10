#!/usr/bin/env python3
"""
Send Dumb Devices bus frames to a 24V AC valve driver via the USB bus adapter HID.

Same USB path as set_color.py (HID report ID 0x00 + raw UART bytes), but uses the
general frame format instead of the legacy lighting protocol.

Frame (little-endian):
  [len+64][addr:u32][type:u8][data 0..50][crc16 CCITT-FALSE]

Examples:
  ./valve_cmd.py status                          # broadcast get status
  ./valve_cmd.py status --addr 0x12345678
  ./valve_cmd.py set --valve 1                   # turn on valve 1 (1-based)
  ./valve_cmd.py set --valve 0                   # all off
  ./valve_cmd.py reset
  ./valve_cmd.py debug --on
  ./valve_cmd.py listen --timeout 2.0            # print incoming frames
"""

from __future__ import annotations

import argparse
import struct
import time
from typing import Optional

import hid

VID_DEFAULT = 0x0483
PID_DEFAULT = 0x5711

ADDR_BROADCAST = 0xFFFFFFFF

CMD_GET_STATUS = 0x00
MSG_STATUS = 0x01
CMD_RESET = 0x02
MSG_DEBUG = 0x03
CMD_DEBUG_SWITCH = 0x04
CMD_SET_OUTPUT = 0x80

DEVICE_TYPE_VALVE = 0x0001

LENGTH_OFFSET = 64
FRAME_MAX = 64

ERR_NAMES = {
    0: "Error",
    1: "Overcurrent",
    2: "Undercurrent",
    3: "Undervoltage",
    4: "Overtemperature",
}


def crc16_ccitt_false(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def build_frame(addr: int, msg_type: int, data: bytes = b"") -> bytes:
    if len(data) > 50:
        raise ValueError(f"data too long: {len(data)} (max 50)")
    frame_len = 1 + 4 + 1 + len(data) + 2
    if frame_len > FRAME_MAX:
        raise ValueError(f"frame too long: {frame_len}")
    body = bytes([frame_len + LENGTH_OFFSET]) + struct.pack("<IB", addr & 0xFFFFFFFF, msg_type & 0xFF) + data
    crc = crc16_ccitt_false(body)
    return body + struct.pack("<H", crc)


def parse_frame(raw: bytes) -> Optional[dict]:
    """Return parsed frame dict, or None if not a valid general frame."""
    if len(raw) < 8:
        return None
    if raw[0] < LENGTH_OFFSET:
        return None  # legacy / noise
    declared = raw[0] - LENGTH_OFFSET
    if declared != len(raw) or declared > FRAME_MAX:
        return None
    expect = crc16_ccitt_false(raw[:-2])
    got = struct.unpack_from("<H", raw, declared - 2)[0]
    if got != expect:
        return None
    addr, msg_type = struct.unpack_from("<IB", raw, 1)
    data = raw[6 : declared - 2]
    return {"addr": addr, "type": msg_type, "data": data, "raw": raw}


def format_error_bits(bits: int) -> str:
    if bits == 0:
        return "none"
    names = [ERR_NAMES[i] for i in range(8) if (bits & (1 << i)) and i in ERR_NAMES]
    extras = [f"bit{i}" for i in range(5, 8) if bits & (1 << i)]
    return ",".join(names + extras) if (names or extras) else f"0x{bits:02x}"


def format_status(data: bytes) -> str:
    if len(data) < 6:
        return f"status (short payload): {data.hex(' ')}"
    dev_type, err, power = struct.unpack_from("<HBH", data, 0)
    temp = struct.unpack_from("<b", data, 5)[0]
    parts = [
        f"device_type=0x{dev_type:04x}",
        f"errors={format_error_bits(err)}",
    ]
    if power == 0xFFFF:
        parts.append("power=n/a")
    else:
        parts.append(f"power={power * 0.01:.2f}A")
    if temp == -128:  # 0x80 as int8
        parts.append("temp=n/a")
    else:
        parts.append(f"temp={temp}C")

    specific = data[6:]
    if len(specific) >= 2 and dev_type == DEVICE_TYPE_VALVE:
        n_valves, valve = specific[0], specific[1]
        if valve == 0:
            parts.append(f"valves={n_valves} active=off")
        else:
            parts.append(f"valves={n_valves} active={valve}")
    elif specific:
        parts.append(f"specific={specific.hex(' ')}")
    return "status: " + " ".join(parts)


def format_frame(parsed: dict) -> str:
    t = parsed["type"]
    addr = parsed["addr"]
    addr_s = "broadcast" if addr == ADDR_BROADCAST else f"0x{addr:08x}"
    data = parsed["data"]
    if t == MSG_STATUS:
        return f"from {addr_s}: {format_status(data)}"
    if t == MSG_DEBUG:
        try:
            text = data.decode("utf-8", errors="replace")
            return f"from {addr_s}: debug {text!r}"
        except Exception:
            return f"from {addr_s}: debug {data.hex(' ')}"
    return f"from {addr_s}: type=0x{t:02x} data={data.hex(' ') if data else '(empty)'}"


def open_device(vid: int, pid: int) -> hid.device:
    dev = hid.device()
    dev.open(vid, pid)
    return dev


def hid_send(dev: hid.device, frame: bytes) -> int:
    # Report ID 0x00 + frame bytes (same as set_color.py — no padding)
    return dev.write(bytes([0x00]) + frame)


def hid_read_frames(dev: hid.device, timeout_s: float) -> list[dict]:
    """Read HID input reports until timeout; reassemble general frames by EOF gap."""
    deadline = time.monotonic() + timeout_s
    buf = bytearray()
    frames: list[dict] = []
    last_rx = time.monotonic()

    while time.monotonic() < deadline:
        remaining_ms = max(1, int((deadline - time.monotonic()) * 1000))
        try:
            report = dev.read(64, timeout_ms=min(50, remaining_ms))
        except Exception:
            break
        now = time.monotonic()
        if report:
            data = bytes(report)
            if data and data[0] == 0x00:
                data = data[1:]
            # Trim trailing NUL padding common in fixed-size HID reports
            data = data.rstrip(b"\x00")
            if data:
                buf.extend(data)
                last_rx = now
        else:
            # idle gap ≈ EOF (1 ms on bus; use a few ms here)
            if buf and (now - last_rx) >= 0.005:
                raw = bytes(buf)
                buf.clear()
                parsed = parse_frame(raw)
                if parsed:
                    frames.append(parsed)
    if buf:
        parsed = parse_frame(bytes(buf))
        if parsed:
            frames.append(parsed)
    return frames


def cmd_send(args: argparse.Namespace, frame: bytes, listen: bool = False) -> int:
    print(f"TX {frame.hex(' ')}")
    dev = open_device(args.vid, args.pid)
    try:
        n = hid_send(dev, frame)
        print(f"sent {n} HID bytes")
        if listen or args.listen:
            timeout = args.timeout
            print(f"listening {timeout:.1f}s...")
            for fr in hid_read_frames(dev, timeout):
                print(format_frame(fr))
    finally:
        dev.close()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Send valve-driver bus commands over USB HID.")
    ap.add_argument("--vid", type=lambda x: int(x, 0), default=VID_DEFAULT)
    ap.add_argument("--pid", type=lambda x: int(x, 0), default=PID_DEFAULT)
    ap.add_argument(
        "--addr",
        type=lambda x: int(x, 0),
        default=ADDR_BROADCAST,
        help="32-bit node ID (default: broadcast 0xFFFFFFFF)",
    )
    ap.add_argument("--listen", action="store_true", help="after TX, listen for replies")
    ap.add_argument("--timeout", type=float, default=1.5, help="listen timeout seconds")

    sub = ap.add_subparsers(dest="cmd", required=True)

    p_status = sub.add_parser("status", help="CMD 0x00 get status")
    p_status.set_defaults(func=lambda a: cmd_send(a, build_frame(a.addr, CMD_GET_STATUS), listen=True))

    p_reset = sub.add_parser("reset", help="CMD 0x02 reset (clear faults)")
    p_reset.set_defaults(func=lambda a: cmd_send(a, build_frame(a.addr, CMD_RESET), listen=True))

    p_set = sub.add_parser("set", help="CMD 0x80 set output")
    p_set.add_argument(
        "--valve",
        type=int,
        required=True,
        help="0 = all off, 1..N = 1-based valve index",
    )
    p_set.set_defaults(
        func=lambda a: cmd_send(a, build_frame(a.addr, CMD_SET_OUTPUT, bytes([a.valve & 0xFF])), listen=True)
    )

    p_dbg = sub.add_parser("debug", help="CMD 0x04 debug message switch")
    g = p_dbg.add_mutually_exclusive_group(required=True)
    g.add_argument("--on", action="store_true")
    g.add_argument("--off", action="store_true")
    p_dbg.set_defaults(
        func=lambda a: cmd_send(a, build_frame(a.addr, CMD_DEBUG_SWITCH, bytes([1 if a.on else 0])))
    )

    p_raw = sub.add_parser("raw", help="send raw type + optional hex data")
    p_raw.add_argument("--type", type=lambda x: int(x, 0), required=True)
    p_raw.add_argument("--data", type=str, default="", help="hex bytes, e.g. '01 02' or '0102'")
    p_raw.set_defaults(
        func=lambda a: cmd_send(
            a,
            build_frame(a.addr, a.type, bytes.fromhex(a.data.replace(" ", "")) if a.data else b""),
        )
    )

    p_listen = sub.add_parser("listen", help="only listen for bus frames")
    p_listen.set_defaults(func=None)

    args = ap.parse_args()

    if args.cmd == "listen":
        dev = open_device(args.vid, args.pid)
        try:
            print(f"listening {args.timeout:.1f}s...")
            for fr in hid_read_frames(dev, args.timeout):
                print(format_frame(fr))
        finally:
            dev.close()
        return 0

    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
