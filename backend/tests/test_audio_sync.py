"""Unit tests for remote YouTube Music audio FFT pre-computation and procedural fallback."""

from __future__ import annotations

import threading
import time

import numpy as np

from ytm_visualizer.audio_sync import (
    PrecomputedTrackFFT,
    RemoteAudioSyncManager,
    compute_fft_from_pcm,
    extract_youtube_video_id,
    generate_procedural_bands,
)
from ytm_visualizer.models import DisplayMode, PlayerState, SettingsUpdate, SourceMode
from ytm_visualizer.server import VisualizerController


def _make_sine_pcm(freq_hz: float, duration_sec: float = 0.5, sample_rate: int = 11025, amp: float = 0.7) -> bytes:
    n = int(duration_sec * sample_rate)
    t = np.arange(n, dtype=np.float32) / float(sample_rate)
    wave = amp * np.sin(2.0 * np.pi * freq_hz * t)
    pcm = np.clip(np.round(wave * 32767.0), -32768, 32767).astype("<i2")
    return pcm.tobytes()


def test_extract_youtube_video_id():
    assert extract_youtube_video_id("dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert extract_youtube_video_id("https://music.youtube.com/watch?v=dQw4w9WgXcQ&list=RD") == "dQw4w9WgXcQ"
    assert extract_youtube_video_id("https://www.youtube.com/watch?v=9bZkp7q19f0") == "9bZkp7q19f0"
    assert extract_youtube_video_id("https://youtu.be/3JZ_D3ELwOQ?t=12") == "3JZ_D3ELwOQ"
    assert extract_youtube_video_id("https://www.youtube.com/embed/kJQP7kiw5Fk") == "kJQP7kiw5Fk"
    assert extract_youtube_video_id(None) is None
    assert extract_youtube_video_id("") is None
    assert extract_youtube_video_id("not-a-valid-id") is None
    assert extract_youtube_video_id("https://example.com/watch?v=dQw4w9WgXcQ") is None


def test_procedural_bands_deterministic_and_state_aware():
    b1 = generate_procedural_bands("yt:abc12345678", "Track A", "Artist 1", 12.5, PlayerState.PLAYING)
    b2 = generate_procedural_bands("yt:abc12345678", "Track A", "Artist 1", 12.5, PlayerState.PLAYING)
    b_other = generate_procedural_bands("yt:xyz98765432", "Track B", "Artist 2", 12.5, PlayerState.PLAYING)
    b_later = generate_procedural_bands("yt:abc12345678", "Track A", "Artist 1", 13.2, PlayerState.PLAYING)

    assert len(b1) == 16
    assert b1 == b2
    assert b1 != b_other
    assert b1 != b_later
    assert all(0.04 <= v <= 1.0 for v in b1)

    b_buf = generate_procedural_bands("yt:abc12345678", "Track A", "Artist 1", 12.5, PlayerState.BUFFERING)
    assert len(b_buf) == 16
    assert all(0.04 <= v <= 1.0 for v in b_buf)

    assert generate_procedural_bands("yt:abc12345678", "Track A", "Artist 1", 12.5, PlayerState.PAUSED) == [0.0] * 16
    assert generate_procedural_bands("yt:abc12345678", "Track A", "Artist 1", 12.5, PlayerState.IDLE) == [0.0] * 16


def test_compute_fft_from_pcm_sine_waves_and_tilt():
    low_pcm = _make_sine_pcm(100.0, duration_sec=0.4)
    low_frames = compute_fft_from_pcm(low_pcm)
    assert low_frames.dtype == np.float32
    assert low_frames.ndim == 2 and low_frames.shape[1] == 16
    assert np.all((low_frames >= 0.0) & (low_frames <= 1.0))
    low_peak_band = int(np.argmax(low_frames[-1]))
    assert low_peak_band <= 4

    high_pcm = _make_sine_pcm(4200.0, duration_sec=0.4)
    high_frames = compute_fft_from_pcm(high_pcm)
    high_peak_band = int(np.argmax(high_frames[-1]))
    assert high_peak_band >= 12

    rng = np.random.default_rng(42)
    noise = (rng.uniform(-0.2, 0.2, size=11025) * 32767.0).astype("<i2").tobytes()
    noise_frames = compute_fft_from_pcm(noise)
    mean_spectrum = noise_frames.mean(axis=0)
    assert float(mean_spectrum[14]) > float(mean_spectrum[0])

    silence = b"\x00\x00" * 2048
    silence_frames = compute_fft_from_pcm(silence)
    assert float(np.max(silence_frames)) == 0.0


def test_remote_audio_sync_manager_background_switchover_cooldown_and_lru():
    gate = threading.Event()
    calls: list[tuple[str | None, str, str]] = []

    def mock_fetcher(content_id: str | None, title: str, artist: str) -> bytes | None:
        calls.append((content_id, title, artist))
        gate.wait(timeout=2.0)
        if content_id == "fail0000000":
            return None
        return _make_sine_pcm(440.0, duration_sec=0.5)

    mgr = RemoteAudioSyncManager(
        enabled=True,
        max_cache_entries=2,
        failure_cooldown_sec=60.0,
        fetcher=mock_fetcher,
    )

    # Cache miss returns procedural fallback immediately
    bands, is_real = mgr.get_bands(
        active=True,
        player_state=PlayerState.PLAYING,
        content_id="dQw4w9WgXcQ",
        title="Song 1",
        artist="Artist 1",
        position_sec=0.1,
    )
    assert len(bands) == 16
    assert is_real is False

    # Release worker and wait for cache population
    gate.set()
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline:
        bands2, is_real2 = mgr.get_bands(
            active=True,
            player_state=PlayerState.PLAYING,
            content_id="dQw4w9WgXcQ",
            title="Song 1",
            artist="Artist 1",
            position_sec=0.1,
        )
        if is_real2:
            break
        time.sleep(0.01)
    assert is_real2 is True
    assert len(bands2) == 16
    assert len(calls) == 1

    # Negative cooldown prevents repeated fetcher calls on failure
    mgr.get_bands(
        active=True,
        player_state=PlayerState.PLAYING,
        content_id="fail0000000",
        title="Fail",
        artist="Artist",
        position_sec=0.1,
    )
    time.sleep(0.05)
    mgr.get_bands(
        active=True,
        player_state=PlayerState.PLAYING,
        content_id="fail0000000",
        title="Fail",
        artist="Artist",
        position_sec=0.2,
    )
    assert sum(1 for c in calls if c[0] == "fail0000000") == 1

    # LRU eviction with max_cache_entries=2
    for vid in ("vid22222222", "vid33333333"):
        mgr.get_bands(
            active=True,
            player_state=PlayerState.PLAYING,
            content_id=vid,
            title=vid,
            artist="A",
            position_sec=0.1,
        )
        time.sleep(0.05)

    with mgr._lock:
        assert len(mgr._cache) <= 2
        assert "yt:dQw4w9WgXcQ" not in mgr._cache


def test_controller_device_payload_and_render_frame_include_remote_bands(tmp_path):
    ctrl = VisualizerController(
        initial_source=SourceMode.MOCK,
        enable_cast=False,
        config_path=tmp_path / "cfg.json",
    )
    ctrl.update_settings(SettingsUpdate(display_mode=DisplayMode.VISUALIZER))

    payload = ctrl.get_device_payload(include_art=False)
    assert payload.remote_bands is not None
    assert len(payload.remote_bands) == 16
    assert payload.remote_audio_source == "procedural"
    assert all(0.0 <= v <= 1.0 for v in payload.remote_bands)

    assert payload.remote_bands_seq_b64 is not None
    assert payload.remote_bands_fps == 30
    import base64

    raw_seq = base64.b64decode(payload.remote_bands_seq_b64)
    assert len(raw_seq) == 18 * 16
    for i in range(16):
        assert abs(raw_seq[i] / 255.0 - payload.remote_bands[i]) <= (1.0 / 255.0 + 1e-3)

    rgb, _t, _snap = ctrl.render_frame()
    assert len(rgb) == 32 * 32 * 3


def test_remote_audio_sync_manager_get_band_sequence_cached_fft():
    mgr = RemoteAudioSyncManager(enabled=True, latency_offset_sec=0.0)
    frames = np.zeros((60, 16), dtype=np.float32)
    frames[:, 0] = np.linspace(0.0, 1.0, 60, dtype=np.float32)
    mgr._cache["yt:dQw4w9WgXcQ"] = PrecomputedTrackFFT(
        track_key="yt:dQw4w9WgXcQ", fps=30, frames=frames
    )

    seq, is_real = mgr.get_band_sequence(
        active=True,
        player_state=PlayerState.PLAYING,
        content_id="https://music.youtube.com/watch?v=dQw4w9WgXcQ",
        title="Song",
        artist="Artist",
        position_sec=0.0,
        num_frames=6,
        fps=30,
    )
    assert is_real is True
    assert len(seq) == 6
    assert all(len(f) == 16 for f in seq)
    assert seq[0][0] < seq[5][0]
