# YouTube Music 32×32 LED Matrix Visualizer

Monorepo for capturing **YouTube Music** now-playing metadata and **Google Nest** speaker info on a **Raspberry Pi 5** (or Windows/macOS dev machine), previewing it on a local **32×32 RGB LED Matrix Emulator**, and driving an **Adafruit 32×32 RGB LED Matrix** via a **Pimoroni Interstate 75 W (RP2350)** + **MAX9814** microphone amplifier.

## Hardware Target

- **Display**: Adafruit 32×32 RGB LED Matrix Panel (HUB75)
- **Controller**: Pimoroni Interstate 75 W (RP2350 + RM2 Wi-Fi/BLE, USB-C powered)
- **Audio Sensor**: MAX9814 electret mic amplifier module (analog ADC sampling on the RP2350 for zero-latency FFT bars)
- **Backend Host**: Raspberry Pi 5 running Python 3.11+
- **Playback Targets**: Google Nest speakers & Cast speaker groups (`pychromecast`)

## Repository Structure

```text
.
├── backend/
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── src/ytm_visualizer/
│   │   ├── artwork.py        # Non-blocking cover fetch, 32x32/12x12 downsample, bright color themes
│   │   ├── cast_monitor.py   # Google Nest mDNS discovery + active YouTube Music speaker matching
│   │   ├── cli.py            # `scan` and `serve` CLI commands
│   │   ├── config.py         # Atomic JSON config persistence + `YTM_VIZ_*` env var overrides
│   │   ├── mock_source.py    # Offline multi-speaker Nest + YouTube Music demo simulator
│   │   ├── models.py         # Shared Pydantic v2 models & device payload schema
│   │   ├── pixel_art.py      # Animated 32x32 8-bit arcade scenes (9 iconic games/classics)
│   │   ├── renderer.py       # Pure-Python 32x32 RGB888 framebuffer + 3x5 font + pure-black modes + OSD
│   │   └── server.py         # FastAPI REST endpoints + A/B hardware button handlers + 25 FPS WS stream
│   └── tests/                # Unit & integration test suite
├── docs/
│   └── protocol.md           # Pi 5 <-> Interstate 75 W Wi-Fi provisioning & streaming protocol
├── emulator/
│   ├── index.html            # Local 32x32 HUB75 LED matrix emulator & inspector UI
│   ├── styles.css
│   └── app.js
├── enclosure/
│   ├── README.md             # Enclosure print guide, filament colors, BOM & OpenSCAD overview
│   ├── ASSEMBLY.md           # Illustrated step-by-step build & wiring instructions
│   ├── 3d-printer/           # Pre-sliced Bambu Studio .3mf print projects
│   ├── stl/                  # Ready-to-slice support-free STL files
│   ├── images/               # CAD renders & assembly diagrams used in ASSEMBLY.md
│   └── *.scad                # Parametric OpenSCAD sources (config.scad, export_all.ps1, ...)
└── firmware/
    └── README.md             # Interstate 75 W (RP2350) + MAX9814 wiring & firmware roadmap
```

## 3D-Printed Enclosure & Assembly

Everything needed to print and assemble the glue-free Neo-Retro desktop enclosure (designed for **Bambu Lab P2S**) lives in [`enclosure/`](enclosure/):

- **[Illustrated Step-by-Step Assembly Guide](enclosure/ASSEMBLY.md)** — BOM, wiring table, and visual step-by-step instructions
- **[Enclosure Print Guide & OpenSCAD Files](enclosure/README.md)** — STL breakdown, filament colours, and parametric CAD sources
- **[Bambu Studio Print Projects](enclosure/3d-printer/)** — pre-sliced `.3mf` files ([`Visualizer Case.3mf`](enclosure/3d-printer/Visualizer%20Case.3mf) and [`Visualizer - Diffusers.3mf`](enclosure/3d-printer/Visualizer%20-%20Diffusers.3mf))

## Quick Start

### 1. Create a Virtual Environment & Install

```bash
python3 -m venv --system-site-packages .venv
# Linux / Raspberry Pi 5:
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

### 3. Launch the Local 32×32 LED Matrix Emulator

Live Google Nest mode:

```bash
python -m ytm_visualizer serve --host 127.0.0.1 --port 8000
```

Offline Mock / Demo mode (no Nest speakers required):

```bash
python -m ytm_visualizer serve --mock
```

Open `http://127.0.0.1:8000` in your browser to inspect:
- Realistic 32×32 RGB LED panel preview (Round LEDs / Square Pixels, LED Glow, Grid, Brightness)
- **Onboard Button A & Button B** (`SW_A` cycles active speakers with a 3.0s static full-screen speaker OSD before settling into the clean visualizer; `SW_B` toggles Visualizer ↔ 8-Bit Art; keyboard shortcuts `A` / `B`)
- **4 matrix display modes**: `Visualizer` (pure black, static track/artist cards or scroll + spectrum bars), `8-Bit Art` (Mario, Zelda Cave, Donkey Kong, Galaga, Space Invaders, Tetris, Pac-Man, Duck Hunt, Breakout — also shown automatically when idle), `Spectrum`, `Artwork`
- **Live 8-Bit Art Gallery**: 3×3 animated preview grid for all 9 pixel-art scenes right in the emulator UI
- **Bright LED color themes**: `Rainbow`, `Neon`, `Cyberpunk`, `Fire`, `Ocean`, `YTM Red`, or optional `Artwork`
- **Google Nest speaker selector** (`Auto` active speaker/group or pin a specific Nest speaker)
- **MAX9814 audio preview**: `Simulated` beat-reactive bands or live `Browser Mic` 16-band Web Audio FFT
- Live `/api/device/now-playing` JSON payload preview for the Interstate 75 W

## Configuration (`config.json` & Environment Variables)

Settings updated through the web UI or hardware buttons persist automatically to `~/.config/ytm-visualizer/config.json` (override path with `--config /path/to/config.json` or `YTM_VIZ_CONFIG`).

Optional environment variable overrides (`YTM_VIZ_*`) take precedence at startup:
- `YTM_VIZ_SOURCE` (`CAST` | `MOCK`)
- `YTM_VIZ_DISPLAY_MODE` (`VISUALIZER` | `VISUALIZER_ONLY` | `PIXEL_ART`)
- `YTM_VIZ_COLOR_THEME` (`RAINBOW` | `NEON` | `CYBERPUNK` | `FIRE` | `OCEAN` | `YTM_RED`)
- `YTM_VIZ_PIXEL_ART_SCENE` (`AUTO` | `MARIO` | `ZELDA_CAVE` | `DONKEY_KONG` | `GALAGA` | `SPACE_INVADERS` | `TETRIS` | `PACMAN` | `DUCK_HUNT` | `BREAKOUT`)
- `YTM_VIZ_TEXT_STYLE` (`STATIC` | `SCROLL`)
- `YTM_VIZ_BRIGHTNESS` (`0.1`..`1.0`)
- `YTM_VIZ_MIC_SENSITIVITY` (`0.2`..`3.0`)
- `YTM_VIZ_YOUTUBE_MUSIC_ONLY` (`true` | `false`)
- `YTM_VIZ_AUDIO_MODE` (`SIMULATED` | `MIC` | `OFF`)
- `YTM_VIZ_SELECTED_SPEAKER_ID` (speaker ID or `auto`)

## Deploying on Synology NAS (DSM 7 Container Manager)

A multi-arch container image (`linux/amd64` + `linux/arm64`) is built automatically by GitHub Actions ([.github/workflows/docker.yml](.github/workflows/docker.yml)) whenever backend/emulator changes land on `main` and published to GitHub Container Registry (`ghcr.io/dnorth98/youtube-music-visualizer:latest`).

### Prerequisites
- Install **Container Manager** from DSM **Package Center** (this automatically creates the `/docker` shared folder). **Git Server is not required.**

### 1. Verify the GitHub Actions Build
In your GitHub repository → **Actions**, confirm **Build & Publish Docker Image (GHCR)** finished with a green checkmark on `main`.

### 2. Create a Read-Only GitHub Token
1. Go to GitHub → **Settings → Developer settings → Personal access tokens → Tokens (classic)**.
2. Click **Generate new token (classic)**.
3. Check **only** the **`read:packages`** scope (do **not** grant `repo` or `write:packages`).
4. Click **Generate token** and copy the token (`ghp_...`).

### 3. Log Synology into `ghcr.io` via SSH (One-Time)
> **Why SSH instead of the Registry GUI?** Container Manager **Projects** run `docker compose` as `root` and read credentials from `/root/.docker/config.json`. Adding `ghcr.io` in DSM's Registry GUI alone often fails with `Head "https://ghcr.io/v2/.../manifests/latest": denied` for private GHCR packages.

1. In DSM, open **Control Panel → Terminal & SNMP**, check **Enable SSH service**, and click **Apply**.
2. SSH into your Synology as your admin user and run:
   ```bash
   sudo docker login ghcr.io -u dnorth98
   ```
3. When prompted for the password, paste your **`read:packages`** token. You should see `Login Succeeded`.
4. *(Optional)* You can disable SSH again in Control Panel once logged in; the credential stays saved in `/root/.docker/config.json`.

### 4. Create the Folder Structure
In DSM **File Station**, open the **`docker`** shared folder and create:
```text
/docker/ytm-visualizer/config
```
*(Full disk path: `/volume1/docker/ytm-visualizer/config` — stores persistent `config.json` settings across container updates.)*

### 5. Create the Container Manager Project
1. Open **DSM Main Menu → Container Manager → Project → Create**.
2. Fill in the Project settings:
   - **Project name**: `ytm-visualizer`
   - **Path**: `/docker/ytm-visualizer`
   - **Source**: choose **Create docker-compose.yml** and paste [docker-compose.yml](docker-compose.yml):
     ```yaml
     services:
       ytm-visualizer:
         image: ghcr.io/dnorth98/youtube-music-visualizer:latest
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

### 6. Verify & Point Your Interstate 75 W Panel
1. Open `http://<synology-ip>:8000` in your browser and confirm your Google Nest speakers show up under **Nest Speakers** (tap **Rescan** if needed).
2. On the Interstate 75 W, hold **Button A + B** (~3 s) to open the setup portal and set **Visualizer Server URL** to `http://<synology-ip>:8000`.
3. *(Optional, if migrating from a Raspberry Pi)* Stop the old Pi service:
   ```bash
   sudo systemctl disable --now ytm-visualizer
   ```

### 7. Updating Later
Whenever backend or emulator changes are pushed to `main` and **Build & Publish Docker Image (GHCR)** finishes on GitHub:
1. Open **Container Manager → Project → `ytm-visualizer`**.
2. Click **Action → Build** (or go to **Image**, pull `ghcr.io/dnorth98/youtube-music-visualizer:latest`, and restart the project).

## Deploying on Raspberry Pi 5 (Debian 12 Bookworm)

### 1. Install Debian 12 Prerequisites

```bash
sudo apt update
sudo apt install -y git python3-venv python3-pip libjpeg-dev zlib1g-dev avahi-daemon
```

> Debian 12 enforces PEP 668 externally-managed Python, so installing inside a `.venv` keeps system Python untouched. `avahi-daemon` ensures `.local` mDNS discovery works reliably for both Google Nest speakers and the Interstate 75 W.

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
python -m ytm_visualizer serve --host 0.0.0.0 --port 8000
```

Open `http://<pi-hostname>.local:8000` (or `http://<pi-ip>:8000`) from your phone on the same Wi-Fi network.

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
ExecStart=/home/pi/youtube-music-visualizer/.venv/bin/python -m ytm_visualizer serve --host 0.0.0.0 --port 8000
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

## Running Tests

```bash
pytest -v backend/tests
```

## Roadmap

1. **Phase 1 (Current)**: Google Nest + YouTube Music capture (`pychromecast`), 32×32 framebuffer renderer, FastAPI + WebSocket backend, local browser LED matrix emulator.
2. **Phase 2**: Pimoroni Interstate 75 W (RP2350) firmware with MAX9814 ADC DMA/FFT sampling, HUB75 DMA refresh, and Wi-Fi provisioning captive portal.
3. **Phase 3**: Device registration (`/api/devices/register`) and low-latency metadata/artwork push from Raspberry Pi 5 to registered Interstate 75 W units.
