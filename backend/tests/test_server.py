"""Integration tests for FastAPI REST endpoints, A/B hardware buttons, gallery, and WS."""

import base64

from fastapi.testclient import TestClient

from ytm_visualizer.models import ArtPack, ColorTheme, DisplayMode, PixelArtScene, SourceMode, TextStyle
from ytm_visualizer.renderer import FRAME_BYTE_LEN
from ytm_visualizer.server import _resolve_emulator_dir, create_app


def _make_test_client() -> TestClient:
    app = create_app(
        initial_source=SourceMode.MOCK,
        youtube_music_only=True,
        enable_cast=False,
        config_path=None,
    )
    return TestClient(app)


def test_static_ui_and_state_endpoints():
    with _make_test_client() as client:
        root_resp = client.get("/")
        assert root_resp.status_code == 200
        for expected in (
            "apple-mobile-web-app-capable",
            "manifest.webmanifest",
            "btn-preview-toggle",
            "settings-drawer",
            "btn-hw-a",
            "btn-hw-b",
            "art-gallery",
            "mic-sensitivity-slider",
            "VISUALIZER_ONLY",
            "viz-style-buttons",
            "quick-viz-style-buttons",
            "art-pack-buttons",
            "setup-wifi-password",
            "btn-toggle-setup-pw",
            "btn-ota-banner",
            "ota-section",
            "ota-bundle-badge",
            "ota-device-list",
        ):
            assert expected in root_resp.text

        for manifest_url in ("/manifest.webmanifest", "/static/manifest.webmanifest"):
            manifest_resp = client.get(manifest_url)
            assert manifest_resp.status_code == 200
            assert manifest_resp.headers["content-type"].startswith("application/manifest+json")
            manifest = manifest_resp.json()
            assert manifest["display"] == "standalone"
            assert manifest["scope"] == "/"
            assert manifest["start_url"] == "/"

        for icon_url in (
            "/static/icon-192.png",
            "/static/icon-512.png",
            "/static/icon-maskable-512.png",
            "/static/apple-touch-icon.png",
            "/static/favicon-32.png",
        ):
            png_resp = client.get(icon_url)
            assert png_resp.status_code == 200
            assert png_resp.headers["content-type"].startswith("image/png")

        icon_resp = client.get("/static/icon.svg")
        assert icon_resp.status_code == 200
        assert "<svg" in icon_resp.text

        js_resp = client.get("/static/app.js")
        assert js_resp.status_code == 200
        assert "ws/emulator" in js_resp.text

        state_resp = client.get("/api/state")
        assert state_resp.status_code == 200
        snap = state_resp.json()
        assert snap["settings"]["source"] == "MOCK"
        assert snap["settings"]["display_mode"] == DisplayMode.VISUALIZER.value
        assert snap["settings"]["color_theme"] == ColorTheme.RAINBOW.value
        assert snap["settings"]["text_style"] == TextStyle.STATIC.value
        assert snap["now_playing"]["active"] is True
        assert len(snap["speakers"]) == 4
        assert snap["active_speaker_count"] == 3


def test_pixel_art_previews_endpoint_returns_all_9_animated_scenes():
    with _make_test_client() as client:
        resp = client.get("/api/pixel-art/previews")
        assert resp.status_code == 200
        data = resp.json()
        scenes = data["scenes"]
        assert len(scenes) == 9
        ids = [s["id"] for s in scenes]
        for expected in ("MARIO", "ZELDA_CAVE", "DONKEY_KONG", "GALAGA", "DUCK_HUNT", "BREAKOUT"):
            assert expected in ids
        assert "ZELDA" not in ids
        for scene in scenes:
            assert scene["w"] == 32
            assert scene["h"] == 32
            assert len(scene["frames_b64"]) == 10
            assert len(base64.b64decode(scene["frames_b64"][0])) == FRAME_BYTE_LEN


def test_settings_update_themes_text_style_pixel_art_and_device_payload():
    with _make_test_client() as client:
        pin_resp = client.post(
            "/api/settings",
            json={
                "selected_speaker_id": "mock-nest-living",
                "display_mode": "VISUALIZER_ONLY",
                "color_theme": "CYBERPUNK",
                "pixel_art_scene": "ZELDA_CAVE",
                "text_style": "SCROLL",
            },
        )
        assert pin_resp.status_code == 200
        pinned = pin_resp.json()
        assert pinned["settings"]["selected_speaker_id"] == "mock-nest-living"
        assert pinned["settings"]["display_mode"] == DisplayMode.VISUALIZER_ONLY.value
        assert pinned["settings"]["color_theme"] == ColorTheme.CYBERPUNK.value
        assert pinned["settings"]["pixel_art_scene"] == PixelArtScene.ZELDA_CAVE.value
        assert pinned["settings"]["text_style"] == TextStyle.SCROLL.value
        assert pinned["now_playing"]["speaker_id"] == "mock-nest-living"

        # Omitting selected_speaker_id keeps it pinned
        keep_resp = client.post("/api/settings", json={"brightness": 0.75, "mic_sensitivity": 1.6})
        assert keep_resp.status_code == 200
        assert keep_resp.json()["settings"]["selected_speaker_id"] == "mock-nest-living"
        assert keep_resp.json()["settings"]["brightness"] == 0.75
        assert keep_resp.json()["settings"]["mic_sensitivity"] == 1.6

        # Cycle 8-bit art scene (ZELDA_CAVE -> DONKEY_KONG)
        next_art_resp = client.post("/api/pixel-art/next")
        assert next_art_resp.status_code == 200
        assert next_art_resp.json()["settings"]["pixel_art_scene"] == PixelArtScene.DONKEY_KONG.value

        # Switching display_mode emits a mode-switch OSD synced via /api/device/now-playing
        mode_resp = client.post("/api/settings", json={"display_mode": "PIXEL_ART"})
        assert mode_resp.status_code == 200
        mode_snap = mode_resp.json()
        assert mode_snap["overlay"] is not None
        assert mode_snap["overlay"]["overlay_type"] == "mode"
        assert mode_snap["overlay"]["mode"] == DisplayMode.PIXEL_ART.value

        # Device payload includes mode, theme, text_style, and overlay
        dev_resp = client.get("/api/device/now-playing")
        assert dev_resp.status_code == 200
        dev = dev_resp.json()
        assert dev["active"] is True
        assert dev["display_mode"] == DisplayMode.PIXEL_ART.value
        assert dev["color_theme"] == ColorTheme.CYBERPUNK.value
        assert dev["pixel_art_scene"] == PixelArtScene.DONKEY_KONG.value
        assert dev["text_style"] == TextStyle.SCROLL.value
        assert dev["brightness"] == 0.75
        assert dev["mic_sensitivity"] == 1.6
        assert dev["active_speaker_count"] == 3
        assert dev["overlay"]["overlay_type"] == "mode"
        assert dev["overlay"]["mode"] == DisplayMode.PIXEL_ART.value


def test_hardware_buttons_a_and_b():
    with _make_test_client() as client:
        # Button B cycles YTM Visualizer -> Visualizer Only -> 8-Bit Art -> YTM Visualizer with mode OSD
        b1 = client.post("/api/hardware/button/b")
        assert b1.status_code == 200
        s1 = b1.json()
        assert s1["settings"]["display_mode"] == DisplayMode.VISUALIZER_ONLY.value
        assert s1["overlay"]["overlay_type"] == "mode"
        assert s1["overlay"]["mode"] == DisplayMode.VISUALIZER_ONLY.value
        assert s1["overlay"]["index"] == 1
        assert s1["overlay"]["total"] == 3

        b2 = client.post("/api/hardware/button/b")
        assert b2.status_code == 200
        s2 = b2.json()
        assert s2["settings"]["display_mode"] == DisplayMode.PIXEL_ART.value
        assert s2["overlay"]["overlay_type"] == "mode"
        assert s2["overlay"]["mode"] == DisplayMode.PIXEL_ART.value
        assert s2["overlay"]["index"] == 2

        b3 = client.post("/api/hardware/button/b")
        assert b3.status_code == 200
        s3 = b3.json()
        assert s3["settings"]["display_mode"] == DisplayMode.VISUALIZER.value
        assert s3["overlay"]["overlay_type"] == "mode"
        assert s3["overlay"]["mode"] == DisplayMode.VISUALIZER.value
        assert s3["overlay"]["index"] == 0

        # In VISUALIZER mode, Button A cycles active speakers only (never selects idle bedroom)
        seen_ids: list[str] = []
        for _ in range(4):
            resp = client.post("/api/hardware/button/a")
            assert resp.status_code == 200
            snap = resp.json()
            assert snap["settings"]["display_mode"] == DisplayMode.VISUALIZER.value
            assert snap["overlay"] is not None
            assert snap["overlay"]["active"] is True
            assert snap["overlay"]["overlay_type"] == "speaker"
            assert snap["overlay"]["duration_sec"] == 3.0
            assert snap["overlay"]["total"] == 3
            seen_ids.append(snap["settings"]["selected_speaker_id"])

        assert "mock-nest-bedroom" not in seen_ids
        assert len(set(seen_ids[:3])) == 3
        assert seen_ids[3] == seen_ids[0]

        # In PIXEL_ART mode, Button A advances pixel_art_scene and emits art OSD (never touches speakers)
        client.post("/api/settings", json={"display_mode": "PIXEL_ART", "pixel_art_scene": "MARIO"})
        art_resp = client.post("/api/hardware/button/a")
        assert art_resp.status_code == 200
        art_snap = art_resp.json()
        assert art_snap["settings"]["display_mode"] == DisplayMode.PIXEL_ART.value
        assert art_snap["settings"]["pixel_art_scene"] == PixelArtScene.ZELDA_CAVE.value
        assert art_snap["overlay"]["overlay_type"] == "art"
        assert art_snap["overlay"]["mode"] == PixelArtScene.ZELDA_CAVE.value

        # In VISUALIZER_ONLY mode, Button A cycles BARS -> MIRROR -> DOTS -> WAVE -> BARS
        client.post("/api/settings", json={"display_mode": "VISUALIZER_ONLY", "visualizer_style": "BARS"})
        seen_styles: list[str] = []
        for _ in range(4):
            vs_resp = client.post("/api/hardware/button/a")
            assert vs_resp.status_code == 200
            vs_snap = vs_resp.json()
            assert vs_snap["settings"]["display_mode"] == DisplayMode.VISUALIZER_ONLY.value
            assert vs_snap["overlay"]["overlay_type"] == "viz_style"
            seen_styles.append(vs_snap["settings"]["visualizer_style"])
        assert seen_styles == ["MIRROR", "DOTS", "WAVE", "BARS"]


def test_switching_to_visualizer_from_idle_speaker_selects_first_active_speaker():
    with _make_test_client() as client:
        # Pin idle bedroom speaker while in PIXEL_ART
        client.post(
            "/api/settings",
            json={"display_mode": "PIXEL_ART", "selected_speaker_id": "mock-nest-bedroom"},
        )
        # Switching to VISUALIZER via web app auto-selects an active speaker
        vis_resp = client.post("/api/settings", json={"display_mode": "VISUALIZER"})
        assert vis_resp.status_code == 200
        snap = vis_resp.json()
        assert snap["settings"]["display_mode"] == DisplayMode.VISUALIZER.value
        assert snap["settings"]["selected_speaker_id"] != "mock-nest-bedroom"
        assert snap["now_playing"]["active"] is True

        # Pin idle bedroom speaker again in PIXEL_ART, then press Button B -> VISUALIZER
        client.post(
            "/api/settings",
            json={"display_mode": "PIXEL_ART", "selected_speaker_id": "mock-nest-bedroom"},
        )
        btn_resp = client.post("/api/hardware/button/b")
        assert btn_resp.status_code == 200
        btn_snap = btn_resp.json()
        assert btn_snap["settings"]["display_mode"] == DisplayMode.VISUALIZER.value
        assert btn_snap["settings"]["selected_speaker_id"] != "mock-nest-bedroom"
        assert btn_snap["now_playing"]["active"] is True


def test_hardware_long_presses_and_device_registration():
    with _make_test_client() as client:
        # Button A long-press cycles brightness 1.0 -> 0.65 -> 0.35 -> 0.15 -> 1.0
        client.post("/api/settings", json={"brightness": 1.0})
        seen_brt = []
        for _ in range(4):
            r = client.post("/api/hardware/button/a-long")
            assert r.status_code == 200
            seen_brt.append(r.json()["settings"]["brightness"])
        assert seen_brt == [0.65, 0.35, 0.15, 1.0]

        # Button B long-press cycles through all 6 ColorThemes and emits theme OSD
        seen_themes = []
        for _ in range(6):
            r = client.post("/api/hardware/button/b-long")
            assert r.status_code == 200
            snap = r.json()
            assert snap["overlay"]["overlay_type"] == "theme"
            assert snap["overlay"]["theme"] == snap["settings"]["color_theme"]
            seen_themes.append(snap["settings"]["color_theme"])
        assert len(set(seen_themes)) == 6

        # Device registration and listing
        reg = client.post(
            "/api/devices/register",
            json={
                "device_id": "i75w-abcd1234",
                "name": "Living Room Matrix",
                "ip": "192.168.1.42",
                "firmware_version": "0.1.0",
                "matrix": {"width": 32, "height": 32},
                "capabilities": ["rgb888_art", "max9814_mic"],
            },
        )
        assert reg.status_code == 200
        reg_data = reg.json()
        assert reg_data["device_id"] == "i75w-abcd1234"
        assert reg_data["brightness"] == 1.0

        devs = client.get("/api/devices")
        assert devs.status_code == 200
        assert len(devs.json()["devices"]) == 1
        assert devs.json()["devices"][0]["ip"] == "192.168.1.42"


def test_websocket_streams_state_and_32x32_frames_and_accepts_audio_bands():
    with _make_test_client() as client:
        with client.websocket_connect("/ws/emulator") as ws:
            saw_state = False
            saw_frame = False
            for _ in range(10):
                msg = ws.receive_json()
                if msg["type"] == "state":
                    saw_state = True
                    assert msg["snapshot"]["now_playing"]["active"] is True
                elif msg["type"] == "frame":
                    saw_frame = True
                    assert msg["w"] == 32
                    assert msg["h"] == 32
                    raw = base64.b64decode(msg["rgb_b64"])
                    assert len(raw) == FRAME_BYTE_LEN
                if saw_state and saw_frame:
                    break

            assert saw_state and saw_frame

            ws.send_json({"type": "audio_bands", "bands": [0.5] * 16})
            next_msg = ws.receive_json()
            assert next_msg["type"] in {"frame", "state"}


def test_websocket_streams_in_visualizer_only_mode():
    with _make_test_client() as client:
        resp = client.post("/api/settings", json={"display_mode": "VISUALIZER_ONLY"})
        assert resp.status_code == 200
        with client.websocket_connect("/ws/emulator") as ws:
            saw_mode_state = False
            saw_frame = False
            for _ in range(10):
                msg = ws.receive_json()
                if msg["type"] == "state":
                    assert msg["snapshot"]["settings"]["display_mode"] == DisplayMode.VISUALIZER_ONLY.value
                    saw_mode_state = True
                elif msg["type"] == "frame":
                    assert len(base64.b64decode(msg["rgb_b64"])) == FRAME_BYTE_LEN
                    saw_frame = True
                if saw_mode_state and saw_frame:
                    break
            assert saw_mode_state and saw_frame


def test_settings_persist_across_restarts_with_config_file(tmp_path):
    cfg_path = tmp_path / "config.json"

    app1 = create_app(enable_cast=False, config_path=cfg_path)
    with TestClient(app1) as client1:
        upd = client1.post(
            "/api/settings",
            json={
                "source": "MOCK",
                "color_theme": "FIRE",
                "text_style": "SCROLL",
                "brightness": 0.6,
                "mic_sensitivity": 2.1,
                "selected_speaker_id": "mock-nest-kitchen",
            },
        )
        assert upd.status_code == 200

    # New app instance reading the same config_path restores saved settings
    app2 = create_app(enable_cast=False, config_path=cfg_path)
    with TestClient(app2) as client2:
        state_resp = client2.get("/api/state")
        assert state_resp.status_code == 200
        settings = state_resp.json()["settings"]
        assert settings["source"] == SourceMode.MOCK.value
        assert settings["color_theme"] == ColorTheme.FIRE.value
        assert settings["text_style"] == TextStyle.SCROLL.value
        assert settings["brightness"] == 0.6
        assert settings["mic_sensitivity"] == 2.1
        assert settings["selected_speaker_id"] == "mock-nest-kitchen"

        cfg_resp = client2.get("/api/config")
        assert cfg_resp.status_code == 200
        cfg_data = cfg_resp.json()
        assert cfg_data["config_path"] == str(cfg_path)
        assert cfg_data["settings"]["color_theme"] == ColorTheme.FIRE.value


def test_selecting_visualizer_with_no_active_speakers_emits_no_music_overlay(monkeypatch):
    app = create_app(
        initial_source=SourceMode.MOCK,
        youtube_music_only=True,
        enable_cast=False,
        config_path=None,
    )
    monkeypatch.setattr(app.state.controller.mock_source, "get_speakers", lambda: [])

    with TestClient(app) as client:
        client.post("/api/settings", json={"display_mode": "PIXEL_ART"})

        # Web UI / POST /api/settings switching to VISUALIZER with 0 active speakers
        r1 = client.post("/api/settings", json={"display_mode": "VISUALIZER"})
        assert r1.status_code == 200
        s1 = r1.json()
        assert s1["settings"]["display_mode"] == DisplayMode.VISUALIZER.value
        assert s1["overlay"]["overlay_type"] == "no_music"
        assert s1["overlay"]["duration_sec"] == 4.3

        np_resp = client.get("/api/device/now-playing")
        assert np_resp.status_code == 200
        np_data = np_resp.json()
        assert np_data["active"] is False
        assert np_data["overlay"]["overlay_type"] == "no_music"
        assert np_data["overlay"]["duration_sec"] == 4.3

        # Re-selecting VISUALIZER while already on VISUALIZER still triggers NO MUSIC
        app.state.controller._overlay_data = None
        r2 = client.post("/api/settings", json={"display_mode": "VISUALIZER"})
        assert r2.status_code == 200
        assert r2.json()["overlay"]["overlay_type"] == "no_music"

        # Hardware Button B cycling PIXEL_ART -> VISUALIZER emits no_music overlay
        client.post("/api/settings", json={"display_mode": "PIXEL_ART"})
        b_resp = client.post("/api/hardware/button/b")
        assert b_resp.status_code == 200
        b_snap = b_resp.json()
        assert b_snap["settings"]["display_mode"] == DisplayMode.VISUALIZER.value
        assert b_snap["overlay"]["overlay_type"] == "no_music"
        assert b_snap["overlay"]["duration_sec"] == 4.3


def test_compact_device_endpoints_for_buttons_and_settings():
    with _make_test_client() as client:
        # Compact Button A endpoint returns DeviceNowPlayingPayload without bulky speakers list
        a_resp = client.post("/api/device/button/a")
        assert a_resp.status_code == 200
        a_data = a_resp.json()
        assert "speakers" not in a_data
        assert a_data["display_mode"] == DisplayMode.VISUALIZER.value
        assert a_data["active"] is True
        assert a_data["overlay"]["overlay_type"] == "speaker"
        assert a_data["overlay"]["speaker_name"] == a_data["speaker"]

        # Compact Button B endpoint cycles VISUALIZER -> VISUALIZER_ONLY
        b_resp = client.post("/api/device/button/b")
        assert b_resp.status_code == 200
        b_data = b_resp.json()
        assert "speakers" not in b_data
        assert b_data["display_mode"] == DisplayMode.VISUALIZER_ONLY.value
        assert b_data["overlay"]["overlay_type"] == "mode"
        assert b_data["overlay"]["mode"] == DisplayMode.VISUALIZER_ONLY.value

        # Compact settings endpoint applies partial update including visualizer_style
        s_resp = client.post(
            "/api/device/settings",
            json={"display_mode": "PIXEL_ART", "color_theme": "FIRE", "visualizer_style": "WAVE"},
        )
        assert s_resp.status_code == 200
        s_data = s_resp.json()
        assert "speakers" not in s_data
        assert s_data["display_mode"] == DisplayMode.PIXEL_ART.value
        assert s_data["color_theme"] == ColorTheme.FIRE.value
        assert s_data["visualizer_style"] == "WAVE"

        # Unknown button action returns 400
        bad = client.post("/api/device/button/invalid")
        assert bad.status_code == 400


def test_resolve_emulator_dir_honors_env_override(monkeypatch, tmp_path):
    custom_dir = tmp_path / "custom-emulator"
    custom_dir.mkdir()
    monkeypatch.setenv("YTM_VIZ_EMULATOR_DIR", str(custom_dir))
    assert _resolve_emulator_dir() == custom_dir


def test_art_pack_previews_switching_and_button_a_cycling():
    with _make_test_client() as client:
        for pack, expected_first in (
            (ArtPack.CLASSIC, "MARIO"),
            (ArtPack.BROFORCE, "RAMBRO"),
            (ArtPack.SCIFI, "LIGHTSABER"),
            (ArtPack.SYNTHWAVE, "OUTRUN_SUN"),
            (ArtPack.CHRISTMAS, "STRING_LIGHTS"),
        ):
            resp = client.get(f"/api/pixel-art/previews?pack={pack.value}")
            assert resp.status_code == 200
            data = resp.json()
            assert data["pack"] == pack.value
            assert len(data["packs"]) == 6
            assert len(data["scenes"]) == 9
            assert data["scenes"][0]["id"] == expected_first
            assert len(data["scenes"][0]["frames_b64"]) == 10

        # Switch to BROFORCE pack in PIXEL_ART mode -> resets scene to AUTO and syncs device payload
        upd = client.post(
            "/api/settings",
            json={"display_mode": "PIXEL_ART", "art_pack": "BROFORCE"},
        )
        assert upd.status_code == 200
        snap = upd.json()
        assert snap["settings"]["art_pack"] == ArtPack.BROFORCE.value
        assert snap["settings"]["pixel_art_scene"] == PixelArtScene.AUTO.value

        dev = client.get("/api/device/now-playing").json()
        assert dev["art_pack"] == ArtPack.BROFORCE.value

        # Button A in PIXEL_ART cycles Broforce's 9 scenes + AUTO
        client.post("/api/settings", json={"pixel_art_scene": "RAMBRO"})
        a_resp = client.post("/api/hardware/button/a")
        assert a_resp.status_code == 200
        a_snap = a_resp.json()
        assert a_snap["settings"]["art_pack"] == ArtPack.BROFORCE.value
        assert a_snap["settings"]["pixel_art_scene"] == PixelArtScene.CHOPPER.value
        assert a_snap["overlay"]["overlay_type"] == "art"
        assert a_snap["overlay"]["mode"] == PixelArtScene.CHOPPER.value
        assert a_snap["overlay"]["total"] == 10


def test_art_pack_all_previews_auto_and_cross_pack_cycling():
    with _make_test_client() as client:
        resp = client.get("/api/pixel-art/previews?pack=ALL")
        assert resp.status_code == 200
        data = resp.json()
        assert data["pack"] == ArtPack.ALL.value
        assert len(data["packs"]) == 6
        assert len(data["scenes"]) == 45
        assert data["scenes"][0]["id"] == "MARIO"
        assert data["scenes"][-1]["id"] == "PRESENT_TRAIN"

        upd = client.post(
            "/api/settings",
            json={"display_mode": "PIXEL_ART", "art_pack": "ALL"},
        )
        assert upd.status_code == 200
        snap = upd.json()
        assert snap["settings"]["art_pack"] == ArtPack.ALL.value
        assert snap["settings"]["pixel_art_scene"] == PixelArtScene.AUTO.value

        dev = client.get("/api/device/now-playing").json()
        assert dev["art_pack"] == ArtPack.ALL.value

        # Pinning a scene while in ALL preserves art_pack == ALL
        pin = client.post("/api/settings", json={"pixel_art_scene": "BREAKOUT"})
        assert pin.status_code == 200
        assert pin.json()["settings"]["art_pack"] == ArtPack.ALL.value

        # Button A steps across pack boundary BREAKOUT -> RAMBRO while keeping ALL
        a_resp = client.post("/api/hardware/button/a")
        assert a_resp.status_code == 200
        a_snap = a_resp.json()
        assert a_snap["settings"]["art_pack"] == ArtPack.ALL.value
        assert a_snap["settings"]["pixel_art_scene"] == PixelArtScene.RAMBRO.value
        assert a_snap["overlay"]["total"] == 46

        # Wrapping from PRESENT_TRAIN returns to AUTO while keeping ALL
        client.post("/api/settings", json={"pixel_art_scene": "PRESENT_TRAIN"})
        nxt = client.post("/api/pixel-art/next")
        assert nxt.status_code == 200
        assert nxt.json()["settings"]["art_pack"] == ArtPack.ALL.value
        assert nxt.json()["settings"]["pixel_art_scene"] == PixelArtScene.AUTO.value


def test_ota_manifest_file_serving_and_manual_push_lifecycle(tmp_path):
    fw_dir = tmp_path / "firmware"
    fw_dir.mkdir()
    (fw_dir / "version.py").write_text(
        'FIRMWARE_VERSION = "0.2.0"\n'
        'OTA_ALLOWED_FILES = ("app.py", "version.py", "main.py")\n',
        encoding="utf-8",
    )
    (fw_dir / "app.py").write_text("print('app v0.2.0')\n", encoding="utf-8")
    (fw_dir / "main.py").write_text("print('immutable watchdog')\n", encoding="utf-8")

    app = create_app(
        initial_source=SourceMode.MOCK,
        youtube_music_only=True,
        enable_cast=False,
        config_path=None,
        firmware_dir=fw_dir,
    )
    with TestClient(app) as client:
        # 1. Manifest lists allowlisted files and excludes main.py
        m_resp = client.get("/api/ota/manifest")
        assert m_resp.status_code == 200
        manifest = m_resp.json()
        assert manifest["available"] is True
        assert manifest["version"] == "0.2.0"
        assert len(manifest["build_id"]) == 12
        names = [f["name"] for f in manifest["files"]]
        assert names == ["app.py", "version.py"]
        assert "main.py" not in names

        # 2. File serving allows app.py and blocks main.py / traversal / unknown
        assert client.get("/api/ota/file/app.py").status_code == 200
        assert client.get("/api/ota/file/main.py").status_code == 404
        assert client.get("/api/ota/file/../secret.py").status_code == 404
        assert client.get("/api/ota/file/unknown.py").status_code == 404

        # 3. Register device on older version -> update_available=True
        reg = client.post(
            "/api/devices/register",
            json={
                "device_id": "i75w-1",
                "name": "Living Room",
                "ip": "192.168.1.42",
                "firmware_version": "0.1.0",
                "capabilities": ["rgb888_art", "max9814_mic", "ota"],
            },
        )
        assert reg.status_code == 200
        state = client.get("/api/state").json()
        assert state["firmware_available"]["version"] == "0.2.0"
        assert len(state["devices"]) == 1
        assert state["devices"][0]["update_available"] is True
        assert state["devices"][0]["online"] is True

        # 4. Manual push queues ota_job_id only for targeted device_id
        push = client.post("/api/ota/push", json={"device_id": "i75w-1"})
        assert push.status_code == 200
        assert push.json()["devices"][0]["ota_status"] == "queued"

        anon_np = client.get("/api/device/now-playing").json()
        assert anon_np["ota_job_id"] is None

        dev_np = client.get("/api/device/now-playing?device_id=i75w-1").json()
        assert dev_np["ota_job_id"] == manifest["job_id"]

        # 5. Status updates clear pending queue and update device state
        st_dl = client.post(
            "/api/ota/status",
            json={
                "device_id": "i75w-1",
                "job_id": manifest["job_id"],
                "status": "downloading",
                "detail": "2 files",
                "version": "0.2.0",
            },
        )
        assert st_dl.status_code == 200
        assert client.get("/api/device/now-playing?device_id=i75w-1").json()["ota_job_id"] is None

        client.post(
            "/api/ota/status",
            json={
                "device_id": "i75w-1",
                "job_id": manifest["job_id"],
                "status": "rebooting",
                "version": "0.2.0",
            },
        )

        # 6. Re-registering with matching version + build_id marks boot_ok & up to date
        client.post(
            "/api/devices/register",
            json={
                "device_id": "i75w-1",
                "name": "Living Room",
                "ip": "192.168.1.42",
                "firmware_version": "0.2.0",
                "firmware_build": manifest["build_id"],
                "capabilities": ["rgb888_art", "max9814_mic", "ota"],
            },
        )
        final_dev = client.get("/api/devices").json()["devices"][0]
        assert final_dev["ota_status"] == "boot_ok"
        assert final_dev["update_available"] is False


def test_ota_device_persistence_and_unregistered_poll_recovery(tmp_path):
    cfg_path = tmp_path / "config.json"
    fw_dir = tmp_path / "firmware"
    fw_dir.mkdir()
    (fw_dir / "version.py").write_text(
        'FIRMWARE_VERSION = "0.2.1"\n'
        'OTA_ALLOWED_FILES = ("app.py", "version.py")\n',
        encoding="utf-8",
    )
    (fw_dir / "app.py").write_text("print('app v0.2.1')\n", encoding="utf-8")

    # 1. Polling with device_id on a fresh backend auto-registers a provisional OTA-capable device
    app1 = create_app(
        initial_source=SourceMode.MOCK,
        youtube_music_only=True,
        enable_cast=False,
        config_path=cfg_path,
        firmware_dir=fw_dir,
    )
    with TestClient(app1) as client1:
        np_orphan = client1.get("/api/device/now-playing?device_id=i75w-orphan").json()
        assert np_orphan["needs_registration"] is True

        devs = client1.get("/api/devices").json()["devices"]
        assert len(devs) == 1
        assert devs[0]["device_id"] == "i75w-orphan"
        assert devs[0]["firmware_version"] == "unknown"
        assert devs[0]["update_available"] is True
        assert "ota" in devs[0]["capabilities"]

        # Full registration clears needs_registration and persists devices.json
        client1.post(
            "/api/devices/register",
            json={
                "device_id": "i75w-orphan",
                "name": "Studio Matrix",
                "ip": "192.168.1.77",
                "firmware_version": "0.2.0",
                "capabilities": ["rgb888_art", "max9814_mic", "ota"],
            },
        )
        assert client1.get("/api/device/now-playing?device_id=i75w-orphan").json()["needs_registration"] is False
        assert (tmp_path / "devices.json").exists()

    # 2. Fresh backend instance reloads persisted devices.json across restarts
    app2 = create_app(
        initial_source=SourceMode.MOCK,
        youtube_music_only=True,
        enable_cast=False,
        config_path=cfg_path,
        firmware_dir=fw_dir,
    )
    with TestClient(app2) as client2:
        devs2 = client2.get("/api/devices").json()["devices"]
        assert len(devs2) == 1
        assert devs2[0]["name"] == "Studio Matrix"
        assert devs2[0]["firmware_version"] == "0.2.0"
        assert devs2[0]["update_available"] is True
