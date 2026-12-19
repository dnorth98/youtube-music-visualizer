"""Unit tests for persistent ConfigStore and YTM_VIZ_* environment variable overrides."""

from pathlib import Path

from ytm_visualizer.config import ConfigStore, apply_env_overrides, default_config_path
from ytm_visualizer.models import (
    AppSettings,
    ArtPack,
    AudioMode,
    ColorTheme,
    DisplayMode,
    PixelArtScene,
    SourceMode,
    TextStyle,
)


def test_config_store_loads_defaults_when_missing(tmp_path: Path):
    cfg_path = tmp_path / "missing" / "config.json"
    store = ConfigStore(cfg_path)
    loaded = store.load(environ={})
    assert loaded == AppSettings()


def test_config_store_save_and_reload_roundtrip(tmp_path: Path):
    cfg_path = tmp_path / "nested" / "config.json"
    store = ConfigStore(cfg_path)

    custom = AppSettings(
        source=SourceMode.MOCK,
        display_mode=DisplayMode.PIXEL_ART,
        color_theme=ColorTheme.CYBERPUNK,
        art_pack=ArtPack.SCIFI,
        pixel_art_scene=PixelArtScene.LIGHTSABER,
        text_style=TextStyle.SCROLL,
        selected_speaker_id="mock-nest-living",
        youtube_music_only=False,
        audio_mode=AudioMode.OFF,
        brightness=0.55,
        mic_sensitivity=1.8,
    )
    store.save(custom)
    assert cfg_path.exists()

    reloaded = ConfigStore(cfg_path).load(environ={})
    assert reloaded == custom


def test_config_store_migrates_legacy_scene_ids(tmp_path: Path):
    cfg_path = tmp_path / "config.json"
    cfg_path.write_text(
        '{"art_pack": "SCIFI", "pixel_art_scene": "STRANGER_WALL", "brightness": 0.7}',
        encoding="utf-8",
    )
    loaded = ConfigStore(cfg_path).load(environ={})
    assert loaded.art_pack == ArtPack.SCIFI
    assert loaded.pixel_art_scene == PixelArtScene.HAL_9000
    assert loaded.brightness == 0.7

    env_migrated = apply_env_overrides(
        AppSettings(),
        environ={"YTM_VIZ_PIXEL_ART_SCENE": "VAPOR_SUN"},
    )
    assert env_migrated.pixel_art_scene == PixelArtScene.KITT_SCANNER


def test_config_store_falls_back_gracefully_on_corrupt_json(tmp_path: Path):
    cfg_path = tmp_path / "config.json"
    cfg_path.write_text("{not valid json", encoding="utf-8")

    loaded = ConfigStore(cfg_path).load(environ={})
    assert loaded == AppSettings()


def test_env_overrides_apply_valid_and_ignore_invalid(monkeypatch, tmp_path: Path):
    custom_path = tmp_path / "env-config.json"
    monkeypatch.setenv("YTM_VIZ_CONFIG", str(custom_path))
    assert default_config_path() == custom_path

    base = AppSettings()
    overridden = apply_env_overrides(
        base,
        environ={
            "YTM_VIZ_SOURCE": "mock",
            "YTM_VIZ_DISPLAY_MODE": "visualizer-only",
            "YTM_VIZ_COLOR_THEME": "neon",
            "YTM_VIZ_ART_PACK": "broforce",
            "YTM_VIZ_PIXEL_ART_SCENE": "donkey-kong",
            "YTM_VIZ_TEXT_STYLE": "scroll",
            "YTM_VIZ_BRIGHTNESS": "0.42",
            "YTM_VIZ_MIC_SENSITIVITY": "2.4",
            "YTM_VIZ_YOUTUBE_MUSIC_ONLY": "false",
            "YTM_VIZ_AUDIO_MODE": "off",
            "YTM_VIZ_SELECTED_SPEAKER_ID": "Living-Room",
        },
    )
    assert overridden.source == SourceMode.MOCK
    assert overridden.display_mode == DisplayMode.VISUALIZER_ONLY
    assert overridden.color_theme == ColorTheme.NEON
    assert overridden.art_pack == ArtPack.BROFORCE
    assert overridden.pixel_art_scene == PixelArtScene.DONKEY_KONG
    assert overridden.text_style == TextStyle.SCROLL
    assert overridden.brightness == 0.42
    assert overridden.mic_sensitivity == 2.4
    assert overridden.youtube_music_only is False
    assert overridden.audio_mode == AudioMode.OFF
    assert overridden.selected_speaker_id == "Living-Room"

    all_env = apply_env_overrides(base, environ={"YTM_VIZ_ART_PACK": "all"})
    assert all_env.art_pack == ArtPack.ALL

    # Invalid values are ignored without crashing; "auto" clears speaker selection
    safe = apply_env_overrides(
        overridden,
        environ={
            "YTM_VIZ_COLOR_THEME": "not-a-theme",
            "YTM_VIZ_BRIGHTNESS": "not-a-float",
            "YTM_VIZ_MIC_SENSITIVITY": "bad-sens",
            "YTM_VIZ_YOUTUBE_MUSIC_ONLY": "maybe",
            "YTM_VIZ_SELECTED_SPEAKER_ID": "auto",
        },
    )
    assert safe.color_theme == ColorTheme.NEON
    assert safe.brightness == 0.42
    assert safe.mic_sensitivity == 2.4
    assert safe.youtube_music_only is False
    assert safe.selected_speaker_id is None
