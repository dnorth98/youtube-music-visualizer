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

## Onboard Buttons (Interstate 75 W `SW_A` & `SW_B`)

- **Button A (`SW_A`)**: Cycles through currently **active** Google Nest speakers (`PLAYING` / `BUFFERING` / `PAUSED`). Displays a 2.5-second speaker selection OSD on the 32×32 matrix, then returns to the pure-black visualizer showing only Track Title, Artist, and spectrum bars (maximizing screen real estate).
- **Button B (`SW_B`)**: Toggles between **Visualizer** mode and **8-Bit Game Art** mode (`Mario`, `Zelda`, `Space Invaders`, `Tetris`, `Pac-Man`). When no music is playing, the panel falls back to 8-Bit Game Art automatically.

## Side A/B Buttons (Enclosure Hardware)

The enclosure (`enclosure/`) does **not** reach the Interstate 75 W's onboard A/B switches. Instead, two external 6×6 mm 2-pin tactile switches are mounted in the case's right side wall and wired to spare header pins:

| Case button | Header pin | RP2350 GPIO | Wiring |
| :--- | :--- | :--- | :--- |
| **A** (upper) | `A1` | `GP27` | switch between pin and `GND` |
| **B** (lower) | `A2` | `GP28` | switch between pin and `GND` |

- Configure both as inputs with **internal pull-ups**. They are **active-low** (pressed = 0).
- Debounce in software (~20–30 ms).
- `A0`/`GP26` stays reserved for the MAX9814 `OUT`.
- The onboard `SW_A`/`SW_B` still work if the cover is off. Firmware may treat them as aliases of the case buttons.

## Planned Firmware Modules

1. `wifi_provision.py` — Soft-AP captive portal + `/config.json` persistence + mDNS/backend registration
2. `audio_fft.py` — ADC sampling + DC bias removal (~1.25V MAX9814 bias) + 16-band logarithmic FFT
3. `sync_client.py` — Polls/subscribes to Pi 5 `/api/device/now-playing` (and reports Button A/B actions)
4. `display.py` — Renders `VISUALIZER`, `PIXEL_ART` (8-bit idle/art), `SPECTRUM`, and `ARTWORK` modes directly onto the Interstate 75 HUB75 framebuffer with bright LED color themes (`RAINBOW`, `NEON`, `CYBERPUNK`, `FIRE`, `OCEAN`, `YTM_RED`, or optional `ARTWORK`)
