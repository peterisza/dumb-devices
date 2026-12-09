# Heating valve controller enclosure · routed PCB

This two-screw enclosure fits the **76.50 × 28.95 × 1.60 mm** routed PCB. Two ledges register its longer lower edge with 0.45 mm of nominal play. The top flashing overlaps the hood by 7.15 mm and has an underside drip groove. Just ahead of the flashing, the hood roof slopes down at 35° to shed water forward. The lower apron and rear sill form a narrow downward outlet across the terminal row.

![Installed enclosure and routed PCB with the hood removed](assembly.png)

## Hardware

- **Two cabinet fasteners with shanks up to Ø3 mm.** The PCB holes are Ø3.2 mm on 69.0 mm centers. The printed passages are Ø3.45 mm. The stack from under the screw head to the cabinet is about 8.1 mm with a 0.5 mm washer.
- **Two thin M3 nylon washers** under the screw heads, up to Ø6 mm outside diameter.
- **For existing M3 cabinet threads**, M3 × 10–12 mm pan-head screws give roughly 2–4 mm of projection past the stack. For sheet-metal screws, choose the length and thread for the cabinet material and available depth behind the wall. The two-screw count assumes the cabinet provides the threads.

## Print

| File | Surface on the build plate | Size in print orientation |
|---|---|---|
| `backplate.stl` | Flat cabinet-facing back | 91.8 × 47.8 × 12.0 mm |
| `hood.stl` | Smooth exterior front | 91.8 × 47.0 × 24.7 mm |

Both STLs are already oriented with their bed surfaces at Z = 0. For a first print, use PETG, a 0.4 mm nozzle, 0.20 mm layers, 4–5 perimeters, and supports off. Dry-fit the hood before installation. Two 10 mm-wide upper rails lock behind solid shoulders in the hood when it swings shut. The nominal vertical engagement is 1.3 mm. The lower detents require about 0.50 mm of modeled sidewall flex per side.

Print the [48 × 14 mm device label](label.svg) at actual size (100%). Apply it directly to the left side of the sloped roof with the title reading from the front. The terminal markings are visible on the PCB when the hood is removed.

## Mount and service

1. Position the backplate flat against the cabinet, with the roof flashing above the board and the cable outlet below. Align the two cabinet fixing points on 69.0 mm centers.
2. Place the PCB against the two standoffs from the front. The lower guides catch the edge while you line up the screw holes. Fit the nylon washers and fasten through the PCB and backplate into the cabinet. The rear chamfers leave space for a small sealant bead around the screw entries if sealing those passages against wall runoff.
3. Route the wires down through the outlet. Hold the hood with the bottom tipped outward about 20°. Slide the top in under the flashing to engage both rails, then swing the bottom in until the lower detents click.
4. For service, pull at both lower grips to release the bottom. Keep the top tucked under the flashing while swinging the bottom out about 20°, roughly 15 mm at the grips. Then pull the tilted hood forward to clear the rails. Allow room to swing and move the hood aside. Removing the PCB screws also releases the backplate.

## Fit

Installed size is **91.8 × 50.2 × 26.4 mm**. The hood clears the populated PCB in the seated position and through the modeled swing-and-pull path. All 19 screwdriver paths clear with the hood removed.

The cable opening narrows to **6.2 mm deep** at the sill across the **77 mm** width of the apron extension. The straight-down wire model clears the sill and apron with Ø3.2 mm input wires and Ø2.5 mm valve wires. Use the actual cable bundle for the fit check, including any bends and outer jackets.

Both print meshes are closed. Check that the hood seats at all four corners, that an outward tug at the top loads the rails, and that swinging the bottom out releases the hood. To check for splash ingress, mount the empty enclosure upright with dry paper just below the top ledge inside. Splash the roof just ahead of the flashing and near both upper corners, then inspect the paper for wetting.

`enclosure.step` uses the installed frame with +Y up, +Z toward the front, and the PCB underside at Z = 0. Run `enclosure.py` with CadQuery 2.7 to regenerate the assembly and print STLs.
