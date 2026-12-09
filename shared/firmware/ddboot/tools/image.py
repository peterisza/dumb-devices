#!/usr/bin/env python3
"""ddboot images (bus-protocol.md section 13), PY32F002B layout.

  image.py full <boot.bin> <app.bin> <out.hex>
      Bootloader, application and image record in one Intel HEX file, for
      flashing over SWD (the bootloader starts only an application with a
      valid record).
  image.py info <app.bin>
      Size, chunks and CRC-32 of the update image.

As a library (host_tool.py): update_image(), firmware_data().
"""
import struct
import sys
import zlib

BOOT_BASE = 0x08000000
BOOT_SIZE = 0x0C00
APP_BASE = 0x08000C00
APP_SIZE = 0x5380  # 21,376 bytes
RECORD_ADDR = 0x08005F80
CHUNK = 32
PAGE = 128
RECORD_MAGIC = 0x31424444  # "DDB1"
FIRMWARE_DATA = 0x09


def update_image(app):
    """The application binary padded with 0xFF to whole chunks: (image, chunks, crc32)."""
    img = bytes(app) + b"\xff" * (-len(app) % CHUNK)
    if len(img) > APP_SIZE:
        raise ValueError(f"application is {len(app)} bytes, the area holds {APP_SIZE}")
    if len(img) < 8:
        raise ValueError("application too small")
    return img, len(img) // CHUNK, zlib.crc32(img) & 0xFFFFFFFF


def record(chunks, crc):
    r = struct.pack("<IHHII", RECORD_MAGIC, chunks, 0xFFFF, crc, crc ^ 0xFFFFFFFF)
    return r + b"\xff" * (PAGE - len(r))


def firmware_data(vendor_id, product_id, hw_version, img, chunks, crc, n):
    """Data of firmware data frame n (51 bytes): message type 0x09, broadcast."""
    return (bytes(vendor_id) + struct.pack("<HBHIH", product_id, hw_version, chunks, crc, n)
            + img[n * CHUNK:(n + 1) * CHUNK])


def ihex(segments):
    """Intel HEX text for [(address, bytes), ...]."""
    out, upper = [], None

    def rec(kind, addr16, data):
        b = bytes([len(data), addr16 >> 8, addr16 & 0xFF, kind]) + data
        out.append(":" + (b + bytes([(-sum(b)) & 0xFF])).hex().upper())

    for base, data in segments:
        for i in range(0, len(data), 16):
            a = base + i
            if a >> 16 != upper:
                upper = a >> 16
                rec(4, 0, struct.pack(">H", upper))
            rec(0, a & 0xFFFF, data[i:i + 16])
    rec(1, 0, b"")
    return "\n".join(out) + "\n"


def full_hex(boot, app):
    if len(boot) > BOOT_SIZE:
        raise ValueError(f"bootloader is {len(boot)} bytes, its area holds {BOOT_SIZE}")
    img, chunks, crc = update_image(app)
    return ihex([(BOOT_BASE, bytes(boot)), (APP_BASE, img), (RECORD_ADDR, record(chunks, crc))])


def main(argv):
    if len(argv) == 5 and argv[1] == "full":
        boot, app = open(argv[2], "rb").read(), open(argv[3], "rb").read()
        open(argv[4], "w").write(full_hex(boot, app))
        img, chunks, crc = update_image(app)
        print(f"{argv[4]}: bootloader {len(boot)} B, application {len(app)} B "
              f"({chunks} chunks, CRC-32 {crc:08x})")
    elif len(argv) == 3 and argv[1] == "info":
        app = open(argv[2], "rb").read()
        img, chunks, crc = update_image(app)
        print(f"{len(app)} bytes, {chunks} chunks of {CHUNK}, CRC-32 {crc:08x}, "
              f"one pass about {chunks * 283 / 4 / 1000:.0f} s")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
