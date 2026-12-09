# Data line (DATA) emission: every bus device, 30 Nov 2026

Simulation only (ngspice 45.2, the device's own simulation harness and schematic); not a measurement and not a CE assessment.

## Bench (`scripts/emc_data.py`)

- **EUT:** one device built from its schematic, outputs idle, transmitting a continuous 0x55 stream. At 10 kbaud this makes DATA alternate every bit, the most edges per second. The transmit pins are driven as the firmware does: TX_INV high and TX_OFF released while sending.
- **EUT grounding:** the board floats; its 0 V has 20 pF (also run with 100 pF) to the reference plane.
- **Cable:** 1 m of 3 x 1.5 mm2 between EUT and AE. Each wire has 5 pF/m to the plane; DATA to 0 V is 100 pF/m.
- **AE (rest of the system):**
  - Bus supply whose 0 V is tied to the plane through 150 ohm, the common-mode impedance the limits assume.
  - The bus controller pull-up at transistor level (BCP53 / MMBT5401 current source, 1 nF + 220 ohm slope limiter).
  - The rest of the bus as 10 m (also 100 m) of DATA capacitance and 30 node receivers.
  - For the bus controller as EUT the AE pull-up is left out, because the controller has its own.
- **Probe:** at the AE end of the 1 m cable.
  - Common-mode current: sum of the three wire currents (current probe).
  - Common-mode voltage: mean of the three wire potentials against the plane (capacitive voltage probe).
- **Receiver:** CISPR 16 band B emulation (`scripts/receiver.py`). Self-test: 0.316 uVs impulses at 100 Hz read 66.5 dBuV QP (standard: 66 +/-1.5 dB).
- **Limits:** EN 55032 Table A.12 class B, asymmetric mode.
  - Voltage: 84-74 dBuV QP, 74-64 AV.
  - Current: 40-30 dBuA QP, 30-20 AV.
  - Under the CISPR 32 Annex C method both apply. The exact rules for our unbalanced 3-wire port are not settled.
- **Traffic:** continuous (100 % bus load), one 20-byte frame (20 ms) every 100 ms (20 % load), one every second (2 % load).

## Results (worst of the three bus/stray cases; margin in dB, negative = over the limit)

| Device | Edges (fall / rise) | Continuous QP | Continuous AV | 20 % load QP | 20 % load AV | 2 % load AV | Common-mode current, worst |
|---|---|---|---|---|---|---|---|
| Bus controller | 0.90 / 0.98 V/us | 5.9 | **-2.5** | 7.4 | 11.8 | 31.8 | 48 |
| Touch panel base | 0.91 / 0.99 | 6.0 | **-2.5** | 7.1 | 12.2 | 32.2 | 44 |
| 8 W LED driver | 0.91 / 0.99 | 6.0 | **-2.5** | 7.1 | 12.2 | 32.2 | 48 |
| 18 W LED driver | 0.91 / 0.99 | 6.0 | **-2.5** | 7.1 | 12.2 | 32.2 | 48 |
| Heating valve controller | 0.91 / 0.99 | 5.7 | **-2.7** | 7.1 | 12.1 | 32.1 | 48 |
| 0 V contact relay | 0.91 / 0.99 | 6.0 | **-2.5** | 7.1 | 12.2 | 32.2 | 43 |
| Presence sensor base | 0.95 / 0.99 | 5.4 | **-3.0** | 7.1 | 11.0 | 31.0 | 42 |
| 4-channel contact input | 0.91 / 0.99 | 6.0 | **-2.5** | 7.1 | 12.2 | 32.2 | 44 |
| Irrigation valve driver (old design) | 2.13 / 0.99 | **-14.1** | **-19.4** | **-12.3** | **-5.4** | 14.6 | 32 |
| What-if: Miller 470 pF, controller slope 1.5 nF | 0.66 / 0.67 | 7.9 | 1.4 | 9.7 | 15.4 | 35.4 | 49 |
| What-if: Miller 680 pF, controller slope 2.2 nF | 0.46 / 0.46 | 9.0 | 2.4 | 10.6 | 16.4 | 36.4 | 51 |

The table uses the bus 10 m / 20 pF case; 100 m and 100 pF differ by at most 1 dB on the voltage. Full rows: `summary.csv`.

![common-mode voltage](data-line-vcm.png)

## Bus load limit (decided 30 Nov 2026)

The average reading follows the bus utilisation. Margin to the class B average limit against bus load (20-byte 0x55 frames, worst pattern). The waveforms were reanalysed at 0.5 us resolution: the presence sensor matches its full-resolution result, while the other boards read up to 1.3 dB optimistic, and that offset is applied below.

| Bus load | Presence sensor base (worst board) | Other boards |
|---|---|---|
| 100 % | -3.0 dB | -1.9 to -2.6 dB |
| 80 % | -1.0 dB | -1.1 to 0.0 dB |
| 70 % | +0.1 dB | +0.6 to +1.2 dB |
| 60 % | +1.5 dB | +2.0 to +2.5 dB |
| 50 % | +3.0 dB | +3.5 to +4.1 dB |

Quasi-peak stays 5.4-7.5 dB under its limit at every load. Rule adopted in `bus-protocol.md` (section 9, "Load limit"): the bus is busy for at most 60 % of any 160 ms (the band B averaging time); the controller paces its own frames (commands, polls, firmware update) to keep it there. Replies are not delayed. Real data has fewer edges than the 0x55 pattern, which adds margin.

## Reading

- **The common-mode voltage is the binding criterion; the current has 42 dB of margin or more.**
  - Only DATA of the three wires moves, by about 21 V, so the cable's mean potential moves by about 7 V.
  - That is a property of the unbalanced bus, the same for every board with the standard transmitter (HL2310A, 330 pF Miller capacitor, 1 V/us) and the controller's 1 V/us rise limiter.
  - A common-mode choke at a node would not change it.
- **Quasi-peak passes** with 5-7 dB everywhere.
- **Average fails** by 2-3 dB only with 100 % bus load. At 20 % load it passes with 11-12 dB. The average detector follows the bus utilisation, so about 50 % load already passes.
- **Irrigation driver (old design):** it has no Miller-controlled fall (2.1 V/us) and fails by 14 dB. Its transmitter should become the standard one in the redesign.
- **Slower edges** help less than the traffic does: going from 1 to 0.66 V/us gains about 4 dB on average and 2 dB on quasi-peak. They also cost timing margin, which the bus timing simulator would have to confirm.

## Not covered

- Radiated emission.
- The exact CISPR 32 Annex C procedure for this port (probe positions, any voltage-limit relaxation when the current is far below its limit).
- Real traffic statistics.
- The bus controller's USB side.
