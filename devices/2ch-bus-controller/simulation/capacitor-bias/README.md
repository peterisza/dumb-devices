# Capacitor DC-bias sensitivity

The 2-channel prototype’s fitted Murata GRM21BR61H106KE43 (LCSC C440198) is a 10 µF, 50 V X5R capacitor. Murata’s 25 °C curve gives about 6.5 µF at 5 V, 1.35 µF at 24 V, 1.22 µF at 26 V and 0.69 µF at 50 V. The test applied that curve to the protected 24 V rail, regulator input and regulator output capacitors on each bus line. [Murata product data sheet, p. 3](https://media.ret.hu/datasheet/GRM21BR61H106KE43.pdf#page=3)

| Simulated event | Protected 24 V capacitor, peak magnitude with C(V) |
| --- | ---: |
| +500 V/2 Ω differential supply surge, nominal TVS curve | 45.80 V |
| +500 V/2 Ω differential supply surge, high-clamp sensitivity | 55.04 V |
| −500 V/2 Ω differential supply surge | 34.48–36.74 V |
| Cold connection to 26 V through 1 m of cable, 0 V contact first | 37.77 V |

The high-clamp case exceeds the fitted capacitor’s 50 V rating. Other results in the table are below that capacitor rating. For the 26 V connection, the simulated 5 V regulator output reached 4.75 V after about 4.06 ms with the voltage-dependent model, versus about 1.80 ms with the source deck’s constant effective capacitances. These single-event simulations use estimated TVS characteristics and omit layout parasitics, temperature effects and connector bounce.

[Results for all 2 lines](results.csv) include the original source deck capacitances, voltage-dependent charge calculated from the Murata curve and a fixed 0.8 µF comparison for the protected-rail and regulator input capacitors. The original ESR and ESL remain in all cases. The charge curve uses a piecewise-linear approximation, with the final slope extended past 50 V so the model can report overvoltage. The nonlinear hot-plug case uses Gear integration with relative tolerance 0.003 and absolute current tolerance 10 nA. The hot-plug decks run to 30.1 ms to capture the regulator rise. Reported pulse current and I²t are stress estimates under these fixture assumptions.

The [source decks](source-decks.zip) contain the exported schematic-derived circuits, stimulus fixtures and component models. To reproduce the results from the repository root with ngspice and Python 3 with NumPy installed:

```sh
scratch=$(mktemp -d)
unzip -q devices/2ch-bus-controller/simulation/capacitor-bias/source-decks.zip -d "$scratch"
python3 shared/simulation/bus-controller/auxiliary/capacitor_bias.py \
  --out "$scratch/capacitor-bias" "$scratch"/*.cir
```

The CSV records the SHA-256 digest of each input deck. The archived results use ngspice 47.

The [power diode hot-plug results](power-diode-hotplug.csv) probe the fitted ES2JW model separately from the fuse. With Murata C(V) and a 5 ns maximum timestep, the modeled diode peak is 52.57 A with a 2.10 µs half-maximum width. The data sheet specifies 50 A for an 8.3 ms half-sine. Short-pulse survival remains unverified. [ES2JW specifications](https://www.lcsc.com/product-detail/C18199156.html)
