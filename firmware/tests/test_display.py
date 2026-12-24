"""Unit tests for firmware 32x32 display renderer, themes, modes, 8-bit scenes, and OSDs."""

from display import (
    COLOR_THEME_ORDER,
    DISPLAY_MODE_ORDER,
    FRAME_BYTE_LEN,
    Matrix32Canvas,
    MatrixDisplay,
    VISUALIZER_STYLE_ORDER,
    build_static_cards_3x5,
    next_brightness_level,
    next_color_theme,
    next_display_mode,
    next_pixel_art_scene,
    next_visualizer_style,
    rotate_xy,
    wrap_text_3x5,
)
from pixel_art import PIXEL_ART_CYCLE, SCENE_DURATION_SEC, resolve_scene


def _px(buf, x, y):
    idx = (y * 32 + x) * 3
    return (buf[idx], buf[idx + 1], buf[idx + 2])


def test_wrap_and_helpers():
    assert wrap_text_3x5("M83") == ["M83"]
    assert wrap_text_3x5("Living Room", max_chars=8, max_lines=3) == ["LIVING", "ROOM"]
    assert next_brightness_level(1.0) == 0.65
    assert next_brightness_level(0.65) == 0.35
    assert next_brightness_level(0.35) == 0.15
    assert next_brightness_level(0.15) == 1.0

    assert len(COLOR_THEME_ORDER) == 6
    assert next_color_theme("RAINBOW") == "NEON"
    assert next_color_theme("YTM_RED") == "RAINBOW"

    assert DISPLAY_MODE_ORDER == ("VISUALIZER", "VISUALIZER_ONLY", "PIXEL_ART")
    assert next_display_mode("VISUALIZER") == ("VISUALIZER_ONLY", 1)
    assert next_display_mode("VISUALIZER_ONLY") == ("PIXEL_ART", 2)
    assert next_display_mode("PIXEL_ART") == ("VISUALIZER", 0)

    assert rotate_xy(1, 2, 0) == (1, 2)
    assert rotate_xy(1, 2, 90) == (29, 1)
    assert rotate_xy(1, 2, 180) == (30, 29)
    assert rotate_xy(1, 2, 270) == (2, 30)


def test_visualizer_pure_black_static_cards_scroll_and_paused_icon():
    disp = MatrixDisplay()
    state = {
        "active": True,
        "state": "PLAYING",
        "title": "Genesis",
        "artist": "Justice",
        "album": "Cross",
        "speaker": "Whole Home",
        "is_group": True,
        "position_sec": 45.0,
        "duration_sec": 240.0,
        "display_mode": "VISUALIZER",
        "color_theme": "RAINBOW",
        "pixel_art_scene": "AUTO",
        "text_style": "STATIC",
        "brightness": 1.0,
        "palette": [[255, 45, 95], [0, 235, 255], [255, 230, 80]],
    }
    bands = [0.6] * 16
    buf = disp.render_frame(state, bands=bands, peaks=bands, t_sec=1.0)
    assert len(buf) == FRAME_BYTE_LEN
    # Spacer row 12 stays pure black (no speaker clutter / artwork bleed)
    assert all(b == 0 for b in buf[12 * 32 * 3 : 13 * 32 * 3])
    # Progress bar on row 31 is lit
    assert sum(_px(buf, 0, 31)) > 0

    # Paused state renders centered || in lower spectrum region without top-right collision
    paused_state = dict(state, state="PAUSED", title="HATE", artist="THAT I")
    pbuf = disp.render_frame(paused_state, bands=[0.0] * 16, peaks=[0.0] * 16, t_sec=1.0)
    for y in range(2, 7):
        for x in range(26, 30):
            assert _px(pbuf, x, y) == (0, 0, 0)
    assert sum(_px(pbuf, 12, 21)) > 0
    assert sum(_px(pbuf, 18, 21)) > 0

    # All supported visualizer themes & text styles render non-empty frames
    for theme in COLOR_THEME_ORDER:
        for style in ("STATIC", "SCROLL"):
            st = dict(state, display_mode="VISUALIZER", color_theme=theme, text_style=style)
            frame = disp.render_frame(st, bands=bands, peaks=bands, t_sec=2.3)
            assert len(frame) == FRAME_BYTE_LEN
            assert any(b > 0 for b in frame)


def test_static_track_cards_do_not_truncate_long_titles():
    title = "Do They Know It's Christmas? (1984 Version)"
    assert build_static_cards_3x5(title) == [
        ["DO THEY", "KNOW"],
        ["IT'S"],
        ["CHRIS-", "TMAS?"],
        ["(1984", "VERSION)"],
    ]
    assert build_static_cards_3x5("Heroes (Live)") == [["HEROES", "(LIVE)"]]
    assert build_static_cards_3x5("Spider-Man - 2022 Remaster") == [
        ["SPIDER-", "MAN"],
        ["2022", "REMASTER"],
    ]

    disp = MatrixDisplay()
    state = {
        "active": True,
        "state": "PLAYING",
        "title": title,
        "artist": "Band Aid",
        "album": "",
        "speaker": "Whole Home",
        "is_group": False,
        "position_sec": 10.0,
        "duration_sec": 220.0,
        "display_mode": "VISUALIZER",
        "color_theme": "NEON",
        "pixel_art_scene": "AUTO",
        "text_style": "STATIC",
        "brightness": 1.0,
    }
    bands = [0.4] * 16
    regions = []
    for t_sec in (1.7, 4.6, 7.5, 10.9, 14.0):
        frame = disp.render_frame(state, bands=bands, peaks=bands, t_sec=t_sec)
        text_region = frame[: 12 * 32 * 3]
        assert any(b > 0 for b in text_region)
        regions.append(bytes(text_region))
    assert len(set(regions)) == 5


def test_draw_text_clipping_and_marquee_wraparound():
    canvas = Matrix32Canvas()
    # Partial left clip at x=-2: 'A' ("010", "101", "111", "101", "101") only shows col 2 at x=0
    canvas.draw_text("AB", -2, 0, (255, 255, 255))
    assert _px(canvas.buf, 0, 0) == (0, 0, 0)
    assert _px(canvas.buf, 0, 1) == (255, 255, 255)
    assert _px(canvas.buf, 2, 0) == (255, 255, 255)

    # Completely off-screen text leaves canvas untouched
    canvas.clear()
    canvas.draw_text("OFFSCREEN", -40, 0, (255, 0, 0))
    canvas.draw_text("OFFSCREEN", 32, 0, (255, 0, 0))
    assert all(b == 0 for b in canvas.buf)

    # Marquee renders non-empty frames across initial and wrap-around offsets
    frames = []
    for t_sec in (0.0, 2.5, 6.0):
        canvas.clear()
        canvas.draw_marquee_text("DO THEY KNOW IT'S CHRISTMAS?", 1, (255, 255, 255), t_sec, speed_px_per_sec=11.5)
        assert any(b > 0 for b in canvas.buf)
        frames.append(bytes(canvas.buf))
    assert len(set(frames)) == 3


def test_visualizer_only_renders_full_height_bars_even_when_idle():
    disp = MatrixDisplay()
    idle_state = {
        "active": False,
        "state": "IDLE",
        "display_mode": "VISUALIZER_ONLY",
        "color_theme": "NEON",
        "brightness": 1.0,
    }
    bands = [0.85] * 16
    buf = bytes(disp.render_frame(idle_state, bands=bands, peaks=bands, t_sec=1.0))
    assert len(buf) == FRAME_BYTE_LEN
    # Top bar rows reach y=6..10 (higher than VISUALIZER top_y=14)
    assert sum(_px(buf, 0, 8)) > 0

    # When silent (even if PAUSED), rows 0..30 stay pure black and row 31 has subtle breathing floor glow
    zero_buf = bytes(
        disp.render_frame(dict(idle_state, state="PAUSED"), bands=[0.0] * 16, peaks=[0.0] * 16, t_sec=1.0)
    )
    assert all(b == 0 for b in zero_buf[: 31 * 32 * 3])
    row31 = zero_buf[31 * 32 * 3 :]
    assert any(b > 0 for b in row31)
    assert max(row31) <= 80

    # Breathing floor glow animates over time (including RAINBOW theme)
    rainbow_a = bytes(
        disp.render_frame(dict(idle_state, color_theme="RAINBOW"), bands=[0.0] * 16, peaks=[0.0] * 16, t_sec=0.0)
    )
    rainbow_b = bytes(
        disp.render_frame(dict(idle_state, color_theme="RAINBOW"), bands=[0.0] * 16, peaks=[0.0] * 16, t_sec=1.2)
    )
    assert rainbow_a[31 * 32 * 3 :] != rainbow_b[31 * 32 * 3 :]


def test_all_9_pixel_art_scenes_and_auto_cycle():
    disp = MatrixDisplay()
    idle_state = {"active": False, "display_mode": "PIXEL_ART", "brightness": 1.0}
    seen = {
        resolve_scene("AUTO", i * SCENE_DURATION_SEC + 0.5)
        for i in range(len(PIXEL_ART_CYCLE))
    }
    assert seen == set(PIXEL_ART_CYCLE)

    for scene in PIXEL_ART_CYCLE:
        st = dict(idle_state, pixel_art_scene=scene)
        f1 = bytes(disp.render_frame(st, bands=[0.0] * 16, t_sec=0.5))
        f2 = bytes(disp.render_frame(st, bands=[0.0] * 16, t_sec=3.5))
        assert len(f1) == FRAME_BYTE_LEN
        assert any(b > 0 for b in f1)
        assert f1 != f2


def test_speaker_brightness_theme_mode_setup_and_wifi_screens():
    disp = MatrixDisplay()
    base = {"active": True, "display_mode": "VISUALIZER", "brightness": 1.0}

    osd = {
        "active": True,
        "speaker_name": "Living Room",
        "is_group": False,
        "index": 1,
        "total": 3,
        "remaining_sec": 2.4,
        "duration_sec": 3.0,
    }
    f_a = bytes(disp.render_frame(base, [0.0] * 16, t_sec=1.0, overlay=osd))
    f_b = bytes(disp.render_frame(base, [0.0] * 16, t_sec=2.0, overlay=osd))
    assert f_a[6 * 32 * 3 : 24 * 32 * 3] == f_b[6 * 32 * 3 : 24 * 32 * 3]
    assert sum(_px(f_a, 1, 30)) > 0

    brt_buf = bytes(
        disp.render_frame(
            base,
            [0.0] * 16,
            t_sec=1.0,
            local_osd={"kind": "brightness", "value": 0.65, "remaining_sec": 1.2, "duration_sec": 1.8},
        )
    )
    assert any(b > 0 for b in brt_buf)

    thm_buf = bytes(
        disp.render_frame(
            base,
            [0.0] * 16,
            t_sec=1.0,
            local_osd={"kind": "theme", "theme": "CYBERPUNK", "remaining_sec": 1.2, "duration_sec": 1.8},
        )
    )
    assert any(b > 0 for b in thm_buf)

    # Fun mode-switch icon OSDs (YTM VIS, spinning Turntable VISUAL, falling Tetris 8-BIT)
    for idx, mode_name in enumerate(DISPLAY_MODE_ORDER):
        m_a = bytes(
            disp.render_frame(
                base,
                [0.0] * 16,
                t_sec=0.0,
                local_osd={
                    "kind": "mode",
                    "mode": mode_name,
                    "index": idx,
                    "total": 3,
                    "remaining_sec": 2.0,
                    "duration_sec": 2.5,
                },
            )
        )
        m_b = bytes(
            disp.render_frame(
                base,
                [0.0] * 16,
                t_sec=0.4,
                local_osd={
                    "kind": "mode",
                    "mode": mode_name,
                    "index": idx,
                    "total": 3,
                    "remaining_sec": 2.0,
                    "duration_sec": 2.5,
                },
            )
        )
        assert len(m_a) == FRAME_BYTE_LEN
        assert sum(_px(m_a, 12 + idx * 3, 2)) > 0  # active pagination pip lit
        assert sum(_px(m_a, 1, 30)) > 0  # countdown bar lit
        if mode_name in ("VISUALIZER_ONLY", "PIXEL_ART"):
            assert m_a != m_b

    setup_buf = bytes(disp.render_setup_screen("YTM-Matrix-ABCD", "192.168.4.1", t_sec=0.5))
    assert len(setup_buf) == FRAME_BYTE_LEN
    assert any(b > 0 for b in setup_buf)

    wifi_0 = bytes(disp.render_wifi_status_screen(1, 3, t_sec=0.0, brightness=1.0))
    wifi_1 = bytes(disp.render_wifi_status_screen(1, 3, t_sec=0.75, brightness=1.0))
    assert len(wifi_0) == FRAME_BYTE_LEN
    assert any(b > 0 for b in wifi_0)
    assert wifi_0 != wifi_1  # animated radar arcs advance over time

    # Two-phase "no_music" OSD: Phase 1 shows YTM VIS intro (remaining=3.8/4.3),
    # Phase 2 shows sleeping music note + animated floating z Z (remaining=1.5/4.3)
    nm_p1 = bytes(
        disp.render_frame(
            dict(base, active=False),
            [0.0] * 16,
            t_sec=0.0,
            local_osd={
                "kind": "no_music",
                "mode": "VISUALIZER",
                "index": 0,
                "total": 3,
                "remaining_sec": 3.8,
                "duration_sec": 4.3,
            },
        )
    )
    nm_a = bytes(
        disp.render_frame(
            dict(base, active=False),
            [0.0] * 16,
            t_sec=0.0,
            local_osd={
                "kind": "no_music",
                "mode": "VISUALIZER",
                "index": 0,
                "total": 3,
                "remaining_sec": 1.5,
                "duration_sec": 4.3,
            },
        )
    )
    nm_b = bytes(
        disp.render_frame(
            dict(base, active=False),
            [0.0] * 16,
            t_sec=0.45,
            local_osd={
                "kind": "no_music",
                "mode": "VISUALIZER",
                "index": 0,
                "total": 3,
                "remaining_sec": 1.5,
                "duration_sec": 4.3,
            },
        )
    )
    assert len(nm_p1) == FRAME_BYTE_LEN
    assert nm_p1 != nm_a
    assert sum(_px(nm_a, 12, 2)) > 0  # first pagination pip lit
    assert any(b > 0 for b in nm_a[22 * 32 * 3 : 27 * 32 * 3])  # "NO MUSIC" text
    assert sum(_px(nm_a, 1, 30)) > 0  # countdown bar lit
    assert nm_a != nm_b  # animated floating z Z

    # All 4 Visualizer Only styles (BARS, MIRROR, DOTS, WAVE) & helper cycles
    assert next_visualizer_style("BARS") == ("MIRROR", 1)
    assert next_visualizer_style("WAVE") == ("BARS", 0)
    assert next_pixel_art_scene("MARIO") == ("ZELDA_CAVE", 2)
    assert next_pixel_art_scene("BREAKOUT") == ("AUTO", 0)

    style_frames = [
        bytes(
            disp.render_frame(
                {"active": False, "display_mode": "VISUALIZER_ONLY", "color_theme": "NEON", "visualizer_style": st, "brightness": 1.0},
                bands=[0.65] * 16,
                peaks=[0.65] * 16,
                t_sec=0.5,
            )
        )
        for st in VISUALIZER_STYLE_ORDER
    ]
    assert len(set(style_frames)) == 4

    for idx, st in enumerate(VISUALIZER_STYLE_ORDER):
        vs_buf = bytes(
            disp.render_frame(
                base,
                [0.0] * 16,
                t_sec=0.3,
                local_osd={"kind": "viz_style", "mode": st, "index": idx, "total": 4, "remaining_sec": 1.2, "duration_sec": 1.8},
            )
        )
        assert any(b > 0 for b in vs_buf[7 * 32 * 3 : 19 * 32 * 3])

    art_buf = bytes(
        disp.render_frame(
            base,
            [0.0] * 16,
            t_sec=0.2,
            local_osd={"kind": "art", "mode": "GALAGA", "index": 4, "total": 10, "remaining_sec": 1.2, "duration_sec": 1.8},
        )
    )
    assert any(b > 0 for b in art_buf[16 * 32 * 3 : 21 * 32 * 3])

    auto_a = bytes(
        disp.render_frame(
            base,
            [0.0] * 16,
            t_sec=0.0,
            local_osd={"kind": "art", "mode": "AUTO", "index": 0, "total": 10, "remaining_sec": 1.2, "duration_sec": 1.8},
        )
    )
    auto_b = bytes(
        disp.render_frame(
            base,
            [0.0] * 16,
            t_sec=0.25,
            local_osd={"kind": "art", "mode": "AUTO", "index": 0, "total": 10, "remaining_sec": 1.2, "duration_sec": 1.8},
        )
    )
    assert any(b > 0 for b in auto_a[7 * 32 * 3 : 18 * 32 * 3])
    assert any(b > 0 for b in auto_a[22 * 32 * 3 : 27 * 32 * 3])
    assert sum(_px(auto_a, 1, 30)) > 0
    assert auto_a != auto_b

    # Both "NO ACTIVE" ("NO ACTIVE SPEAKERS") and verbatim status messages ("NO REPLY") render
    for msg_text in ("NO ACTIVE", "NO REPLY"):
        msg_buf = bytes(
            disp.render_frame(
                base,
                [0.0] * 16,
                t_sec=0.2,
                overlay={
                    "active": True,
                    "speaker_name": "",
                    "is_group": False,
                    "index": 0,
                    "total": 0,
                    "remaining_sec": 1.4,
                    "duration_sec": 1.5,
                    "message": msg_text,
                },
            )
        )
        assert len(msg_buf) == FRAME_BYTE_LEN
        assert any(b > 0 for b in msg_buf[6 * 32 * 3 : 25 * 32 * 3])


def test_all_5_art_packs_45_scenes_and_lazy_module_unloading():
    import sys
    import pixel_art

    disp = MatrixDisplay()
    expected_packs = ("CLASSIC", "BROFORCE", "SCIFI", "SYNTHWAVE", "CHRISTMAS")
    assert tuple(pixel_art.PACK_SCENES.keys()) == expected_packs

    seen_ids = set()
    for pack_name in expected_packs:
        scenes = pixel_art.get_pack_scenes(pack_name)
        assert len(scenes) == 9
        for sid in scenes:
            assert sid not in seen_ids
            seen_ids.add(sid)
            assert sid in pixel_art.SCENE_OSD_LABELS
            assert len(pixel_art.SCENE_OSD_LABELS[sid]) <= 8

            st = {
                "active": False,
                "display_mode": "PIXEL_ART",
                "art_pack": pack_name,
                "pixel_art_scene": sid,
                "brightness": 1.0,
            }
            f1 = bytes(disp.render_frame(st, [0.0] * 16, t_sec=0.5))
            f2 = bytes(disp.render_frame(st, [0.0] * 16, t_sec=1.15))
            f3 = bytes(disp.render_frame(st, [0.0] * 16, t_sec=2.0))
            f4 = bytes(disp.render_frame(st, [0.0] * 16, t_sec=3.5))
            assert len(f1) == FRAME_BYTE_LEN
            assert any(b > 0 for b in f1), f"{pack_name}/{sid} produced blank frame"
            assert len({f1, f2, f3, f4}) >= 2, f"{pack_name}/{sid} did not animate"

    assert len(seen_ids) == 45

    # No unbounded sprite cache in pixel_art
    assert not hasattr(pixel_art, "_SPRITE_CACHE")

    # Lazy pack loading & sys.modules cleanup on pack switches (including Classic)
    disp.render_frame(
        {"active": False, "display_mode": "PIXEL_ART", "art_pack": "CLASSIC", "pixel_art_scene": "MARIO", "brightness": 1.0},
        [0.0] * 16,
        t_sec=1.0,
    )
    assert "art_classic" in sys.modules
    assert "art_broforce" not in sys.modules
    assert "art_scifi" not in sys.modules
    assert "art_synthwave" not in sys.modules

    disp.render_frame(
        {"active": False, "display_mode": "PIXEL_ART", "art_pack": "BROFORCE", "pixel_art_scene": "AUTO", "brightness": 1.0},
        [0.0] * 16,
        t_sec=1.0,
    )
    assert "art_classic" not in sys.modules
    assert "art_broforce" in sys.modules
    assert "art_scifi" not in sys.modules
    assert "art_synthwave" not in sys.modules

    disp.render_frame(
        {"active": False, "display_mode": "PIXEL_ART", "art_pack": "SCIFI", "pixel_art_scene": "AUTO", "brightness": 1.0},
        [0.0] * 16,
        t_sec=1.0,
    )
    assert "art_classic" not in sys.modules
    assert "art_broforce" not in sys.modules
    assert "art_scifi" in sys.modules
    assert "art_synthwave" not in sys.modules

    disp.render_frame(
        {"active": False, "display_mode": "PIXEL_ART", "art_pack": "CLASSIC", "pixel_art_scene": "AUTO", "brightness": 1.0},
        [0.0] * 16,
        t_sec=1.0,
    )
    assert "art_classic" in sys.modules
    assert "art_broforce" not in sys.modules
    assert "art_scifi" not in sys.modules
    assert "art_synthwave" not in sys.modules
    assert "art_christmas" not in sys.modules

    disp.render_frame(
        {"active": False, "display_mode": "PIXEL_ART", "art_pack": "CHRISTMAS", "pixel_art_scene": "AUTO", "brightness": 1.0},
        [0.0] * 16,
        t_sec=1.0,
    )
    assert "art_classic" not in sys.modules
    assert "art_broforce" not in sys.modules
    assert "art_scifi" not in sys.modules
    assert "art_synthwave" not in sys.modules
    assert "art_christmas" in sys.modules

    # Switching to non-art visualizer mode unloads all 5 art pack modules
    disp.render_frame(
        {"active": True, "display_mode": "VISUALIZER_ONLY", "color_theme": "NEON", "brightness": 1.0},
        [0.4] * 16,
        t_sec=1.2,
    )
    for mod_name in ("art_classic", "art_broforce", "art_scifi", "art_synthwave", "art_christmas"):
        assert mod_name not in sys.modules

    # Pack-scoped cycling and OSD labels for new pack scenes
    assert next_pixel_art_scene("HELLFIRE", pack="BROFORCE") == ("AUTO", 0)
    assert next_pixel_art_scene("AUTO", t_sec=0.0, pack="SCIFI") == ("DELOREAN", 2)
    assert next_pixel_art_scene("MARIO", t_sec=0.0, pack="SYNTHWAVE") == ("CASSETTE", 2)
    assert next_pixel_art_scene("STRING_LIGHTS", t_sec=0.0, pack="CHRISTMAS") == ("COZY_HEARTH", 2)

    for sid in ("BROMINATOR", "HAL_9000", "KITT_SCANNER", "REINDEER_SLEIGH"):
        osd_buf = bytes(
            disp.render_frame(
                {"active": False, "display_mode": "PIXEL_ART", "brightness": 1.0},
                [0.0] * 16,
                t_sec=0.2,
                local_osd={"kind": "art", "mode": sid, "index": 1, "total": 10, "remaining_sec": 1.2, "duration_sec": 1.8},
            )
        )
        assert any(b > 0 for b in osd_buf[16 * 32 * 3 : 21 * 32 * 3])


def test_pixel_art_oom_retry_and_import_error_fallback(monkeypatch):
    import builtins
    import sys
    import pixel_art

    disp = MatrixDisplay()
    pixel_art.unload_packs()
    orig_import = builtins.__import__

    try:
        # 1. Transient MemoryError on first attempt retries once and succeeds
        calls = []

        def retry_once_import(name, *args, **kwargs):
            if name == "art_broforce":
                calls.append(name)
                if len(calls) == 1:
                    raise MemoryError("memory allocation failed, allocating 256 bytes")
            return orig_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", retry_once_import)
        buf = bytes(
            disp.render_frame(
                {"active": False, "display_mode": "PIXEL_ART", "art_pack": "BROFORCE", "pixel_art_scene": "AUTO", "brightness": 1.0},
                [0.0] * 16,
                t_sec=1.0,
            )
        )
        assert len(calls) == 2
        assert "art_broforce" in sys.modules
        assert len(buf) == FRAME_BYTE_LEN
        assert any(b > 0 for b in buf)

        # 2. Persistent MemoryError renders fallback cleanly, keeps sys.modules clean, and cools down
        pixel_art.unload_packs()
        scifi_calls = []

        def oom_scifi_import(name, *args, **kwargs):
            if name == "art_scifi":
                scifi_calls.append(name)
                raise MemoryError("memory allocation failed, allocating 136 bytes")
            return orig_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", oom_scifi_import)
        fb1 = bytes(
            disp.render_frame(
                {"active": False, "display_mode": "PIXEL_ART", "art_pack": "SCIFI", "pixel_art_scene": "AUTO", "brightness": 1.0},
                [0.0] * 16,
                t_sec=2.0,
            )
        )
        assert len(scifi_calls) == 2
        assert "art_scifi" not in sys.modules
        assert len(fb1) == FRAME_BYTE_LEN
        assert any(b > 0 for b in fb1)

        # Within 5s cooldown, does not thrash __import__
        disp.render_frame(
            {"active": False, "display_mode": "PIXEL_ART", "art_pack": "SCIFI", "pixel_art_scene": "AUTO", "brightness": 1.0},
            [0.0] * 16,
            t_sec=3.0,
        )
        assert len(scifi_calls) == 2

        # After 5s cooldown expires, retries again
        disp.render_frame(
            {"active": False, "display_mode": "PIXEL_ART", "art_pack": "SCIFI", "pixel_art_scene": "AUTO", "brightness": 1.0},
            [0.0] * 16,
            t_sec=7.5,
        )
        assert len(scifi_calls) == 4

        # 3. Missing pack (ImportError) tries once and falls back gracefully without crashing
        synth_calls = []

        def missing_synth_import(name, *args, **kwargs):
            if name == "art_synthwave":
                synth_calls.append(name)
                raise ImportError("no module named 'art_synthwave'")
            return orig_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", missing_synth_import)
        fb2 = bytes(
            disp.render_frame(
                {"active": False, "display_mode": "PIXEL_ART", "art_pack": "SYNTHWAVE", "pixel_art_scene": "AUTO", "brightness": 1.0},
                [0.0] * 16,
                t_sec=3.5,
            )
        )
        assert len(synth_calls) == 1
        assert "art_synthwave" not in sys.modules
        assert any(b > 0 for b in fb2)
    finally:
        monkeypatch.undo()
        pixel_art.unload_packs()


def test_firmware_art_pack_all_rotates_all_packs_with_single_module_in_ram():
    import sys

    import display
    import pixel_art

    disp = display.MatrixDisplay()
    pack_mods = ("art_classic", "art_broforce", "art_scifi", "art_synthwave", "art_christmas")
    pixel_art.unload_packs()
    try:
        for idx, expected_mod in (
            (0, "art_classic"),
            (9, "art_broforce"),
            (18, "art_scifi"),
            (27, "art_synthwave"),
            (36, "art_christmas"),
        ):
            buf = bytes(
                disp.render_frame(
                    {
                        "active": False,
                        "display_mode": "PIXEL_ART",
                        "art_pack": "ALL",
                        "pixel_art_scene": "AUTO",
                        "brightness": 1.0,
                    },
                    [0.0] * 16,
                    t_sec=idx * 12.0 + 0.5,
                )
            )
            assert any(b > 0 for b in buf)
            loaded = [m for m in pack_mods if m in sys.modules]
            assert loaded == [expected_mod]

        assert display.next_pixel_art_scene("BREAKOUT", 0.0, pack="ALL") == ("RAMBRO", 10)
        assert display.next_pixel_art_scene("KITT_SCANNER", 0.0, pack="ALL") == ("STRING_LIGHTS", 37)
        assert display.next_pixel_art_scene("PRESENT_TRAIN", 0.0, pack="ALL") == ("AUTO", 0)
    finally:
        pixel_art.unload_packs()
