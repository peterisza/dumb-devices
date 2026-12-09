# Shared firmware

Firmware code used by more than one device.

| Folder | What |
| --- | --- |
| [`ddbus/`](ddbus/) | Bus communication library for devices and the bus controller (implements [`bus-protocol.md`](../../bus-protocol.md)), with unit tests, a bus simulator and a simulation report (`make report`) |
| [`ddboot/`](ddboot/) | Receive-only bootloader for firmware updates over the bus (section 13 of the protocol), for the PY32F002B devices |
| [`ch32fun-libc/`](ch32fun-libc/) | The few C library headers ch32fun includes, so it builds with a bare RISC-V GCC such as Homebrew's `riscv64-elf-gcc` (pass `NEWLIB=` this folder) |

Third-party firmware libraries stay in their own folders under `shared/` (for example `shared/ch32fun`).
