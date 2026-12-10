# Licenses

Copyright © 2025–2026 Peter Isza

ROCKS is open source hardware. Each part of the repository is licensed as follows.

| What | Licence |
| --- | --- |
| Hardware designs: schematics, boards, production files, enclosures and labels in `devices/`, `shared/kicad/` and `shared/junction-box-enclosures/` | [CERN-OHL-S-2.0](LICENSES/CERN-OHL-S-2.0.txt) |
| Firmware and software: `devices/*/firmware/`, `shared/firmware/`, `shared/home-assistant/`, `simulations/`, `tools/` and the simulation scripts | [GPL-3.0-or-later](LICENSES/GPL-3.0-or-later.txt) |
| Documentation: README and other Markdown files, `bus-protocol.md`, simulation reports, charts and images | [CC-BY-SA-4.0](LICENSES/CC-BY-SA-4.0.txt) |

## Exceptions

- `devices/wall-panel/enclosure/` is derived from an earlier enclosure released
  under CERN-OHL-P-2.0 and stays under that licence. See the
  [licence text](devices/wall-panel/enclosure/LICENSE-CERN-OHL-P-2.0.txt) there.
- `shared/ch32fun` is a Git submodule with its own licence.
- `devices/24V-ac-valve-driver/firmware/lib/HAL/` is the Puya PY32F0xx HAL
  (© Puya Semiconductor and STMicroelectronics, BSD-3-Clause), and
  `devices/24V-ac-valve-driver/firmware/lib/CMSIS/` is Arm CMSIS (Apache-2.0).
  Both keep the licence notices in their files.

## Future terms

The bus interface circuit and the bus library (`shared/firmware/ddbus`) may be
offered under more permissive terms later, to make compatible devices easier
to build.
