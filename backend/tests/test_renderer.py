"""Unit tests for artwork processing, themes, 8-bit art, text wrapping, and 32x32 renderer."""

from PIL import Image

from ytm_visualizer.artwork import (
    ArtworkManager,
    extract_palette,
    generate_mock_artwork,
    get_theme_palette,
    process_image,
)
from ytm_visualizer.cast_monitor import build_now_playing
from ytm_visualizer.mock_source import MockSource
from ytm_visualizer.models import (
    AudioMode,
    ColorPalette,
    ColorTheme,
    DisplayMode,
    NowPlaying,
    PixelArtScene,
    PlayerState,
    RGBColor,
    SourceMode,
    SpeakerOverlay,
    TextStyle,
)
from ytm_visualizer.pixel_art import (
    PIXEL_ART_CATALOG,
    PIXEL_ART_CYCLE,
    SCENE_DURATION_SEC,
    resolve_scene,
)
from ytm_visualizer.renderer import (
    FRAME_BYTE_LEN,
    MatrixRenderer,
    SimulatedAudioEngine,
    wrap_text_3x5,
)


def test_wrap_text_3x5_handles_short_multiword_and_long_words():
    assert wrap_text_3x5("M83") == ["M83"]
    assert wrap_text_3x5("Living Room", max_chars=8, max_lines=3) == ["LIVING", "ROOM"]
    wrapped_long = wrap_text_3x5("Synthesizer", max_chars=8, max_lines=3)
    assert len(wrapped_long) == 2
    assert all(len(line) <= 8 for line in wrapped_long)


def test_artwork_processing_and_palette_extraction():
    img = Image.new("RGB", (80, 60))
    px = img.load()
    for y in range(60):
        for x in range(80):
            if x < 28:
                px[x, y] = (230, 30, 70)
            elif x < 55:
                px[x, y] = (30, 140, 240)
            else:
                px[x, y] = (240, 210, 40)

    result = process_image(img, source_key="test://img")
    assert len(result.rgb32) == 32 * 32 * 3
    assert len(result.rgb12) == 12 * 12 * 3

    palette = extract_palette(img)
    assert palette.primary.as_tuple() != palette.secondary.as_tuple()


def test_theme_palettes_and_optional_artwork_palette():
    art_palette = ColorPalette(
        primary=RGBColor(r=120, g=200, b=90),
        secondary=RGBColor(r=90, g=110, b=220),
        accent=RGBColor(r=250, g=240, b=180),
    )
    neon = get_theme_palette(ColorTheme.NEON, art_palette)
    assert neon.primary.as_tuple() != art_palette.primary.as_tuple()

    chosen_art = get_theme_palette(ColorTheme.ARTWORK, art_palette)
    assert chosen_art == art_palette

    fallback_art = get_theme_palette(ColorTheme.ARTWORK, None)
    assert fallback_art == get_theme_palette(ColorTheme.YTM_RED, None)


def test_mock_source_has_active_and_idle_speakers_and_tracks():
    mock = MockSource()
    mgr = ArtworkManager(mock_resolver=mock.get_artwork)

    speakers_first = mock.get_speakers()
    assert len(speakers_first) == 4
    assert sum(1 for s in speakers_first if s.player_state == PlayerState.PLAYING) == 3
    assert sum(1 for s in speakers_first if s.player_state == PlayerState.IDLE) == 1

    np_first = build_now_playing(speakers_first, source=SourceMode.MOCK)
    assert np_first.active is True
    assert np_first.artwork_url is not None

    art = mgr.get_cached(np_first.artwork_url)
    assert art is not None
    assert len(art.rgb32) == FRAME_BYTE_LEN

    first_title = np_first.title
    mock.next_track()
    np_second = build_now_playing(mock.get_speakers(), source=SourceMode.MOCK)
    assert np_second.title != first_title

    mock.prev_track()
    np_back = build_now_playing(mock.get_speakers(), source=SourceMode.MOCK)
    assert np_back.title == first_title


def test_8bit_pixel_art_scenes_including_new_arcade_classics_and_auto_cycling():
    renderer = MatrixRenderer()
    audio = SimulatedAudioEngine()
    idle_np = NowPlaying(active=False, player_state=PlayerState.IDLE, source=SourceMode.MOCK)
    bands, peaks = audio.step(PlayerState.IDLE, AudioMode.SIMULATED, 1.0)

    assert len(PIXEL_ART_CYCLE) == 9
    assert len(PIXEL_ART_CATALOG) == 9
    for expected in (
        PixelArtScene.ZELDA_CAVE,
        PixelArtScene.DONKEY_KONG,
        PixelArtScene.GALAGA,
        PixelArtScene.DUCK_HUNT,
        PixelArtScene.BREAKOUT,
    ):
        assert expected in PIXEL_ART_CYCLE

    # AUTO cycles through all 9 scenes over time
    seen = {
        resolve_scene(PixelArtScene.AUTO, i * SCENE_DURATION_SEC + 0.5)
        for i in range(len(PIXEL_ART_CYCLE))
    }
    assert seen == set(PIXEL_ART_CYCLE)

    for scene in PIXEL_ART_CYCLE:
        frame = renderer.render(
            idle_np,
            None,
            bands,
            peaks,
            DisplayMode.PIXEL_ART,
            ColorTheme.RAINBOW,
            scene,
            None,
            t_sec=1.25,
        )
        assert len(frame) == FRAME_BYTE_LEN
        assert any(b > 0 for b in frame), f"Scene {scene} produced blank frame"

    # All animated scenes visibly change between t=0.5s and t=3.5s
    for scene in (
        PixelArtScene.ZELDA_CAVE,
        PixelArtScene.DONKEY_KONG,
        PixelArtScene.GALAGA,
        PixelArtScene.DUCK_HUNT,
        PixelArtScene.BREAKOUT,
    ):
        f_a = renderer.render(
            idle_np, None, bands, peaks, DisplayMode.PIXEL_ART, ColorTheme.RAINBOW,
            scene, None, t_sec=0.5,
        )
        f_b = renderer.render(
            idle_np, None, bands, peaks, DisplayMode.PIXEL_ART, ColorTheme.RAINBOW,
            scene, None, t_sec=3.5,
        )
        assert f_a != f_b, f"Scene {scene} did not animate between t=0.5 and t=3.5"


def test_matrix_renderer_static_cards_scroll_themes_and_static_osd():
    renderer = MatrixRenderer()
    audio = SimulatedAudioEngine()
    art = generate_mock_artwork("seed", (255, 40, 90), (40, 90, 255), (255, 220, 90))

    short_np = NowPlaying(
        active=True,
        speaker_id="mock-group-home",
        speaker_name="Whole Home",
        is_group=True,
        active_speakers=["Whole Home"],
        player_state=PlayerState.PLAYING,
        title="Genesis",
        artist="Justice",
        album="Cross",
        duration_sec=240.0,
        position_sec=45.0,
        palette=get_theme_palette(ColorTheme.RAINBOW, art.palette),
        source=SourceMode.MOCK,
    )
    long_np = short_np.model_copy(update={"title": "Midnight City", "artist": "M83"})
    bands, peaks = audio.step(PlayerState.PLAYING, AudioMode.SIMULATED, 2.5)

    # VISUALIZER has NO background artwork bleed on spacer row 12
    vis_frame = renderer.render(
        short_np, art, bands, peaks, DisplayMode.VISUALIZER, ColorTheme.RAINBOW,
        PixelArtScene.AUTO, None, t_sec=2.5, brightness=1.0, text_style=TextStyle.STATIC,
    )
    assert len(vis_frame) == FRAME_BYTE_LEN
    row12_slice = vis_frame[12 * 32 * 3 : 13 * 32 * 3]
    assert all(b == 0 for b in row12_slice)

    # Static text stays fixed on short song+artist (rows 0..11 identical between t=1.0 and t=1.5)
    f_short_a = renderer.render(
        short_np, art, bands, peaks, DisplayMode.VISUALIZER, ColorTheme.NEON,
        PixelArtScene.AUTO, None, t_sec=1.0, text_style=TextStyle.STATIC,
    )
    f_short_b = renderer.render(
        short_np, art, bands, peaks, DisplayMode.VISUALIZER, ColorTheme.NEON,
        PixelArtScene.AUTO, None, t_sec=1.5, text_style=TextStyle.STATIC,
    )
    assert f_short_a[: 12 * 32 * 3] == f_short_b[: 12 * 32 * 3]

    # Long title/artist flips between title card and artist card over time
    f_long_title = renderer.render(
        long_np, art, bands, peaks, DisplayMode.VISUALIZER, ColorTheme.NEON,
        PixelArtScene.AUTO, None, t_sec=1.2, text_style=TextStyle.STATIC,
    )
    f_long_artist = renderer.render(
        long_np, art, bands, peaks, DisplayMode.VISUALIZER, ColorTheme.NEON,
        PixelArtScene.AUTO, None, t_sec=4.5, text_style=TextStyle.STATIC,
    )
    assert f_long_title[: 12 * 32 * 3] != f_long_artist[: 12 * 32 * 3]

    for mode in DisplayMode:
        for style in (TextStyle.STATIC, TextStyle.SCROLL):
            frame = renderer.render(
                long_np, art, bands, peaks, mode, ColorTheme.CYBERPUNK,
                PixelArtScene.ZELDA_CAVE, None, t_sec=2.5, brightness=0.9, text_style=style,
            )
            assert len(frame) == FRAME_BYTE_LEN
            assert any(b > 0 for b in frame)

    # Static Speaker Selection OSD renders static text across timestamps + countdown bar
    osd = SpeakerOverlay(
        active=True,
        speaker_name="Living Room",
        is_group=False,
        index=1,
        total=3,
        remaining_sec=2.4,
        duration_sec=3.0,
    )
    osd_a = renderer.render(
        long_np, art, bands, peaks, DisplayMode.VISUALIZER, ColorTheme.RAINBOW,
        PixelArtScene.AUTO, osd, t_sec=1.0,
    )
    osd_b = renderer.render(
        long_np, art, bands, peaks, DisplayMode.VISUALIZER, ColorTheme.RAINBOW,
        PixelArtScene.AUTO, osd, t_sec=2.0,
    )
    # Center text region (rows 6..24) is static (identical regardless of t_sec)
    assert osd_a[6 * 32 * 3 : 24 * 32 * 3] == osd_b[6 * 32 * 3 : 24 * 32 * 3]
    # Countdown bar at row 30 is lit
    assert osd_a[30 * 32 * 3 + 2] > 0


def test_paused_visualizer_draws_center_pause_icon_without_overlapping_text():
    renderer = MatrixRenderer()
    paused_np = NowPlaying(
        active=True,
        speaker_id="mock-nest-living",
        speaker_name="Living Room",
        is_group=False,
        active_speakers=["Living Room"],
        player_state=PlayerState.PAUSED,
        title="HATE",
        artist="THAT I",
        duration_sec=180.0,
        position_sec=60.0,
        palette=get_theme_palette(ColorTheme.RAINBOW, None),
        source=SourceMode.MOCK,
    )
    zeros = [0.0] * 16
    frame = renderer.render(
        paused_np,
        None,
        zeros,
        zeros,
        DisplayMode.VISUALIZER,
        ColorTheme.RAINBOW,
        PixelArtScene.AUTO,
        None,
        t_sec=1.0,
        brightness=1.0,
        text_style=TextStyle.STATIC,
    )

    def px(x: int, y: int) -> tuple[int, int, int]:
        idx = (y * 32 + x) * 3
        return (frame[idx], frame[idx + 1], frame[idx + 2])

    # Top-right corner where the old pause badge collided with text must be pure black
    for y in range(2, 7):
        for x in range(26, 30):
            assert px(x, y) == (0, 0, 0), f"Unexpected pixel at ({x}, {y}) in top-right text area"

    # Centered pause bars in lower spectrum area (x=12..13 and x=18..19, center_y=21) must be lit
    assert sum(px(12, 21)) > 0
    assert sum(px(18, 21)) > 0
