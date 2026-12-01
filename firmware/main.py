"""Main Interstate 75 W (RP2350) firmware entrypoint for 32x32 LED Matrix Visualizer."""

import asyncio
import gc

from audio_fft import ADC_PIN, AudioFFTAnalyzer
from buttons import make_hardware_button_controller, ticks_diff, ticks_ms
from display import (
    Interstate75Driver,
    MatrixDisplay,
    next_brightness_level,
    next_color_theme,
)
from sync_client import DeviceState, SyncClient
from wifi_provision import (
    DEFAULT_CONFIG_PATH,
    async_discover_backend_mdns,
    connect_wifi,
    get_device_id,
    load_config,
    run_captive_portal,
    save_config,
)

FIRMWARE_VERSION = "0.1.0"
POLL_INTERVAL_SEC = 2.0
MDNS_RETRY_MS = 10000


class MatrixApp:
    """Coordinates display, MAX9814 FFT, buttons, Wi-Fi provisioning, and Pi 5 sync."""

    def __init__(self, config_path=DEFAULT_CONFIG_PATH):
        self.config_path = config_path
        self.cfg = load_config(config_path)
        self.device_id = get_device_id()

        self.driver = Interstate75Driver(rotation=self.cfg.get("rotation", 0))
        self.display = MatrixDisplay(driver=self.driver, rotation=self.cfg.get("rotation", 0))
        self.buttons = make_hardware_button_controller(self.driver.i75)
        self.audio = AudioFFTAnalyzer(adc_pin=ADC_PIN)
        self.state = DeviceState(brightness=self.cfg.get("brightness", 0.95))

        self.client = None
        self.ip_addr = ""
        self.speaker_overlay = None
        self.local_osd = None
        self.setup_requested = False

        self._boot_ms = ticks_ms()
        self._last_mdns_ms = None
        self._fail_streak = 0
        self._bg_tasks = set()
        self._button_inflight = False
        self._local_overlay_until_ms = None

    def _spawn(self, coro):
        async def _runner():
            try:
                await coro
            finally:
                self._bg_tasks.discard(task)

        task = asyncio.create_task(_runner())
        self._bg_tasks.add(task)
        return task

    async def _enter_setup_portal(self):
        self.cfg["force_setup"] = True
        save_config(self.cfg, self.config_path)
        self.cfg = await run_captive_portal(
            self.display,
            config_path=self.config_path,
            buttons=self.buttons,
        )
        self.display.set_rotation(self.cfg.get("rotation", 0))
        self.state.brightness = self.cfg.get("brightness", 0.95)
        self.setup_requested = False

    async def _ensure_wifi_and_backend(self):
        while True:
            if self.cfg.get("force_setup") or not self.cfg.get("ssid"):
                await self._enter_setup_portal()

            start_ms = ticks_ms()

            def _wifi_status(attempt, total):
                t_sec = ticks_diff(ticks_ms(), start_ms) / 1000.0
                self.display.render_status_screen(
                    "WIFI",
                    "TRY " + str(attempt) + "/" + str(total),
                    color=(0, 235, 255),
                    t_sec=t_sec,
                    brightness=self.state.brightness,
                )

            ip = await connect_wifi(
                self.cfg.get("ssid", ""),
                self.cfg.get("password", ""),
                max_retries=3,
                timeout_sec=12,
                on_status=_wifi_status,
            )
            if ip:
                self.ip_addr = ip
                break

            # Wi-Fi failed after 3 retries -> launch Soft-AP setup portal
            await self._enter_setup_portal()

        await self._resolve_backend()

    async def _resolve_backend(self):
        url = (self.cfg.get("backend_url") or "").strip().rstrip("/")
        if not url:
            self.display.render_status_screen(
                "FINDING",
                "PI 5...",
                color=(0, 235, 255),
                t_sec=0.0,
                brightness=self.state.brightness,
            )
            url = await async_discover_backend_mdns(timeout_ms=3000) or ""
            self._last_mdns_ms = ticks_ms()

        if not url:
            self.client = None
            return

        try:
            self.client = SyncClient(
                backend_url=url,
                device_id=self.device_id,
                device_name=self.cfg.get("device_name", "YTM Matrix"),
                firmware_version=FIRMWARE_VERSION,
            )
            reg = await self.client.register(self.ip_addr)
            if reg is not None:
                self.state.apply_registration(reg)
            need_art = self.state.display_mode == "ARTWORK"
            initial_np = await self.client.fetch_now_playing(include_art=need_art)
            if initial_np is not None:
                self.state.apply_now_playing(initial_np, now_ms=ticks_ms())
        except ValueError:
            self.client = None

    async def _send_button_async(self, action):
        self._button_inflight = True
        try:
            if self.client is None:
                if action == "a":
                    now_ms = ticks_ms()
                    self.speaker_overlay = {
                        "active": True,
                        "speaker_name": "",
                        "is_group": False,
                        "index": 0,
                        "total": 0,
                        "duration_sec": 2.0,
                        "remaining_sec": 2.0,
                        "expires_ms": now_ms + 2000,
                        "message": "NO",
                    }
                    self._local_overlay_until_ms = now_ms + 2000
                return

            snap = await self.client.send_button(action)
            if snap is None:
                if action == "a":
                    now_ms = ticks_ms()
                    self.speaker_overlay = {
                        "active": True,
                        "speaker_name": "",
                        "is_group": False,
                        "index": 0,
                        "total": 0,
                        "duration_sec": 2.0,
                        "remaining_sec": 2.0,
                        "expires_ms": now_ms + 2000,
                        "message": "OFFLINE",
                    }
                    self._local_overlay_until_ms = now_ms + 2000
                return

            overlay = self.state.apply_button_snapshot(action, snap)
            if action == "a" and overlay is not None:
                self.local_osd = None
                self.speaker_overlay = overlay
                self._local_overlay_until_ms = overlay.get("expires_ms")
        finally:
            self._button_inflight = False

    def _handle_button_event(self, ev, now_ms):
        if ev == "a_short":
            self.local_osd = None
            self.speaker_overlay = {
                "active": True,
                "speaker_name": "NEXT...",
                "is_group": False,
                "index": 0,
                "total": 1,
                "duration_sec": 3.0,
                "remaining_sec": 3.0,
                "expires_ms": now_ms + 3000,
                "message": None,
            }
            self._local_overlay_until_ms = now_ms + 3200
            self._spawn(self._send_button_async("a"))
        elif ev == "a_long":
            next_brt = next_brightness_level(self.state.brightness)
            self.state.brightness = next_brt
            self.state.mark_local_override("brightness", 2000, now_ms)
            self.cfg["brightness"] = next_brt
            save_config(self.cfg, self.config_path)
            self.speaker_overlay = None
            self.local_osd = {
                "kind": "brightness",
                "value": next_brt,
                "duration_sec": 1.8,
                "remaining_sec": 1.8,
                "expires_ms": now_ms + 1800,
            }
            self._spawn(self._send_button_async("a-long"))
        elif ev == "b_short":
            self.speaker_overlay = None
            self.local_osd = None
            if self.state.display_mode == "PIXEL_ART":
                self.state.display_mode = "VISUALIZER"
            else:
                self.state.display_mode = "PIXEL_ART"
            self.state.mark_local_override("display_mode", 2000, now_ms)
            self._spawn(self._send_button_async("b"))
        elif ev == "b_long":
            next_theme = next_color_theme(self.state.color_theme)
            self.state.color_theme = next_theme
            self.state.mark_local_override("color_theme", 2000, now_ms)
            self.speaker_overlay = None
            self.local_osd = {
                "kind": "theme",
                "theme": next_theme,
                "palette": self.state.palette,
                "duration_sec": 1.8,
                "remaining_sec": 1.8,
                "expires_ms": now_ms + 1800,
            }
            self._spawn(self._send_button_async("b-long"))
        elif ev == "ab_chord":
            self.setup_requested = True

    def _refresh_osd_timers(self, now_ms):
        if self.speaker_overlay is not None:
            rem_ms = ticks_diff(self.speaker_overlay["expires_ms"], now_ms)
            if rem_ms <= 0:
                self.speaker_overlay = None
            else:
                self.speaker_overlay["remaining_sec"] = rem_ms / 1000.0

        if self.local_osd is not None:
            rem_ms = ticks_diff(self.local_osd["expires_ms"], now_ms)
            if rem_ms <= 0:
                self.local_osd = None
            else:
                self.local_osd["remaining_sec"] = rem_ms / 1000.0

    async def _render_loop(self):
        last_ms = ticks_ms()
        while not self.setup_requested:
            now_ms = ticks_ms()
            dt = max(0.005, min(0.15, ticks_diff(now_ms, last_ms) / 1000.0))
            last_ms = now_ms

            for ev in self.buttons.poll(now_ms):
                self._handle_button_event(ev, now_ms)
                if self.setup_requested:
                    return

            self._refresh_osd_timers(now_ms)

            mode = self.state.display_mode
            want_audio = (
                self.state.active
                and mode in ("VISUALIZER", "SPECTRUM")
                and self.state.state in ("PLAYING", "BUFFERING")
            )
            if want_audio:
                bands, peaks = self.audio.step(dt=dt)
            else:
                bands, peaks = self.audio.decay_to_zero(dt=dt)

            t_sec = ticks_diff(now_ms, self._boot_ms) / 1000.0
            self.display.render_frame(
                self.state.to_render_dict(now_ms),
                bands=bands,
                peaks=peaks,
                t_sec=t_sec,
                overlay=self.speaker_overlay,
                local_osd=self.local_osd,
                brightness=self.state.brightness,
            )
            frame_elapsed_ms = ticks_diff(ticks_ms(), now_ms)
            sleep_ms = max(5, 33 - frame_elapsed_ms)
            await asyncio.sleep(sleep_ms / 1000.0)

    async def _sync_loop(self):
        poll_count = 0
        while not self.setup_requested:
            now_ms = ticks_ms()
            if self.client is None:
                if (
                    not self.cfg.get("backend_url")
                    and (
                        self._last_mdns_ms is None
                        or ticks_diff(now_ms, self._last_mdns_ms) >= MDNS_RETRY_MS
                    )
                ):
                    self._last_mdns_ms = now_ms
                    url = await async_discover_backend_mdns(timeout_ms=1500)
                    if url:
                        try:
                            self.client = SyncClient(
                                backend_url=url,
                                device_id=self.device_id,
                                device_name=self.cfg.get("device_name", "YTM Matrix"),
                                firmware_version=FIRMWARE_VERSION,
                            )
                            reg = await self.client.register(self.ip_addr)
                            if reg is not None:
                                self.state.apply_registration(reg)
                        except ValueError:
                            self.client = None
                await asyncio.sleep(POLL_INTERVAL_SEC)
                continue

            if self._button_inflight:
                await asyncio.sleep(0.05)
                continue

            need_art = (
                self.state.display_mode == "ARTWORK"
                and (
                    self.state.artwork_rgb32 is None
                    or self.state.artwork_key != self.state.track_signature()
                )
            )
            payload = await self.client.fetch_now_playing(include_art=need_art)
            if payload is not None:
                self._fail_streak = 0
                prev_sig = self.state.track_signature()
                now_poll_ms = ticks_ms()
                if not self._button_inflight:
                    self.state.apply_now_playing(payload, now_ms=now_poll_ms)
                    local_active = (
                        self._local_overlay_until_ms is not None
                        and ticks_diff(self._local_overlay_until_ms, now_poll_ms) > 0
                    )
                    if self.state.remote_theme_osd is not None:
                        self.speaker_overlay = None
                        self.local_osd = self.state.remote_theme_osd
                        self._local_overlay_until_ms = self.state.remote_theme_osd.get("expires_ms")
                    elif self.state.remote_overlay is not None and not local_active:
                        self.local_osd = None
                        self.speaker_overlay = self.state.remote_overlay
                # If ARTWORK mode is active and track just changed, fetch 32x32 cover immediately
                if (
                    self.state.display_mode == "ARTWORK"
                    and not need_art
                    and self.state.track_signature() != prev_sig
                ):
                    art_payload = await self.client.fetch_now_playing(include_art=True)
                    if art_payload is not None:
                        self.state.apply_now_playing(art_payload, now_ms=ticks_ms())
            else:
                self._fail_streak += 1
                if self._fail_streak >= 10:
                    self.state.online = False
                    self.state.active = False

            poll_count += 1
            if poll_count % 20 == 0:
                gc.collect()

            await asyncio.sleep(POLL_INTERVAL_SEC)

    async def run(self):
        if self.buttons.both_held_raw():
            self.cfg["force_setup"] = True

        while True:
            await self._ensure_wifi_and_backend()
            self.setup_requested = False

            render_task = asyncio.create_task(self._render_loop())
            sync_task = asyncio.create_task(self._sync_loop())

            while not self.setup_requested:
                if render_task.done() or sync_task.done():
                    break
                await asyncio.sleep(0.1)

            for task in (render_task, sync_task):
                task.cancel()
                try:
                    await task
                except Exception:
                    pass

            if self.setup_requested:
                await self._enter_setup_portal()


async def main():
    app = MatrixApp()
    await app.run()


if __name__ == "__main__":
    asyncio.run(main())
