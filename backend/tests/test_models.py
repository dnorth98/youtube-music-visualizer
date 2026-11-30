"""Unit tests for core Pydantic data models."""

import pytest
from pydantic import ValidationError

from ytm_visualizer.models import (
    ColorPalette,
    DeviceNowPlayingPayload,
    NowPlaying,
    PlayerState,
    RGBColor,
    SourceMode,
)


def test_rgb_color_helpers_and_bounds():
    c = RGBColor(r=255, g=48, b=79)
    assert c.as_tuple() == (255, 48, 79)
    assert c.to_hex() == "#ff304f"

    with pytest.raises(ValidationError):
        RGBColor(r=256, g=0, b=0)
    with pytest.raises(ValidationError):
        RGBColor(r=-1, g=0, b=0)


def test_color_palette_defaults_and_lists():
    palette = ColorPalette()
    lists = palette.as_lists()
    assert len(lists) == 3
    assert all(len(item) == 3 for item in lists)
    assert lists[0] == [255, 48, 79]


def test_now_playing_and_device_payload_serialization():
    np = NowPlaying(
        active=True,
        speaker_id="nest-1",
        speaker_name="Living Room",
        speaker_model="Nest Audio",
        is_group=False,
        active_speakers=["Living Room"],
        app_name="YouTube Music",
        is_youtube_music=True,
        player_state=PlayerState.PLAYING,
        title="Midnight City",
        artist="M83",
        album="Hurry Up, We're Dreaming",
        duration_sec=243.0,
        position_sec=30.0,
        source=SourceMode.CAST,
    )
    assert np.active is True
    assert np.player_state == PlayerState.PLAYING

    payload = DeviceNowPlayingPayload(
        active=np.active,
        state=np.player_state,
        title=np.title,
        artist=np.artist,
        album=np.album,
        speaker=np.speaker_name or "",
        is_group=np.is_group,
        position_sec=np.position_sec,
        duration_sec=np.duration_sec,
        palette=np.palette.as_lists(),
        artwork_rgb888_b64=None,
    )
    dumped = payload.model_dump()
    assert dumped["state"] == PlayerState.PLAYING
    assert dumped["speaker"] == "Living Room"
    assert len(dumped["palette"]) == 3
