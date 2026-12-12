# Lab measurements on representative boards

These points let a lab record what happens inside an assembled design during qualification, compare the traces with simulations and repeat the measurements after a design change. Select representative samples of each hardware, firmware and component combination. Retain the exact source revision and measurements with the type-test record.

Production still uses assembly inspection, the flasher and functional checks. A successful flash cannot establish the voltage at a floating reference during a surge or the ability of a fuse to clear a fault. Keep destructive faults, overloads and immunity tests on designated lab samples. Do not return stressed samples to saleable stock.

## Find the measurement

Each board guide pairs the new windows with existing connector pins, capacitor pads and shunt terminals. Select the probe reference in that guide. The SVGs show the face looking directly at it, with the same edge up on both views. The CSVs use **KiCad coordinates from the top**, in mm. The group column identifies related readings. TP numbers are local map identifiers. They add no footprint, component, paste aperture or assembly operation.

| Board | New windows | Main observations |
| --- | ---: | --- |
| [8 W LED driver](8W-led-driver/lab/README.md) | 6 back | Both sides of F3, shunt return, clamp and LED switching |
| [18 W LED driver](18W-led-driver/lab/README.md) | 6 back | OUT to RTN, IN to RTN, RTN to GND, UVLO and both loads |
| [Heating valve controller](24V-heating-valve-controller/lab/README.md) | 6 back | Three eFuse differentials, switching and winding transients |
| [AC valve driver](24V-ac-valve-driver/lab/README.md) | 6 back | Input switch, bridge supply, shared current sense and four floating outputs |
| [Contact relay](0V-contact-driver/lab/README.md) | 6 back | Fused supply, logic, DATA and both isolated contacts |
| [Contact input](4ch-contact-input/lab/README.md) | 7 back, 2 front | Supply, receive path, scan timing, divider and contact inputs |
| [Two-line controller](2ch-bus-controller/lab/README.md) | 14 back | Supply clamp and DATA pull-up on each line, USB VBUS and protected 5 V |
| [Four-line controller](4ch-bus-controller/lab/README.md) | 24 back | All four lines, cross-line faults and both sides of the USB resettable fuse |
| [Radar sensor](radar-presence-sensor/lab/README.md) | 4 back | Supply during radar activity, module signals and light sensor |
| [Wall panel base](wall-panel/lab/README.md) | 6 back | Bus, regulator headroom, rail stability and touch operation |
| [Passive touch front](wall-panel/front/lab/README.md) | Existing sockets | All 16 electrodes. The bonded face stays clear |

## Record a type test

1. **Define the decision first.** Record the requirement, applicable standard and edition, circuit node and reference, numeric limits or required safe state, allowed transients, recovery criterion and measurement uncertainty. Identify the sample, firmware, fitted fuses and TVS, supply model, current limit, output capacitance, cable, load, temperature and enclosure. Keep measured, simulated and assumed quantities separate.
2. **Check the setup unpowered.** Confirm the board matches its map, verify contact and return identity and check for alternate paths through USB, instruments, loads and programmers. Use short high-impedance probes. Select [differential or isolated inputs](https://www.tek.com/en/datasheet/floating-measurements-selection-guide) rated for the differential and common-mode transients. Keep protective earth intact. A shared scope ground can bypass isolation, a shunt or reverse protection.
3. **Use the terminals for power and current.** The 0.50 mm openings are voltage pickups. Do not inject a surge or load through them. Use a fixture or fine insulated leads on a lab sample before closing the case. Record probe loading, bandwidth, sampling, timing alignment and peak polarity. Check marginal readings at the part itself. High-current copper drops can matter even within a single net.
4. **Cover normal and abnormal use.** Compare startup, power loss, brownout, reversal where applicable, switching, minimum and maximum loads, communication and recovery with the device requirements. Use the actual fault and EMC matrix for that product. For fault testing use a qualified lab, defined source characteristics, containment and independent current monitoring. Capture both the first transient and the later shutdown or retry. Assess safe failure separately from continued operation.
5. **Repeat enclosure-sensitive tests on a complete unmodified sample.** Check hot spots at maximum sustained load and ambient, fuse and terminal temperatures, insulation and accessible surfaces, immunity, emissions, sensing and cable operation as applicable. Temporary probe wires or an open cover can alter the result. Attach waveforms, temperatures, photographs, post-test inspection and the verdict per requirement. Mark missing evidence as open.

## Layout and release checks

The circular mask openings expose copper already assigned to named nets. Some pickups use short widened trace sections or a nearby tented via. Avoid holes in the opening, high-impedance stubs, copper across an isolation boundary, antenna and touch areas, and mechanical contact with the enclosure. Use a nearby existing pad when it gives a better measurement. Keep access for the reference as well as the signal.

Run [check-lab-points.py](../tools/check-lab-points.py) from the repository root with KiCad 10's Python and the pcbnew module. Pass `--draw` to regenerate the SVG maps. The tool refills in memory and checks round mask geometry, net copper, outline and drills. The common 0.50 mm diameter suits fine probes on these compact boards. It is a project choice for lab work. Use the actual coordinates and pitch for any fixture. The minimum nominal radial copper overlap of 0.075 mm is a project screen. Check registration capability with the fabricator. Inspect the exported mask, legend, paste and drill files separately.

### Current prototype checks

KiCad 10.0.3 comparison of the eleven layouts before and after adding access found no new ERC or DRC findings and no unrouted connections. All 87 new apertures were checked against the plotted mask. The smallest nominal copper margin is 0.075 mm. The probe windows add no components. Two contact boards now have square wire-entry corners. The heating controller adds R54, R55 and C33 beside U7. Existing findings still require review before ordering.

| Board | Existing DRC errors | Existing ERC errors |
| --- | --- | ---: |
| Contact relay | None | 9 |
| AC valve driver | J1 and U8 courtyards overlap | 13 |
| Heating valve controller | Seven courtyard overlaps | 5 |
| Contact input | Via clearance at C5 | 0 |
| Radar sensor | None | 4 |
| Wall panel base | J1 and U8 courtyards overlap | 3 |

Both LED drivers, both bus controllers and the passive touch front have zero ERC and DRC errors. Retain the original warnings, including those for libraries, silk and dangling traces, for review. These checks cover the design files. Type testing on physical samples remains open.
