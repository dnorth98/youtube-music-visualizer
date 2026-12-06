"""Persistent JSON configuration and YTM_VIZ_* environment variable overrides."""

from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
from pathlib import Path
from typing import Mapping

from pydantic import ValidationError

from .models import (
    AppSettings,
    ArtPack,
    AudioMode,
    ColorTheme,
    DisplayMode,
    PixelArtScene,
    SourceMode,
    TextStyle,
)

logger = logging.getLogger(__name__)

ENV_CONFIG_PATH = "YTM_VIZ_CONFIG"

_LEGACY_SCENE_MAP: dict[str, str] = {
    "STRANGER_WALL": "HAL_9000",
    "LASER_PYRAMID": "NEON_FLAMINGO",
    "CYBER_ROAD": "RETRO_TV",
    "VAPOR_SUN": "KITT_SCANNER",
    "JAWS_WAVE": "TARDIS",
}


def default_config_path() -> Path:
    """Return the default config.json path, honoring YTM_VIZ_CONFIG if set."""
    override = os.environ.get(ENV_CONFIG_PATH, "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / ".config" / "ytm-visualizer" / "config.json"


def _parse_bool(raw: str) -> bool | None:
    val = raw.strip().lower()
    if val in {"1", "true", "yes", "on"}:
        return True
    if val in {"0", "false", "no", "off"}:
        return False
    return None


def _parse_enum(enum_cls, raw: str):
    cleaned = raw.strip().upper().replace("-", "_")
    if enum_cls is PixelArtScene:
        cleaned = _LEGACY_SCENE_MAP.get(cleaned, cleaned)
    return enum_cls(cleaned)


def apply_env_overrides(
    settings: AppSettings,
    environ: Mapping[str, str] | None = None,
) -> AppSettings:
    """Return a copy of settings with valid YTM_VIZ_* environment overrides applied."""
    env = os.environ if environ is None else environ
    updated = settings.model_copy(deep=True)

    enum_fields = (
        ("YTM_VIZ_SOURCE", "source", SourceMode),
        ("YTM_VIZ_DISPLAY_MODE", "display_mode", DisplayMode),
        ("YTM_VIZ_COLOR_THEME", "color_theme", ColorTheme),
        ("YTM_VIZ_PIXEL_ART_SCENE", "pixel_art_scene", PixelArtScene),
        ("YTM_VIZ_ART_PACK", "art_pack", ArtPack),
        ("YTM_VIZ_TEXT_STYLE", "text_style", TextStyle),
        ("YTM_VIZ_AUDIO_MODE", "audio_mode", AudioMode),
    )
    for env_key, attr, enum_cls in enum_fields:
        raw = env.get(env_key)
        if raw is not None and raw.strip():
            try:
                setattr(updated, attr, _parse_enum(enum_cls, raw))
            except ValueError:
                logger.warning("Ignoring invalid %s=%r", env_key, raw)

    raw_bright = env.get("YTM_VIZ_BRIGHTNESS")
    if raw_bright is not None and raw_bright.strip():
        try:
            val = float(raw_bright)
            updated.brightness = max(0.1, min(1.0, val))
        except ValueError:
            logger.warning("Ignoring invalid YTM_VIZ_BRIGHTNESS=%r", raw_bright)

    raw_mic_sens = env.get("YTM_VIZ_MIC_SENSITIVITY")
    if raw_mic_sens is not None and raw_mic_sens.strip():
        try:
            val = float(raw_mic_sens)
            updated.mic_sensitivity = max(0.2, min(3.0, val))
        except ValueError:
            logger.warning("Ignoring invalid YTM_VIZ_MIC_SENSITIVITY=%r", raw_mic_sens)

    raw_ytm = env.get("YTM_VIZ_YOUTUBE_MUSIC_ONLY")
    if raw_ytm is not None and raw_ytm.strip():
        parsed = _parse_bool(raw_ytm)
        if parsed is None:
            logger.warning("Ignoring invalid YTM_VIZ_YOUTUBE_MUSIC_ONLY=%r", raw_ytm)
        else:
            updated.youtube_music_only = parsed

    if "YTM_VIZ_SELECTED_SPEAKER_ID" in env:
        raw_spk = env["YTM_VIZ_SELECTED_SPEAKER_ID"].strip()
        if raw_spk.lower() in {"", "auto", "none", "null"}:
            updated.selected_speaker_id = None
        else:
            updated.selected_speaker_id = raw_spk

    return updated


class ConfigStore:
    """Thread-safe atomic JSON store for AppSettings (or in-memory if path is None)."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self._lock = threading.RLock()

    def load(self, environ: Mapping[str, str] | None = None) -> AppSettings:
        settings = AppSettings()
        if self.path is not None:
            with self._lock:
                if self.path.exists():
                    try:
                        raw = self.path.read_text(encoding="utf-8")
                        data = json.loads(raw)
                        if isinstance(data, dict):
                            scene = data.get("pixel_art_scene")
                            if isinstance(scene, str):
                                mapped = _LEGACY_SCENE_MAP.get(scene.strip().upper())
                                if mapped is not None:
                                    data["pixel_art_scene"] = mapped
                        settings = AppSettings.model_validate(data)
                    except (OSError, json.JSONDecodeError, ValidationError) as exc:
                        logger.warning("Failed to load config %s (%s); using defaults", self.path, exc)
                        settings = AppSettings()
        return apply_env_overrides(settings, environ=environ)

    def save(self, settings: AppSettings) -> None:
        if self.path is None:
            return
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = json.dumps(settings.model_dump(mode="json"), indent=2) + "\n"
            fd, tmp_name = tempfile.mkstemp(
                prefix=".config-",
                suffix=".tmp",
                dir=str(self.path.parent),
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(payload)
                os.replace(tmp_name, self.path)
            except Exception:
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
                raise
