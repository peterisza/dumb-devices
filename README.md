# ROCKS

*[AI-generated README. This public repository is maintained by AI.]*

Open source hardware designs for wired home automation: bus controllers, LED
drivers, valve drivers, contact relays and inputs, a presence sensor and a touch
panel.

Design goals:

- Low-cost, low-volume production at JLCPCB.
- CE compliance (not yet assessed).
- Home Assistant integration.

The devices share a three-wire 24 V bus, which a USB bus controller connects
to a Home Assistant host such as a Raspberry Pi. Bus devices are detected
automatically, there is no need to pair. The Home Assistant integration currently
supports the 18 W and 8 W LED drivers and the contact relay. Full support for
all devices is coming soon.

> **Status: prototypes.** The designs are being evaluated and are not ready
> for use yet.

Website: [dumbdevices.hu](https://dumbdevices.hu/en/) · [Ordering guide](https://dumbdevices.hu/en/get/#make) · [Firmware uploader](https://dumbdevices.hu/en/instructions/firmware/)

## The bus

- 3-wire cable: 0 V, DATA, 24 V (SELV).
- Up to 32 devices and 400 m of cable per bus line, in any topology.
- Up to 100 W per line.
- DATA is a current-limited 24 V open-collector line at 10 kbaud. The frame
  layer is specified in [bus-protocol.md](bus-protocol.md).
- Only the central computer connects to the internet. The devices never do.

## Devices

The [lab measurement guide](devices/lab-test-points.md) links to the probe maps and type-test plans for each board.

| Device | Folder | What it does |
| --- | --- | --- |
| 2-channel bus controller | [devices/2ch-bus-controller](devices/2ch-bus-controller) | USB interface between the host and 2 independently powered bus lines. DIN rail. |
| 4-channel bus controller | [devices/4ch-bus-controller](devices/4ch-bus-controller) | USB interface between the host and 4 independently powered bus lines. DIN rail. |
| 8 W LED driver | [devices/8W-led-driver](devices/8W-led-driver) | 1 PWM channel, 24 V, 8 W. |
| 18 W dual-white LED driver | [devices/18W-led-driver](devices/18W-led-driver) | 2 PWM channels, 24 V, 18 W total. Brightness and colour temperature. |
| 2-channel contact relay | [devices/0V-contact-driver](devices/0V-contact-driver) | Isolated contacts for gates, garage doors and thermostat inputs. 80 mA maximum. |
| 4-channel contact input | [devices/4ch-contact-input](devices/4ch-contact-input) | Wall switches, push buttons and window contacts. Optional temperature and humidity sensor. |
| 8-channel heating valve driver | [devices/24V-heating-valve-controller](devices/24V-heating-valve-controller) | 24 V DC heating valves, 5 W per channel. |
| Touch panel base | [devices/wall-panel](devices/wall-panel) | Back-box base with temperature and humidity sensing, optional CO₂. |
| Touch panel front | [devices/wall-panel/front](devices/wall-panel/front) | Touch buttons and sliders behind a printed acrylic front. |
| Presence sensor | [devices/radar-presence-sensor](devices/radar-presence-sensor) | 24 GHz radar presence and ambient light. |
| Irrigation controller | [devices/24V-ac-valve-driver](devices/24V-ac-valve-driver) | 4 outputs for 24 V AC irrigation valves. Retired prototype; a new version is coming. |

Hardware versions are listed in [hardware-revisions.md](hardware-revisions.md).

## Repository layout

Each device folder contains:

| Path | Contents |
| --- | --- |
| `*.kicad_pro`, `*.kicad_sch`, `*.kicad_pcb` | KiCad project, schematic and board |
| `production/` | Files to order the assembled board: Gerber ZIP, BOM, placement and netlist |
| `enclosure/` | Enclosure source (OpenSCAD), printable STL files and the label |
| `firmware/` | Device firmware, where it is not in `shared/firmware` yet |
| `simulation/` | Fault, surge and ESD simulations with ngspice, with results and method |

Shared parts:

| Path | Contents |
| --- | --- |
| [shared/firmware](shared/firmware) | Bus library (`ddbus`) and bus bootloader (`ddboot`) |
| [shared/home-assistant](shared/home-assistant) | Home Assistant integration for the bus controller |
| [shared/kicad](shared/kicad) | KiCad libraries used by more than one board |
| [shared/junction-box-enclosures](shared/junction-box-enclosures) | Shared enclosure models |
| `shared/ch32fun` | [ch32fun](https://github.com/cnlohr/ch32fun) (Git submodule), used by the bus controller firmware |
| [simulations](simulations) | Browser-based cable simulator for the bus |
| [tools](tools) | JLCPCB placement rotation helper |

## Getting started

```sh
git clone --recursive <repository URL>
```

- **Hardware:** open the `.kicad_pro` files with KiCad 10.0.3 or newer.
- **Firmware:** the PY32F002B devices build with `arm-none-eabi-gcc`. See the
  README in each firmware folder. Firmware for the CH32X035 bus controller
  prototypes is pending hardware validation. Prebuilt firmware can be flashed
  from the browser with the [firmware uploader](https://dumbdevices.hu/en/instructions/firmware/).
- **Simulations:** device simulations need ngspice. The cable simulator needs
  Node.js: `npm install`, then `npm run dev` in its folder.

## Ordering

Step-by-step guide: [dumbdevices.hu/en/get](https://dumbdevices.hu/en/get/#make). Each part is
ordered separately:

| Part | Supplier | Files | Guide |
| --- | --- | --- | --- |
| Assembled boards | JLCPCB, 5 pcs minimum | `production/`: Gerber ZIP, `bom.csv`, `positions.csv` | [Electronics](https://dumbdevices.hu/en/instructions/electronics/) |
| Enclosures | IN3DTEC, PC-FR | For both LED drivers use `enclosure/rear-load/shell.stl` and `enclosure/rear-load/cap.stl`. For other devices see their enclosure guides. | [3D-printed enclosures](https://dumbdevices.hu/en/instructions/3d-printed-enclosures/) |
| Acrylic fronts (touch panel, presence sensor) | Wooacry | PNG from the [front plate designer](https://dumbdevices.hu/panel-designer/) | [Acrylic fronts](https://dumbdevices.hu/en/instructions/acrylic-fronts/) |
| DIN-rail enclosures (bus controllers) | Gainta D2MG, D4MG | — | [Standard enclosures](https://dumbdevices.hu/en/instructions/standard-enclosures/) |
| Firmware | WCH-LinkE adapter | — | [Firmware uploader](https://dumbdevices.hu/en/instructions/firmware/) |

## License

- **Hardware:** [CERN-OHL-S-2.0](LICENSES/CERN-OHL-S-2.0.txt), the strongly reciprocal CERN Open Hardware Licence.
- **Firmware and software:** [GPL-3.0-or-later](LICENSES/GPL-3.0-or-later.txt).
- **Documentation:** [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt).

You may make, modify and sell the devices. If you distribute a modified design, publish your modified design files under the same licence. Details and exceptions are in [LICENSE.md](LICENSE.md).
