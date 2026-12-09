#!/usr/bin/env python3
"""Talks to the Dumb Devices bus controller over its USB serial port
(bus-protocol.md, section 10 and Appendix A). Standard library only.

    host_tool.py info                      controller identity
    host_tool.py list                      assigned devices
    host_tool.py monitor                   print everything the controller sends
    host_tool.py watch [--every S]         get status from every device every S
                                           seconds (default 2) and print everything
    host_tool.py status all                get status from every device
    host_tool.py send <device|all> <type> [hex data] [--r]
                                           a batch of one message per device
    host_tool.py broadcast <type> [hex data]
    host_tool.py rescan
    host_tool.py light <device|all> <brightness 0-255> [mix 0-255] [fade x100ms]
                                           18 W driver: set light (0x80), constant
                                           brightness across the mix, with R;
                                           mix 0 = warmest, 255 = coldest
    host_tool.py channels <device|all> <cold 0-255> <warm 0-255> [fade x100ms]
                                           18 W driver: both channels (0x81), with R
    host_tool.py relative <device|all> <brightness 0-255> [mix 0-255] [fade x100ms]
                                           18 W driver: light with brightness relative
                                           to the maximum at that mix (0x82), with R
    host_tool.py legacy <line 1|2> <light id> <r> <g> <b> <w> [brightness 0-255] [fade ms]
                                           legacy garden light (bus-protocol.md section 12):
                                           colours 0-15; the other lights in the frame get 0
    host_tool.py update <app.bin> <device|all> [--product 0x0001] [--passes N]
                                           firmware update over the bus (bus-protocol.md
                                           section 13): enter update mode, then the image
                                           as broadcast firmware data, pass after pass,
                                           until every target is back (default at most 5)
    host_tool.py update <app.bin> --product P --hw H --vendor V [--passes N]
                                           the image only, for devices already waiting in
                                           update mode (silent: a broken application)
    host_tool.py selftest                  check the framing code

Options: --port /dev/cu.usbmodemXXXX (default: the first /dev/cu.usbmodem*),
--wait SECONDS (how long to listen after sending, default 2; for monitor: forever).
Device IDs are 16 hex digits as printed by "list".
"""
import glob
import os
import select
import sys
import termios
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../ddboot/tools"))
import image as ddboot_image  # noqa: E402  (shared/firmware/ddboot/tools/image.py)

# ---------------------------------------------------------------- framing

def crc16(data):
    """CRC-16/CCITT-FALSE, as on the bus."""
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return crc


def cobs_encode(data):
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


def cobs_decode(data):
    out, i = bytearray(), 0
    while i < len(data):
        code = data[i]
        i += 1
        if code == 0 or i + code - 1 > len(data):
            return None
        out += data[i:i + code - 1]
        i += code - 1
        if code != 0xFF and i < len(data):
            out.append(0)
    return bytes(out)


def crc8_atm(data):
    """CRC-8/ATM: polynomial 0x07, initial value 0, not reflected (legacy lighting frames)."""
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def legacy_frame(lights, brightness=255, fade_ms=0):
    """lights: list of (r, g, b, w), 0-15 each, index = light ID."""
    f = bytearray([len(lights) - 1])
    for r, g, b, w in lights:
        f += bytes([(r & 15) | (g & 15) << 4, (b & 15) | (w & 15) << 4])
    f += min(fade_ms, 32767).to_bytes(2, "big") + bytes([brightness])
    return bytes(f) + bytes([crc8_atm(f)])


def frame(msg):
    raw = bytes(msg) + crc16(msg).to_bytes(2, "little")
    return cobs_encode(raw) + b"\x00"


# ---------------------------------------------------------------- messages

BATCH_MESSAGE, BROADCAST, GET_DEVICE_LIST, RESCAN, GET_INFO, LEGACY_FRAME = 0x01, 0x02, 0x03, 0x04, 0x05, 0x06
BROADCAST_RESULT = 0x07
ENTER_UPDATE, FIRMWARE_DATA = 0x08, 0x09
RESULT, BATCH_DONE, DEVICE_MESSAGE, DEVICE_APPEARED = 0x81, 0x82, 0x83, 0x84
DEVICE_RESTARTED, DEVICE_MISSING, LINE_PROBLEM, CONTROLLER_INFO, DEVICE_LIST_DONE = 0x85, 0x86, 0x87, 0x88, 0x89
RESULTS = {0: "reply", 1: "no reply", 2: "sent", 3: "unknown device", 4: "busy"}
PROBLEMS = {0: "ok", 1: "DATA shorted to 24 V", 2: "DATA stuck low", 3: "line full"}
R = 0x40


def hexid(b):
    return b.hex()


def describe(m):
    t = m[0]
    if t == RESULT:
        s = f"result batch {int.from_bytes(m[1:3], 'little')} #{m[3]}: {RESULTS.get(m[4], m[4])}"
        if m[4] == 0 and len(m) > 5:
            s += f", type 0x{m[5]:02x} data {m[6:].hex(' ')}"
        return s
    if t == BATCH_DONE:
        return f"batch {int.from_bytes(m[1:3], 'little')} done"
    if t == DEVICE_MESSAGE:
        return f"device {hexid(m[1:9])}: type 0x{m[9]:02x} data {m[10:].hex(' ')}"
    if t == DEVICE_APPEARED:
        a = m[10:]
        s = f"device {hexid(m[1:9])} on line {m[9]}"
        if len(a) >= 23:
            name = a[23:].decode("utf-8", "replace")
            s += (f": protocol {a[0]}, vendor {a[9:17].hex()}, product 0x{int.from_bytes(a[17:19], 'little'):04x},"
                  f" hw {a[19]}, fw {int.from_bytes(a[20:22], 'little')}, error 0x{a[22]:02x}, \"{name}\"")
        return s
    if t == DEVICE_RESTARTED:
        return f"device {hexid(m[1:9])} restarted (outputs off)"
    if t == DEVICE_MISSING:
        return f"device {hexid(m[1:9])} missing"
    if t == LINE_PROBLEM:
        return f"line {m[1]}: {PROBLEMS.get(m[2], m[2])}"
    if t == CONTROLLER_INFO:
        s = (f"controller: protocol {m[1]}, vendor {m[2:10].hex()}, product 0x{int.from_bytes(m[10:12], 'little'):04x},"
             f" hw {m[12]}, fw {int.from_bytes(m[13:15], 'little')}, {m[15]} lines")
        if len(m) >= 20:
            s += (f"; since start: {int.from_bytes(m[16:18], 'little')} messages dropped,"
                  f" {int.from_bytes(m[18:20], 'little')} USB send stalls")
        return s
    if t == DEVICE_LIST_DONE:
        return "device list done"
    return f"unknown message {m.hex(' ')}"


# ---------------------------------------------------------------- port

class Port:
    def __init__(self, path):
        self.fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        attrs = termios.tcgetattr(self.fd)
        attrs[0] = 0                                     # iflag: raw
        attrs[1] = 0                                     # oflag: raw
        attrs[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        attrs[3] = 0                                     # lflag: no echo, no canonical mode
        attrs[4] = attrs[5] = termios.B115200            # ignored by CDC
        termios.tcsetattr(self.fd, termios.TCSANOW, attrs)
        termios.tcflush(self.fd, termios.TCIOFLUSH)
        self.buf = bytearray()

    def send(self, msg):
        data = frame(msg)
        while data:
            select.select([], [self.fd], [], 1)
            n = os.write(self.fd, data)
            data = data[n:]

    def messages(self, seconds):
        """Yields decoded messages for the given time."""
        end = time.time() + seconds
        while True:
            left = end - time.time()
            if left <= 0:
                return
            r, _, _ = select.select([self.fd], [], [], left)
            if not r:
                continue
            try:
                self.buf += os.read(self.fd, 4096)
            except BlockingIOError:
                continue
            while 0 in self.buf:
                i = self.buf.index(0)
                chunk, self.buf = bytes(self.buf[:i]), self.buf[i + 1:]
                raw = cobs_decode(chunk) if chunk else None
                if not raw or len(raw) < 3 or crc16(raw[:-2]) != int.from_bytes(raw[-2:], "little"):
                    print(f"(bad frame: {chunk.hex(' ')})")
                    continue
                yield raw[:-2]


def default_port():
    ports = sorted(glob.glob("/dev/cu.usbmodem*"))
    if not ports:
        sys.exit("no /dev/cu.usbmodem* port: is the controller plugged in?")
    return ports[0]


# ---------------------------------------------------------------- commands

def device_list(port, seconds):
    port.send([GET_DEVICE_LIST])
    devices = []
    for m in port.messages(seconds):
        print(describe(m))
        if m[0] == DEVICE_APPEARED:
            devices.append(bytes(m[1:9]))
        if m[0] == DEVICE_LIST_DONE:
            break
    return devices


def batch(port, targets, mtype, data, wait):
    batch_id = int(time.time() * 1000) & 0xFFFF
    for i, dev in enumerate(targets):
        last = 1 if i == len(targets) - 1 else 0
        port.send(bytes([BATCH_MESSAGE]) + batch_id.to_bytes(2, "little") + bytes([i, last]) + dev
                  + bytes([mtype]) + data)
    for m in port.messages(wait):
        print(describe(m))
        if m[0] == BATCH_DONE and int.from_bytes(m[1:3], "little") == batch_id:
            break


def adverts(port, seconds):
    """Device list as {device ID: advertisement data (protocol version onwards)}."""
    port.send([GET_DEVICE_LIST])
    found = {}
    for m in port.messages(seconds):
        if m[0] == DEVICE_APPEARED:
            found[bytes(m[1:9])] = bytes(m[10:])
        if m[0] == DEVICE_LIST_DONE:
            break
    return found


def advert_identity(a):
    """(vendor ID, product ID, hardware version, firmware version) from an advertisement."""
    return a[9:17], int.from_bytes(a[17:19], "little"), a[19], int.from_bytes(a[20:22], "little")


def update(port, path, spec, opts):
    """Firmware update (bus-protocol.md section 13)."""
    img, chunks, crc = ddboot_image.update_image(open(path, "rb").read())
    passes = int(opts.get("passes", 5))
    targets = {}
    if spec is None:  # devices already in update mode: identity from the options
        vendor = bytes.fromhex(opts["vendor"])
        product, hw = int(opts["product"], 0), int(opts["hw"], 0)
    else:
        known = adverts(port, 2)
        if spec == "all":
            if "product" not in opts:
                sys.exit("update all: give --product (the image does not say which product it is for)")
            want = int(opts["product"], 0)
            targets = {d: a for d, a in known.items() if advert_identity(a)[1] == want}
        else:
            d = bytes.fromhex(spec)
            if d not in known:
                sys.exit(f"device {spec} is not in the device list")
            targets = {d: known[d]}
        if not targets:
            sys.exit("no matching device")
        ids = {advert_identity(a)[:3] for a in targets.values()}
        if len(ids) > 1:
            sys.exit("the targets differ in vendor ID or hardware version: update them separately")
        vendor, product, hw = ids.pop()
    ident = bytes(vendor) + product.to_bytes(2, "little") + bytes([hw])
    print(f"image {path}: {len(img)} bytes, {chunks} chunks, CRC-32 {crc:08x}; product 0x{product:04x} hw {hw}, "
          f"vendor {bytes(vendor).hex()}")
    for d, a in targets.items():
        print(f"  target {d.hex()}: firmware {advert_identity(a)[3]}")

    # Messages already waiting (an earlier restart, for example) must not count as "back".
    for _ in port.messages(0.3):
        pass

    # Enter update mode: one device with R (its reply confirms it), several by broadcast.
    if len(targets) == 1:
        (d,) = targets
        for attempt in range(6):  # a device that has just restarted needs a few seconds for its address
            batch_id = 0xE000 + attempt
            port.send(bytes([BATCH_MESSAGE]) + batch_id.to_bytes(2, "little") + bytes([0, 1]) + d
                      + bytes([ENTER_UPDATE | R]) + ident)
            res = None
            for m in port.messages(2):
                if m[0] == RESULT and int.from_bytes(m[1:3], "little") == batch_id:
                    res = m[4]
                if m[0] == BATCH_DONE and int.from_bytes(m[1:3], "little") == batch_id:
                    break
            if res == 0:
                print("  enter update mode: confirmed")
                break
            print(f"  enter update mode: {RESULTS.get(res, res)}, trying again")
            time.sleep(1.0)
        else:
            sys.exit(f"{d.hex()} does not answer: not in update mode, nothing sent "
                     "(if it is already waiting in update mode, use the image-only form)")
    elif targets:
        port.send(bytes([BROADCAST, ENTER_UPDATE]) + ident)
    time.sleep(1.0)  # the bootloaders start

    # A device in its bootloader is silent: one that still answers has not restarted yet.
    if len(targets) == 1:
        for check in range(10):
            batch_id = 0xE100 + check
            port.send(bytes([BATCH_MESSAGE]) + batch_id.to_bytes(2, "little") + bytes([0, 1]) + d
                      + bytes([0x00 | R]))
            res = None
            for m in port.messages(1.5):
                if m[0] == RESULT and int.from_bytes(m[1:3], "little") == batch_id:
                    res = m[4]
                if m[0] == BATCH_DONE and int.from_bytes(m[1:3], "little") == batch_id:
                    break
            if res != 0:
                print("  silent: in its bootloader")
                break
            print(f"  still answers in its application ({check + 1} s after the confirmation), waiting")
            time.sleep(1.0)
        else:
            sys.exit(f"{d.hex()} confirmed update mode but stayed in its application")

    back = {}
    def note(m):
        if m[0] in (DEVICE_RESTARTED, DEVICE_APPEARED) and bytes(m[1:9]) in targets:
            d = bytes(m[1:9])
            if m[0] == DEVICE_APPEARED and len(m) >= 10 + 22 and d not in back:
                back[d] = advert_identity(m[10:])[3]
                print(f"\n  {d.hex()} is back with firmware {back[d]}")

    base = 0xA000

    def send_chunk(n):
        port.send(bytes([BROADCAST_RESULT]) + (base + n).to_bytes(2, "little") + bytes([FIRMWARE_DATA])
                  + ddboot_image.firmware_data(vendor, product, hw, img, chunks, crc, n))

    for p in range(1, passes + 1):
        t0, sent, inflight, n, shown = time.time(), 0, set(), 0, -1
        # The first frame of a new image makes the devices erase their application
        # area, during which they cannot receive (about 55 ms on the PY32F002B):
        # send it alone and leave them that time.
        send_chunk(0)
        for m in port.messages(1.0):
            note(m)
            if m[0] == RESULT and int.from_bytes(m[1:3], "little") == base:
                break
        time.sleep(0.1)
        sent, n = 1, 1
        while n < chunks or inflight:
            if targets and len(back) == len(targets) and not inflight:
                break  # everyone is back: the rest of the pass is not needed
            while n < chunks and len(inflight) < 2 and not (targets and len(back) == len(targets)):
                send_chunk(n)
                inflight.add(n)
                n += 1
            for m in port.messages(0.2):
                note(m)
                if m[0] == RESULT and int.from_bytes(m[1:3], "little") - base in inflight:
                    k = int.from_bytes(m[1:3], "little") - base
                    inflight.discard(k)
                    if m[4] == 4:  # busy: again later in this pass
                        n = min(n, k)
                    else:
                        sent += 1
                    break
            if sent % 20 == 0 and sent != shown:
                shown = sent
                print(f"\r  pass {p}: {sent}/{chunks} frames, {time.time() - t0:.0f} s", end="", flush=True)
        print(f"\r  pass {p}: {sent} frames in {time.time() - t0:.1f} s", flush=True)
        for m in port.messages(4.0):  # finished devices restart and advertise after 0.5-3 s
            note(m)
        if targets and len(back) == len(targets):
            break
    if not targets:
        print(f"sent {p} passes; devices that were waiting should be back now (host_tool.py list)")
        return
    missing = [d.hex() for d in targets if d not in back]
    if missing:
        sys.exit(f"not back after {p} passes: {' '.join(missing)} (still in update mode: send the image again)")
    print(f"all {len(targets)} back after {p} pass(es)")


def selftest():
    assert crc16(b"123456789") == 0x29B1
    assert crc8_atm(b"123456789") == 0xF4
    import random
    for n in list(range(0, 600)) + [254, 255, 256, 508, 509]:
        data = bytes(random.choice([0, random.randrange(256)]) for _ in range(n))
        enc = cobs_encode(data)
        assert 0 not in enc and cobs_decode(enc) == data, n
    print("selftest ok")


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    opts = {}
    i = 0
    while i < len(argv):
        if argv[i].startswith("--"):
            key = argv[i][2:]
            if key in ("port", "wait", "product", "hw", "vendor", "passes"):
                opts[key] = argv[i + 1]
                args.remove(argv[i + 1])
                i += 1
            else:
                opts[key] = True
        i += 1
    if not args:
        sys.exit(__doc__)
    cmd = args[0]
    if cmd == "selftest":
        return selftest()
    wait = float(opts.get("wait", 2))
    port = Port(opts.get("port") or default_port())

    def targets(spec):
        if spec == "all":
            return device_list(port, wait)
        return [bytes.fromhex(spec)]

    if cmd == "update":
        if len(args) < 2:
            sys.exit(__doc__)
        return update(port, args[1], args[2] if len(args) > 2 else None, opts)
    if cmd == "info":
        port.send([GET_INFO])
        for m in port.messages(wait):
            print(describe(m))
            if m[0] == CONTROLLER_INFO:
                break
    elif cmd == "list":
        device_list(port, wait)
    elif cmd == "monitor":
        for m in port.messages(float(opts["wait"]) if "wait" in opts else float("inf")):
            print(time.strftime("%H:%M:%S"), describe(m))
    elif cmd == "watch":
        every = float(opts.get("every", 2))
        total = float(opts["wait"]) if "wait" in opts else float("inf")
        devices = device_list(port, 2)
        end = time.time() + total
        batch_id = 1
        while time.time() < end:
            for i, dev in enumerate(devices): # one batch: get status with R to every device
                port.send(bytes([BATCH_MESSAGE]) + batch_id.to_bytes(2, "little")
                          + bytes([i, 1 if i == len(devices) - 1 else 0]) + dev + bytes([0x00 | R]))
            batch_id = (batch_id + 1) & 0xFFFF
            for m in port.messages(min(every, max(0.0, end - time.time()))):
                print(time.strftime("%H:%M:%S"), describe(m), flush=True)
    elif cmd == "rescan":
        port.send([RESCAN])
        for m in port.messages(wait):
            print(describe(m))
    elif cmd == "broadcast":
        port.send(bytes([BROADCAST, int(args[1], 0)]) + bytes.fromhex(args[2] if len(args) > 2 else ""))
    elif cmd == "status":
        batch(port, targets(args[1]), 0x00 | R, b"", wait)
    elif cmd == "light":
        mix = int(args[3], 0) if len(args) > 3 else 128
        fade = int(args[4], 0) if len(args) > 4 else 0
        batch(port, targets(args[1]), 0x80 | R, bytes([int(args[2], 0), mix, fade]), wait)
    elif cmd == "relative":
        mix = int(args[3], 0) if len(args) > 3 else 128
        fade = int(args[4], 0) if len(args) > 4 else 0
        batch(port, targets(args[1]), 0x82 | R, bytes([int(args[2], 0), mix, fade]), wait)
    elif cmd == "channels":
        fade = int(args[4], 0) if len(args) > 4 else 0
        batch(port, targets(args[1]), 0x81 | R, bytes([int(args[2], 0), int(args[3], 0), fade]), wait)
    elif cmd == "legacy":
        line, light = int(args[1]) - 1, int(args[2])
        r, g, b, w = (int(x, 0) for x in args[3:7])
        brightness = int(args[7], 0) if len(args) > 7 else 255
        fade = int(args[8], 0) if len(args) > 8 else 0
        lights = [(0, 0, 0, 0)] * light + [(r, g, b, w)]
        f = legacy_frame(lights, brightness, fade)
        batch_id = 0xF000 | (int(time.time()) & 0x0FFF)
        print(f"frame: {f.hex(' ')}")
        port.send(bytes([LEGACY_FRAME]) + batch_id.to_bytes(2, "little") + bytes([line]) + f)
        for m in port.messages(wait):
            print(describe(m))
            if m[0] == BATCH_DONE and int.from_bytes(m[1:3], "little") == batch_id:
                break
    elif cmd == "send":
        mtype = int(args[2], 0) | (R if opts.get("r") else 0)
        data = bytes.fromhex(args[3]) if len(args) > 3 else b""
        batch(port, targets(args[1]), mtype, data, wait)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
