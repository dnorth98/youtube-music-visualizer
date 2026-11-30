"""Offline Google Nest + YouTube Music demo source for local testing without hardware."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

from .artwork import ArtworkResult, generate_mock_artwork
from .models import PlayerState, SpeakerInfo


@dataclass(frozen=True, slots=True)
class MockTrack:
    id: str
    title: str
    artist: str
    album: str
    duration_sec: float
    primary: tuple[int, int, int]
    secondary: tuple[int, int, int]
    accent: tuple[int, int, int]

    @property
    def artwork_url(self) -> str:
        return f"mock://{self.id}"


_MOCK_TRACKS: tuple[MockTrack, ...] = (
    MockTrack(
        id="midnight-city",
        title="Midnight City",
        artist="M83",
        album="Hurry Up, We're Dreaming",
        duration_sec=243.0,
        primary=(255, 38, 110),
        secondary=(42, 72, 255),
        accent=(255, 215, 92),
    ),
    MockTrack(
        id="genesis",
        title="Genesis",
        artist="Justice",
        album="Cross",
        duration_sec=234.0,
        primary=(255, 178, 36),
        secondary=(220, 44, 48),
        accent=(255, 245, 214),
    ),
    MockTrack(
        id="nightcall",
        title="Nightcall",
        artist="Kavinsky",
        album="OutRun",
        duration_sec=258.0,
        primary=(255, 32, 82),
        secondary=(128, 22, 180),
        accent=(76, 232, 255),
    ),
    MockTrack(
        id="veridis-quo",
        title="Veridis Quo",
        artist="Daft Punk",
        album="Discovery",
        duration_sec=345.0,
        primary=(44, 214, 198),
        secondary=(40, 88, 245),
        accent=(255, 198, 92),
    ),
    MockTrack(
        id="respiration",
        title="Respiration",
        artist="Black Star",
        album="Mos Def & Talib Kweli",
        duration_sec=365.0,
        primary=(245, 112, 42),
        secondary=(36, 152, 128),
        accent=(255, 236, 178),
    ),
)


class MockSource:
    """Thread-safe simulated Google Nest speaker topology and YouTube Music session."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._track_idx = 0
        self._playing = True
        self._position_sec = 28.0
        self._last_tick = time.time()
        self._active_speaker_id = "mock-group-home"
        self._art_cache: dict[str, ArtworkResult] = {
            track.artwork_url: generate_mock_artwork(
                seed=track.id,
                primary=track.primary,
                secondary=track.secondary,
                accent=track.accent,
            )
            for track in _MOCK_TRACKS
        }

    def _advance_clock_locked(self, now: float | None = None) -> float:
        ts = now if now is not None else time.time()
        dt = max(0.0, ts - self._last_tick)
        self._last_tick = ts
        if self._playing:
            self._position_sec += dt
            track = _MOCK_TRACKS[self._track_idx]
            if self._position_sec >= track.duration_sec:
                self._position_sec = 0.0
                self._track_idx = (self._track_idx + 1) % len(_MOCK_TRACKS)
        return ts

    def next_track(self) -> None:
        with self._lock:
            self._advance_clock_locked()
            self._track_idx = (self._track_idx + 1) % len(_MOCK_TRACKS)
            self._position_sec = 0.0
            self._last_tick = time.time()

    def prev_track(self) -> None:
        with self._lock:
            self._advance_clock_locked()
            if self._position_sec > 5.0:
                self._position_sec = 0.0
            else:
                self._track_idx = (self._track_idx - 1) % len(_MOCK_TRACKS)
                self._position_sec = 0.0
            self._last_tick = time.time()

    def toggle_play(self) -> None:
        with self._lock:
            self._advance_clock_locked()
            self._playing = not self._playing
            self._last_tick = time.time()

    def set_active_speaker(self, speaker_id: str) -> bool:
        valid_ids = {
            "mock-group-home",
            "mock-nest-living",
            "mock-nest-kitchen",
            "mock-nest-bedroom",
        }
        if speaker_id not in valid_ids:
            return False
        with self._lock:
            self._advance_clock_locked()
            self._active_speaker_id = speaker_id
            return True

    def get_artwork(self, artwork_url: str) -> ArtworkResult | None:
        return self._art_cache.get(artwork_url)

    def get_speakers(self) -> list[SpeakerInfo]:
        with self._lock:
            ts = self._advance_clock_locked()
            state = PlayerState.PLAYING if self._playing else PlayerState.PAUSED

            def make_speaker(
                sid: str,
                name: str,
                model: str,
                is_group: bool,
                volume: float,
                track_offset: int | None,
            ) -> SpeakerInfo:
                if track_offset is None:
                    return SpeakerInfo(
                        id=sid,
                        name=name,
                        model=model,
                        cast_type="group" if is_group else "audio",
                        is_group=is_group,
                        app_id=None,
                        app_name=None,
                        is_youtube_music=False,
                        player_state=PlayerState.IDLE,
                        volume_level=volume,
                        volume_muted=False,
                        connected=True,
                    )

                track = _MOCK_TRACKS[(self._track_idx + track_offset) % len(_MOCK_TRACKS)]
                pos = min(self._position_sec, track.duration_sec - 1.0)
                return SpeakerInfo(
                    id=sid,
                    name=name,
                    model=model,
                    cast_type="group" if is_group else "audio",
                    is_group=is_group,
                    app_id="2DB7CC49",
                    app_name="YouTube Music",
                    is_youtube_music=True,
                    player_state=state,
                    volume_level=volume,
                    volume_muted=False,
                    title=track.title,
                    artist=track.artist,
                    album=track.album,
                    artwork_url=track.artwork_url,
                    duration_sec=track.duration_sec,
                    position_sec=pos,
                    position_updated_at=ts,
                    content_id=track.id,
                    connected=True,
                )

            return [
                make_speaker("mock-group-home", "Whole Home", "Google Cast Group", True, 0.58, 0),
                make_speaker("mock-nest-living", "Living Room", "Nest Audio", False, 0.62, 1),
                make_speaker("mock-nest-kitchen", "Kitchen Nest", "Nest Mini", False, 0.45, 2),
                make_speaker("mock-nest-bedroom", "Bedroom Nest", "Nest Mini", False, 0.35, None),
            ]
