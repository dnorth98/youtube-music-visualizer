"""Remote YouTube Music audio pre-computation, FFT analysis, and procedural fallback."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
import hashlib
import logging
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time
from urllib.parse import parse_qs, urlparse

import numpy as np

from .models import PlayerState

logger = logging.getLogger(__name__)

NUM_BANDS = 16
DEFAULT_SAMPLE_RATE = 11025
DEFAULT_FPS = 30
DEFAULT_FFT_SIZE = 512
_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def extract_youtube_video_id(content_id: str | None) -> str | None:
    """Extract an 11-character YouTube video ID from raw IDs or YouTube URLs."""
    if not content_id:
        return None
    raw = str(content_id).strip()
    if not raw:
        return None
    if _VIDEO_ID_RE.fullmatch(raw):
        return raw

    candidate = raw
    if "://" not in candidate and ("youtube.com" in candidate or "youtu.be" in candidate):
        candidate = f"https://{candidate}"

    try:
        parsed = urlparse(candidate)
    except ValueError:
        return None

    host = (parsed.hostname or "").lower()
    if host in {"youtu.be", "www.youtu.be"}:
        seg = next((p for p in parsed.path.split("/") if p), "")
        return seg if _VIDEO_ID_RE.fullmatch(seg) else None

    if host == "youtube.com" or host.endswith(".youtube.com"):
        qs = parse_qs(parsed.query)
        vid_list = qs.get("v")
        if vid_list:
            vid = vid_list[0].strip()
            if _VIDEO_ID_RE.fullmatch(vid):
                return vid
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2 and parts[0] in {"embed", "v", "shorts", "live"}:
            vid = parts[1].strip()
            if _VIDEO_ID_RE.fullmatch(vid):
                return vid

    return None


def generate_procedural_bands(
    track_key: str,
    title: str,
    artist: str,
    position_sec: float,
    player_state: PlayerState,
) -> list[float]:
    """Generate deterministic, song-seeded 16-band rhythmic spectrum synced to position_sec."""
    if player_state not in {PlayerState.PLAYING, PlayerState.BUFFERING}:
        return [0.0] * NUM_BANDS

    digest = hashlib.sha256(f"{track_key}|{title}|{artist}".encode("utf-8")).digest()
    bpm = 92.0 + (int.from_bytes(digest[0:2], "big") / 65535.0) * 46.0
    phase = (int.from_bytes(digest[2:4], "big") / 65535.0) * 2.0 * math.pi
    bass_weight = 0.72 + (digest[4] / 255.0) * 0.48
    spectral_tilt = 0.75 + (digest[5] / 255.0) * 0.50

    beat_hz = bpm / 60.0
    t = max(0.0, float(position_sec))

    kick = (0.5 + 0.5 * math.sin(2.0 * math.pi * beat_hz * t + phase)) ** 2.4
    snare = (0.5 + 0.5 * math.sin(math.pi * beat_hz * t + phase + 1.1)) ** 2.0
    hat = (0.5 + 0.5 * math.sin(4.0 * math.pi * beat_hz * t + phase * 0.5)) ** 1.6

    bands: list[float] = []
    for i in range(NUM_BANDS):
        norm = i / 15.0
        b_phase = (digest[6 + i] / 255.0) * 2.0 * math.pi
        b_rate = 0.45 + (digest[22 + (i % 10)] / 255.0) * 1.15
        wave1 = 0.5 + 0.5 * math.sin(
            2.0 * math.pi * (beat_hz * 0.5 * b_rate) * t + b_phase + i * 0.37
        )
        wave2 = 0.5 + 0.5 * math.cos(
            2.0 * math.pi * (beat_hz * 0.25 * (1.5 - norm * 0.6)) * t - b_phase * 0.7
        )
        base = 0.18 + 0.42 * wave1 + 0.22 * wave2
        if i < 4:
            val = base * bass_weight * 0.85 + kick * 0.42 * bass_weight
        elif i < 11:
            val = base * (0.85 + 0.2 * math.sin(norm * math.pi)) + snare * 0.28
        else:
            val = base * spectral_tilt * 0.85 + hat * 0.30 * spectral_tilt

        if player_state == PlayerState.BUFFERING:
            val *= 0.45

        bands.append(round(max(0.04, min(1.0, val)), 4))
    return bands


def _build_log_band_edges(fft_size: int, num_bands: int = NUM_BANDS) -> list[tuple[int, int]]:
    """Return `num_bands` contiguous non-empty (lo, hi) FFT bin slices over 1..N//2."""
    max_bin = fft_size // 2
    edges = [1]
    for i in range(1, num_bands):
        raw = int(round(max_bin ** (i / float(num_bands))))
        min_allowed = edges[-1] + 1
        max_allowed = max_bin - (num_bands - i)
        if raw < min_allowed:
            raw = min_allowed
        elif raw > max_allowed:
            raw = max_allowed
        edges.append(raw)
    edges.append(max_bin)
    return [(edges[i], edges[i + 1]) for i in range(num_bands)]


def compute_fft_from_pcm(
    pcm_bytes: bytes,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    fps: int = DEFAULT_FPS,
    fft_size: int = DEFAULT_FFT_SIZE,
) -> np.ndarray:
    """Compute vectorized 16-band log FFT with pink-noise EQ tilt and AGC from mono s16le PCM."""
    usable_len = len(pcm_bytes) - (len(pcm_bytes) % 2)
    if usable_len <= 0:
        return np.zeros((0, NUM_BANDS), dtype=np.float32)

    samples = np.frombuffer(pcm_bytes[:usable_len], dtype="<i2").astype(np.float32) / 32768.0
    if samples.size == 0:
        return np.zeros((0, NUM_BANDS), dtype=np.float32)

    if samples.size < fft_size:
        samples = np.pad(samples, (0, fft_size - samples.size))

    hop = max(1, int(sample_rate) // max(1, int(fps)))
    num_frames = 1 + (samples.size - fft_size) // hop
    frames = np.lib.stride_tricks.as_strided(
        samples,
        shape=(num_frames, fft_size),
        strides=(hop * samples.strides[0], samples.strides[0]),
    )

    frames = frames - frames.mean(axis=1, keepdims=True)
    window = np.hanning(fft_size).astype(np.float32)
    windowed = frames * window
    spec = np.abs(np.fft.rfft(windowed, axis=1)).astype(np.float32) * (4.0 / float(fft_size))

    edges = _build_log_band_edges(fft_size, NUM_BANDS)
    raw_bands = np.zeros((num_frames, NUM_BANDS), dtype=np.float32)
    for b_idx, (lo, hi) in enumerate(edges):
        rms = np.sqrt(np.mean(spec[:, lo:hi] ** 2, axis=1))
        gain = 1.0 + 2.0 * ((b_idx / 15.0) ** 1.15)
        floor = 0.016 if b_idx < 2 else 0.008
        raw_bands[:, b_idx] = np.maximum(0.0, rms * gain - floor)

    dt = 1.0 / float(max(1, fps))
    agc_peak = 0.06
    agc_attack = min(1.0, dt * 8.0)
    agc_release = dt * 0.08
    attack = min(1.0, dt * 24.0)
    decay = min(1.0, dt * 8.5)

    out = np.zeros((num_frames, NUM_BANDS), dtype=np.float32)
    cur = np.zeros(NUM_BANDS, dtype=np.float32)

    for idx in range(num_frames):
        row = raw_bands[idx]
        frame_peak = float(np.max(row))
        if frame_peak > agc_peak:
            agc_peak += (frame_peak - agc_peak) * agc_attack
        else:
            agc_peak = max(0.06, agc_peak - agc_release)

        tgt = np.sqrt(np.clip(row / agc_peak, 0.0, 1.0))
        cur = cur + (tgt - cur) * np.where(tgt > cur, attack, decay)
        out[idx] = np.clip(cur, 0.0, 1.0)

    return out


@dataclass(frozen=True)
class PrecomputedTrackFFT:
    """Pre-computed 30 FPS 16-band FFT frames for a single track."""

    track_key: str
    fps: int
    frames: np.ndarray

    def sample_at(self, position_sec: float) -> list[float]:
        n = int(self.frames.shape[0])
        if n <= 0:
            return [0.0] * NUM_BANDS
        idx = int(round(max(0.0, float(position_sec)) * self.fps))
        idx = max(0, min(n - 1, idx))
        row = self.frames[idx]
        return [max(0.0, min(1.0, float(v))) for v in row]


class RemoteAudioSyncManager:
    """Manages background yt-dlp/ffmpeg FFT pre-computation with LRU cache and procedural fallback."""

    def __init__(
        self,
        enabled: bool = True,
        max_cache_entries: int = 24,
        failure_cooldown_sec: float = 120.0,
        latency_offset_sec: float = 0.15,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        fps: int = DEFAULT_FPS,
        fft_size: int = DEFAULT_FFT_SIZE,
        max_duration_sec: int = 900,
        cookies_path: str | Path | None = None,
        fetcher: Callable[[str | None, str, str], bytes | None] | None = None,
    ) -> None:
        self.enabled = enabled
        self.max_cache_entries = max(1, int(max_cache_entries))
        self.failure_cooldown_sec = float(failure_cooldown_sec)
        self.latency_offset_sec = float(latency_offset_sec)
        self.sample_rate = int(sample_rate)
        self.fps = int(fps)
        self.fft_size = int(fft_size)
        self.max_duration_sec = int(max_duration_sec)
        self._cookies_path = Path(cookies_path) if cookies_path else None
        self._fetcher = fetcher or self._default_fetch_pcm

        self._lock = threading.Lock()
        self._cache: OrderedDict[str, PrecomputedTrackFFT] = OrderedDict()
        self._in_flight: set[str] = set()
        self._failed_until: dict[str, float] = {}

    def _resolve_cookies_path(self) -> str | None:
        candidates: list[Path] = []
        if self._cookies_path is not None:
            candidates.append(self._cookies_path)
        env_path = os.environ.get("YTM_VIZ_COOKIES_PATH", "").strip()
        if env_path:
            candidates.append(Path(env_path).expanduser())
        candidates.append(Path("/config/cookies.txt"))

        for cand in candidates:
            if cand.is_file():
                return str(cand)
        return None

    def _default_fetch_pcm(
        self, content_id: str | None, title: str, artist: str
    ) -> bytes | None:
        if not shutil.which("yt-dlp") or not shutil.which("ffmpeg"):
            logger.debug("yt-dlp or ffmpeg not found on PATH; using procedural fallback")
            return None

        vid = extract_youtube_video_id(content_id)
        if vid:
            target = f"https://music.youtube.com/watch?v={vid}"
        else:
            query = " - ".join(p for p in (artist.strip(), title.strip()) if p)
            if not query:
                return None
            target = f"ytsearch1:{query} Topic"

        yt_cmd = [
            "yt-dlp",
            "--no-playlist",
            "--no-warnings",
            "-f",
            "bestaudio[acodec=opus]/bestaudio/best",
            "-g",
        ]
        cookies = self._resolve_cookies_path()
        if cookies:
            yt_cmd.extend(["--cookies", cookies])
        yt_cmd.append(target)

        try:
            yt_proc = subprocess.run(
                yt_cmd,
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
        except Exception as exc:
            logger.debug("yt-dlp failed for %s: %s", target, exc)
            return None

        if yt_proc.returncode != 0:
            return None
        stream_url = next(
            (line.strip() for line in yt_proc.stdout.splitlines() if line.strip()), ""
        )
        if not stream_url:
            return None

        ff_cmd = [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-i",
            stream_url,
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(self.sample_rate),
            "-f",
            "s16le",
            "-t",
            str(self.max_duration_sec),
            "pipe:1",
        ]
        try:
            ff_proc = subprocess.run(
                ff_cmd,
                capture_output=True,
                timeout=60,
                check=False,
            )
        except Exception as exc:
            logger.debug("ffmpeg decode failed for %s: %s", target, exc)
            return None

        if ff_proc.returncode != 0 or not ff_proc.stdout:
            return None
        return ff_proc.stdout

    def _worker(
        self, track_key: str, content_id: str | None, title: str, artist: str
    ) -> None:
        try:
            pcm = self._fetcher(content_id, title, artist)
            if pcm:
                frames = compute_fft_from_pcm(
                    pcm,
                    sample_rate=self.sample_rate,
                    fps=self.fps,
                    fft_size=self.fft_size,
                )
                if frames.shape[0] > 0:
                    entry = PrecomputedTrackFFT(
                        track_key=track_key,
                        fps=self.fps,
                        frames=frames,
                    )
                    with self._lock:
                        self._cache[track_key] = entry
                        self._cache.move_to_end(track_key)
                        while len(self._cache) > self.max_cache_entries:
                            self._cache.popitem(last=False)
                        self._failed_until.pop(track_key, None)
                    return

            with self._lock:
                self._failed_until[track_key] = (
                    time.monotonic() + self.failure_cooldown_sec
                )
        except Exception as exc:
            logger.debug("RemoteAudioSyncManager worker error for %s: %s", track_key, exc)
            with self._lock:
                self._failed_until[track_key] = (
                    time.monotonic() + self.failure_cooldown_sec
                )
        finally:
            with self._lock:
                self._in_flight.discard(track_key)

    def get_bands(
        self,
        active: bool,
        player_state: PlayerState,
        content_id: str | None,
        title: str,
        artist: str,
        position_sec: float | None,
        t_sec: float = 0.0,
        allow_precompute: bool = True,
    ) -> tuple[list[float], bool]:
        """Return `(16_bands, is_real_fft)` for the active track at `position_sec`."""
        if not active or player_state not in {PlayerState.PLAYING, PlayerState.BUFFERING}:
            return ([0.0] * NUM_BANDS, False)

        vid = extract_youtube_video_id(content_id)
        if vid:
            track_key = f"yt:{vid}"
        else:
            track_key = f"meta:{artist.strip().lower()}|{title.strip().lower()}"

        pos = float(position_sec) if position_sec is not None else max(0.0, float(t_sec))

        should_spawn = False
        with self._lock:
            cached = self._cache.get(track_key)
            if cached is not None:
                self._cache.move_to_end(track_key)
                return (cached.sample_at(pos + self.latency_offset_sec), True)

            if (
                self.enabled
                and allow_precompute
                and track_key not in self._in_flight
                and time.monotonic() >= self._failed_until.get(track_key, 0.0)
            ):
                self._in_flight.add(track_key)
                should_spawn = True

        if should_spawn:
            thread = threading.Thread(
                target=self._worker,
                args=(track_key, content_id, title, artist),
                daemon=True,
                name=f"audio-sync-{track_key[:16]}",
            )
            thread.start()

        return (generate_procedural_bands(track_key, title, artist, pos, player_state), False)

    def get_band_sequence(
        self,
        active: bool,
        player_state: PlayerState,
        content_id: str | None,
        title: str,
        artist: str,
        position_sec: float | None,
        t_sec: float = 0.0,
        allow_precompute: bool = True,
        num_frames: int = 18,
        fps: int = 30,
    ) -> tuple[list[list[float]], bool]:
        """Return `(num_frames_x_16_bands, is_real_fft)` spaced by `1/fps` from `position_sec`."""
        n_frames = max(1, int(num_frames))
        step_sec = 1.0 / max(1, int(fps))
        if not active or player_state not in {PlayerState.PLAYING, PlayerState.BUFFERING}:
            return ([[0.0] * NUM_BANDS for _ in range(n_frames)], False)

        vid = extract_youtube_video_id(content_id)
        if vid:
            track_key = f"yt:{vid}"
        else:
            track_key = f"meta:{artist.strip().lower()}|{title.strip().lower()}"

        pos = float(position_sec) if position_sec is not None else max(0.0, float(t_sec))

        should_spawn = False
        with self._lock:
            cached = self._cache.get(track_key)
            if cached is not None:
                self._cache.move_to_end(track_key)
                base_pos = pos + self.latency_offset_sec
                seq = [cached.sample_at(base_pos + i * step_sec) for i in range(n_frames)]
                return (seq, True)

            if (
                self.enabled
                and allow_precompute
                and track_key not in self._in_flight
                and time.monotonic() >= self._failed_until.get(track_key, 0.0)
            ):
                self._in_flight.add(track_key)
                should_spawn = True

        if should_spawn:
            thread = threading.Thread(
                target=self._worker,
                args=(track_key, content_id, title, artist),
                daemon=True,
                name=f"audio-sync-{track_key[:16]}",
            )
            thread.start()

        seq = [
            generate_procedural_bands(track_key, title, artist, pos + i * step_sec, player_state)
            for i in range(n_frames)
        ]
        return (seq, False)
