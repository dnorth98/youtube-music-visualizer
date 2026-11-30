# Raspberry Pi 5 ↔ Interstate 75 W (RP2350) Protocol

This document defines the communication and provisioning contract between the **Raspberry Pi 5 backend** and one or more **Interstate 75 W (RP2350)** matrix controllers.

## 1. Wi-Fi Provisioning & Backend Registration

Because the Interstate 75 W runs headless behind an LED matrix panel, first-time setup uses a captive-portal Access Point followed by LAN registration:

1. **Boot / Config Check**:
   - Firmware checks flash storage (`/config.json`) for saved Wi-Fi credentials (`ssid`, `password`) and `backend_url`.
   - If missing or connection fails after 3 retries, the RP2350 starts a soft-AP (`YTM-Matrix-XXXX`) with a lightweight HTTP setup page on `192.168.4.1`.
   - The matrix displays `SETUP` + the AP name/PIN in scrolling 3×5 pixel text.
2. **Station Join & Backend Discovery**:
   - Once Wi-Fi credentials are saved, the Interstate 75 W connects to the home WLAN.
   - If `backend_url` was not explicitly configured, the device queries mDNS for `_ytm-viz._tcp.local.` (advertised by the Pi 5 backend) or falls back to the user-entered Pi 5 IP/hostname.
3. **Device Registration (`POST /api/devices/register`)**:
   - Device sends:
     ```json
     {
       "device_id": "i75w-e6632891",
       "name": "Living Room Matrix",
       "ip": "192.168.1.42",
       "firmware_version": "0.1.0",
       "matrix": { "width": 32, "height": 32 },
       "capabilities": ["rgb888_art", "max9814_mic"]
     }
     ```
   - Backend responds with assigned display settings (`display_mode`, `color_theme`, `pixel_art_scene`, `text_style`, `selected_speaker_id`, `brightness`, `poll_url`, `poll_interval_ms`).
   - `GET /api/devices` lists active registered devices.

## 2. Now-Playing Metadata & Artwork Transport

### Implemented Pull Endpoint (`GET /api/device/now-playing`)

Available today on the FastAPI backend (`?include_art=true` includes the 32×32 RGB888 cover buffer):

```json
{
  "active": true,
  "state": "PLAYING",
  "title": "Midnight City",
  "artist": "M83",
  "album": "Hurry Up, We're Dreaming",
  "speaker": "Whole Home",
  "is_group": true,
  "position_sec": 32.4,
  "duration_sec": 243.0,
  "display_mode": "VISUALIZER",
  "color_theme": "RAINBOW",
  "pixel_art_scene": "AUTO",
  "text_style": "STATIC",
  "brightness": 0.95,
  "active_speaker_count": 3,
  "palette": [
    [255, 45, 95],
    [0, 235, 255],
    [255, 230, 80]
  ],
  "artwork_rgb888_b64": "<optional base64 of 3072 raw RGB bytes>"
}
```

### Hardware Button Control Endpoints (Interstate 75 W `SW_A` / `SW_B` & Case Buttons)

- `POST /api/hardware/button/a` — Cycles through currently **active** speakers (`PLAYING` / `BUFFERING` / `PAUSED`), pins the selected speaker, ensures `VISUALIZER` mode, and displays a 3.0s static full-screen speaker name OSD before returning to a clean track + artist + spectrum screen (no persistent speaker clutter). Persists selection to `config.json`.
- `POST /api/hardware/button/b` — Toggles between `VISUALIZER` and `PIXEL_ART` (animated 8-bit video game art) and persists to `config.json`.
- `POST /api/hardware/button/a-long` (~0.8s hold on the Interstate 75 W) — Cycles display brightness (`100%` → `65%` → `35%` → `15%`) and persists to `config.json`.
- `POST /api/hardware/button/b-long` (~0.8s hold on the Interstate 75 W) — Cycles `color_theme` (`RAINBOW` → `NEON` → `CYBERPUNK` → `FIRE` → `OCEAN` → `YTM_RED` → `ARTWORK`) and persists to `config.json`.
- **Backend Config Inspection**: `GET /api/config` returns the active `config.json` path and persisted settings.

### Design Notes for RP2350 Efficiency

- **Local Audio Loop**: Spectrum analysis stays on the RP2350 using the MAX9814 analog input so beat reactivity has sub-10 ms latency independent of Wi-Fi jitter.
- **Metadata Push/Poll**: Track metadata, speaker name, palette, and 32×32 cover art (3,072 bytes raw RGB888, or 2,048 bytes RGB565 on-device) only need to transfer when a track changes or playback pauses/resumes, plus light periodic position syncs.
- **Planned Push Channel**: A lightweight WebSocket endpoint (`/ws/device/{device_id}`) will push track-change JSON events and binary artwork frames immediately when `CastMonitor` receives a Cast media status update.
