"""Unit tests for theme palettes, 8-bit art, text wrapping, overlays, and 32x32 renderer."""

from ytm_visualizer.artwork import (
    THEME_PALETTES,
    ArtworkManager,
    generate_mock_artwork,
    get_theme_palette,
)
from ytm_visualizer.cast_monitor import build_now_playing
from ytm_visualizer.mock_source import MockSource
from ytm_visualizer.models import (
    ArtPack,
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
    VisualizerStyle,
)
from ytm_visualizer.pixel_art import (
    ART_PACK_CATALOG,
    PIXEL_ART_CATALOG,
    PIXEL_ART_CYCLE,
    SCENE_DURATION_SEC,
    SCENE_OSD_LABELS,
    get_pack_scenes,
    resolve_scene,
)
from ytm_visualizer.renderer import (
    FRAME_BYTE_LEN,
    MatrixRenderer,
    SimulatedAudioEngine,
    build_static_cards_3x5,
    wrap_text_3x5,
)


def test_wrap_text_3x5_handles_short_multiword_and_long_words():
    assert wrap_text_3x5("M83") == ["M83"]
    assert wrap_text_3x5("Living Room", max_chars=8, max_lines=3) == ["LIVING", "ROOM"]
    wrapped_long = wrap_text_3x5("Synthesizer", max_chars=8, max_lines=3)
    assert len(wrapped_long) == 2
    assert all(len(line) <= 8 for line in wrapped_long)


def test_theme_palettes_cover_all_6_presets_and_return_copies():
    art_palette = ColorPalette(
        primary=RGBColor(r=120, g=200, b=90),
        secondary=RGBColor(r=90, g=110, b=220),
        accent=RGBColor(r=250, g=240, b=180),
    )
    assert len(THEME_PALETTES) == 6
    for theme in ColorTheme:
        pal = get_theme_palette(theme, art_palette)
        assert pal == THEME_PALETTES[theme]
        # Returns a copy rather than aliasing shared globals
        pal.primary.r = 1
        assert THEME_PALETTES[theme].primary.r != 1


def test_mock_source_has_active_and_idle_speakers_and_tracks():
    mock = MockSource()
    mgr = ArtworkManager(mock_resolver=mock.get_artwork)

    speakers_first = mock.get_speakers()
    assert len(speakers_first) == 4
    assert sum(1 for s in speakers_first if s.player_state == PlayerState.PLAYING) == 3
    assert sum(1 for s in speakers_first if s.player_state == PlayerState.IDLE) == 1

    np_first = build_now_playing(speakers_first, source=SourceMode.MOCK)
    assert np_first.active is True
    assert mgr.get_cached(np_first.artwork_url) is None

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
    art = generate_mock_artwork("seed")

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

    renderer = MatrixRenderer()
    audio = SimulatedAudioEngine()
    art = generate_mock_artwork("seed")
    np = NowPlaying(
        active=True,
        speaker_id="mock-speaker",
        speaker_name="Living Room",
        is_group=False,
        active_speakers=["Living Room"],
        player_state=PlayerState.PLAYING,
        title=title,
        artist="Band Aid",
        album="",
        duration_sec=220.0,
        position_sec=10.0,
        palette=get_theme_palette(ColorTheme.NEON, art.palette),
        source=SourceMode.MOCK,
    )
    bands, peaks = audio.step(PlayerState.PLAYING, AudioMode.SIMULATED, 1.5)

    regions = []
    for t_sec in (1.7, 4.6, 7.5, 10.9, 14.0):
        frame = renderer.render(
            np,
            art,
            bands,
            peaks,
            DisplayMode.VISUALIZER,
            ColorTheme.NEON,
            PixelArtScene.AUTO,
            None,
            t_sec=t_sec,
            text_style=TextStyle.STATIC,
        )
        text_region = frame[: 12 * 32 * 3]
        assert any(b > 0 for b in text_region)
        regions.append(bytes(text_region))
    assert len(set(regions)) == 5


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


def test_visualizer_only_renders_full_height_bars_when_idle():
    renderer = MatrixRenderer()
    idle_np = NowPlaying(active=False, player_state=PlayerState.IDLE, source=SourceMode.CAST)
    bands = [0.95] * 16

    frame = renderer.render(
        idle_np,
        None,
        bands,
        bands,
        DisplayMode.VISUALIZER_ONLY,
        ColorTheme.NEON,
        PixelArtScene.MARIO,
        None,
        t_sec=1.0,
        brightness=1.0,
    )
    assert len(frame) == FRAME_BYTE_LEN
    # Full-height spectrum bars light rows 2..30 even when Google Cast is idle
    row3_slice = frame[3 * 32 * 3 : 4 * 32 * 3]
    row30_slice = frame[30 * 32 * 3 : 31 * 32 * 3]
    assert any(b > 0 for b in row3_slice)
    assert any(b > 0 for b in row30_slice)
    # Row 31 carries a subtle dim floor glow
    row31_slice = frame[31 * 32 * 3 : 32 * 32 * 3]
    assert any(b > 0 for b in row31_slice)
    assert max(row31_slice) <= 80

    # Silent bands keep rows 0..30 pure black (no 8-bit art fallback) with dim row 31 glow
    quiet = renderer.render(
        idle_np,
        None,
        [0.0] * 16,
        [0.0] * 16,
        DisplayMode.VISUALIZER_ONLY,
        ColorTheme.RAINBOW,
        PixelArtScene.MARIO,
        None,
        t_sec=1.0,
        brightness=1.0,
    )
    assert all(b == 0 for b in quiet[: 31 * 32 * 3])
    quiet_row31 = quiet[31 * 32 * 3 : 32 * 32 * 3]
    assert any(b > 0 for b in quiet_row31)
    assert max(quiet_row31) <= 80


def test_mode_switch_icon_overlays_and_theme_overlay():
    renderer = MatrixRenderer()
    idle_np = NowPlaying(active=False, player_state=PlayerState.IDLE, source=SourceMode.MOCK)
    zeros = [0.0] * 16

    for idx, mode in enumerate(
        (DisplayMode.VISUALIZER, DisplayMode.VISUALIZER_ONLY, DisplayMode.PIXEL_ART)
    ):
        osd = SpeakerOverlay(
            active=True,
            overlay_type="mode",
            mode=mode.value,
            index=idx,
            total=3,
            remaining_sec=2.0,
            duration_sec=2.5,
        )
        frame = renderer.render(
            idle_np, None, zeros, zeros, mode, ColorTheme.RAINBOW, PixelArtScene.AUTO, osd, t_sec=0.25
        )
        assert len(frame) == FRAME_BYTE_LEN
        # Top pagination pips (row 2), icon (rows 6..19), label (rows 22..26), countdown (row 30)
        assert any(b > 0 for b in frame[2 * 32 * 3 : 3 * 32 * 3])
        assert any(b > 0 for b in frame[10 * 32 * 3 : 16 * 32 * 3])
        assert any(b > 0 for b in frame[22 * 32 * 3 : 27 * 32 * 3])
        assert any(b > 0 for b in frame[30 * 32 * 3 : 31 * 32 * 3])

    # Turntable sheen and Tetris falling piece animate over time
    for mode in (DisplayMode.VISUALIZER_ONLY, DisplayMode.PIXEL_ART):
        osd = SpeakerOverlay(
            active=True,
            overlay_type="mode",
            mode=mode.value,
            index=1,
            total=3,
            remaining_sec=2.0,
            duration_sec=2.5,
        )
        f0 = renderer.render(
            idle_np, None, zeros, zeros, mode, ColorTheme.RAINBOW, PixelArtScene.AUTO, osd, t_sec=0.0
        )
        f1 = renderer.render(
            idle_np, None, zeros, zeros, mode, ColorTheme.RAINBOW, PixelArtScene.AUTO, osd, t_sec=0.4
        )
        assert f0[6 * 32 * 3 : 19 * 32 * 3] != f1[6 * 32 * 3 : 19 * 32 * 3]

    # Theme OSD renders swatch bar on row 19
    for theme in (ColorTheme.RAINBOW, ColorTheme.FIRE):
        theme_osd = SpeakerOverlay(
            active=True,
            overlay_type="theme",
            theme=theme.value,
            remaining_sec=2.0,
            duration_sec=2.5,
        )
        t_frame = renderer.render(
            idle_np, None, zeros, zeros, DisplayMode.VISUALIZER, theme, PixelArtScene.AUTO, theme_osd, t_sec=0.5
        )
        assert any(b > 0 for b in t_frame[19 * 32 * 3 : 23 * 32 * 3])

    # Two-phase "no_music" OSD: Phase 1 shows YTM VIS intro, Phase 2 shows sleeping note + z Z
    p1 = renderer.render(
        idle_np,
        None,
        zeros,
        zeros,
        DisplayMode.VISUALIZER,
        ColorTheme.RAINBOW,
        PixelArtScene.AUTO,
        SpeakerOverlay(
            active=True,
            overlay_type="no_music",
            mode=DisplayMode.VISUALIZER.value,
            index=0,
            total=3,
            remaining_sec=3.8,
            duration_sec=4.3,
        ),
        t_sec=0.0,
    )
    p2_a = renderer.render(
        idle_np,
        None,
        zeros,
        zeros,
        DisplayMode.VISUALIZER,
        ColorTheme.RAINBOW,
        PixelArtScene.AUTO,
        SpeakerOverlay(
            active=True,
            overlay_type="no_music",
            mode=DisplayMode.VISUALIZER.value,
            index=0,
            total=3,
            remaining_sec=1.5,
            duration_sec=4.3,
        ),
        t_sec=0.0,
    )
    p2_b = renderer.render(
        idle_np,
        None,
        zeros,
        zeros,
        DisplayMode.VISUALIZER,
        ColorTheme.RAINBOW,
        PixelArtScene.AUTO,
        SpeakerOverlay(
            active=True,
            overlay_type="no_music",
            mode=DisplayMode.VISUALIZER.value,
            index=0,
            total=3,
            remaining_sec=1.5,
            duration_sec=4.3,
        ),
        t_sec=0.45,
    )
    assert len(p1) == FRAME_BYTE_LEN
    assert p1 != p2_a
    assert p2_a != p2_b
    assert any(b > 0 for b in p2_a[2 * 32 * 3 : 3 * 32 * 3])
    assert any(b > 0 for b in p2_a[6 * 32 * 3 : 19 * 32 * 3])
    assert any(b > 0 for b in p2_a[22 * 32 * 3 : 27 * 32 * 3])
    assert any(b > 0 for b in p2_a[30 * 32 * 3 : 31 * 32 * 3])

    # viz_style and art OSDs render non-blank icons/labels + countdown bar
    for idx, style in enumerate(VisualizerStyle):
        vs_frame = renderer.render(
            idle_np,
            None,
            zeros,
            zeros,
            DisplayMode.VISUALIZER_ONLY,
            ColorTheme.NEON,
            PixelArtScene.AUTO,
            SpeakerOverlay(
                active=True,
                overlay_type="viz_style",
                mode=style.value,
                index=idx,
                total=4,
                remaining_sec=1.2,
                duration_sec=1.8,
            ),
            t_sec=0.3,
        )
        assert any(b > 0 for b in vs_frame[7 * 32 * 3 : 19 * 32 * 3])
        assert any(b > 0 for b in vs_frame[30 * 32 * 3 : 31 * 32 * 3])

    art_frame = renderer.render(
        idle_np,
        None,
        zeros,
        zeros,
        DisplayMode.PIXEL_ART,
        ColorTheme.RAINBOW,
        PixelArtScene.GALAGA,
        SpeakerOverlay(
            active=True,
            overlay_type="art",
            mode=PixelArtScene.GALAGA.value,
            index=4,
            total=10,
            remaining_sec=1.2,
            duration_sec=1.8,
        ),
        t_sec=0.2,
    )
    assert any(b > 0 for b in art_frame[16 * 32 * 3 : 21 * 32 * 3])
    assert any(b > 0 for b in art_frame[30 * 32 * 3 : 31 * 32 * 3])

    auto_a = renderer.render(
        idle_np,
        None,
        zeros,
        zeros,
        DisplayMode.PIXEL_ART,
        ColorTheme.RAINBOW,
        PixelArtScene.AUTO,
        SpeakerOverlay(
            active=True,
            overlay_type="art",
            mode=PixelArtScene.AUTO.value,
            index=0,
            total=10,
            remaining_sec=1.2,
            duration_sec=1.8,
        ),
        t_sec=0.0,
    )
    auto_b = renderer.render(
        idle_np,
        None,
        zeros,
        zeros,
        DisplayMode.PIXEL_ART,
        ColorTheme.RAINBOW,
        PixelArtScene.AUTO,
        SpeakerOverlay(
            active=True,
            overlay_type="art",
            mode=PixelArtScene.AUTO.value,
            index=0,
            total=10,
            remaining_sec=1.2,
            duration_sec=1.8,
        ),
        t_sec=0.25,
    )
    assert any(b > 0 for b in auto_a[7 * 32 * 3 : 18 * 32 * 3])
    assert any(b > 0 for b in auto_a[22 * 32 * 3 : 27 * 32 * 3])
    assert any(b > 0 for b in auto_a[30 * 32 * 3 : 31 * 32 * 3])
    assert auto_a != auto_b

    # All 4 VisualizerStyle renders (BARS, MIRROR, DOTS, WAVE) produce distinct non-blank frames
    bands = [0.65] * 16
    active_frames = [
        renderer.render(
            idle_np,
            None,
            bands,
            bands,
            DisplayMode.VISUALIZER_ONLY,
            ColorTheme.NEON,
            PixelArtScene.AUTO,
            None,
            t_sec=0.5,
            brightness=1.0,
            visualizer_style=style,
        )
        for style in VisualizerStyle
    ]
    assert len(set(active_frames)) == 4
    for fr in active_frames:
        assert any(b > 0 for b in fr)
    for style in VisualizerStyle:
        silent = renderer.render(
            idle_np,
            None,
            zeros,
            zeros,
            DisplayMode.VISUALIZER_ONLY,
            ColorTheme.NEON,
            PixelArtScene.AUTO,
            None,
            t_sec=0.5,
            brightness=1.0,
            visualizer_style=style,
        )
        assert any(b > 0 for b in silent)


def test_all_5_art_packs_render_animate_and_cycle_all_45_scenes():
    renderer = MatrixRenderer()
    idle_np = NowPlaying(active=False, player_state=PlayerState.IDLE, source=SourceMode.MOCK)
    zeros = [0.0] * 16

    assert len(ART_PACK_CATALOG) == 6
    seen_all: set[PixelArtScene] = set()
    for pack in (
        ArtPack.CLASSIC,
        ArtPack.BROFORCE,
        ArtPack.SCIFI,
        ArtPack.SYNTHWAVE,
        ArtPack.CHRISTMAS,
    ):
        scenes = get_pack_scenes(pack)
        assert len(scenes) == 9
        auto_seen = {
            resolve_scene(PixelArtScene.AUTO, i * SCENE_DURATION_SEC + 0.5, pack=pack)
            for i in range(len(scenes))
        }
        assert auto_seen == set(scenes)

        for scene in scenes:
            seen_all.add(scene)
            assert scene.value in SCENE_OSD_LABELS
            f_a = renderer.render(
                idle_np,
                None,
                zeros,
                zeros,
                DisplayMode.PIXEL_ART,
                ColorTheme.RAINBOW,
                scene,
                None,
                t_sec=0.4,
                art_pack=pack,
            )
            f_b = renderer.render(
                idle_np,
                None,
                zeros,
                zeros,
                DisplayMode.PIXEL_ART,
                ColorTheme.RAINBOW,
                scene,
                None,
                t_sec=2.8,
                art_pack=pack,
            )
            assert len(f_a) == FRAME_BYTE_LEN
            assert any(b > 0 for b in f_a), f"{pack.value}/{scene.value} rendered blank"
            assert f_a != f_b, f"{pack.value}/{scene.value} did not animate"

    assert len(seen_all) == 45

    all_scenes = get_pack_scenes(ArtPack.ALL)
    assert len(all_scenes) == 45
    auto_all = {
        resolve_scene(PixelArtScene.AUTO, i * SCENE_DURATION_SEC + 0.5, pack=ArtPack.ALL)
        for i in range(45)
    }
    assert auto_all == seen_all
    for idx in (0, 9, 18, 27, 36):
        t0 = idx * SCENE_DURATION_SEC + 0.4
        fa = renderer.render(
            idle_np, None, zeros, zeros, DisplayMode.PIXEL_ART,
            ColorTheme.RAINBOW, PixelArtScene.AUTO, None, t_sec=t0, art_pack=ArtPack.ALL,
        )
        fb = renderer.render(
            idle_np, None, zeros, zeros, DisplayMode.PIXEL_ART,
            ColorTheme.RAINBOW, PixelArtScene.AUTO, None, t_sec=t0 + 2.4, art_pack=ArtPack.ALL,
        )
        assert any(b > 0 for b in fa)
        assert fa != fb
