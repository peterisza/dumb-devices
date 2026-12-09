# Shared tools

Keep device-specific Fabrication Toolkit settings and the generated `production/` files with each device.

## JLCPCB placement rotations

The [rotation table](jlcpcb-rotations.csv) stores preview corrections for exact LCSC part numbers and BOM footprint names. Its two angle columns are the offset observed in the Fabrication Toolkit export and the additional turn needed in the preview. Both use JLCPCB's CPL convention, with positive degrees turning counterclockwise. The entries apply to top-side placements.

Fabrication Toolkit applies corrections stored in a board's `FT Rotation Offset` fields when it exports `production/positions.csv`. For a board without those fields, run this command after exporting and upload the resulting CSV as the CPL.

```sh
python3 tools/apply-jlcpcb-rotations.py \
  devices/2ch-bus-controller/2ch-bus-controller.kicad_pcb \
  /tmp/2ch-bus-controller-positions.csv
```

On macOS, pass `--kicad-cli /Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli` if `kicad-cli` is outside your PATH. The script checks the exported rotation against the board's raw angle and the recorded toolkit offset before applying each match. It also accepts a match that is already at the corrected angle.
