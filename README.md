# YouTube Music 32×32 LED Matrix Visualizer

Monorepo for capturing **YouTube Music** now-playing metadata and **Google Nest** speaker info on a **Synology NAS (DSM 7 Container Manager / Docker)**, **Raspberry Pi 5**, or Windows/macOS dev machine, controlling and previewing it via a mobile-first **PWA Web UI & 32×32 LED Matrix Emulator**, and driving a real **Adafruit 32×32 RGB LED Matrix** with a **Pimoroni Interstate 75 W (RP2350)** + **MAX9814** microphone amplifier inside a glue-free 3D-printed enclosure.

![YTM Matrix Web UI & 32×32 LED Matrix Emulator](docs/images/ui-dashboard.jpg)

## Hardware Target

- **Display**: Adafruit 32×32 RGB LED Matrix Panel (HUB75, 1/16 scan)
- **Controller**: Pimoroni Interstate 75 W (RP2350 + RM2 Wi-Fi, USB-C powered)
- **Audio Sensor**: MAX9814 electret mic amplifier on `A0` / `GP26` (zero-latency on-device 16-band FFT bars)
- **External Case Buttons**: Upper tactile switch **Button A** (`A1` / `GP27`) and lower tactile switch **Button B** (`INT` / `GP19`), aliased to onboard `SW_A` / `SW_B`
- **Backend Host**: Synology NAS (DSM 7 Container Manager, recommended), Raspberry Pi 5 (Debian 12), or desktop Python 3.11+
- **Playback Targets**: Google Nest speakers & Cast speaker groups (`pychromecast`)

## Repository Structure

```text
.
├── .github/workflows/
│   └── docker.yml            # Multi-arch (linux/amd64 + linux/arm64) GHCR Docker image build
├── Dockerfile                # Container image definition (Python 3.11 + backend + emulator)
├── docker-compose.yml        # Synology Container Manager / Docker Compose deployment
├── .dockerignore
├── backend/
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── src/ytm_visualizer/
│   │   ├── art_pack_broforce.py  # Broforce 8-bit art pack (9 animated 32x32 scenes)
│   │   ├── art_pack_scifi.py     # 8-Bit Sci-Fi & Movies pack (9 animated 32x32 scenes)
│   │   ├── art_pack_synthwave.py # 80s Neon / Synthwave pack (9 animated 32x32 scenes)
│   │   ├── art_pack_christmas.py # Christmas pack (9 animated 32x32 scenes)
│   │   ├── artwork.py        # Bright LED color theme palettes (HSV/RGB)
│   │   ├── audio_sync.py     # Remote YouTube Music FFT pre-computation (yt-dlp + ffmpeg) & procedural fallback
│   │   ├── cast_monitor.py   # Passive, non-destructive Google Nest Cast discovery + playback tracking
│   │   ├── cli.py            # `scan` and `serve` CLI commands
│   │   ├── config.py         # Atomic JSON config persistence + `YTM_VIZ_*` env var overrides
│   │   ├── mdns.py           # Optional `_ytm-viz._tcp.local.` mDNS advertiser
│   │   ├── mock_source.py    # Offline multi-speaker Nest + YouTube Music demo simulator
│   │   ├── models.py         # Shared Pydantic v2 models & compact device payload schema
│   │   ├── pixel_art.py      # 5 animated 8-bit art packs (Classic Arcade, Broforce, 8-Bit Sci-Fi, 80s Neon, Christmas — 45 scenes)
│   │   ├── renderer.py       # Pure-Python 32x32 RGB888 framebuffer + 3x5 font + animated icon OSDs
│   │   └── server.py         # FastAPI REST endpoints + `/api/device/*` + 25 FPS WS emulator stream
│   └── tests/                # Backend unit & API integration tests
├── docs/
│   ├── images/               # Web UI, 8-bit art gallery & settings screenshots
│   └── protocol.md           # Backend <-> Interstate 75 W Wi-Fi provisioning & API protocol
├── emulator/
│   ├── index.html            # Mobile-first PWA controller + collapsible 32x32 LED matrix preview
│   ├── styles.css
│   ├── app.js
│   ├── manifest.webmanifest
│   └── icon.svg
├── enclosure/
│   ├── README.md             # Enclosure print guide, filament colors, BOM & OpenSCAD overview
│   ├── ASSEMBLY.md           # Illustrated step-by-step build & wiring instructions
│   ├── 3d-printer/           # Pre-sliced Bambu Studio .3mf print projects
│   ├── stl/                  # Ready-to-slice support-free STL files
│   ├── images/               # CAD renders & assembly diagrams used in ASSEMBLY.md
│   └── *.scad                # Parametric OpenSCAD sources (config.scad, export_all.ps1, ...)
└── firmware/
    ├── README.md             # Interstate 75 W (RP2350) + MAX9814 + Button A/B wiring & firmware notes
    ├── main.py               # Boot sequence, Wi-Fi/backend loops, button coalescing & 30 FPS renderer
    ├── buttons.py            # Instant-press + lockout debounced `GP27`/`GP19` (`SW_A`/`SW_B`) handler
    ├── wifi_provision.py     # Flash `/config.json`, Matrix Studio captive portal (`192.168.4.1`) & Wi-Fi helper
    ├── audio_fft.py          # `GP26` (`ADC0`) sampling, DC bias removal, 16-band log FFT + peak hold
    ├── sync_client.py        # Non-blocking keep-alive HTTP/1.1 client for `/api/device/*` & `/api/devices/register`
    ├── display.py            # Native 32x32 PicoGraphics renderer matching all backend modes, styles & OSDs
    ├── pixel_art.py          # Lightweight 4-pack 8-bit art dispatcher (lazy load/unload for all 4 packs)
    ├── art_classic.py        # Classic Arcade 8-bit art pack (9 animated scenes, loaded lazily)
    ├── art_broforce.py       # Broforce 8-bit art pack (9 animated scenes, loaded lazily)
    ├── art_scifi.py          # 8-Bit Sci-Fi & Movies pack (9 animated scenes, loaded lazily)
    ├── art_synthwave.py      # 80s Neon / Synthwave pack (9 animated scenes, loaded lazily)
    ├── art_christmas.py      # Christmas pack (9 animated scenes, loaded lazily)
    └── tests/                # Host-side MicroPython portability & firmware tests
```

## Features & Display Modes

- **3 Display Modes** (selectable in the web UI or cycled via **Button B**):
  1. **`YTM Vis` (`VISUALIZER`)**: Pure-black `#000000` background with crisp static flip-card (or scrolling) Track Title + Artist, centered pulsing `||` pause icon, 1 px bottom progress bar, and 16-band audio spectrum bars. Selecting `YTM Vis` when the pinned speaker is idle automatically switches to the first playing speaker—or plays a two-phase `YTM VIS` → sleeping-note `IDLE` OSD before returning to 8-bit art.
  2. **`Visualizer` (`VISUALIZER_ONLY`)**: Standalone audio-reactive visualizer for a turntable or ambient listening with **no Google Cast track info** and a subtle dim row-31 breathing floor glow when silent. Includes **4 styles**: **`Bars`**, **`Mirror`**, **`Dots`**, and **`Wave`**.
  3. **`8-Bit Art` (`PIXEL_ART`)**: **5 switchable art packs** (app-selectable) totaling **45 animated 32×32 scenes**, each with 9 scenes + `AUTO` cycling (and an animated chasing-arrows `AUTO` OSD). Shown automatically whenever a pinned Nest speaker stops or goes idle:
     - **Classic**: `Mario`, `Zelda Cave`, `Donkey Kong`, `Galaga`, `Space Invaders`, `Tetris`, `Pac-Man`, `Duck Hunt`, `Breakout`
     - **Broforce**: `Rambro`, `Chopper`, `Red Barrel`, `Freedom Eagle`, `Brominator`, `Brodator`, `The Brode`, `Checkpoint`, `Hellfire`
     - **8-Bit Sci-Fi**: `Lightsaber`, `DeLorean`, `Ghostbusters`, `Matrix Rain`, `TRON Cycles`, `E.T. Moon`, `T-Rex Storm`, `TARDIS`, `HAL 9000`
     - **80s Neon**: `Outrun Sun`, `Cassette`, `Boombox`, `Neon Palms`, `Vinyl Spin`, `Arcade Cab`, `Neon Flamingo`, `Retro TV`, `K.I.T.T.`
     - **Christmas**: `String Lights`, `Cozy Hearth`, `Snow Globe`, `Pixel Wreath`, `Reindeer Sleigh`, `Candy Cane`, `Pine Tree`, `Window Candle`, `Present Train`
- **Mode-Switch & Status Icon OSDs**:
  - Mode transitions flash synced 2.5 s icon overlays: red YouTube Music logo (`YTM VIS`), spinning wooden vinyl turntable (`VISUAL`), and mini falling-block Tetris (`8-BIT`).
  - Boot Wi-Fi connecting screen (`WIFI` / `1/3`) animates a 3-arc radar icon.
- **Mode-Specific Hardware Buttons (A & B)**:
  - **Button A (short press)**:
    - In `YTM Vis`: cycles active Nest speakers (`3.0 s` speaker OSD).
    - In `Visualizer Only`: cycles style (**`Bars` → `Mirror` → `Dots` → `Wave`**) with a live style preview OSD.
    - In `8-Bit Art`: cycles the 9 pixel-art scenes and `AUTO` cycle of the active art pack with an `ART` OSD *(switching between the 4 art packs is done in the web UI)*.
  - **Button B (short press)**: cycles **`YTM Vis` → `Visualizer Only` → `8-Bit Art`**.
  - **Button A (long press ~0.85 s)**: cycles panel brightness (**`100%` → `65%` → `35%` → `15%`**).
  - **Button B (long press ~0.85 s)**: cycles color themes (**`Rainbow` → `Neon` → `Cyberpunk` → `Fire` → `Ocean` → `YTM Red`**) with a swatch OSD.
  - **Button A + B (hold ~3 s)**: launches the **Matrix Studio** Soft-AP Wi-Fi setup portal (`YTM-Matrix-XXXX`, password `ytmsetup`, at `192.168.4.1`).
- **Mobile-First PWA Web UI & Emulator**:
  - Installable as a phone home-screen app, with collapsible 32×32 LED matrix preview, active Nest speaker picker, passive **Rescan** (reads receiver status without ever launching Cast apps or disturbing TVs/displays), 4-pack **8-Bit Art** selector + 3×3 live preview gallery, and MAX9814 mic sensitivity slider.

### Web UI & 8-Bit Art Gallery

| 8-Bit Art Gallery — Classic | 8-Bit Art Gallery — Sci-Fi | Display & Hardware Settings |
| :---: | :---: | :---: |
| ![8-Bit Art Gallery — Classic Pack](docs/images/ui-art-classic.png) | ![8-Bit Art Gallery — Sci-Fi Pack](docs/images/ui-art-scifi.png) | ![Settings Drawer](docs/images/ui-settings.png) |

## 3D-Printed Enclosure & Assembly

Everything needed to print and assemble the glue-free Neo-Retro desktop enclosure (designed for **Bambu Lab P2S**) lives in [`enclosure/`](enclosure/):

- **[Illustrated Step-by-Step Assembly Guide](enclosure/ASSEMBLY.md)** — BOM, wiring table, and visual step-by-step instructions
- **[Enclosure Print Guide & OpenSCAD Files](enclosure/README.md)** — STL breakdown, filament colours, and parametric CAD sources
- **[Bambu Studio Print Projects](enclosure/3d-printer/)** — pre-sliced `.3mf` files ([`Visualizer Case.3mf`](enclosure/3d-printer/Visualizer%20Case.3mf) and [`Visualizer - Diffusers.3mf`](enclosure/3d-printer/Visualizer%20-%20Diffusers.3mf))

| Front 3/4 View | Exploded Assembly |
| :---: | :---: |
| ![Neo-Retro Hi-Fi Enclosure Front 3/4 View](enclosure/images/cad_front_34.png) | ![Exploded Assembly View](enclosure/images/cad_exploded.png) |

---

## Quick Start (Local Development)

### 1. Create a Virtual Environment & Install

```bash
python3 -m venv --system-site-packages .venv
# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1

pip install -r backend/requirements.txt
pip install -e backend
```

### 2. Scan Your LAN for Google Nest Speakers

```bash
python -m ytm_visualizer scan --timeout 8
```

### 3. Launch the Backend & Emulator UI

Live Google Nest mode:

```bash
python -m ytm_visualizer serve --host 127.0.0.1 --port 8000 --no-mdns
```

Offline Mock / Demo mode (no Nest speakers required):

```bash
python -m ytm_visualizer serve --mock --no-mdns
```

Open `http://127.0.0.1:8000` in your browser.

---

## Configuration (`config.json` & Environment Variables)

Settings changed through the web UI or hardware buttons persist automatically to `~/.config/ytm-visualizer/config.json` (override path with `--config /path/to/config.json` or `YTM_VIZ_CONFIG`).

Optional environment variable overrides (`YTM_VIZ_*`):
- `YTM_VIZ_CONFIG` (path to `config.json`)
- `YTM_VIZ_COOKIES_PATH` (optional path to Netscape `cookies.txt` for `yt-dlp`; auto-detected at `/config/cookies.txt`)
- `YTM_VIZ_EMULATOR_DIR` (path to `emulator/` static assets, set to `/app/emulator` in Docker)
- `YTM_VIZ_PORT` (HTTP listen port in Docker container; default `8000`)
- `YTM_VIZ_SOURCE` (`CAST` | `MOCK`)
- `YTM_VIZ_DISPLAY_MODE` (`VISUALIZER` | `VISUALIZER_ONLY` | `PIXEL_ART`)
- `YTM_VIZ_COLOR_THEME` (`RAINBOW` | `NEON` | `CYBERPUNK` | `FIRE` | `OCEAN` | `YTM_RED`)
- `YTM_VIZ_ART_PACK` (`CLASSIC` | `BROFORCE` | `SCIFI` | `SYNTHWAVE` | `CHRISTMAS` | `ALL`)
- `YTM_VIZ_PIXEL_ART_SCENE` (`AUTO` or any scene ID from the 4 art packs, e.g. `MARIO`, `RAMBRO`, `LIGHTSABER`, `OUTRUN_SUN`, ...)
- `YTM_VIZ_TEXT_STYLE` (`STATIC` | `SCROLL`)
- `YTM_VIZ_VISUALIZER_STYLE` *(configured via UI / Button A / `config.json`)*
- `YTM_VIZ_BRIGHTNESS` (`0.1`..`1.0`)
- `YTM_VIZ_MIC_SENSITIVITY` (`0.2`..`3.0`)
- `YTM_VIZ_YOUTUBE_MUSIC_ONLY` (`true` | `false`)
- `YTM_VIZ_AUDIO_MODE` (`SIMULATED` | `MIC` | `OFF`)
- `YTM_VIZ_SELECTED_SPEAKER_ID` (speaker ID or `auto`)

---

## Deploying on Synology NAS (DSM 7 Container Manager)

A multi-arch container image (`linux/amd64` + `linux/arm64`) is built automatically by GitHub Actions ([`.github/workflows/docker.yml`](.github/workflows/docker.yml)) whenever backend/emulator changes land on `main` and published to GitHub Container Registry (`ghcr.io/dnorth98/youtube-music-visualizer:latest`).

The prebuilt image is public on GHCR, so **no GitHub account or login token is required** to pull it. *(If you fork this repo privately, create a `read:packages` PAT and run `sudo docker login ghcr.io` on your NAS first.)*

### Prerequisites
- Install **Container Manager** from DSM **Package Center** (this automatically creates the `/docker` shared folder). **Git Server is not required.**

### 1. Create the Folder Structure
In DSM **File Station**, open the **`docker`** shared folder and create:
```text
/docker/ytm-visualizer/config
```
*(Full disk path: `/volume1/docker/ytm-visualizer/config` — stores persistent `config.json` settings across container updates.)*

### 2. Create the Container Manager Project
1. Open **DSM Main Menu → Container Manager → Project → Create**.
2. Fill in the Project settings:
   - **Project name**: `ytm-visualizer`
   - **Path**: `/docker/ytm-visualizer`
   - **Source**: choose **Create docker-compose.yml** and paste [`docker-compose.yml`](docker-compose.yml):
     ```yaml
     services:
       ytm-visualizer:
         image: ghcr.io/dnorth98/youtube-music-visualizer:latest
         pull_policy: always
         container_name: ytm-visualizer
         network_mode: host
         restart: unless-stopped
         environment:
           - TZ=America/New_York
           - YTM_VIZ_PORT=8000
           - YTM_VIZ_CONFIG=/config/config.json
         volumes:
           - ./config:/config
     ```
3. Click **Next**. On **Web portal settings**, leave **Set up web portal via Web Station** **unchecked** and click **Next → Done**.
   > `network_mode: host` is required so `pychromecast` can receive LAN multicast mDNS from your Google Nest speakers, and it binds port `8000` directly on your NAS IP. If port `8000` is already used by another service, change `YTM_VIZ_PORT` in `docker-compose.yml`.

### 3. Verify & Point Your Interstate 75 W Panel
1. Open `http://<synology-ip>:8000` in your browser and confirm your Google Nest speakers show up under **Nest Speakers** (tap **Rescan** if needed).
2. On the Interstate 75 W, hold **Button A + B** (~3 s) to open the setup portal and set **Visualizer Server URL** to `http://<synology-ip>:8000`.
3. *(Optional, if migrating from a Raspberry Pi)* Stop the old Pi service:
   ```bash
   sudo systemctl disable --now ytm-visualizer
   ```

### 4. Updating the Synology Container Later
Container Manager **Projects** don't expose a one-click pull button unless `pull_policy: always` triggers on **Build**, so pick whichever method you prefer after GitHub Actions finishes a new build:

- **Option A — 1-Click Update in DSM Control Panel (Recommended, no SSH needed later)**:
  1. One-time setup: open **DSM Control Panel → Task Scheduler → Create → Scheduled Task → User-defined script**.
  2. Name it **`Update YTM Visualizer`**, set **User** to **`root`**, and **uncheck Enabled** (so it only runs when you click Run).
  3. Under **Task Settings → Run command**, paste:
     ```bash
     cd /volume1/docker/ytm-visualizer && docker compose pull && docker compose up -d
     ```
  4. Whenever you want to update, open **Task Scheduler**, select **`Update YTM Visualizer`**, and click **Run** (your `/config/config.json` is preserved).

- **Option B — Pure Container Manager UI (No Task Scheduler or SSH)**:
  - **If `pull_policy: always` is in your Project's `docker-compose.yml`**: open **Container Manager → Project → `ytm-visualizer` → Action → Stop**, wait for it to stop, then click **Action → Build** *(or **Reset**)* — Compose will pull the newer `latest` digest automatically.
  - **Without `pull_policy: always`**:
    1. **Container Manager → Project → `ytm-visualizer` → Action → Clean** (stops and removes the container, keeping `/docker/ytm-visualizer/config/config.json` safe).
    2. **Container Manager → Image** → select `ghcr.io/dnorth98/youtube-music-visualizer:latest` → **Delete**.
    3. **Container Manager → Project → `ytm-visualizer` → Action → Build** to pull the fresh `latest` image and recreate the container.

- **Option C — SSH 1-Liner**:
  ```bash
  cd /volume1/docker/ytm-visualizer && sudo docker compose pull && sudo docker compose up -d
  ```

### 5. Optional: YouTube Cookies (`cookies.txt`) for Remote Audio Sync
Try running without cookies first—home residential IPs often work out of the box, and cookies are only needed if YouTube rate-limits `yt-dlp` or triggers a *"Sign in to confirm you're not a bot"* check.

- **Option A — Browser Extension (Chrome / Edge / Firefox)**:
  1. Install **Get cookies.txt LOCALLY** (Chrome/Edge) or **cookies.txt** (Firefox) and enable **Allow in Incognito / Private**.
  2. Open a **new Incognito/Private window** (keeps YouTube from rotating/expiring your exported session while you browse normally).
  3. Sign in at `https://music.youtube.com`, then navigate to `https://music.youtube.com/robots.txt` in that same tab and click **Export** in the extension to save `cookies.txt` (Netscape format).
  4. Close the Incognito window **without** clicking Sign Out.
- **Option B — `yt-dlp` CLI (Firefox)**:
  ```bash
  python -m yt_dlp --cookies-from-browser firefox --cookies cookies.txt --skip-download "https://music.youtube.com"
  ```

Place the exported file at `/docker/ytm-visualizer/config/cookies.txt` on your NAS (mounted as `/config/cookies.txt` in the container). The backend detects it automatically with no container restart required (or override the path via `YTM_VIZ_COOKIES_PATH`). **Never commit `cookies.txt` to Git.**

---

## Flashing & Managing Firmware with Thonny (Interstate 75 W RP2350)

The panel runs Pimoroni MicroPython on the Interstate 75 W (RP2350). You can upload and manage its files visually using **Thonny** (`https://thonny.org`), without `mpremote`:

### 1. First-Time MicroPython `.uf2` Flash *(Skip if already running Pimoroni MicroPython)*
1. Download the latest **Pimoroni Interstate 75 W (RP2350)** MicroPython `.uf2` firmware from Pimoroni's GitHub Releases (`pimoroni-interstate75_rp2350-...-micropython.uf2`).
2. Plug the panel into your computer over USB-C, hold **`BOOT`** (`B` pinhole on the rear cover), tap **`RST`** (`R` pinhole), and release `BOOT`. A `RP2350` USB drive appears.
3. Drag and drop the `.uf2` file onto the `RP2350` drive — the board reboots automatically into MicroPython.

### 2. Connect in Thonny
1. Open **Thonny** and turn on the file browser via **View → Files**.
2. In the bottom-right interpreter selector, choose **MicroPython (Raspberry Pi Pico)** (or **Run → Configure interpreter...** → select **MicroPython (Raspberry Pi Pico)** and your USB COM/`ttyACM` port).
3. Click the red **Stop / Restart backend** button (`Ctrl+F2`) so Thonny pauses `main.py` and shows the `>>>` prompt in the Shell pane, and the **Raspberry Pi Pico** `/` root filesystem appears in the bottom-left pane.

### 3. Upload Firmware Files
1. In the top-left (**This computer**) pane, open this repo's **`firmware/`** folder.
2. Select all **11 runtime `.py` files** (do **not** upload `tests/` or `README.md`):
   - `main.py`
   - `buttons.py`
   - `wifi_provision.py`
   - `audio_fft.py`
   - `sync_client.py`
   - `display.py`
   - `pixel_art.py`
   - `art_classic.py`
   - `art_broforce.py`
   - `art_scifi.py`
   - `art_synthwave.py`
3. Right-click the selection and choose **Upload to /** (confirm overwrite if prompted). Your saved **`/config.json`** on the board is left untouched.
4. Click inside the **Shell** pane and press **`Ctrl+D`** (or power-cycle the panel) to boot into the updated firmware and watch live startup/Wi-Fi logs in real time.

> **Troubleshooting in Thonny**: You can double-click `/config.json` directly in Thonny's bottom-left device pane to inspect or edit `ssid`, `backend_url`, or `rotation`, or right-click → **Delete** it to trigger fresh first-boot **Matrix Studio** setup mode (just like holding **Button A + B** for ~3 seconds).

For full wiring tables, GPIO pin assignments (`A0=GP26`, `A1=GP27`, `INT=GP19`), and `mpremote` CLI upload commands, see [`firmware/README.md`](firmware/README.md).

---

## Deploying on Raspberry Pi 5 (Debian 12 Bookworm)

### 1. Install Debian 12 Prerequisites

```bash
sudo apt update
sudo apt install -y git python3-venv python3-pip libjpeg-dev zlib1g-dev avahi-daemon
```

### 2. Clone & Install the Backend

```bash
cd ~
git clone https://github.com/dnorth98/youtube-music-visualizer.git
cd youtube-music-visualizer

python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip wheel
pip install -r backend/requirements.txt
pip install -e backend
```

### 3. Verify Discovery & Manual Run

```bash
python -m ytm_visualizer scan --timeout 8
python -m ytm_visualizer serve --host 0.0.0.0 --port 8000 --no-mdns
```

Open `http://<pi-ip>:8000` (or `http://<pi-hostname>.local:8000` if Avahi is configured for IPv4 on your LAN interface) from your browser.

### 4. Auto-Start on Boot (`systemd`)

Create `/etc/systemd/system/ytm-visualizer.service` (replace `pi` with your Linux username if different):

```bash
sudo tee /etc/systemd/system/ytm-visualizer.service > /dev/null <<'EOF'
[Unit]
Description=YouTube Music 32x32 Visualizer Backend
After=network-online.target avahi-daemon.service
Wants=network-online.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/youtube-music-visualizer
ExecStart=/home/pi/youtube-music-visualizer/.venv/bin/python -m ytm_visualizer serve --host 0.0.0.0 --port 8000 --no-mdns
Restart=on-failure
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now ytm-visualizer
sudo systemctl status ytm-visualizer
```

Useful maintenance commands:
```bash
# View live service logs
journalctl -u ytm-visualizer -f

# Pull updates and restart
cd ~/youtube-music-visualizer && git pull && sudo systemctl restart ytm-visualizer

# Inspect persisted settings
cat ~/.config/ytm-visualizer/config.json
```

---

## Running Tests

Run both backend and host-side firmware test suites:

```bash
pytest -v backend/tests firmware/tests
```

## Roadmap

- **Completed — Backend & Mobile-First Emulator (`backend/`, `emulator/`)**: Passive Google Nest Cast capture (`pychromecast`), 32×32 RGB888 renderer, 3 display modes (`YTM Vis`, `Visualizer Only` with `Bars`/`Mirror`/`Dots`/`Wave`, `8-Bit Art` with 4 switchable packs & 36 animated scenes), 6 color themes, FastAPI REST + compact `/api/device/*` API, 25 FPS WebSocket stream, persistent `config.json`, and PWA web UI.
- **Completed — Interstate 75 W RP2350 Firmware (`firmware/`)**: MAX9814 `GP26` ADC + 16-band log FFT, native PicoGraphics HUB75 renderer with synced icon OSDs, Matrix Studio Soft-AP captive Wi-Fi setup portal, keep-alive polling, and hardware Button A/B gestures (`GP27`/`GP19`).
- **Completed — Glue-Free 3D-Printed Enclosure (`enclosure/`)**: Parametric OpenSCAD design, support-free STLs, Bambu Studio `.3mf` projects, and [illustrated assembly guide](enclosure/ASSEMBLY.md).
- **Completed — Synology NAS Container Deployment (`Dockerfile`, `docker-compose.yml`, `.github/workflows/docker.yml`)**: Automated multi-arch GHCR builds and DSM 7 Container Manager setup.
- **Future Enhancements**:
  - Reliable LAN mDNS auto-discovery across Windows/Pi/NAS/RP2350 networks so `backend_url` doesn't require a manual IP.
  - Optional Cast device-type filter to hide TV/Chromecast video targets from the speaker picker while still keeping discovery passive.
  - Additional 8-bit art scenes and `Visualizer Only` animations.

---

## License

MIT License — see [LICENSE](LICENSE).
