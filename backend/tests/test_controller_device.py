"""Unit tests for VisualizerController long-presses, device registration, and mDNS helper."""

from ytm_visualizer.mdns import _detect_lan_ip
from ytm_visualizer.models import (
    ColorTheme,
    DeviceRegistrationRequest,
    PixelArtScene,
    SettingsUpdate,
    SourceMode,
)
from ytm_visualizer.server import BRIGHTNESS_STEPS, COLOR_THEME_CYCLE, VisualizerController


def test_controller_long_presses_and_device_registration(tmp_path):
    cfg = tmp_path / "config.json"
    ctrl = VisualizerController(
        initial_source=SourceMode.MOCK,
        enable_cast=False,
        config_path=cfg,
    )
    ctrl.update_settings(
        SettingsUpdate(
            brightness=1.0,
            pixel_art_scene=PixelArtScene.GALAGA,
            color_theme=ColorTheme.RAINBOW,
        )
    )

    brt_cycle = [ctrl.press_button_a_long().settings.brightness for _ in range(4)]
    assert tuple(brt_cycle) == (0.65, 0.35, 0.15, 1.0)
    assert ctrl._overlay_data is None  # brightness OSD is rendered on-device

    themes = [ctrl.press_button_b_long().settings.color_theme for _ in range(len(COLOR_THEME_CYCLE))]
    assert tuple(themes) == COLOR_THEME_CYCLE[1:] + COLOR_THEME_CYCLE[:1]

    payload = ctrl.get_device_payload(include_art=False)
    assert payload.brightness == 1.0
    assert payload.pixel_art_scene == PixelArtScene.GALAGA

    reg_resp = ctrl.register_device(
        DeviceRegistrationRequest(
            device_id="i75w-00112233",
            name="Studio Matrix",
            ip="192.168.1.77",
            capabilities=["rgb888_art", "max9814_mic"],
        )
    )
    assert reg_resp.device_id == "i75w-00112233"
    assert reg_resp.brightness in BRIGHTNESS_STEPS
    devices = ctrl.get_devices()
    assert len(devices) == 1
    assert devices[0].name == "Studio Matrix"


def test_detect_lan_ip_explicit_override():
    assert _detect_lan_ip("192.168.1.50") == "192.168.1.50"
    fallback = _detect_lan_ip("0.0.0.0")
    assert isinstance(fallback, str) and len(fallback.split(".")) == 4
