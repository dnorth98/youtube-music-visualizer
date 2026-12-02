# Interstate 75 W (RP2350) Firmware Notes

Phase 2 will live in this directory (MicroPython with Pimoroni `interstate75` / `picographics`, or C++ Pico SDK).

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
- **Placement:** the board sits in the enclosure's mic carrier behind the front grille, at the lower right of the bezel seen from the front. The capsule faces the grille. Wires leave the board's inner end through a hole into the rear cavity. The 200 mm QW/ST cable reaches; a 50 mm one does not. See `enclosure/README.md`.

## Onboard & Case Buttons (A & B)

Both the case tactile switches (`GP27` / `GP19`) and the Interstate 75 W's onboard `SW_A` / `SW_B` share these short-press, long-press, and chord actions:

- **Button A (short press)**: Cycles through currently **active** Google Nest speakers (`PLAYING` / `BUFFERING` / `PAUSED`). Displays a 3.0-second static full-screen speaker selection OSD on the 32×32 matrix, then returns to the pure-black visualizer showing only Track Title, Artist, and spectrum bars.
- **Button A (long press ~0.8 s)**: Cycles panel brightness (`100%` → `65%` → `35%` → `15%`) with a brief brightness OSD and syncs to the backend.
- **Button B (short press)**: Toggles between **Visualizer** mode and **8-Bit Game Art** mode (`Mario`, `Zelda Cave`, `Donkey Kong`, `Galaga`, `Space Invaders`, `Tetris`, `Pac-Man`, `Duck Hunt`, `Breakout`). When no music is playing (or a chosen speaker stops), the panel falls back to 8-Bit Game Art automatically.
- **Button B (long press ~0.8 s)**: Cycles **Color Theme** (`Rainbow` → `Neon` → `Cyberpunk` → `Fire` → `Ocean` → `YTM Red` → `Artwork`) with a brief theme-name preview in its own colors and syncs to the backend.
- **Button A + Button B chord (hold ~3 s)**: Re-enters Wi-Fi provisioning soft-AP mode (`YTM-Matrix-XXXX`).

> Set-and-forget options such as **Text Style** (`Static Cards` vs `Scroll`) and `YouTube Music only` are configured via the Pi 5 backend `config.json` / web UI rather than on-device buttons.

## Side A/B Buttons (Enclosure Hardware)

The enclosure (`enclosure/`) does **not** reach the Interstate 75 W's onboard A/B switches. Instead, two external 6×6 mm 2-pin tactile switches are mounted in the case's right side wall and wired to spare header pins:

| Case button | Header pin | RP2350 GPIO | Wiring |
| :--- | :--- | :--- | :--- |
| **A** (upper) | `A1` | `GP27` | switch between `A1` and `⊖` (`GND`) |
| **B** (lower) | `INT` | `GP19` | switch between `INT` and `⊖` (`GND`) |

> **Finding `GND` on the Interstate 75 W (RP2350):** Pimoroni labels all three ground pads on the side header with **`⊖`** (circle with minus sign — one below `5V`, one between `INT` and `A0`, and one below `SWD`). On the RP2350 board there is no `A2` pad (`GP28` is internally wired to `5V_SENSE`), so Button B uses `INT` (`GP19`).

- Configure both as inputs with **internal pull-ups**. They are **active-low** (pressed = 0).
- Debounce in software (~20–30 ms).
- `A0`/`GP26` stays reserved for the MAX9814 `OUT`.
- The onboard `SW_A`/`SW_B` still work if the cover is off. Firmware may treat them as aliases of the case buttons.

## Firmware Modules (Pimoroni MicroPython — RP2350)

1. `main.py` — Boot sequence, async render/audio/sync scheduler, button gesture router
2. `buttons.py` — Software-debounced (`25 ms`) `GP27`/`GP19` + `SW_A`/`SW_B` short/long/chord detector
3. `wifi_provision.py` — `/config.json` flash persistence, Soft-AP `YTM-Matrix-XXXX` captive portal (`192.168.4.1`), and `_ytm-viz._tcp.local.` mDNS discovery
4. `audio_fft.py` — `GP26` (`ADC0`) sampling, adaptive ~1.25 V DC bias subtraction, Hann-windowed 16-band log FFT + attack/decay & peak hold
5. `sync_client.py` — Non-blocking `asyncio` HTTP client for `/api/device/now-playing`, `/api/devices/register`, and `/api/hardware/button/*`
6. `display.py` — `Interstate75` (`32×32`) renderer for `VISUALIZER`, `SPECTRUM`, `ARTWORK`, `PIXEL_ART`, `SETUP`, and static OSDs
7. `pixel_art.py` — All 9 animated 32×32 8-bit game art scenes (`MARIO`, `ZELDA_CAVE`, `DONKEY_KONG`, `GALAGA`, `SPACE_INVADERS`, `TETRIS`, `PACMAN`, `DUCK_HUNT`, `BREAKOUT`)

## Flashing & Deploying to Interstate 75 W (RP2350)

1. Download and flash the latest **Pimoroni Interstate 75 W (RP2350)** MicroPython `.uf2` while holding `BOOT` and tapping `RST` (panel appears as `RP2350`).
2. Copy all runtime `.py` files onto the board with `mpremote`:

```bash
pip install mpremote
mpremote fs cp firmware/main.py firmware/buttons.py firmware/wifi_provision.py firmware/audio_fft.py firmware/sync_client.py firmware/display.py firmware/pixel_art.py :
mpremote reset
```

3. **First-boot Wi-Fi Setup**:
   - On first boot (or when holding **A + B** for ~3 s), the matrix displays `SETUP` and starts the open Wi-Fi AP **`YTM-Matrix-XXXX`**.
   - Connect from your phone/laptop, open `http://192.168.4.1` if the captive portal does not pop up automatically, enter your home Wi-Fi SSID/password, optionally set the Pi 5 URL (leave blank for `_ytm-viz._tcp.local.` mDNS auto-discovery), and select panel rotation (`0` / `90` / `180` / `270`).

## Host-Side Firmware Tests

All firmware modules share a MicroPython/CPython portability layer so logic can be verified locally before flashing:

```bash
pytest -v firmware/tests
```
