# 4-channel contact input manufacturing files

## PCB assembly

The BOM and placement file include the optional U1 temperature and humidity
sensor. Deselect U1 during parts selection for the contact-input-only build.
Firmware is pending.

## Enclosure and label

`enclosure-3d-print.stl` is oriented rear-face-down for FDM printing. Use
flame-retardant polycarbonate (PC-FR) rated UL 94 V-0 at 1.5 mm and a heat
deflection temperature of at least 100 °C at 0.45 MPa. Check clip flex,
board fit, screwdriver access and wire insertion on a physical sample
before ordering a batch. Fit has been checked in CAD.

Print `enclosure-label.svg` at 100% scale (29 × 23 mm) on thin matte stock.
Check it on paper first. Apply the label with the pin marks facing the wire
entries. Keep the rear-right vent clear when U1 is fitted.
