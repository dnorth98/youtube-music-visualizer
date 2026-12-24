"""FastAPI backend, REST control plane, device payload API, and WebSocket 32x32 streamer."""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import mimetypes
import os
import tempfile
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .artwork import ArtworkManager, ArtworkResult, get_theme_palette
from .audio_sync import RemoteAudioSyncManager
from .cast_monitor import CastMonitor, build_now_playing, get_active_speakers
from .config import ConfigStore
from .mdns import BackendMDNSAdvertiser
from .mock_source import MockSource
from .models import (
    AppSettings,
    ArtPack,
    AudioMode,
    ColorPalette,
    ColorTheme,
    DeviceNowPlayingPayload,
    DeviceRegistrationRequest,
    DeviceRegistrationResponse,
    DisplayMode,
    MatrixDimensions,
    OtaManifest,
    OtaPushRequest,
    OtaStatusReport,
    PixelArtScene,
    PlayerState,
    RegisteredDevice,
    SettingsUpdate,
    SourceMode,
    SpeakerInfo,
    SpeakerOverlay,
    StateSnapshot,
    VisualizerStyle,
)
from .ota import OtaManager
from .pixel_art import (
    ART_PACK_CATALOG,
    CONCRETE_ART_PACKS,
    get_pack_catalog,
    get_pack_scenes,
    pack_for_scene,
    render_pixel_art,
    resolve_scene,
)
from .renderer import (
    MATRIX_HEIGHT,
    MATRIX_WIDTH,
    Matrix32Canvas,
    MatrixRenderer,
    SimulatedAudioEngine,
)


BRIGHTNESS_STEPS: tuple[float, ...] = (1.0, 0.65, 0.35, 0.15)
DISPLAY_MODE_CYCLE: tuple[DisplayMode, ...] = (
    DisplayMode.VISUALIZER,
    DisplayMode.VISUALIZER_ONLY,
    DisplayMode.PIXEL_ART,
)
COLOR_THEME_CYCLE: tuple[ColorTheme, ...] = (
    ColorTheme.RAINBOW,
    ColorTheme.NEON,
    ColorTheme.CYBERPUNK,
    ColorTheme.FIRE,
    ColorTheme.OCEAN,
    ColorTheme.YTM_RED,
)
VISUALIZER_STYLE_CYCLE: tuple[VisualizerStyle, ...] = (
    VisualizerStyle.BARS,
    VisualizerStyle.MIRROR,
    VisualizerStyle.DOTS,
    VisualizerStyle.WAVE,
)
NO_MUSIC_TOTAL_SEC = 4.3

mimetypes.add_type("application/manifest+json", ".webmanifest")


def _resolve_emulator_dir() -> Path:
    override = os.environ.get("YTM_VIZ_EMULATOR_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    repo_path = Path(__file__).resolve().parents[3] / "emulator"
    if repo_path.exists():
        return repo_path
    cwd_path = Path.cwd() / "emulator"
    if cwd_path.exists():
        return cwd_path
    return repo_path


class VisualizerController:
    """Thread-safe coordinator binding CastMonitor, MockSource, ArtworkManager, and Renderer."""

    def __init__(
        self,
        initial_source: SourceMode | None = None,
        youtube_music_only: bool | None = None,
        enable_cast: bool = True,
        config_path: str | Path | None = None,
        firmware_dir: str | Path | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self.enable_cast = enable_cast
        self.config_store = ConfigStore(Path(config_path).expanduser() if config_path else None)
        self.settings = self.config_store.load()
        if initial_source is not None:
            self.settings.source = initial_source
        if youtube_music_only is not None:
            self.settings.youtube_music_only = youtube_music_only
        self.mock_source = MockSource()
        self.cast_monitor = CastMonitor()
        self.artwork_manager = ArtworkManager(mock_resolver=self.mock_source.get_artwork)
        self.remote_audio = RemoteAudioSyncManager(enabled=enable_cast)
        self.audio_engine = SimulatedAudioEngine()
        self.renderer = MatrixRenderer()
        self.ota_manager = OtaManager(firmware_dir=firmware_dir)
        self._start_mono = time.monotonic()
        self._overlay_data: dict[str, Any] | None = None
        self._devices: dict[str, RegisteredDevice] = {}
        self._pending_ota: dict[str, str] = {}
        self._devices_path: Path | None = (
            self.config_store.path.with_name("devices.json")
            if self.config_store.path is not None
            else None
        )
        self._load_devices()

    def _load_devices(self) -> None:
        if self._devices_path is None or not self._devices_path.exists():
            return
        try:
            raw = json.loads(self._devices_path.read_text(encoding="utf-8"))
        except Exception:
            return
        items = raw if isinstance(raw, list) else (raw.values() if isinstance(raw, dict) else [])
        for item in items:
            if not isinstance(item, dict):
                continue
            try:
                dev = RegisteredDevice.model_validate(item)
                self._devices[dev.device_id] = dev
            except Exception:
                continue

    def _save_devices(self) -> None:
        if self._devices_path is None:
            return
        with self._lock:
            self._devices_path.parent.mkdir(parents=True, exist_ok=True)
            payload = (
                json.dumps([dev.model_dump(mode="json") for dev in self._devices.values()], indent=2)
                + "\n"
            )
            fd, tmp_name = tempfile.mkstemp(
                prefix=".devices-",
                suffix=".tmp",
                dir=str(self._devices_path.parent),
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(payload)
                os.replace(tmp_name, self._devices_path)
            except Exception:
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass

    def start(self) -> None:
        if self.enable_cast:
            self.cast_monitor.start()

    def stop(self) -> None:
        if self.enable_cast:
            self.cast_monitor.stop()

    def _get_active_overlay(self) -> SpeakerOverlay | None:
        with self._lock:
            data = self._overlay_data
            if data is None:
                return None
            remaining = data["expires_mono"] - time.monotonic()
            if remaining <= 0.0:
                self._overlay_data = None
                return None
            return SpeakerOverlay(
                active=True,
                overlay_type=data.get("overlay_type", "speaker"),
                speaker_name=data.get("speaker_name", ""),
                theme=data.get("theme"),
                mode=data.get("mode"),
                is_group=data.get("is_group", False),
                index=data.get("index", 0),
                total=data.get("total", 0),
                remaining_sec=remaining,
                duration_sec=data["duration_sec"],
                message=data.get("message"),
            )

    @staticmethod
    def _make_mode_overlay(mode: DisplayMode) -> dict[str, Any]:
        idx = DISPLAY_MODE_CYCLE.index(mode) if mode in DISPLAY_MODE_CYCLE else 0
        return {
            "overlay_type": "mode",
            "speaker_name": "",
            "theme": None,
            "mode": mode.value,
            "is_group": False,
            "index": idx,
            "total": len(DISPLAY_MODE_CYCLE),
            "duration_sec": 2.5,
            "expires_mono": time.monotonic() + 2.5,
            "message": None,
        }

    @staticmethod
    def _make_no_music_overlay() -> dict[str, Any]:
        return {
            "overlay_type": "no_music",
            "speaker_name": "",
            "theme": None,
            "mode": DisplayMode.VISUALIZER.value,
            "is_group": False,
            "index": 0,
            "total": len(DISPLAY_MODE_CYCLE),
            "duration_sec": NO_MUSIC_TOTAL_SEC,
            "expires_mono": time.monotonic() + NO_MUSIC_TOTAL_SEC,
            "message": None,
        }

    @staticmethod
    def _make_art_overlay(
        scene: PixelArtScene, pack: ArtPack = ArtPack.CLASSIC
    ) -> dict[str, Any]:
        scenes = get_pack_scenes(pack)
        if scene == PixelArtScene.AUTO:
            idx = 0
        elif scene in scenes:
            idx = scenes.index(scene) + 1
        else:
            idx = 0
        return {
            "overlay_type": "art",
            "speaker_name": "",
            "theme": None,
            "mode": scene.value,
            "is_group": False,
            "index": idx,
            "total": len(scenes) + 1,
            "duration_sec": 1.8,
            "expires_mono": time.monotonic() + 1.8,
            "message": None,
        }

    @staticmethod
    def _make_viz_style_overlay(style: VisualizerStyle) -> dict[str, Any]:
        idx = VISUALIZER_STYLE_CYCLE.index(style) if style in VISUALIZER_STYLE_CYCLE else 0
        return {
            "overlay_type": "viz_style",
            "speaker_name": "",
            "theme": None,
            "mode": style.value,
            "is_group": False,
            "index": idx,
            "total": len(VISUALIZER_STYLE_CYCLE),
            "duration_sec": 1.8,
            "expires_mono": time.monotonic() + 1.8,
            "message": None,
        }

    def _ensure_active_speaker_for_visualizer(self) -> bool:
        """If pinned speaker is idle/missing, switch to the first active speaker.

        Returns True when at least one active speaker is available, False otherwise.
        """
        speakers = (
            self.mock_source.get_speakers()
            if self.settings.source == SourceMode.MOCK
            else self.cast_monitor.get_speakers()
        )
        active_list = get_active_speakers(
            speakers, youtube_music_only=self.settings.youtube_music_only
        )
        if not active_list:
            return False
        active_ids = {sp.id for sp in active_list}
        if self.settings.selected_speaker_id not in active_ids:
            self.settings.selected_speaker_id = active_list[0].id
        return True

    def update_settings(self, update: SettingsUpdate) -> AppSettings:
        with self._lock:
            fields = update.model_fields_set
            if "source" in fields and update.source is not None:
                if update.source != self.settings.source and "selected_speaker_id" not in fields:
                    self.settings.selected_speaker_id = None
                self.settings.source = update.source
            if "display_mode" in fields and update.display_mode is not None:
                mode_changed = update.display_mode != self.settings.display_mode
                self.settings.display_mode = update.display_mode
                no_active_for_vis = False
                if (
                    update.display_mode == DisplayMode.VISUALIZER
                    and "selected_speaker_id" not in fields
                ):
                    no_active_for_vis = not self._ensure_active_speaker_for_visualizer()
                if no_active_for_vis:
                    self._overlay_data = self._make_no_music_overlay()
                elif mode_changed:
                    self._overlay_data = self._make_mode_overlay(update.display_mode)
            if "color_theme" in fields and update.color_theme is not None:
                theme_changed = update.color_theme != self.settings.color_theme
                self.settings.color_theme = update.color_theme
                if theme_changed:
                    self._overlay_data = {
                        "overlay_type": "theme",
                        "speaker_name": "",
                        "theme": update.color_theme.value,
                        "is_group": False,
                        "index": 0,
                        "total": 0,
                        "duration_sec": 2.5,
                        "expires_mono": time.monotonic() + 2.5,
                        "message": None,
                    }
            if "art_pack" in fields and update.art_pack is not None:
                pack_changed = update.art_pack != self.settings.art_pack
                self.settings.art_pack = update.art_pack
                pack_scenes = get_pack_scenes(update.art_pack)
                if "pixel_art_scene" not in fields or update.pixel_art_scene is None:
                    if (
                        self.settings.pixel_art_scene != PixelArtScene.AUTO
                        and self.settings.pixel_art_scene not in pack_scenes
                    ) or pack_changed:
                        self.settings.pixel_art_scene = PixelArtScene.AUTO
                if (
                    pack_changed
                    and self.settings.display_mode == DisplayMode.PIXEL_ART
                    and "display_mode" not in fields
                    and "pixel_art_scene" not in fields
                ):
                    self._overlay_data = self._make_art_overlay(
                        self.settings.pixel_art_scene, self.settings.art_pack
                    )
            if "pixel_art_scene" in fields and update.pixel_art_scene is not None:
                art_changed = update.pixel_art_scene != self.settings.pixel_art_scene
                self.settings.pixel_art_scene = update.pixel_art_scene
                if "art_pack" not in fields:
                    if update.pixel_art_scene not in get_pack_scenes(self.settings.art_pack):
                        owner = pack_for_scene(update.pixel_art_scene)
                        if owner is not None:
                            self.settings.art_pack = owner
                if (
                    art_changed
                    and self.settings.display_mode == DisplayMode.PIXEL_ART
                    and "display_mode" not in fields
                ):
                    self._overlay_data = self._make_art_overlay(
                        update.pixel_art_scene, self.settings.art_pack
                    )
            if "text_style" in fields and update.text_style is not None:
                self.settings.text_style = update.text_style
            if "visualizer_style" in fields and update.visualizer_style is not None:
                style_changed = update.visualizer_style != self.settings.visualizer_style
                self.settings.visualizer_style = update.visualizer_style
                if (
                    style_changed
                    and self.settings.display_mode == DisplayMode.VISUALIZER_ONLY
                    and "display_mode" not in fields
                ):
                    self._overlay_data = self._make_viz_style_overlay(update.visualizer_style)
            if "selected_speaker_id" in fields:
                changed = update.selected_speaker_id != self.settings.selected_speaker_id
                self.settings.selected_speaker_id = update.selected_speaker_id
                if changed:
                    speakers = (
                        self.mock_source.get_speakers()
                        if self.settings.source == SourceMode.MOCK
                        else self.cast_monitor.get_speakers()
                    )
                    active_list = get_active_speakers(
                        speakers, youtube_music_only=self.settings.youtube_music_only
                    )
                    chosen = next(
                        (s for s in speakers if s.id == update.selected_speaker_id),
                        active_list[0] if active_list else None,
                    )
                    if chosen is not None:
                        idx = next(
                            (i for i, s in enumerate(active_list) if s.id == chosen.id),
                            0,
                        )
                        self._overlay_data = {
                            "speaker_name": chosen.name,
                            "is_group": chosen.is_group,
                            "index": idx,
                            "total": max(1, len(active_list)),
                            "duration_sec": 3.0,
                            "expires_mono": time.monotonic() + 3.0,
                            "message": None,
                        }
            if "youtube_music_only" in fields and update.youtube_music_only is not None:
                self.settings.youtube_music_only = update.youtube_music_only
            if "audio_mode" in fields and update.audio_mode is not None:
                self.settings.audio_mode = update.audio_mode
            if "brightness" in fields and update.brightness is not None:
                self.settings.brightness = update.brightness
            if "mic_sensitivity" in fields and update.mic_sensitivity is not None:
                self.settings.mic_sensitivity = update.mic_sensitivity
            self.config_store.save(self.settings)
            return self.settings.model_copy(deep=True)

    def press_button_a(self) -> StateSnapshot:
        """Hardware Button A: mode-specific short-press (speaker / scene / viz style)."""
        t_sec = time.monotonic() - self._start_mono
        with self._lock:
            mode = self.settings.display_mode
            if mode == DisplayMode.PIXEL_ART:
                scenes = get_pack_scenes(self.settings.art_pack)
                cur = self.settings.pixel_art_scene
                if cur == PixelArtScene.AUTO or cur not in scenes:
                    displayed = resolve_scene(cur, t_sec, pack=self.settings.art_pack)
                    idx = scenes.index(displayed)
                    self.settings.pixel_art_scene = scenes[(idx + 1) % len(scenes)]
                else:
                    idx = scenes.index(cur)
                    if idx + 1 >= len(scenes):
                        self.settings.pixel_art_scene = PixelArtScene.AUTO
                    else:
                        self.settings.pixel_art_scene = scenes[idx + 1]
                self._overlay_data = self._make_art_overlay(
                    self.settings.pixel_art_scene, self.settings.art_pack
                )
                self.config_store.save(self.settings)
                return self.get_snapshot()

            if mode == DisplayMode.VISUALIZER_ONLY:
                cur_style = self.settings.visualizer_style
                try:
                    idx = VISUALIZER_STYLE_CYCLE.index(cur_style)
                    next_style = VISUALIZER_STYLE_CYCLE[(idx + 1) % len(VISUALIZER_STYLE_CYCLE)]
                except ValueError:
                    next_style = VISUALIZER_STYLE_CYCLE[0]
                self.settings.visualizer_style = next_style
                self._overlay_data = self._make_viz_style_overlay(next_style)
                self.config_store.save(self.settings)
                return self.get_snapshot()

            settings = self.settings.model_copy(deep=True)
        speakers = (
            self.mock_source.get_speakers()
            if settings.source == SourceMode.MOCK
            else self.cast_monitor.get_speakers()
        )
        active_list = get_active_speakers(
            speakers, youtube_music_only=settings.youtube_music_only
        )

        with self._lock:
            if not active_list:
                self._overlay_data = {
                    "speaker_name": "",
                    "is_group": False,
                    "index": 0,
                    "total": 0,
                    "duration_sec": 2.0,
                    "expires_mono": time.monotonic() + 2.0,
                    "message": "NO ACTIVE",
                }
            else:
                current_id = self.settings.selected_speaker_id
                cur_idx = next(
                    (i for i, sp in enumerate(active_list) if sp.id == current_id),
                    -1,
                )
                next_idx = (cur_idx + 1) % len(active_list)
                next_sp = active_list[next_idx]
                self.settings.selected_speaker_id = next_sp.id
                self.settings.display_mode = DisplayMode.VISUALIZER
                self.config_store.save(self.settings)
                self._overlay_data = {
                    "speaker_name": next_sp.name,
                    "is_group": next_sp.is_group,
                    "index": next_idx,
                    "total": len(active_list),
                    "duration_sec": 3.0,
                    "expires_mono": time.monotonic() + 3.0,
                    "message": None,
                }
        return self.get_snapshot()

    def press_button_b(self) -> StateSnapshot:
        """Hardware Button B: cycle YTM Visualizer -> Visualizer Only -> 8-Bit Art."""
        with self._lock:
            cur = self.settings.display_mode
            try:
                idx = DISPLAY_MODE_CYCLE.index(cur)
                next_mode = DISPLAY_MODE_CYCLE[(idx + 1) % len(DISPLAY_MODE_CYCLE)]
            except ValueError:
                next_mode = DISPLAY_MODE_CYCLE[0]
            self.settings.display_mode = next_mode
            if next_mode == DisplayMode.VISUALIZER:
                has_active = self._ensure_active_speaker_for_visualizer()
                self._overlay_data = (
                    self._make_mode_overlay(next_mode)
                    if has_active
                    else self._make_no_music_overlay()
                )
            else:
                self._overlay_data = self._make_mode_overlay(next_mode)
            self.config_store.save(self.settings)
        return self.get_snapshot()

    def press_button_a_long(self) -> StateSnapshot:
        """Hardware Button A (~0.8s hold): cycle brightness 100% -> 65% -> 35% -> 15%."""
        with self._lock:
            cur = self.settings.brightness
            next_val = BRIGHTNESS_STEPS[0]
            for step in BRIGHTNESS_STEPS:
                if step < cur - 0.02:
                    next_val = step
                    break
            self.settings.brightness = next_val
            self.config_store.save(self.settings)
        return self.get_snapshot()

    def press_button_b_long(self) -> StateSnapshot:
        """Hardware Button B (~0.8s hold): cycle color_theme and trigger 2s theme OSD."""
        with self._lock:
            cur = self.settings.color_theme
            try:
                idx = COLOR_THEME_CYCLE.index(cur)
                next_theme = COLOR_THEME_CYCLE[(idx + 1) % len(COLOR_THEME_CYCLE)]
            except ValueError:
                next_theme = COLOR_THEME_CYCLE[0]
            self.settings.color_theme = next_theme
            self._overlay_data = {
                "overlay_type": "theme",
                "speaker_name": "",
                "theme": next_theme.value,
                "is_group": False,
                "index": 0,
                "total": 0,
                "duration_sec": 2.5,
                "expires_mono": time.monotonic() + 2.5,
                "message": None,
            }
            self.config_store.save(self.settings)
        return self.get_snapshot()

    def register_device(self, req: DeviceRegistrationRequest) -> DeviceRegistrationResponse:
        """Register or refresh an Interstate 75 W LED matrix controller."""
        manifest = self.ota_manager.get_manifest()
        with self._lock:
            prev = self._devices.get(req.device_id)
            ota_status = prev.ota_status if prev else "idle"
            ota_detail = prev.ota_detail if prev else ""
            ota_job_id = prev.ota_job_id if prev else None
            ota_updated_at = prev.ota_updated_at if prev else None

            if (
                ota_status in {"queued", "downloading", "rebooting"}
                and manifest.available
                and not self.ota_manager.is_update_available(
                    req.firmware_version, req.firmware_build, manifest
                )
            ):
                ota_status = "boot_ok"
                ota_detail = f"Updated to v{req.firmware_version}"
                ota_job_id = None
                ota_updated_at = time.time()
                self._pending_ota.pop(req.device_id, None)

            self._devices[req.device_id] = RegisteredDevice(
                device_id=req.device_id,
                name=req.name,
                ip=req.ip,
                firmware_version=req.firmware_version,
                firmware_build=req.firmware_build,
                matrix=req.matrix,
                capabilities=list(req.capabilities),
                last_seen=time.time(),
                ota_status=ota_status,
                ota_detail=ota_detail,
                ota_job_id=ota_job_id,
                ota_updated_at=ota_updated_at,
            )
            settings = self.settings.model_copy(deep=True)
        self._save_devices()
        return DeviceRegistrationResponse(
            device_id=req.device_id,
            display_mode=settings.display_mode,
            color_theme=settings.color_theme,
            art_pack=settings.art_pack,
            pixel_art_scene=settings.pixel_art_scene,
            text_style=settings.text_style,
            visualizer_style=settings.visualizer_style,
            selected_speaker_id=settings.selected_speaker_id,
            brightness=settings.brightness,
            mic_sensitivity=settings.mic_sensitivity,
        )

    def get_devices(self) -> list[RegisteredDevice]:
        """Return currently registered Interstate 75 W devices."""
        manifest = self.ota_manager.get_manifest()
        now = time.time()
        with self._lock:
            out: list[RegisteredDevice] = []
            for dev in self._devices.values():
                copy = dev.model_copy(deep=True)
                copy.online = (now - copy.last_seen) < 35.0
                copy.update_available = self.ota_manager.is_update_available(
                    copy.firmware_version, copy.firmware_build, manifest
                )
                copy.ota_job_id = self._pending_ota.get(copy.device_id, copy.ota_job_id)
                out.append(copy)
            return out

    def get_ota_manifest(self) -> OtaManifest:
        return self.ota_manager.get_manifest()

    def get_ota_file_path(self, filename: str) -> Path | None:
        return self.ota_manager.resolve_file_path(filename)

    def push_ota(self, device_id: str | None = None) -> StateSnapshot:
        manifest = self.ota_manager.get_manifest()
        if not manifest.available:
            raise ValueError("No firmware bundle available")
        with self._lock:
            if device_id:
                if device_id not in self._devices:
                    raise KeyError(f"Unknown device: {device_id}")
                targets = [device_id]
            else:
                if not self._devices:
                    raise KeyError("No registered devices")
                targets = list(self._devices.keys())

            now = time.time()
            for did in targets:
                self._pending_ota[did] = manifest.job_id
                dev = self._devices[did]
                dev.ota_status = "queued"
                dev.ota_job_id = manifest.job_id
                dev.ota_detail = f"Queued v{manifest.version}"
                dev.ota_updated_at = now
        return self.get_snapshot()

    def record_ota_status(self, report: OtaStatusReport) -> dict[str, Any]:
        with self._lock:
            dev = self._devices.get(report.device_id)
            if dev is not None:
                now = time.time()
                dev.ota_status = report.status
                dev.ota_detail = report.detail
                dev.ota_updated_at = now
                dev.last_seen = now
                if report.status == "boot_ok" and report.version:
                    dev.firmware_version = report.version
                if report.status in {
                    "downloading",
                    "rebooting",
                    "boot_ok",
                    "up_to_date",
                    "rolled_back",
                    "rollback_blocked",
                    "error",
                }:
                    self._pending_ota.pop(report.device_id, None)
                    if report.status in {"boot_ok", "up_to_date", "rolled_back", "rollback_blocked", "error"}:
                        dev.ota_job_id = None
        self._save_devices()
        return {"ok": True}

    def next_pixel_art(self) -> StateSnapshot:
        """Cycle through the 8-bit game art scenes of the active pack."""
        t_sec = time.monotonic() - self._start_mono
        with self._lock:
            scenes = get_pack_scenes(self.settings.art_pack)
            cur = self.settings.pixel_art_scene
            if cur == PixelArtScene.AUTO or cur not in scenes:
                displayed = resolve_scene(cur, t_sec, pack=self.settings.art_pack)
                idx = scenes.index(displayed)
                self.settings.pixel_art_scene = scenes[(idx + 1) % len(scenes)]
            else:
                idx = scenes.index(cur)
                if idx + 1 >= len(scenes):
                    self.settings.pixel_art_scene = PixelArtScene.AUTO
                else:
                    self.settings.pixel_art_scene = scenes[idx + 1]
            self.config_store.save(self.settings)
        return self.get_snapshot()

    def _resolve_context(
        self,
    ) -> tuple[
        AppSettings,
        list[SpeakerInfo],
        int,
        ArtworkResult | None,
        Any,
        SpeakerOverlay | None,
        float,
        str,
    ]:
        with self._lock:
            settings = self.settings.model_copy(deep=True)
        speakers = (
            self.mock_source.get_speakers()
            if settings.source == SourceMode.MOCK
            else self.cast_monitor.get_speakers()
        )
        active_list = get_active_speakers(
            speakers, youtube_music_only=settings.youtube_music_only
        )
        active_count = len(active_list)
        if not settings.selected_speaker_id or not any(
            s.id == settings.selected_speaker_id for s in speakers
        ):
            fallback_sp = active_list[0] if active_list else (speakers[0] if speakers else None)
            if fallback_sp is not None:
                with self._lock:
                    self.settings.selected_speaker_id = fallback_sp.id
                    settings.selected_speaker_id = fallback_sp.id
                    self.config_store.save(self.settings)
        probe = build_now_playing(
            speakers=speakers,
            selected_speaker_id=settings.selected_speaker_id,
            youtube_music_only=settings.youtube_music_only,
            palette=ColorPalette(),
            source=settings.source,
        )
        artwork = None
        if probe.artwork_url:
            artwork = self.artwork_manager.get_cached(probe.artwork_url)
            if artwork is None:
                self.artwork_manager.ensure_fetched(probe.artwork_url)

        palette = get_theme_palette(
            settings.color_theme,
            artwork.palette if artwork is not None else None,
        )
        now_playing = build_now_playing(
            speakers=speakers,
            selected_speaker_id=settings.selected_speaker_id,
            youtube_music_only=settings.youtube_music_only,
            palette=palette,
            source=settings.source,
        )
        t_sec = time.monotonic() - self._start_mono
        overlay = self._get_active_overlay()
        current_art = resolve_scene(
            settings.pixel_art_scene, t_sec, pack=settings.art_pack
        ).value.lower()
        return (
            settings,
            speakers,
            active_count,
            artwork,
            now_playing,
            overlay,
            t_sec,
            current_art,
        )

    def _build_snapshot(
        self,
        settings: AppSettings,
        speakers: list[SpeakerInfo],
        active_count: int,
        now_playing: Any,
        overlay: SpeakerOverlay | None,
        current_art: str,
    ) -> StateSnapshot:
        cast_status = self.cast_monitor.status_text if self.enable_cast else "disabled"
        cast_error = self.cast_monitor.last_error if self.enable_cast else None
        return StateSnapshot(
            now_playing=now_playing,
            speakers=speakers,
            active_speaker_count=active_count,
            settings=settings,
            overlay=overlay,
            current_pixel_art=current_art,
            cast_status=cast_status,
            cast_error=cast_error,
            devices=self.get_devices(),
            firmware_available=self.ota_manager.get_manifest(),
        )

    def get_snapshot(self) -> StateSnapshot:
        settings, speakers, active_count, _art, np, overlay, _t, current_art = (
            self._resolve_context()
        )
        return self._build_snapshot(settings, speakers, active_count, np, overlay, current_art)

    def get_device_payload(
        self,
        include_art: bool = False,
        device_id: str | None = None,
        client_ip: str = "",
    ) -> DeviceNowPlayingPayload:
        settings, _speakers, active_count, artwork, np, overlay, t_sec, _art = (
            self._resolve_context()
        )
        ota_job_id: str | None = None
        needs_registration = False
        if device_id:
            with self._lock:
                dev = self._devices.get(device_id)
                if dev is not None:
                    dev.last_seen = time.time()
                    if client_ip and not dev.ip:
                        dev.ip = client_ip
                    if dev.firmware_version == "unknown":
                        needs_registration = True
                else:
                    self._devices[device_id] = RegisteredDevice(
                        device_id=device_id,
                        name="Interstate 75 W",
                        ip=client_ip or "",
                        firmware_version="unknown",
                        firmware_build=None,
                        matrix=MatrixDimensions(),
                        capabilities=["rgb888_art", "max9814_mic", "ota"],
                        last_seen=time.time(),
                    )
                    needs_registration = True
                ota_job_id = self._pending_ota.get(device_id)
        art_b64 = None
        if include_art and artwork is not None:
            art_b64 = base64.b64encode(artwork.rgb32).decode("ascii")

        remote_bands: list[float] | None = None
        remote_bands_seq_b64: str | None = None
        remote_bands_fps: int | None = None
        remote_audio_source: str | None = None
        if (
            settings.display_mode == DisplayMode.VISUALIZER
            and np.active
            and np.player_state in {PlayerState.PLAYING, PlayerState.BUFFERING}
        ):
            band_seq, is_real_fft = self.remote_audio.get_band_sequence(
                active=np.active,
                player_state=np.player_state,
                content_id=np.content_id,
                title=np.title,
                artist=np.artist,
                position_sec=np.position_sec,
                t_sec=t_sec,
                allow_precompute=(settings.source == SourceMode.CAST),
                num_frames=18,
                fps=30,
            )
            remote_bands = [round(v, 3) for v in band_seq[0]]
            packed = bytes(
                int(max(0.0, min(1.0, v)) * 255.0 + 0.5) for frame in band_seq for v in frame
            )
            remote_bands_seq_b64 = base64.b64encode(packed).decode("ascii")
            remote_bands_fps = 30
            remote_audio_source = "ytm_fft" if is_real_fft else "procedural"

        return DeviceNowPlayingPayload(
            active=np.active,
            state=np.player_state,
            title=np.title,
            artist=np.artist,
            album=np.album,
            speaker=np.speaker_name or "",
            is_group=np.is_group,
            position_sec=round(np.position_sec, 2) if np.position_sec is not None else None,
            duration_sec=round(np.duration_sec, 2) if np.duration_sec is not None else None,
            display_mode=settings.display_mode,
            color_theme=settings.color_theme,
            art_pack=settings.art_pack,
            pixel_art_scene=settings.pixel_art_scene,
            text_style=settings.text_style,
            visualizer_style=settings.visualizer_style,
            brightness=settings.brightness,
            mic_sensitivity=settings.mic_sensitivity,
            active_speaker_count=active_count,
            palette=np.palette.as_lists(),
            artwork_rgb888_b64=art_b64,
            remote_bands=remote_bands,
            remote_bands_seq_b64=remote_bands_seq_b64,
            remote_bands_fps=remote_bands_fps,
            remote_audio_source=remote_audio_source,
            overlay=overlay,
            ota_job_id=ota_job_id,
            needs_registration=needs_registration,
        )

    def render_frame(self) -> tuple[bytes, float, StateSnapshot]:
        settings, speakers, active_count, artwork, np, overlay, t_sec, current_art = (
            self._resolve_context()
        )
        audio_state = (
            PlayerState.PLAYING
            if settings.display_mode == DisplayMode.VISUALIZER_ONLY
            else np.player_state
        )
        effective_audio_mode = settings.audio_mode
        if (
            settings.display_mode == DisplayMode.VISUALIZER
            and settings.audio_mode == AudioMode.SIMULATED
            and np.active
            and np.player_state in {PlayerState.PLAYING, PlayerState.BUFFERING}
        ):
            remote_bands, _ = self.remote_audio.get_bands(
                active=np.active,
                player_state=np.player_state,
                content_id=np.content_id,
                title=np.title,
                artist=np.artist,
                position_sec=np.position_sec,
                t_sec=t_sec,
                allow_precompute=(settings.source == SourceMode.CAST),
            )
            self.audio_engine.set_external_bands(remote_bands)
            effective_audio_mode = AudioMode.MIC
        bands, peaks = self.audio_engine.step(
            player_state=audio_state,
            audio_mode=effective_audio_mode,
            t_sec=t_sec,
        )
        rgb = self.renderer.render(
            now_playing=np,
            artwork=artwork,
            bands=bands,
            peaks=peaks,
            mode=settings.display_mode,
            color_theme=settings.color_theme,
            pixel_art_scene=settings.pixel_art_scene,
            overlay=overlay,
            t_sec=t_sec,
            brightness=settings.brightness,
            text_style=settings.text_style,
            visualizer_style=settings.visualizer_style,
            art_pack=settings.art_pack,
        )
        snapshot = self._build_snapshot(settings, speakers, active_count, np, overlay, current_art)
        return rgb, t_sec, snapshot

    def get_pixel_art_previews(self, pack: ArtPack | None = None) -> list[dict[str, Any]]:
        """Render and cache animated 8-bit preview keyframes for a given art pack."""
        with self._lock:
            target_pack = pack if pack is not None else self.settings.art_pack
            cache_map: dict[ArtPack, list[dict[str, Any]]] = getattr(
                self, "_pixel_art_previews_cache", {}
            )
            if isinstance(cache_map, dict) and target_pack in cache_map:
                return cache_map[target_pack]

        if target_pack == ArtPack.ALL:
            previews = [
                entry
                for sub_pack in CONCRETE_ART_PACKS
                for entry in self.get_pixel_art_previews(sub_pack)
            ]
        else:
            previews = []
            sample_times = [i * 0.8 for i in range(10)]
            for entry in get_pack_catalog(target_pack):
                scene = PixelArtScene(entry["id"])
                frames_b64: list[str] = []
                for t in sample_times:
                    canvas = Matrix32Canvas()
                    render_pixel_art(canvas, scene, t, pack=target_pack)
                    frames_b64.append(base64.b64encode(bytes(canvas.buf)).decode("ascii"))
                previews.append(
                    {
                        "id": entry["id"],
                        "label": entry["label"],
                        "w": MATRIX_WIDTH,
                        "h": MATRIX_HEIGHT,
                        "frames_b64": frames_b64,
                    }
                )

        with self._lock:
            cache_map = getattr(self, "_pixel_art_previews_cache", {})
            if not isinstance(cache_map, dict):
                cache_map = {}
            cache_map[target_pack] = previews
            self._pixel_art_previews_cache = cache_map
        return previews


def create_app(
    initial_source: SourceMode | None = None,
    youtube_music_only: bool | None = None,
    enable_cast: bool = True,
    config_path: str | Path | None = None,
    advertise_mdns: bool = False,
    mdns_port: int = 8000,
    advertise_ip: str | None = None,
    firmware_dir: str | Path | None = None,
) -> FastAPI:
    controller = VisualizerController(
        initial_source=initial_source,
        youtube_music_only=youtube_music_only,
        enable_cast=enable_cast,
        config_path=config_path,
        firmware_dir=firmware_dir,
    )
    emulator_dir = _resolve_emulator_dir()
    mdns_advertiser = (
        BackendMDNSAdvertiser(port=mdns_port, advertise_ip=advertise_ip)
        if advertise_mdns
        else None
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        controller.start()
        if mdns_advertiser is not None:
            await mdns_advertiser.start()
        try:
            yield
        finally:
            if mdns_advertiser is not None:
                await mdns_advertiser.stop()
            controller.stop()

    app = FastAPI(
        title="YouTube Music 32x32 Visualizer",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.controller = controller

    @app.get("/manifest.webmanifest")
    @app.get("/static/manifest.webmanifest")
    async def webmanifest() -> FileResponse:
        manifest_path = emulator_dir / "manifest.webmanifest"
        if not manifest_path.exists():
            raise HTTPException(status_code=404, detail="Web manifest not found")
        return FileResponse(manifest_path, media_type="application/manifest+json")

    if emulator_dir.exists():
        app.mount("/static", StaticFiles(directory=str(emulator_dir)), name="static")

    @app.get("/")
    async def index() -> FileResponse:
        index_path = emulator_dir / "index.html"
        if not index_path.exists():
            raise HTTPException(status_code=404, detail="Emulator UI not found")
        return FileResponse(index_path)

    @app.get("/api/state", response_model=StateSnapshot)
    async def get_state() -> StateSnapshot:
        return controller.get_snapshot()

    @app.get("/api/config")
    async def get_config() -> dict[str, Any]:
        with controller._lock:
            cfg = controller.settings.model_copy(deep=True)
        return {
            "config_path": str(controller.config_store.path) if controller.config_store.path else None,
            "settings": cfg.model_dump(mode="json"),
        }

    @app.post("/api/settings", response_model=StateSnapshot)
    async def post_settings(payload: SettingsUpdate) -> StateSnapshot:
        controller.update_settings(payload)
        return controller.get_snapshot()

    @app.post("/api/mock/{action}", response_model=StateSnapshot)
    async def post_mock_action(action: str) -> StateSnapshot:
        if action == "next":
            controller.mock_source.next_track()
        elif action == "prev":
            controller.mock_source.prev_track()
        elif action == "toggle":
            controller.mock_source.toggle_play()
        else:
            raise HTTPException(status_code=400, detail=f"Unknown mock action: {action}")
        return controller.get_snapshot()

    @app.post("/api/mock/speaker/{speaker_id}", response_model=StateSnapshot)
    async def post_mock_speaker(speaker_id: str) -> StateSnapshot:
        if not controller.mock_source.set_active_speaker(speaker_id):
            raise HTTPException(status_code=404, detail=f"Unknown mock speaker: {speaker_id}")
        return controller.get_snapshot()

    @app.post("/api/cast/rescan", response_model=StateSnapshot)
    async def post_cast_rescan() -> StateSnapshot:
        if controller.enable_cast:
            controller.cast_monitor.rescan()
        return controller.get_snapshot()

    @app.post("/api/hardware/button/a", response_model=StateSnapshot)
    async def post_hardware_button_a() -> StateSnapshot:
        return controller.press_button_a()

    @app.post("/api/hardware/button/b", response_model=StateSnapshot)
    async def post_hardware_button_b() -> StateSnapshot:
        return controller.press_button_b()

    @app.post("/api/hardware/button/a-long", response_model=StateSnapshot)
    async def post_hardware_button_a_long() -> StateSnapshot:
        return controller.press_button_a_long()

    @app.post("/api/hardware/button/b-long", response_model=StateSnapshot)
    async def post_hardware_button_b_long() -> StateSnapshot:
        return controller.press_button_b_long()

    @app.post("/api/devices/register", response_model=DeviceRegistrationResponse)
    async def post_devices_register(
        payload: DeviceRegistrationRequest,
    ) -> DeviceRegistrationResponse:
        return controller.register_device(payload)

    @app.get("/api/devices")
    async def get_devices() -> dict[str, Any]:
        return {"devices": [dev.model_dump(mode="json") for dev in controller.get_devices()]}

    @app.post("/api/pixel-art/next", response_model=StateSnapshot)
    async def post_pixel_art_next() -> StateSnapshot:
        return controller.next_pixel_art()

    @app.get("/api/pixel-art/previews")
    async def get_pixel_art_previews(pack: ArtPack | None = Query(default=None)) -> dict[str, Any]:
        target_pack = pack if pack is not None else controller.settings.art_pack
        return {
            "pack": target_pack.value,
            "packs": list(ART_PACK_CATALOG),
            "scenes": controller.get_pixel_art_previews(target_pack),
        }

    @app.get("/api/device/now-playing", response_model=DeviceNowPlayingPayload)
    async def get_device_now_playing(
        request: Request,
        include_art: bool = Query(default=False),
        device_id: str | None = Query(default=None),
    ) -> DeviceNowPlayingPayload:
        client_ip = request.client.host if request.client else ""
        return controller.get_device_payload(
            include_art=include_art,
            device_id=device_id,
            client_ip=client_ip,
        )

    @app.get("/api/ota/manifest", response_model=OtaManifest)
    async def get_ota_manifest() -> OtaManifest:
        manifest = controller.get_ota_manifest()
        if not manifest.available:
            raise HTTPException(status_code=404, detail="No firmware bundle available")
        return manifest

    @app.get("/api/ota/file/{filename}")
    async def get_ota_file(filename: str) -> FileResponse:
        path = controller.get_ota_file_path(filename)
        if path is None:
            raise HTTPException(status_code=404, detail=f"Unknown or disallowed OTA file: {filename}")
        return FileResponse(path, media_type="text/plain; charset=utf-8")

    @app.post("/api/ota/push", response_model=StateSnapshot)
    async def post_ota_push(payload: OtaPushRequest | None = None) -> StateSnapshot:
        try:
            return controller.push_ota(payload.device_id if payload else None)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/ota/status")
    async def post_ota_status(report: OtaStatusReport) -> dict[str, Any]:
        return controller.record_ota_status(report)

    @app.post("/api/device/settings", response_model=DeviceNowPlayingPayload)
    async def post_device_settings(payload: SettingsUpdate) -> DeviceNowPlayingPayload:
        controller.update_settings(payload)
        return controller.get_device_payload(include_art=False)

    @app.post("/api/device/button/{action}", response_model=DeviceNowPlayingPayload)
    async def post_device_button(action: str) -> DeviceNowPlayingPayload:
        if action == "a":
            controller.press_button_a()
        elif action == "b":
            controller.press_button_b()
        elif action == "a-long":
            controller.press_button_a_long()
        elif action == "b-long":
            controller.press_button_b_long()
        else:
            raise HTTPException(status_code=400, detail=f"Unknown button action: {action}")
        return controller.get_device_payload(include_art=False)

    @app.websocket("/ws/emulator")
    async def ws_emulator(websocket: WebSocket) -> None:
        await websocket.accept()

        async def _recv_loop() -> None:
            while True:
                raw = await websocket.receive_text()
                try:
                    msg: dict[str, Any] = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if msg.get("type") == "audio_bands":
                    bands = msg.get("bands")
                    if isinstance(bands, list):
                        controller.audio_engine.set_external_bands(bands)

        recv_task = asyncio.create_task(_recv_loop())
        last_state_sent = 0.0
        last_state_sig: tuple[Any, ...] | None = None

        try:
            while True:
                rgb, t_sec, snapshot = controller.render_frame()
                sig = (
                    snapshot.now_playing.title,
                    snapshot.now_playing.artist,
                    snapshot.now_playing.speaker_id,
                    snapshot.now_playing.player_state,
                    snapshot.settings.source,
                    snapshot.settings.display_mode,
                    snapshot.settings.color_theme,
                    snapshot.settings.art_pack,
                    snapshot.settings.pixel_art_scene,
                    snapshot.settings.text_style,
                    snapshot.settings.visualizer_style,
                    snapshot.settings.audio_mode,
                    snapshot.settings.brightness,
                    snapshot.settings.mic_sensitivity,
                    snapshot.settings.selected_speaker_id,
                    snapshot.settings.youtube_music_only,
                    snapshot.active_speaker_count,
                    snapshot.current_pixel_art,
                    (
                        snapshot.overlay.overlay_type,
                        snapshot.overlay.mode,
                        snapshot.overlay.theme,
                        snapshot.overlay.speaker_name,
                        snapshot.overlay.message,
                    )
                    if snapshot.overlay
                    else None,
                    len(snapshot.speakers),
                    snapshot.cast_status,
                    tuple(
                        (
                            d.device_id,
                            d.firmware_version,
                            d.firmware_build,
                            d.ota_status,
                            d.ota_detail,
                            d.update_available,
                            d.online,
                        )
                        for d in snapshot.devices
                    ),
                    snapshot.firmware_available.job_id if snapshot.firmware_available else None,
                )
                now_mono = time.monotonic()
                if sig != last_state_sig or (now_mono - last_state_sent) >= 0.5:
                    await websocket.send_json(
                        {
                            "type": "state",
                            "snapshot": snapshot.model_dump(mode="json"),
                        }
                    )
                    last_state_sig = sig
                    last_state_sent = now_mono

                await websocket.send_json(
                    {
                        "type": "frame",
                        "w": MATRIX_WIDTH,
                        "h": MATRIX_HEIGHT,
                        "rgb_b64": base64.b64encode(rgb).decode("ascii"),
                        "t": round(t_sec, 3),
                    }
                )
                await asyncio.sleep(0.04)
        except (WebSocketDisconnect, asyncio.CancelledError):
            pass
        finally:
            recv_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await recv_task

    return app
