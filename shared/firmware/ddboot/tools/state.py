#!/usr/bin/env python3
"""Reads the bootloader's state over SWD without halting it (pyOCD, LinkE in DAP mode).

    state.py <boot.elf>

The addresses come from the ELF (arm-none-eabi-nm); the field offsets follow
struct Rx in src/py32f002b.cpp and ddboot::Loader in include/ddboot/loader.h
(8 slots, 176 pages). Only meaningful while the bootloader runs: in the
application the same RAM holds other data.
"""
import re
import struct
import subprocess
import sys


def symbol(elf, name):
    out = subprocess.run(["arm-none-eabi-nm", elf], capture_output=True, text=True, check=True).stdout
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[2] == name:
            return int(parts[0], 16)
    sys.exit(f"{name} not in {elf}")


def read(addr, n):
    out = subprocess.run(["pyocd", "cmd", "-t", "py32f002bx5", "-O", "connect_mode=attach",
                          "-c", f"read8 0x{addr:08x} {n}"], capture_output=True, text=True).stdout
    b = bytearray()
    for line in out.splitlines():
        m = re.match(r"\s*[0-9a-fA-F]{8}:\s+((?:[0-9a-fA-F]{2}\s+)+)", line)
        if m:
            b += bytes(int(x, 16) for x in m.group(1).split()[:16])
    if len(b) < n:
        sys.exit("could not read the target (is the LinkE in DAP mode and the board powered?)")
    return bytes(b[:n])


def main(elf):
    rx = read(symbol(elf, "g_rx"), 248)
    wraps, ok, bad, drop, ign, acc, fe, ore, lng, polls, emax, pmax, ne, npg = struct.unpack_from(
        "<IHHHHHHHHIIIHH", rx, 140)
    print(f"up {wraps * 0.699:.0f} s; frames: {ok} ok, {bad} too long, {drop} dropped; "
          f"loader: {acc} accepted, {ign} ignored")
    print(f"receive errors: framing {fe}, overrun {ore}; flash: {ne} erases (longest {emax / 24000:.2f} ms), "
          f"{npg} page writes, {polls} polls while busy")
    L = read(symbol(elf, "g_loader"), 44)
    intact, started, length, crc, left = struct.unpack_from("<BBHIH", L, 8)
    written = L[19:41]
    missing = [p for p in range((length + 3) // 4) if not (written[p >> 3] >> (p & 7)) & 1] if started else []
    print(f"image: intact {intact}, collecting {started}, {length} chunks, CRC-32 {crc:08x}, "
          f"{left} pages to go {missing if missing else ''}")
    n = rx[180]
    for k in range(max(0, n - 8), n):
        e = rx[181 + (k & 7) * 8:189 + (k & 7) * 8]
        print(f"  frame with an error: {e[0]} bytes, first error at byte {e[1]}, starts {e[2:].hex(' ')}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
