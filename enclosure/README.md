# Neo-Retro Hi-Fi Enclosure — 32×32 LED Matrix Visualizer

Parametric OpenSCAD CAD and print-ready STLs for the **YouTube Music 32×32 LED Matrix Visualizer**, tailored for **Bambu Lab P2S (`256 × 256 × 256 mm`)** single-piece front printing with zero supports.

> **New here?** Follow the **[Illustrated Step-by-Step Assembly Guide (`ASSEMBLY.md`)](ASSEMBLY.md)** for photo-rendered diagrams, wiring tables, and build order, or open the pre-sliced Bambu Studio projects in [`3d-printer/`](3d-printer/) ([`Visualizer Case.3mf`](3d-printer/Visualizer%20Case.3mf) and [`Visualizer - Diffusers.3mf`](3d-printer/Visualizer%20-%20Diffusers.3mf)).

## Files

| File | Description | Filament colour |
| :--- | :--- | :--- |
| [ASSEMBLY.md](ASSEMBLY.md) | Complete illustrated build & wiring guide (viewable directly on GitHub) | — |
| [3d-printer/Visualizer Case.3mf](3d-printer/Visualizer%20Case.3mf) | Pre-sliced Bambu Studio `.3mf` project for the enclosure parts | Multi-plate |
| [3d-printer/Visualizer - Diffusers.3mf](3d-printer/Visualizer%20-%20Diffusers.3mf) | Pre-sliced Bambu Studio `.3mf` project for diffuser sheets | ⬜ Matte white PLA / Natural PETG |
| [config.scad](config.scad) | All hardware & case parameters (panel tolerances, tilt, USB-C offset, diffuser thickness) | — |
| [common.scad](common.scad) | Shared 2D/3D profiles, Dieter-Rams mic grille generator, tilted body helpers | — |
| [main_shell.scad](main_shell.scad) | Main `10°` tilted front enclosure (`01_main_shell.stl`) | ⬜ Matte warm off-white / light grey |
| [accent_ring.scad](accent_ring.scad) | Front-loading snap-in accent frame (`02_accent_ring.stl`) | 🟧 Matte burnt orange / terracotta |
| [pixel_grid.scad](pixel_grid.scad) | 32×32 (`6.0 mm` pitch) light baffle grid (`03_pixel_grid.stl`) | ⬛ Matte black |
| [diffuser_panel.scad](diffuser_panel.scad) | Printed diffuser sheets in `0.4 mm`, `0.6 mm`, and `0.8 mm` (`04_diffuser_*.stl`) | ⬜ Matte white PLA (or natural PETG) |
| [rear_cover.scad](rear_cover.scad) | Flush rear cover with 7 flat clamp stays, switch hold-down posts, drop-down USB-C cup/trough, and debossed `R`/`B` pinholes (`05_rear_cover.stl`) | ⬜ Matte warm grey / off-white (match the shell) |
| [usb_fit_jig.scad](usb_fit_jig.scad) | ~10-minute top-left corner alignment jig for USB-C cup & `R`/`B` pinholes (`test_usb_jig.stl`) | Any (test print) |
| [button_caps.scad](button_caps.scad) | 1-piece compliant snap-fit A/B buttons: 4 standard (`6.50 mm`) + 2 snug (`6.80 mm`) (`06_button_caps_kit.stl`) | ⬛ Matte charcoal / dark grey |
| [mic_carrier.scad](mic_carrier.scad) | Slide-in MAX9814 carrier (`07_mic_carrier.stl`) | Any (hidden inside); charcoal to share a plate with the caps |
| [usb_support.scad](usb_support.scad) | Support column under the UGREEN USB-C adapter, 3 heights (`08_usb_support_kit.stl`) | Any (hidden inside); charcoal to share a plate with the caps |
| [assembly.scad](assembly.scad) | Full assembly + hardware mockup for clearance inspection | — |
| [section_check.scad](section_check.scad) | 2D cross-section helper used to verify fits | — |
| [guide_views.scad](guide_views.scad) | Camera views used to generate the illustrated assembly guide diagrams | — |
| [export_all.ps1](export_all.ps1) | Re-generates all STLs into `enclosure/stl/` via OpenSCAD CLI | — |

---

## Bill of Materials (BOM)

- **4 × M3 × 8 mm** socket-head cap screws (rear cover corners; M3 × 10 also fits; zero internal panel screws required)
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
- **Wiring:** one switch leg goes to **`⊖` (`GND`)** on the header (there are 3 `⊖` pads: under `5V`, between `INT`/`A0`, and under `SWD`). The other goes to **`A1`** (`GP27`) for A, or **`INT`** (`GP19`) for B. *(RP2350 boards have no `A2` pad.)*
- **Firmware:** reads them with internal pull-ups. See [firmware/README.md](../firmware/README.md).
- **Different switch?** If your switch's height differs from 4.0 mm body + 1.1 mm plunger, change `sw_body_h` / `sw_plunger_h` in `config.scad` and re-export.
- `RST` and `BOOT` stay as paperclip pinholes in the rear cover.

## How the Front Is Held Together (glue-free)

- The **LED panel** goes in from the back of the shell, while the **pixel grid**, **diffuser**, and **orange accent frame** (`02_accent_ring.stl`) load **from the front**.
- Four midpoint 45° snap ridges on the accent frame flex gently past the shell's 199.8 mm opening and click into the 203.4 mm undercut groove behind the front bezel (pop it out with a plastic spudger to swap diffusers without removing the rear cover).
- The rear cover's 7 solid `25.5 mm` flat clamp stays rest squarely on the LED panel's black plastic perimeter frame (zero brass-insert alignment needed) and clamp the stack forward: panel → grid → diffuser → snap-in frame.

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
| **Plate 2** | `02_accent_ring.stl` | Matte Burnt-Orange / Terracotta PLA | `0.16 mm` or `0.20 mm`, 3 walls | Front-loading snap-in accent frame; front face down on textured PEI, zero supports |
| **Plate 3** | `03_pixel_grid.stl` | Matte Black PLA | `0.20 mm`, `0.4 mm` nozzle, **Arachne** wall generator | `0.84 mm` ribs slice cleanly as 2 perimeters with zero gap-fill |
| **Plate 4** | `04_diffuser_0.6mm.stl` *(start here)* | Matte White PLA (or Natural PETG) | `0.12 mm` or `0.15 mm` layers, **100% rectilinear infill** | Print `0.4`, `0.6`, and `0.8 mm` to pick your favorite glow vs crispness |
| **Plate 5** | `05_rear_cover.stl` *(optional [`test_usb_jig.stl`](stl/test_usb_jig.stl) ~10 min)* | Matte Warm Gray / Off-White PLA | `0.20 mm`, 3 walls, 20% gyroid | Outer rear face on bed; 7 solid clamp stays (`25.5 mm`), closed drop-down USB-C cup (`8.0 × 15.0 mm` collar → `12.5 × 19.5 mm` well), debossed `R`/`B` labels |
| **Plate 6** | `06_button_caps_kit.stl` + `07_mic_carrier.stl` + `08_usb_support_kit.stl` | Matte Charcoal / Dark Gray PLA | `0.12–0.16 mm`, 3 walls, 100% infill | Snap buttons print flat on their side (continuous spring perimeters, zero supports); front row = `6.50 mm` standard, back row = `6.80 mm` snug |

---

## Assembly Steps

1. **Set the Heat-Set Inserts**: With the shell face-down, press the 4 × M3×6×5 inserts into the corner bosses with a soldering iron (~220 °C for PLA). Stop when they're flush with the boss top.
2. **Fit the Mic**: Solder the MAX9814 wires first. Slide the board into `07_mic_carrier.stl` from the carrier's bottom end, capsule facing away from the tray. With the shell still face-down, lower the carrier into the panel pocket and slide it, bottom end first, down into the chin slot behind the grille until it bottoms out. Feed the wires through the hole at the top of the slot into the rear cavity.
3. **Install the LED Panel & USB Support (From the Back)**: Lower the panel face-down into the rear pocket with the **Interstate 75 W at top-left as seen from the back**. Plug in the UGREEN 90° USB-C adapter and slide the chosen USB support column under its elbow. The panel's bottom edge now traps the mic carrier.
4. **Snap In the Front Stack (From the Front)**: Support the panel lightly from behind and drop `03_pixel_grid.stl` (flange toward front), `04_diffuser_0.6mm.stl`, and `02_accent_ring.stl` into the front opening, pressing the 4 edge midpoints until the snap ridges click into the undercut groove.
5. **Fit the Side Buttons**: From the **outside** of the shell, line up each 1-piece snap-fit button (`A` = 1 dot upper, `B` = 2 dots lower) with its teardrop spine pointing **up / toward the back of the case** and push straight in until the barbs click open behind the inner wall (use the back-row `6.80 mm` pair if the `6.50 mm` pair feels loose; pinch barb tips with tweezers from inside to remove). Next, drop each 6×6 mm tactile switch straight down into its cradle behind the button with the **plunger facing the wall** and **both metal legs stacked vertically (front-to-back)** through the 3.5 mm back slot. Wire them to **`⊖` (`GND`)**, **`A1`** (`GP27`), and **`INT`** (`GP19`), and wire the mic: red QW/ST wire to `VDD`, black to `GND`, and `OUT` to the `A0` pad.
6. **Close Up**: Lower the cover so the UGREEN USB-C port drops into the snug inner collar of the recessed USB-C cup and the two posts drop into the switch cradles to hold the switches down. Install the **4 × M3×8** corner screws into the heat-set inserts — tightening the corners draws the **7 solid flat stays** onto the panel frame with zero brass-insert alignment needed.
7. **Route the Cable**: Plug the USB-C cord into the UGREEN port, press it into the rear trough, and run it out through the notch in the heel.
