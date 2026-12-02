# Step-by-Step Assembly Guide — Neo-Retro Hi-Fi Enclosure

Complete, glue-free build instructions for the **YouTube Music 32×32 LED Matrix Visualizer** enclosure, tailored for a **Bambu Lab P2S (`256 × 256 × 256 mm`)** with zero supports.

| Front 3/4 View | Exploded Assembly |
| :---: | :---: |
| ![Neo-Retro Hi-Fi Enclosure Front 3/4 View](images/cad_front_34.png) | ![Exploded Assembly View](images/cad_exploded.png) |

---

## Pre-Sliced Bambu Studio Projects & Print Files

If you use **Bambu Studio** on a Bambu Lab printer, open the ready-to-slice project files directly:

- **[`3d-printer/Visualizer Case.3mf`](3d-printer/Visualizer%20Case.3mf)** — main enclosure plates
- **[`3d-printer/Visualizer - Diffusers.3mf`](3d-printer/Visualizer%20-%20Diffusers.3mf)** — multi-thickness diffuser test plates

Or slice the individual pre-oriented STLs from [`stl/`](stl/) (**100% support-free**, flat on the build plate):

| Plate | STL File | Filament Colour | Recommended Slicer Settings | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **1** | [`stl/01_main_shell.stl`](stl/01_main_shell.stl) | ⬜ Matte Warm Off-White / Light Grey PLA | `0.20 mm` layer, `0.4 mm` nozzle, 3 walls, 15% gyroid | Textured PEI gives a clean pebble matte finish on the front bezel |
| **2** | [`stl/02_accent_ring.stl`](stl/02_accent_ring.stl) | 🟧 Matte Burnt Orange / Terracotta PLA | `0.16–0.20 mm`, 3 walls | Front-loading snap-in accent frame (`201.4 × 201.4 × 5.2 mm`), clicks into the shell from the front |
| **3** | [`stl/03_pixel_grid.stl`](stl/03_pixel_grid.stl) | ⬛ Matte Black PLA | `0.20 mm`, `0.4 mm` nozzle, **Arachne** walls | `0.84 mm` baffles print cleanly as 2 perimeters |
| **4** | [`stl/04_diffuser_0.6mm.stl`](stl/04_diffuser_0.6mm.stl) *(also [`0.4mm`](stl/04_diffuser_0.4mm.stl) / [`0.8mm`](stl/04_diffuser_0.8mm.stl))* | ⬜ Matte White PLA (or Natural PETG) | `0.12–0.15 mm` layers, **100% rectilinear infill** | `0.6 mm` is the sweet spot; `0.4 mm` = brighter/crisper, `0.8 mm` = softer glow |
| **5** | [`stl/05_rear_cover.stl`](stl/05_rear_cover.stl) | ⬜ Matte Warm Grey / Off-White PLA | `0.20 mm`, 3 walls, 20% gyroid | Print outer rear face down; 7 solid `25.5 mm` clamp stays (no panel screws needed), centered drop-down USB-C cup, debossed **`R`** / **`B`** labels |
| **Test** | [`stl/test_usb_jig.stl`](stl/test_usb_jig.stl) *(optional)* | ⬜ Same as rear cover | `0.20 mm`, 3 walls | ~10-min (`12 g`) top-left corner swatch to test USB-C cup & `R`/`B` fit before printing full cover |
| **6** | [`stl/06_button_caps_kit.stl`](stl/06_button_caps_kit.stl) | ⬛ Matte Charcoal / Dark Grey PLA | `0.12–0.16 mm`, 3 walls, 100% infill | 1-piece compliant snap buttons printed flat on their side: front row = 4 × standard (`6.50 mm`), back row = 2 × snug (`6.80 mm`) |
| **6** | [`stl/07_mic_carrier.stl`](stl/07_mic_carrier.stl) | ⬛ Matte Charcoal (or any) | `0.16–0.20 mm`, 3 walls | Slides into chin slot behind the lower-right mic grille |
| **6** | [`stl/08_usb_support_kit.stl`](stl/08_usb_support_kit.stl) | ⬛ Matte Charcoal (or any) | `0.16–0.20 mm`, 3 walls, 25%+ infill | Includes `11.0 mm` (1 notch), `11.5 mm` (2 notches), and `12.0 mm` (3 notches) columns |

---

## Hardware & Electronics Checklist

- **Display Panel**: Adafruit 32×32 RGB LED Matrix Panel — 6 mm pitch (`192 × 192 × 12.8 mm`)
- **Controller**: Pimoroni Interstate 75 W (RP2350 + RM2) + **UGREEN 90° USB-C adapter**
- **Audio Sensor**: **MAX9814** electret microphone amplifier + `200 mm` **QW/ST** JST-SH cable (connector cut off mic end) + extra hookup wire
- **Side Switches**: **2 × `6 × 6 × 5 mm`** 2-pin tactile switches (e.g., QTEATAK) + ~`30 cm` thin hookup wire
- **Fasteners (Zero Glue Required)**:
  - **4 × `M3 × 6 × 5`** brass heat-set inserts (6 mm long, 5 mm OD)
  - **4 × `M3 × 8 mm`** (or `M3 × 10 mm`) socket-head cap screws *(rear cover corners — the 7 inner flat stays clamp the panel forward with no brass-insert screws needed)*
- *(Optional)* **4 × `Ø10 mm`** thin silicone bumper feet for the recessed bottom pads

---

## Step 1 — Press In the 4 Corner Heat-Set Inserts

1. Lay `01_main_shell` **face-down** on a soft towel or silicone mat.
2. Using a soldering iron (~`220 °C` for PLA), press one **`M3 × 6 × 5`** heat-set insert straight down into each of the **4 corner bosses** until flush with the top of the boss. Let them cool completely.

> **Prefer no heat-set inserts?** Set `use_heat_inserts = false;` in [`config.scad`](config.scad) and regenerate [`01_main_shell.stl`](stl/01_main_shell.stl) for self-tapping `Ø2.85 mm` M3 pilots.

---

## Step 2 — Wire & Slide In the MAX9814 Mic Carrier

![MAX9814 Mic Carrier Installation](images/guide_03_mic_carrier.png)

1. **Solder the mic wires first** (leave ~`180 mm` slack on `OUT` to reach `A0` cleanly):
   - **Red** QW/ST wire → MAX9814 `VDD`
   - **Black** QW/ST wire → MAX9814 `GND`
   - Separate wire → MAX9814 `OUT` *(do **not** use the blue or yellow I2C wires — trim or heat-shrink them)*
2. Slide the MAX9814 PCB into `07_mic_carrier` from the carrier's **bottom end** until it meets the internal stop, with the round silver mic capsule facing **away** from the flat tray (toward the front grille).
3. With `01_main_shell` still face-down, lower the carrier into the lower-right corner of the panel pocket (above the chin) and slide it straight **down** into the chin slot until it bottoms out.
4. Feed the 3 wires through the round pass-through hole at the top edge of the chin slot into the rear cavity. *(Wait for Step 3 so the LED panel's bottom edge locks the carrier tongue in place.)*

---

## Step 3 — Install the LED Panel & USB-C Adapter Support (From the Back)

![Front & Back Display Stack Order](images/guide_04_front_stack.png)

With `01_main_shell` still **face-down**:

1. Lower the `192 × 192 mm` LED matrix panel **face-down** into the rear panel pocket, oriented so the **Interstate 75 W sits at the top-left corner when looking at the back** (tucking the 5 V red/black spade leads neatly into the top wire notch).
   - Confirm the panel's bottom edge sits just above the mic carrier tongue, trapping the mic carrier securely.
2. Plug the **UGREEN 90° USB-C adapter** into the Interstate 75 W.
3. From `08_usb_support_kit`, pick the tallest column that slides snugly onto the clear PCB area **directly underneath the UGREEN adapter elbow** without lifting the board (`1` notch = `11.0 mm`, `2` = `11.5 mm`, `3` = `12.0 mm`). Plugging in a USB-C cable now transfers downward force straight into the panel frame instead of flexing the board or HUB75 header.

| USB Support Placement | Three Included Heights |
| :---: | :---: |
| ![USB Support Placement](images/cad_usb_support.png) | ![USB Support Kit](images/usb_support_kit.png) |

---

## Step 4 — Snap In the Front Display Stack (From the Front)

![Snap-In Accent Frame Cross-Section](images/section_front_stack.png)

Stand or lay `01_main_shell` **face-up** while supporting the back of the LED panel gently with one hand so it stays forward in its pocket:

1. **`03_pixel_grid`**: Lay it straight onto the LEDs from the front (**flat perimeter flange facing out toward you**, `32 × 32` baffle walls nesting cleanly between the LEDs).
2. **`04_diffuser_0.6mm`**: Lay it flat on top of the pixel grid's flange.
3. **`02_accent_ring` (Snap-In Frame)**: Align the frame with the `199.8 mm` front bezel opening (smooth front face out, locating rim facing the diffuser). Press gently at the midpoint of each edge until the **4 snap ridges click into the shell's `203.4 mm` undercut groove**.

---

## Step 5 — Snap In the 1-Piece Side A/B Buttons

| Printed Button Kit | Snap-In Installation | Cross-Section |
| :---: | :---: | :---: |
| ![Printable 1-Piece Snap-Fit Button Kit](images/snap_button_kit.png) | ![1-Piece Snap-Fit Side Button Installation](images/guide_01_button_caps.png) | ![Top-Down Cross-Section of Snap-Fit Buttons](images/section_side_buttons.png) |

Install the caps **before** dropping the switches into their cradles:

1. Start with one standard **`A` button** (`1` tactile dot on the dome, `6.50 mm` front row) and **`B` button** (`2` tactile dots, `6.50 mm` front row). Use the `6.80 mm` back-row pair if your shell holes came out slightly loose.
2. Line up the **teardrop anti-rotation spine** on the shaft with the pointed top of the wall bore (**pointing toward the back of the case**, away from the front bezel).
3. Push each button straight in **from the outside** of the shell until the split spring barbs **click open** behind the `9.0 mm` inner wall.
4. Tug gently from outside — it should lock solidly against the inner wall and glide smoothly by `~1.5 mm` without falling out.

---

## Step 6 — Drop In & Wire the 6×6 Tactile Switches

![6x6 Tactile Switch Orientation](images/guide_02_switch_install.png)

1. Pre-solder (or crimp) two thin wires onto each `6 × 6 × 5 mm` 2-pin switch, bent gently in-line with the legs so they exit cleanly through the `3.5 mm` back slot.
2. Drop each switch straight down into its inner wall cradle (`A` upper, `B` lower):
   - **Black round plunger** facing the side wall (resting gently against the button backing flange)
   - **Both silver metal legs** stacked **vertically (front-to-back)** so both exit together out the `3.5 mm` back slot
3. Test `A` and `B` from the outside — both should give an immediate crisp tactile click (`0.2 mm` pre-travel).
4. Wire to the Interstate 75 W (see [`../firmware/README.md`](../firmware/README.md) for GPIO details):

| Component | Wire / Pin | Interstate 75 W Target |
| :--- | :--- | :--- |
| **MAX9814 Mic** | QW/ST **Red** (`VDD`), **Black** (`GND`) | `QW/ST` connector *(3.3 V & GND)* |
| **MAX9814 Mic** | `OUT` *(dedicated wire)* | **`A0`** (`GP26`) |
| **Button `A` (upper)** | Leg 1 / Leg 2 | **`A1`** (`GP27`) + **`⊖`** (`GND`) |
| **Button `B` (lower)** | Leg 1 / Leg 2 | **`INT`** (`GP19`) + **`⊖`** (`GND`) |

> **Where is `GND` on the header?** Pimoroni marks all three ground pads on the side header with **`⊖`** (a circle with a minus sign — one below `5V`, one between `INT` and `A0`, and one below `SWD`). Using the `⊖` pad between `INT` and `A0` and the `⊖` pad below `SWD` gives each switch its own ground pad right next to `A1` and `INT`. *(The RP2350 board has no `A2` pad, so Button B uses `INT` / `GP19`.)*

---

## Step 7 — Close & Fasten the Rear Cover

| Clamp-Only Rear Cover (Inside) | Drop-Down USB-C Cup Section | Debossed R / B Pinholes |
| :---: | :---: | :---: |
| ![Clamp-Only Rear Cover](images/rear_cover_updated.png) | ![Drop-Down USB-C Cup Section](images/usb_cup_section.png) | ![Debossed R and B Pinholes](images/rear_rb_check.png) |

1. Tuck all wires neatly into the open rear panel bays away from the 7 perimeter clamp stay pads (especially the spare white HUB75 power plug — keep it clear of the top-center pad).
2. Lower `05_rear_cover` straight onto the back of the shell, guiding:
   - The **UGREEN USB-C barrel** into the centered drop-down cup (`8.0 × 15.0 mm` inner collar → `45°` support-free shroud → `12.5 × 19.5 mm` outer cable-boot pocket).
   - The **two hold-down posts** directly into the `A` and `B` switch cradles (they stop `0.3 mm` above each switch so neither switch can lift out).
3. *(Optional quick pre-check)* Before printing a full rear cover on a fresh build, you can print [`stl/test_usb_jig.stl`](stl/test_usb_jig.stl) (~10 min) and hold it in the top-left rabbet corner (`images/test_usb_jig_preview.png` below) to verify USB-C cup and `R`/`B` pinhole fit first.
4. Install the **4 × `M3 × 8 mm`** (or `M3 × 10 mm`) screws at the outer corners into the heat-set inserts. Tightening the 4 corners pulls all **7 solid `25.5 mm` flat clamp stays** onto the LED panel's black plastic perimeter frame, locking the panel → pixel grid → diffuser → snap frame stack cleanly with zero brass-insert alignment needed.
5. Plug your USB-C power/data cable into the UGREEN port, press the cord into the vertical rear channel, and route it out through the bottom heel notch.
6. *(Optional)* Press `4 × Ø10 mm` silicone pads into the bottom foot recesses. Use a paperclip in the debossed **`R`** (`RST`) and **`B`** (`BOOT`) rear pinholes when flashing firmware.

![10-Minute USB-C Alignment Test Jig](images/test_usb_jig_preview.png)

---

## Serviceability & Rebuilding STLs

- **Swap diffusers anytime**: Slide a fingernail or plastic spudger under any edge midpoint of `02_accent_ring` to pop the front frame out without removing the rear cover.
- **Remove side buttons**: Lift out the tactile switch from inside, pinch the two snap barb tips together with tweezers, and push the button cap back out.
- **Modify & re-export STLs**: Edit dimensions in [`config.scad`](config.scad) and run [`export_all.ps1`](export_all.ps1) with OpenSCAD installed to regenerate all files in [`stl/`](stl/).
