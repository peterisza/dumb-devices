# Isolated 0–10 V output

Bus node with one galvanically isolated 0–10 V output for HVAC equipment and 24 V DC actuators. The KiCad project contains a single A4 landscape schematic. The PCB is pending. The earlier review PDF and concept SVG show previous circuit versions.

## Production design optimized for low-cost, low-volume production

The production target is a **19.2–28.8 V DC field supply**, **5 mA output at 10 V** (a 2 kΩ passive load), and **±100 mV settled output accuracy** with a common firmware scale and no per-unit calibration. The schematic uses the [passive 5 mA output stage](simulation/production-3v3/README.md#5-ma-output-stage-with-passive-protection). The simulation study records the 2 kΩ design screen and the earlier 10 kΩ circuit results. Verify the final accuracy, loop margin, fault recovery and EMC performance with the production layout.

The field supply range is a compatibility target. The Belimo LM24A-SR, for example, specifies 19.2–28.8 V DC. The bus supply has a 26.4 V upper design limit and uses a 28 V standoff TVS. The field TVS has a 30 V standoff to cover the wider continuous supply range. [Belimo LM24A-SR datasheet](https://www.belimo.com/mam/general-documents/datasheets/es-es/belimo_LM24A-SR_datasheet_es-es.pdf#page=1)

### Connector U4

| Pin | Terminal | Use |
|---|---|---|
| 1 | 24V | Bus supply, `24V_CONN` on the schematic |
| 2 | 0V | Bus return, `GND` on the schematic |
| 3 | DATA | Bus data |
| 4, 5 | Gap | Unconnected |
| 6 | 24V_ISO | Isolated side 24 V DC input |
| 7 | 0V_ISO | Field supply return and receiver common |
| 8 | OUTPUT | 0–10 V signal referenced to pin 7 |

If the receiver does not supply 24 V and the bus supply is used for pins 6 and 7, the external connection joins the grounds and bypasses the galvanic isolation.

### Signal and power paths

- F100 feeds the Liown 5.0SMDJ30CA and port bypass. F101 protects the downstream branch. The split filter is 33 Ω, DSK110 and two 33 Ω resistors in series. It has a 100 nF, 100 V bypass on either side of the diode and a reverse clamp on `VANA_ISO`. `VANA_ISO` powers the amplifier and LR8352A-T50. The hot surge screen sets a provisional C100 target of at least 10 µF effective capacitance.
- The LR8352A-T50 supplies 5 V to the field side of the CA-IS3721CLS, the UMW SN74LVC1G3157DBVR and the Legendsemi LHR4033DFGR. The LHR4033 output supplies the switch's B1 input. The switch selects 0 V or 3.3 V with the isolated PWM.
- Two 10 kΩ / 220 nF sections filter the PWM. The LM358BAIDR drives the terminal through an ES1JW blocking diode and a single 820 Ω, 2 W pulse-rated resistor. The project includes the ES1JW land pattern with the manufacturer's recommended pad width. Feedback senses the terminal using a 21 kΩ / 10 kΩ pair, both 0.1% and 10 ppm/°C. A BAS116WS clamps negative feedback-node excursions, and the 22 kΩ input resistor limits amplifier injection. The candidate local compensation uses 47 kΩ and 220 pF.
- The output has a Liown SMBJ30CA and a 100 nF, 100 V bypass. The feedback divider discharges a passive load toward zero when the driver stops sourcing. The passive stage targets a ground short, +28.8 V backdrive and wire swaps involving one field supply. The model predicts a peak of about 13.8 V after a ground short is cleared. [Passive-stage fault and transient results](simulation/production-3v3/README.md#5-ma-output-stage-with-passive-protection)

### Firmware contract

- PA0 drives TIM1_CH1 at 24 MHz / 4096, or 5.859 kHz. The nominal gain is ×3.1 and continuous high corresponds to 10.23 V. A 10 V command uses about 4004 high ticks out of 4096.
- PA1 reads `ISO_OK`. High indicates that the isolated digital supply and return channel are operating. Reference health and output voltage are separate from that status.
- The isolator's default-low PWM selects 0 V during bus-side reset. Firmware should request zero on bus timeout.

### Protection parts pending final selection

F100 is the Hongda 1206T 3A63V candidate used elsewhere on the bus. F101 is the JDT JFC2410-0062FS 62 mA candidate. Finalize F101's land pattern and confirm fuse coordination with the allowed field source, especially when it current-limits into a shorted primary TVS. Bound the energy R100, R103 and R113 absorb before F101 clears a branch short. Confirm C100's effective capacitance and impedance at the rated bias and temperature and the short-return layout assumed by the transient study. [Hongda fuse datasheet](https://atta.szlcsc.com/upload/public/pdf/source/20250320/3E31F42E62080041DF0621930ABD2E53.pdf) · [JDT fuse datasheet](https://www.jdtfuse.com/upload/PDF/JFC2410FS.pdf) · [Earlier field-input study with unverified surge figures](simulation/production-3v3/README.md#updated-field-input-parts)

Flasher integration requires a distinguishing bus-side signature and device firmware.
