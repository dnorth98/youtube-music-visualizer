# Neo-Retro Hi-Fi Enclosure — 32×32 LED Matrix Visualizer

Parametric OpenSCAD CAD and print-ready STLs for the **YouTube Music 32×32 LED Matrix Visualizer**, tailored for **Bambu Lab P2S (`256 × 256 × 256 mm`)** single-piece front printing with zero supports.

## Files

| File | Description | Filament colour |
| :--- | :--- | :--- |
| [config.scad](config.scad) | All hardware & case parameters (panel tolerances, tilt, USB-C offset, diffuser thickness) | — |
| [common.scad](common.scad) | Shared 2D/3D profiles, Dieter-Rams mic grille generator, tilted body helpers | — |
| [main_shell.scad](main_shell.scad) | Main `10°` tilted front enclosure (`01_main_shell.stl`) | ⬜ Matte warm off-white / light grey |
| [accent_ring.scad](accent_ring.scad) | Accent frame around the display window (`02_accent_ring.stl`) | 🟧 Matte burnt orange / terracotta |
| [pixel_grid.scad](pixel_grid.scad) | 32×32 (`6.0 mm` pitch) light baffle grid (`03_pixel_grid.stl`) | ⬛ Matte black |
| [diffuser_panel.scad](diffuser_panel.scad) | Printed diffuser sheets in `0.4 mm`, `0.6 mm`, and `0.8 mm` (`04_diffuser_*.stl`) | ⬜ Matte white PLA (or natural PETG) |
| [rear_cover.scad](rear_cover.scad) | Flush rear cover with 7 M3 standoffs, switch hold-down posts, USB-C trough, RST/BOOT pinholes (`05_rear_cover.stl`) | ⬜ Matte warm grey / off-white (match the shell) |
| [button_caps.scad](button_caps.scad) | Side A/B button caps, 2 × A + 2 × B (`06_button_caps_kit.stl`) | ⬛ Matte charcoal / dark grey |
| [mic_carrier.scad](mic_carrier.scad) | Slide-in MAX9814 carrier (`07_mic_carrier.stl`) | Any (hidden inside); charcoal to share a plate with the caps |
| [usb_support.scad](usb_support.scad) | Support column under the UGREEN USB-C adapter, 3 heights (`08_usb_support_kit.stl`) | Any (hidden inside); charcoal to share a plate with the caps |
| [assembly.scad](assembly.scad) | Full assembly + hardware mockup for clearance inspection | — |
| [section_check.scad](section_check.scad) | 2D cross-section helper used to verify fits | — |
| [export_all.ps1](export_all.ps1) | Re-generates all STLs into `enclosure/stl/` via OpenSCAD CLI | — |

---

## Bill of Materials (BOM)

- **7 × M3 × 12 mm** socket-head cap screws (rear cover standoffs → LED panel's own brass inserts)
- **4 × M3 × 8 mm** socket-head cap screws (rear cover corners; M3 × 10 also fits)
- **4 × M3 × 6 × 5 heat-set inserts** (6 mm long, 5 mm OD) for the shell's corner bosses
  - Bore: `Ø4.2 × 8.5 mm` with a lead-in chamfer. Set `use_heat_inserts = false` in `config.scad` to go back to self-tapping pilots.
- *(Optional)* **4 × Ø10 mm** thin silicone bumper pads for the recessed bottom feet
- **2 × 6×6×5 mm 2-pin tactile switches** (e.g. QTEATAK 20-pack) for the side A/B buttons
- About 30 cm of thin hookup wire (or Dupont jumper leads) to connect them to the Interstate 75 W header
- **No glue anywhere.** Every part is held by the screws, the clamped display stack, or the rear cover.

## Side A/B Buttons

- Two printed caps slide through the **right side wall as seen from the front** (the same side as the Interstate 75 W), upper area: **A** above, **B** below.
- Each presses a 6×6 mm tactile switch that sits in a cradle molded onto the inside of the wall.
- When the cover closes, a post on the rear cover drops into each cradle and stops 0.3 mm above the switch, so it can't lift out.
- **Wiring:** one switch leg goes to `GND` on the header. The other goes to `A1`/GP27 for A, or `A2`/GP28 for B.
- **Firmware:** reads them with internal pull-ups. See [firmware/README.md](../firmware/README.md).
- **Different switch?** If your switch's height differs from 4.0 mm body + 1.1 mm plunger, change `sw_body_h` / `sw_plunger_h` in `config.scad` and re-export.
- `RST` and `BOOT` stay as paperclip pinholes in the rear cover.

## How the Front Is Held Together (glue-free)

- The **orange accent frame** goes in **from the back**. Its 2 mm front band fills the bezel opening, flush with the face. A 45° chamfered flange behind the band bears on a matching seat in the shell, so the frame can't come out the front.
- The **diffuser** and **pixel grid** sit inside a locating rim on the back of the frame. The **LED panel** goes in behind the grid.
- The **rear cover's 7 standoffs** screw into the panel's brass inserts, and the cover screws into the 4 corner heat-set inserts. That clamps the whole stack forward: panel → grid → diffuser → frame → shell seat.

## USB-C Adapter Support (glue-free)

- The UGREEN right-angle adapter is held only by the Interstate 75 W's USB-C socket. Plugging a cable in from the back would push it toward the panel, levering the socket and the HUB75 header.
- `08_usb_support_kit.stl` is a short column that sits on the panel's circuit board, directly under the adapter's elbow, in a spot with no components. The elbow sits in a shallow cradle on top, so plugging-in force goes into the panel instead of the board.
- **The kit has three heights.** The measured gap is 11.5 mm. Notches on the base mark each one: 1 = 11.0 mm, 2 = 11.5 mm, 3 = 12.0 mm. Use the tallest one that slides under the elbow with light friction without lifting the adapter.
- It's trapped between the adapter and the panel, so it needs no glue.

## MAX9814 Mic (glue-free)

- The board slides into two rails on `07_mic_carrier.stl`, entering from the carrier's bottom end until it hits the stops.
- The carrier slides down into a slot in the chin, behind the grille at the **lower-right of the bezel as seen from the front**.
- Once the carrier is in, the slot floor stops the board sliding back out of its rails. When the LED panel goes in, its bottom edge blocks the carrier's tongue.
- **Check before printing:** where the capsule sits on your board. The design assumes it's 6.5 mm off the board's center, toward the case's outer edge (`mic_capsule_dx` in `config.scad`).
- **Wiring:** the red QW/ST wire goes to `VDD`, black to `GND`, and a separate wire runs from `OUT` to the `A0` pad. **Not** the blue or yellow wire, which are I2C. See [firmware/README.md](../firmware/README.md).

---

## Bambu Lab P2S Print Guide

Every STL exports **already oriented flat on the build plate** and prints **100% support-free**:

| Plate | STL | Filament Suggestion | Layer / Nozzle | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Plate 1** | `01_main_shell.stl` | Matte Warm Off-White / Light Gray PLA | `0.20 mm`, `0.4 mm` nozzle, 3 walls, 15% gyroid | Textured PEI gives a clean Braun pebble finish on the front face |
| **Plate 2** | `02_accent_ring.stl` | Matte Burnt-Orange / Terracotta PLA | `0.16 mm` or `0.20 mm`, 3 walls | Accent frame; front face down on textured PEI |
| **Plate 3** | `03_pixel_grid.stl` | Matte Black PLA | `0.20 mm`, `0.4 mm` nozzle, **Arachne** wall generator | `0.84 mm` ribs slice cleanly as 2 perimeters with zero gap-fill |
| **Plate 4** | `04_diffuser_0.6mm.stl` *(start here)* | Matte White PLA (or Natural PETG) | `0.12 mm` or `0.15 mm` layers, **100% rectilinear infill** | Print `0.4`, `0.6`, and `0.8 mm` to pick your favorite glow vs crispness |
| **Plate 5** | `05_rear_cover.stl` | Matte Warm Gray / Off-White PLA | `0.20 mm`, 3 walls, 20% gyroid | Outer rear face on bed; standoffs and switch posts grow upward |
| **Plate 6** | `06_button_caps_kit.stl` + `07_mic_carrier.stl` + `08_usb_support_kit.stl` | Matte Charcoal / Dark Gray PLA | `0.12 mm`, 100% infill | Caps flange-down; carrier tray-down |

---

## Assembly Steps

1. **Set the Heat-Set Inserts**: With the shell face-down, press the 4 × M3×6×5 inserts into the corner bosses with a soldering iron (~220 °C for PLA). Stop when they're flush with the boss top.
2. **Fit the Mic**: Solder the MAX9814 wires first. Slide the board into `07_mic_carrier.stl` from the carrier's bottom end, capsule facing away from the tray. With the shell still face-down, lower the carrier into the panel pocket and slide it, bottom end first, down into the chin slot behind the grille until it bottoms out. Feed the wires through the hole at the top of the slot into the rear cavity.
3. **Drop In the Accent Frame**: Lower `02_accent_ring.stl` front-band first into the bezel opening. Its chamfer seats itself.
4. **Load the Diffuser and Grid**: Drop `04_diffuser_0.6mm.stl` into the frame's back rim, then `03_pixel_grid.stl` with the flange toward the diffuser.
5. **Install the LED Panel**: Lower the panel face-down onto the pixel grid with the **Interstate 75 W at top-left as seen from the back**. Plug in the UGREEN 90° USB-C adapter and slide the chosen USB support column under its elbow. The panel's bottom edge now traps the mic carrier.
6. **Fit the Side Buttons**: From inside the shell, push an `A` cap (1 dot) through the upper hole in the side wall next to the Interstate 75 W, and a `B` cap (2 dots) through the lower one, flange inside. Drop each tactile switch into its cradle behind the cap, plunger facing the wall and legs pointing inward. Wire them to `GND`, `A1` and `A2`, and wire the mic: red QW/ST wire to `VDD`, black to `GND`, and `OUT` to the `A0` pad.
7. **Close Up**: Lower the cover over the USB-C port. Its two posts drop into the switch cradles and hold the switches down. Start the **7 × M3×12** screws into the panel's brass inserts (snug, don't overtighten), then the **4 × M3×8** corner screws into the heat-set inserts.
8. **Route the Cable**: Plug the USB-C cord into the UGREEN port, press it into the rear trough, and run it out through the notch in the heel.
