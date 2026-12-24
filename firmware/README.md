# Interstate 75 W (RP2350) Firmware Notes

MicroPython firmware for the **Pimoroni Interstate 75 W (RP2350)** driving an **Adafruit 32×32 RGB LED Matrix** and **MAX9814** microphone, synced with the YTM Visualizer backend (running on a Synology NAS, Raspberry Pi 5, or desktop host).

## Target Hardware

- **Controller**: Pimoroni Interstate 75 W (Raspberry Pi RP2350 + RM2 wireless module, USB-C powered)
- **Panel**: Adafruit 32×32 RGB LED Matrix (HUB75, 1/16 scan)
- **Microphone**: MAX9814 Electret Microphone Amplifier with Auto Gain Control (AGC)

## MAX9814 Wiring Notes (USB-Powered Interstate 75 W)

The MAX9814 is an **analog** mic. Its `OUT` must go to an ADC-capable pin. On the RP2350, only `GP26`–`GP29` can read analog. This build uses **`A0` / `GP26`**.

| MAX9814 pin | Connects to | How (as built) |
| :--- | :--- | :--- |
| `VDD` | `3V3` | **Red** wire of the QW/ST (STEMMA QT) cable, with the mic-end plug cut off |
| `GND` | `GND` | **Black** wire of the same QW/ST cable |
| `OUT` | `A0` / `GP26` | Separate short wire soldered to the `A0` pad on the Interstate 75 W |
| `GAIN` | *(unconnected for now)* | See gain note below |
| `AR` | *(unconnected)* | See attack/release note below |

> **Do NOT connect `OUT` to the QW/ST blue or yellow wire.** Those are `SDA`/`SCL` on `GP20`/`GP21`. They aren't ADC pins, so the mic signal can't be read there. Tape off or trim the blue and yellow wires. The QW/ST cable is used only for 3.3 V power and ground.

- Never feed more than 3.3 V into an RP2350 ADC pin. Powering the MAX9814 from `3V3` keeps `OUT` within range (it idles at about 1.25 V bias).
- `GAIN`: leave floating for `60 dB`, connect to `GND` for `50 dB`, or `VDD` for `40 dB`. Start with `40 dB` or `50 dB` near Google Nest speakers so loud playback doesn't clip the AGC.
- `AR` (attack/release): leave floating for `1:4000`, or tie to `VDD`/`GND` for faster transient tracking on beat-heavy music.
- **Placement:** the board sits in the enclosure's mic carrier behind the front grille, at the lower right of the bezel seen from the front. The capsule faces the grille. Wires leave the board's inner end through a hole into the rear cavity. The 200 mm QW/ST cable reaches; a 50 mm one does not. See [`enclosure/README.md`](../enclosure/README.md).

## Onboard & Case Buttons (A & B)

Both the case tactile switches (`GP27` / `GP19`) and the Interstate 75 W's onboard `SW_A` / `SW_B` share these mode-specific short-press, long-press, and chord actions:

- **Button A (short press — depends on active mode)**:
  - In **YTM Vis (`VISUALIZER`)**: cycles active Google Nest speakers (`PLAYING` / `BUFFERING` / `PAUSED`) with a 3.0 s static speaker OSD.
  - In **Visualizer Only (`VISUALIZER_ONLY`)**: cycles visual styles (**`BARS` → `MIRROR` → `DOTS` → `WAVE`**) with a live style preview OSD.
  - In **8-Bit Art (`PIXEL_ART`)**: cycles through all 9 animated scenes and `AUTO` of the currently active art pack (showing an animated chasing-arrows `AUTO` OSD or `ART` scene OSD). Switching between the 4 art packs is done in the web UI.
- **Button A (long press ~0.85 s)**: cycles panel brightness (**`100%` → `65%` → `35%` → `15%`**) with a brightness bar OSD and syncs to the backend.
- **Button B (short press)**: cycles modes (**`YTM Vis` → `Visualizer Only` → `8-Bit Art`**) with animated icon OSDs (`YTM VIS` badge, spinning turntable `VISUAL`, mini Tetris `8-BIT`, or two-phase `YTM VIS` → sleeping-note `IDLE` if no Cast speakers are active).
- **Button B (long press ~0.85 s)**: cycles color theme (**`Rainbow` → `Neon` → `Cyberpunk` → `Fire` → `Ocean` → `YTM Red`**) with a color-swatch OSD and syncs to the backend.
- **Button A + Button B chord (hold ~3 s)**: launches the **Matrix Studio** Soft-AP Wi-Fi provisioning portal (`YTM-Matrix-XXXX` at `192.168.4.1`).

> Set-and-forget options such as **Text Style** (`Static Cards` vs `Scroll`), **Mic Sensitivity**, and `YouTube Music only` are configured in the web UI and persisted by the backend.

## Side A/B Buttons (Enclosure Hardware)

The enclosure (`enclosure/`) does **not** reach the Interstate 75 W's onboard A/B switches. Instead, two external 6×6 mm 2-pin tactile switches are mounted in the case's right side wall and wired to spare header pins:

| Case button | Header pin | RP2350 GPIO | Wiring |
| :--- | :--- | :--- | :--- |
| **A** (upper) | `A1` | `GP27` | switch between `A1` and `⊖` (`GND`) |
| **B** (lower) | `INT` | `GP19` | switch between `INT` and `⊖` (`GND`) |

> **Finding `GND` on the Interstate 75 W (RP2350):** Pimoroni labels all three ground pads on the side header with **`⊖`** (circle with minus sign — one below `5V`, one between `INT` and `A0`, and one below `SWD`). On the RP2350 board there is no `A2` pad (`GP28` is internally wired to `5V_SENSE`), so Button B uses `INT` (`GP19`).

- Configured as inputs with **internal pull-ups** (**active-low**, pressed = `0`).
- Debounced in software (`20 ms` lockout in `buttons.py`).
- `A0` / `GP26` stays reserved for the MAX9814 `OUT`.

## Firmware Modules (Pimoroni MicroPython — RP2350)

1. [`main.py`](main.py) — Boot sequence, animated Wi-Fi radar status, async render/audio/sync loops, generation-gated setting sync, and button gesture router
2. [`buttons.py`](buttons.py) — Instant-press + `20 ms` lockout `GP27`/`GP19` (`SW_A`/`SW_B`) short/long (`850 ms`)/chord (`3 s`) detector
3. [`wifi_provision.py`](wifi_provision.py) — `/config.json` flash persistence, Matrix Studio Soft-AP captive portal (`192.168.4.1`) with required `Visualizer Server URL`, and Wi-Fi reconnect helper
4. [`audio_fft.py`](audio_fft.py) — `GP26` (`ADC0`) sampling, adaptive ~1.25 V DC bias subtraction, Hann-windowed 16-band log FFT + attack/decay & peak hold
5. [`sync_client.py`](sync_client.py) — Non-blocking `select.select` persistent HTTP/1.1 keep-alive client for `/api/device/now-playing`, `/api/device/settings`, `/api/device/button/{action}`, and `/api/devices/register`
6. [`display.py`](display.py) — `Interstate75` (`32×32`) PicoGraphics renderer for `VISUALIZER`, `VISUALIZER_ONLY` (`BARS`/`MIRROR`/`DOTS`/`WAVE` + row-31 breathing floor glow), `PIXEL_ART`, `SETUP`, Wi-Fi radar, and all OSDs
7. [`pixel_art.py`](pixel_art.py) — Lightweight 5-pack 8-bit art dispatcher (RAM-safe lazy load/unload for `CLASSIC`, `BROFORCE`, `SCIFI`, `SYNTHWAVE`, and `CHRISTMAS`)
8. [`art_classic.py`](art_classic.py) — Classic Arcade 8-bit art pack (`MARIO`, `ZELDA_CAVE`, `DONKEY_KONG`, `GALAGA`, `SPACE_INVADERS`, `TETRIS`, `PACMAN`, `DUCK_HUNT`, `BREAKOUT`)
9. [`art_broforce.py`](art_broforce.py) — Broforce 8-bit art pack (`RAMBRO`, `CHOPPER`, `RED_BARREL`, `FREEDOM_EAGLE`, `BROMINATOR`, `BRODATOR`, `THE_BRODE`, `CHECKPOINT`, `HELLFIRE`)
10. [`art_scifi.py`](art_scifi.py) — 8-Bit Sci-Fi & Movies pack (`LIGHTSABER`, `DELOREAN`, `GHOSTBUSTERS`, `MATRIX_RAIN`, `TRON_CYCLES`, `ET_MOON`, `TREX_STORM`, `JAWS_WAVE`, `HAL_9000`)
11. [`art_synthwave.py`](art_synthwave.py) — 80s Neon / Synthwave pack (`OUTRUN_SUN`, `CASSETTE`, `BOOMBOX`, `NEON_PALMS`, `VINYL_SPIN`, `ARCADE_CAB`, `NEON_FLAMINGO`, `RETRO_TV`, `KITT_SCANNER`)
12. [`art_christmas.py`](art_christmas.py) — Christmas pack (`STRING_LIGHTS`, `COZY_HEARTH`, `SNOW_GLOBE`, `PIXEL_WREATH`, `REINDEER_SLEIGH`, `CANDY_CANE`, `PINE_TREE`, `WINDOW_CANDLE`, `PRESENT_TRAIN`)

## Flashing & Deploying to Interstate 75 W (RP2350)

### 1. Flash Pimoroni MicroPython `.uf2` *(First Time Only)*
Download the latest **Pimoroni Interstate 75 W (RP2350)** MicroPython `.uf2`, hold `BOOT` (`B` pinhole) while tapping `RST` (`R` pinhole) to mount `RP2350`, and copy the `.uf2` file onto the drive.

### 2. Upload Firmware Files via Thonny *(Recommended GUI)*
1. Install and open **Thonny** (`https://thonny.org`), and enable **View → Files**.
2. Set the bottom-right interpreter to **MicroPython (Raspberry Pi Pico)** + the board's USB serial port, then click **Stop/Restart (`Ctrl+F2`)** to get a `>>>` prompt.
3. In the local file pane, open `firmware/`, select the **12 runtime `.py` files** (`main.py`, `buttons.py`, `wifi_provision.py`, `audio_fft.py`, `sync_client.py`, `display.py`, `pixel_art.py`, `art_classic.py`, `art_broforce.py`, `art_scifi.py`, `art_synthwave.py`, `art_christmas.py`), right-click → **Upload to /**. *(Your existing `/config.json` stays untouched.)*
4. Press **`Ctrl+D`** in the Shell pane (or power-cycle) to boot into the updated firmware and view live logs.

### Alternative: Upload via `mpremote` CLI

```bash
pip install mpremote
mpremote fs cp firmware/main.py firmware/buttons.py firmware/wifi_provision.py firmware/audio_fft.py firmware/sync_client.py firmware/display.py firmware/pixel_art.py firmware/art_classic.py firmware/art_broforce.py firmware/art_scifi.py firmware/art_synthwave.py firmware/art_christmas.py :
mpremote reset
```

### 3. First-Boot Wi-Fi & Server Setup
- On first boot (or when holding **A + B** for ~3 s), the matrix displays `SETUP` and starts the Wi-Fi AP **`YTM-Matrix-XXXX`** (password: **`ytmsetup`**).
- Connect from your phone or laptop, open `http://192.168.4.1` if the captive portal does not pop up automatically, select/enter your Wi-Fi **SSID** and **Password**, enter your required **Visualizer Server URL** (e.g. `http://192.168.1.50:8000` pointing to your Synology NAS or Pi), and optionally set Display Name and Panel Rotation (`0°` / `90°` / `180°` / `270°`).

## Host-Side Firmware Tests

All firmware modules share a MicroPython/CPython portability layer so logic can be verified locally before flashing:

```bash
pytest -v firmware/tests
```
