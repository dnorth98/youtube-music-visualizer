"""Unit tests for firmware 32x32 display renderer, themes, 8-bit scenes, and OSDs."""

from display import (
    COLOR_THEME_ORDER,
    FRAME_BYTE_LEN,
    MatrixDisplay,
    next_brightness_level,
    next_color_theme,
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
    assert next_color_theme("RAINBOW") == "NEON"
    assert next_color_theme("ARTWORK") == "RAINBOW"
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

    # All modes & themes render non-empty frames
    for mode in ("VISUALIZER", "SPECTRUM", "ARTWORK"):
        for theme in COLOR_THEME_ORDER:
            for style in ("STATIC", "SCROLL"):
                st = dict(state, display_mode=mode, color_theme=theme, text_style=style)
                frame = disp.render_frame(st, bands=bands, peaks=bands, t_sec=2.3)
                assert len(frame) == FRAME_BYTE_LEN
                assert any(b > 0 for b in frame)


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


def test_speaker_brightness_theme_and_setup_osds():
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

    setup_buf = bytes(disp.render_setup_screen("YTM-Matrix-ABCD", "192.168.4.1", t_sec=0.5))
    assert len(setup_buf) == FRAME_BYTE_LEN
    assert any(b > 0 for b in setup_buf)
