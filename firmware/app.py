"""Main Interstate 75 W (RP2350) firmware entrypoint for 32x32 LED Matrix Visualizer."""

import asyncio
import gc
import json
import os
import sys

from audio_fft import ADC_PIN, AudioFFTAnalyzer
from buttons import make_hardware_button_controller, ticks_diff, ticks_ms
from display import (
    Interstate75Driver,
    MatrixDisplay,
    next_brightness_level,
    next_color_theme,
    next_display_mode,
    next_pixel_art_scene,
    next_visualizer_style,
)
import pixel_art
from sync_client import DeviceState, SyncClient
from version import FIRMWARE_VERSION

DEFAULT_CONFIG_PATH = "/config.json"
POLL_INTERVAL_SEC = 2.0
FAST_POLL_INTERVAL_SEC = 0.2
MDNS_RETRY_MS = 10000
TARGET_FRAME_MS = 16

if hasattr(asyncio, "sleep_ms"):
    _sleep_ms = asyncio.sleep_ms
else:
    async def _sleep_ms(ms):
        await asyncio.sleep(ms / 1000.0)

_CONFIG_DEFAULTS = {
    "ssid": "",
    "password": "",
    "backend_url": "",
    "device_name": "YTM Matrix",
    "brightness": 0.95,
    "rotation": 0,
    "force_setup": False,
}


def _import_wifi_provision():
    """Unload any cached art pack before importing `wifi_provision` to keep heap free."""
    pixel_art.unload_packs()
    gc.collect()
    return __import__("wifi_provision")


def _unload_wifi_provision():
    """Evict `wifi_provision` from `sys.modules` after boot/setup/reconnect."""
    if "wifi_provision" in sys.modules:
        del sys.modules["wifi_provision"]
        gc.collect()


def _import_ota():
    """Unload any cached art pack before importing `ota` to keep heap free."""
    pixel_art.unload_packs()
    gc.collect()
    return __import__("ota")


def _unload_ota():
    """Evict `ota` from `sys.modules` after OTA check/update."""
    if "ota" in sys.modules:
        del sys.modules["ota"]
        gc.collect()


def _save_config_light(cfg, path=DEFAULT_CONFIG_PATH):
    """Persist `/config.json` atomically without importing `wifi_provision`."""
    merged = dict(_CONFIG_DEFAULTS)
    if isinstance(cfg, dict):
        for key in merged:
            if key in cfg and cfg[key] is not None:
                merged[key] = cfg[key]
    payload = json.dumps(merged)
    tmp_path = path + ".tmp"
    try:
        with open(tmp_path, "w") as handle:
            handle.write(payload)
        try:
            os.rename(tmp_path, path)
            return
        except OSError:
            try:
                os.remove(path)
                os.rename(tmp_path, path)
                return
            except OSError:
                pass
    except OSError:
        pass
    with open(path, "w") as handle:
        handle.write(payload)


def _current_wifi_ip():
    """Return the active STA IPv4 address if already connected, else None."""
    try:
        import network

        sta = network.WLAN(network.STA_IF)
        if sta.active() and sta.isconnected():
            ip = sta.ifconfig()[0]
            if ip and ip != "0.0.0.0":
                return ip
    except Exception:
        pass
    return None


class MatrixApp:
    """Coordinates display, MAX9814 FFT, buttons, Wi-Fi provisioning, and Pi 5 sync."""

    firmware_build = None
    ota_requested_job_id = None
    _ota_boot_confirmed = False

    def __init__(self, config_path=DEFAULT_CONFIG_PATH):
        self.config_path = config_path
        wp = _import_wifi_provision()
        try:
            self.cfg = wp.load_config(config_path)
            self.device_id = wp.get_device_id()
        finally:
            _unload_wifi_provision()

        self.driver = Interstate75Driver(rotation=self.cfg.get("rotation", 0))
        self.display = MatrixDisplay(driver=self.driver, rotation=self.cfg.get("rotation", 0))
        self.buttons = make_hardware_button_controller(self.driver.i75)
        self.audio = AudioFFTAnalyzer(adc_pin=ADC_PIN)
        self.state = DeviceState(brightness=self.cfg.get("brightness", 0.95))
        gc.collect()

        self.client = None
        self.ip_addr = ""
        self.speaker_overlay = None
        self.local_osd = None
        self.setup_requested = False

        self._boot_ms = ticks_ms()
        self._last_mdns_ms = None
        self._fail_streak = 0
        self._registered = False
        self._bg_tasks = set()
        self._button_inflight = 0
        self._local_overlay_until_ms = None
        self._pending_settings = {}
        self._settings_gen = 0
        self._settings_flushing = False
        self._button_a_seq = 0
        self.ota_requested_job_id = None
        self._ota_boot_confirmed = False
        self._ota_dismissed_jobs = set()
        ota_mod = _import_ota()
        try:
            self.firmware_build = ota_mod.compute_local_build_id()
        finally:
            _unload_ota()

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
        if self.client is not None:
            self.client.close()
            self.client = None
        self.cfg["force_setup"] = True
        _save_config_light(self.cfg, self.config_path)
        wp = _import_wifi_provision()
        try:
            self.cfg = await wp.run_captive_portal(
                self.display,
                config_path=self.config_path,
                buttons=self.buttons,
            )
        finally:
            _unload_wifi_provision()
        self.display.set_rotation(self.cfg.get("rotation", 0))
        self.state.brightness = self.cfg.get("brightness", 0.95)
        self.setup_requested = False

    async def _ensure_wifi_and_backend(self):
        while True:
            if self.cfg.get("force_setup") or not self.cfg.get("ssid"):
                await self._enter_setup_portal()

            existing_ip = _current_wifi_ip()
            if existing_ip:
                self.ip_addr = existing_ip
                break

            start_ms = ticks_ms()
            gc.collect()

            def _wifi_status(attempt, total):
                t_sec = ticks_diff(ticks_ms(), start_ms) / 1000.0
                self.display.render_wifi_status_screen(
                    attempt,
                    total,
                    t_sec=t_sec,
                    brightness=self.state.brightness,
                )

            wp = _import_wifi_provision()
            try:
                ip = await wp.connect_wifi(
                    self.cfg.get("ssid", ""),
                    self.cfg.get("password", ""),
                    max_retries=3,
                    timeout_sec=12,
                    on_status=_wifi_status,
                )
            finally:
                _unload_wifi_provision()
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
            wp = _import_wifi_provision()
            try:
                url = await wp.async_discover_backend_mdns(timeout_ms=3000) or ""
            finally:
                _unload_wifi_provision()
            self._last_mdns_ms = ticks_ms()

        if self.client is not None:
            self.client.close()
            self.client = None

        if not url:
            return

        try:
            free_mem = gc.mem_free() if hasattr(gc, "mem_free") else "?"
            print("Wi-Fi connected:", self.ip_addr, "Backend:", url, "free=", free_mem)
            self._registered = False
            self.client = SyncClient(
                backend_url=url,
                device_id=self.device_id,
                device_name=self.cfg.get("device_name", "YTM Matrix"),
                firmware_version=FIRMWARE_VERSION,
                firmware_build=self.firmware_build,
            )
        except ValueError:
            self.client = None

    async def _flush_pending_settings_async(self):
        if self._settings_flushing or self.client is None or not self._pending_settings:
            return
        self._settings_flushing = True
        self._button_inflight += 1
        try:
            while self._pending_settings and not self.setup_requested:
                gen = self._settings_gen
                patch = dict(self._pending_settings)
                snap = await self.client.update_settings(patch)
                if snap is None:
                    break
                if self._settings_gen != gen:
                    continue

                for k in patch:
                    self._pending_settings.pop(k, None)

                now_done_ms = ticks_ms()
                overlay = self.state.apply_button_snapshot("settings", snap, now_ms=now_done_ms)
                if "display_mode" in patch:
                    if overlay is not None:
                        guard_ms = overlay["expires_ms"] + 600
                        if (
                            self._local_overlay_until_ms is None
                            or ticks_diff(guard_ms, self._local_overlay_until_ms) > 0
                        ):
                            self._local_overlay_until_ms = guard_ms
                        if (
                            self.local_osd is None
                            or self.local_osd.get("kind") != overlay.get("kind")
                            or self.local_osd.get("mode") != overlay.get("mode")
                        ):
                            self.speaker_overlay = None
                            self.local_osd = overlay
                    else:
                        guard_ms = now_done_ms + 600
                        if (
                            self._local_overlay_until_ms is None
                            or ticks_diff(guard_ms, self._local_overlay_until_ms) > 0
                        ):
                            self._local_overlay_until_ms = guard_ms

                if "color_theme" in patch:
                    guard_ms = now_done_ms + 3100
                    if (
                        self._local_overlay_until_ms is None
                        or ticks_diff(guard_ms, self._local_overlay_until_ms) > 0
                    ):
                        self._local_overlay_until_ms = guard_ms

                if "pixel_art_scene" in patch or "visualizer_style" in patch:
                    guard_ms = now_done_ms + 2400
                    if (
                        self._local_overlay_until_ms is None
                        or ticks_diff(guard_ms, self._local_overlay_until_ms) > 0
                    ):
                        self._local_overlay_until_ms = guard_ms
        finally:
            self._settings_flushing = False
            self._button_inflight = max(0, self._button_inflight - 1)

    async def _send_button_async(self, action):
        seq = self._button_a_seq if action == "a" else None
        self._button_inflight += 1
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
                        "duration_sec": 1.8,
                        "remaining_sec": 1.8,
                        "expires_ms": now_ms + 1800,
                        "message": "NO SERVER",
                    }
                    self._local_overlay_until_ms = now_ms + 1800
                return

            snap = await self.client.send_button(action)
            if action == "a" and seq != self._button_a_seq:
                return
            if snap is None:
                if action == "a":
                    now_ms = ticks_ms()
                    self.speaker_overlay = {
                        "active": True,
                        "speaker_name": "",
                        "is_group": False,
                        "index": 0,
                        "total": 0,
                        "duration_sec": 1.5,
                        "remaining_sec": 1.5,
                        "expires_ms": now_ms + 1500,
                        "message": "NO REPLY",
                    }
                    self._local_overlay_until_ms = now_ms + 1500
                return

            now_done_ms = ticks_ms()
            overlay = self.state.apply_button_snapshot(action, snap, now_ms=now_done_ms)
            if action == "a" and overlay is not None:
                self.local_osd = None
                self.speaker_overlay = overlay
                guard_ms = overlay.get("expires_ms", now_done_ms + 2000) + 600
                self._local_overlay_until_ms = guard_ms
                if not overlay.get("message"):
                    self._pending_settings.pop("display_mode", None)
            elif action == "b" and overlay is not None:
                if self.local_osd is None or self.local_osd.get("kind") != overlay.get("kind"):
                    self.speaker_overlay = None
                    self.local_osd = overlay
                    self._local_overlay_until_ms = overlay.get("expires_ms")
        finally:
            self._button_inflight = max(0, self._button_inflight - 1)

    def _handle_button_event(self, ev, now_ms):
        if ev == "a_short":
            mode = (self.state.display_mode or "VISUALIZER").upper()
            if mode == "PIXEL_ART":
                t_sec = ticks_diff(now_ms, self._boot_ms) / 1000.0
                next_scene, next_idx = next_pixel_art_scene(
                    self.state.pixel_art_scene,
                    t_sec,
                    pack=self.state.art_pack,
                )
                self.state.pixel_art_scene = next_scene
                self.state.mark_local_override("pixel_art_scene", 6000, now_ms)
                self._pending_settings["pixel_art_scene"] = next_scene
                self._settings_gen += 1
                self.speaker_overlay = None
                self.local_osd = {
                    "kind": "art",
                    "mode": next_scene,
                    "index": next_idx,
                    "total": len(pixel_art.get_pack_scenes(self.state.art_pack)) + 1,
                    "duration_sec": 1.8,
                    "remaining_sec": 1.8,
                    "expires_ms": now_ms + 1800,
                }
                self._local_overlay_until_ms = now_ms + 1800
                self._spawn(self._flush_pending_settings_async())
            elif mode == "VISUALIZER_ONLY":
                next_style, next_idx = next_visualizer_style(self.state.visualizer_style)
                self.state.visualizer_style = next_style
                self.state.mark_local_override("visualizer_style", 6000, now_ms)
                self._pending_settings["visualizer_style"] = next_style
                self._settings_gen += 1
                self.speaker_overlay = None
                self.local_osd = {
                    "kind": "viz_style",
                    "mode": next_style,
                    "index": next_idx,
                    "total": 4,
                    "duration_sec": 1.8,
                    "remaining_sec": 1.8,
                    "expires_ms": now_ms + 1800,
                }
                self._local_overlay_until_ms = now_ms + 1800
                self._spawn(self._flush_pending_settings_async())
            else:
                self._button_a_seq += 1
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
            self.state.mark_local_override("brightness", 6000, now_ms)
            self._pending_settings["brightness"] = next_brt
            self._settings_gen += 1
            self.cfg["brightness"] = next_brt
            _save_config_light(self.cfg, self.config_path)
            self.speaker_overlay = None
            self.local_osd = {
                "kind": "brightness",
                "value": next_brt,
                "duration_sec": 1.8,
                "remaining_sec": 1.8,
                "expires_ms": now_ms + 1800,
            }
            self._local_overlay_until_ms = now_ms + 1800
            self._spawn(self._flush_pending_settings_async())
        elif ev == "b_short":
            next_mode, next_idx = next_display_mode(self.state.display_mode)
            self.state.display_mode = next_mode
            self.state.mark_local_override("display_mode", 6000, now_ms)
            self._pending_settings["display_mode"] = next_mode
            self._settings_gen += 1
            self.speaker_overlay = None
            if (
                next_mode == "VISUALIZER"
                and self.state.active_speaker_count == 0
                and not self.state.active
            ):
                self.local_osd = {
                    "kind": "no_music",
                    "mode": "VISUALIZER",
                    "index": next_idx,
                    "total": 3,
                    "duration_sec": 4.3,
                    "remaining_sec": 4.3,
                    "expires_ms": now_ms + 4300,
                }
                self._local_overlay_until_ms = now_ms + 4300
            else:
                self.local_osd = {
                    "kind": "mode",
                    "mode": next_mode,
                    "index": next_idx,
                    "total": 3,
                    "duration_sec": 2.5,
                    "remaining_sec": 2.5,
                    "expires_ms": now_ms + 2500,
                }
                self._local_overlay_until_ms = now_ms + 2500
            self._spawn(self._flush_pending_settings_async())
        elif ev == "b_long":
            next_theme = next_color_theme(self.state.color_theme)
            self.state.color_theme = next_theme
            self.state.mark_local_override("color_theme", 6000, now_ms)
            self._pending_settings["color_theme"] = next_theme
            self._settings_gen += 1
            self.speaker_overlay = None
            self.local_osd = {
                "kind": "theme",
                "theme": next_theme,
                "palette": self.state.palette,
                "duration_sec": 1.8,
                "remaining_sec": 1.8,
                "expires_ms": now_ms + 1800,
            }
            self._local_overlay_until_ms = now_ms + 1800
            self._spawn(self._flush_pending_settings_async())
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
        frame_count = 0
        while not self.setup_requested and not self.ota_requested_job_id:
            now_ms = ticks_ms()
            dt = max(0.005, min(0.15, ticks_diff(now_ms, last_ms) / 1000.0))
            last_ms = now_ms

            for ev in self.buttons.poll(now_ms):
                self._handle_button_event(ev, now_ms)
                if self.setup_requested:
                    return

            self._refresh_osd_timers(now_ms)

            mode = self.state.display_mode
            if hasattr(self.audio, "set_sensitivity"):
                self.audio.set_sensitivity(self.state.mic_sensitivity)
            if mode == "VISUALIZER_ONLY":
                bands, peaks = self.audio.step(dt=dt, copy=False)
            elif (
                mode == "VISUALIZER"
                and self.state.active
                and self.state.state in ("PLAYING", "BUFFERING")
            ):
                if self.state.has_fresh_remote_bands(now_ms):
                    bands, peaks = self.audio.apply_external_bands(
                        self.state.sample_remote_bands(now_ms), dt=dt, copy=False
                    )
                else:
                    bands, peaks = self.audio.step(dt=dt, copy=False)
            else:
                bands, peaks = self.audio.decay_to_zero(dt=dt, copy=False)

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
            frame_count += 1
            if frame_count >= 240:
                frame_count = 0
                if not hasattr(gc, "mem_free") or gc.mem_free() < 32768:
                    gc.collect()
            frame_elapsed_ms = ticks_diff(ticks_ms(), now_ms)
            sleep_ms = TARGET_FRAME_MS - frame_elapsed_ms
            await _sleep_ms(sleep_ms if sleep_ms > 0 else 0)

    async def _confirm_ota_boot_if_needed(self):
        if self._ota_boot_confirmed or self.client is None:
            return
        ota_mod = _import_ota()
        try:
            confirmed_job = ota_mod.confirm_boot_ok()
            rollback = ota_mod.consume_unreported_rollback()
        finally:
            _unload_ota()
        if confirmed_job:
            await self.client.report_ota_status(
                confirmed_job, "boot_ok", version_str=FIRMWARE_VERSION
            )
        if rollback:
            await self.client.report_ota_status(
                rollback.get("job_id", ""),
                "rolled_back",
                detail=rollback.get("error", ""),
                version_str=FIRMWARE_VERSION,
            )
        self._ota_boot_confirmed = True

    async def _sync_loop(self):
        poll_count = 0
        while not self.setup_requested and not self.ota_requested_job_id:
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
                    wp = _import_wifi_provision()
                    try:
                        url = await wp.async_discover_backend_mdns(timeout_ms=1500)
                    finally:
                        _unload_wifi_provision()
                    if url:
                        try:
                            self.client = SyncClient(
                                backend_url=url,
                                device_id=self.device_id,
                                device_name=self.cfg.get("device_name", "YTM Matrix"),
                                firmware_version=FIRMWARE_VERSION,
                                firmware_build=self.firmware_build,
                            )
                            reg = await self.client.register(self.ip_addr)
                            if reg is not None:
                                self._registered = True
                                self.state.apply_registration(reg)
                                await self._confirm_ota_boot_if_needed()
                        except ValueError:
                            self.client = None
                await asyncio.sleep(POLL_INTERVAL_SEC)
                continue

            if self._button_inflight > 0:
                await asyncio.sleep(0.05)
                continue

            if not self._registered:
                reg = await self.client.register(self.ip_addr)
                if reg is not None:
                    self._registered = True
                    self.state.apply_registration(reg)
                    await self._confirm_ota_boot_if_needed()

            if self._pending_settings and not self._settings_flushing:
                await self._flush_pending_settings_async()

            if not hasattr(gc, "mem_free") or gc.mem_free() < 40960:
                gc.collect()
            payload = await self.client.fetch_now_playing()
            if payload is not None:
                if self._fail_streak >= 2:
                    self._registered = False
                self._fail_streak = 0
                prev_sig = self.state.track_signature()
                now_poll_ms = ticks_ms()
                if self._button_inflight == 0:
                    self.state.apply_now_playing(
                        payload,
                        now_ms=now_poll_ms,
                        skip_fields=self._pending_settings,
                    )
                    local_active = (
                        self._local_overlay_until_ms is not None
                        and ticks_diff(self._local_overlay_until_ms, now_poll_ms) > 0
                    )
                    if self.state.remote_theme_osd is not None and not local_active:
                        self.speaker_overlay = None
                        self.local_osd = self.state.remote_theme_osd
                    elif self.state.remote_mode_osd is not None and not local_active:
                        self.speaker_overlay = None
                        self.local_osd = self.state.remote_mode_osd
                    elif self.state.remote_overlay is not None and not local_active:
                        self.local_osd = None
                        self.speaker_overlay = self.state.remote_overlay
                    if self.state.needs_registration:
                        self._registered = False
                    if (
                        self.state.ota_job_id
                        and self.state.ota_job_id not in self._ota_dismissed_jobs
                    ):
                        self.ota_requested_job_id = self.state.ota_job_id
                        break

            else:
                self._fail_streak += 1
                if self._fail_streak >= 10:
                    self.state.online = False
                    self.state.active = False
                if (
                    self.cfg.get("ssid")
                    and (
                        self._fail_streak == 5
                        or (self._fail_streak > 5 and self._fail_streak % 15 == 0)
                    )
                ):
                    if self.client is not None:
                        self.client.close()
                    wp = _import_wifi_provision()
                    try:
                        new_ip = await wp.connect_wifi(
                            self.cfg.get("ssid", ""),
                            self.cfg.get("password", ""),
                            max_retries=1,
                            timeout_sec=8,
                        )
                    finally:
                        _unload_wifi_provision()
                    if new_ip:
                        self.ip_addr = new_ip
                        reg = await self.client.register(self.ip_addr)
                        if reg is not None:
                            self.state.apply_registration(reg)

            poll_count += 1
            if poll_count % 20 == 0 and (not hasattr(gc, "mem_free") or gc.mem_free() < 40960):
                gc.collect()

            if self._fail_streak >= 3:
                sleep_sec = 4.0
            elif (
                self._fail_streak == 0
                and self.state.display_mode == "VISUALIZER"
                and self.state.active
            ):
                sleep_sec = FAST_POLL_INTERVAL_SEC
            else:
                sleep_sec = POLL_INTERVAL_SEC
            await asyncio.sleep(sleep_sec)

    async def run(self):
        if self.buttons.both_held_raw():
            self.cfg["force_setup"] = True

        mem_err_streak = 0
        while True:
            gc.collect()
            await self._ensure_wifi_and_backend()
            self.setup_requested = False

            loop_start_ms = ticks_ms()
            render_task = asyncio.create_task(self._render_loop())
            sync_task = asyncio.create_task(self._sync_loop())

            while not self.setup_requested and not self.ota_requested_job_id:
                if render_task.done() or sync_task.done():
                    break
                await asyncio.sleep(0.1)

            saw_mem_err = False
            for task in (render_task, sync_task) + tuple(self._bg_tasks):
                task.cancel()
                try:
                    await task
                except (Exception, asyncio.CancelledError) as exc:
                    if not isinstance(exc, asyncio.CancelledError):
                        free_mem = gc.mem_free() if hasattr(gc, "mem_free") else "?"
                        print("Task err:", exc, "free=", free_mem)
                        if isinstance(exc, MemoryError):
                            saw_mem_err = True

            if saw_mem_err:
                mem_err_streak += 1
                pixel_art.unload_packs()
                _unload_wifi_provision()
                gc.collect()
                if mem_err_streak >= 3:
                    try:
                        import machine

                        machine.soft_reset()
                    except ImportError:
                        pass
            elif ticks_diff(ticks_ms(), loop_start_ms) > 10000:
                mem_err_streak = 0

            if self.ota_requested_job_id:
                job_id = self.ota_requested_job_id
                self.ota_requested_job_id = None
                backend_url = (
                    self.client.backend_url
                    if self.client is not None
                    else (self.cfg.get("backend_url") or "")
                )
                if self.client is not None:
                    self.client.close()
                    self.client = None
                pixel_art.unload_packs()
                _unload_wifi_provision()
                gc.collect()
                self.display.render_status_screen(
                    "OTA",
                    "STARTING",
                    color=(0, 235, 255),
                    t_sec=0.0,
                    brightness=self.state.brightness,
                )
                ota_mod = _import_ota()
                try:
                    ok = ota_mod.HttpOtaUpdater(
                        backend_url=backend_url,
                        device_id=self.device_id,
                        display=self.display,
                        brightness=self.state.brightness,
                    ).run(job_id=job_id)
                finally:
                    _unload_ota()
                if not ok:
                    self._ota_dismissed_jobs.add(job_id)
                    self.state.ota_job_id = None
                    gc.collect()
            elif self.setup_requested:
                self.display.render_status_screen(
                    "SETUP",
                    "AP MODE",
                    color=(255, 180, 40),
                    t_sec=0.0,
                    brightness=self.state.brightness,
                )
                gc.collect()
                await self._enter_setup_portal()
            else:
                gc.collect()
                await asyncio.sleep(0.5)


async def main():
    app = MatrixApp()
    await app.run()


def run_app():
    asyncio.run(main())


if __name__ == "__main__":
    run_app()
