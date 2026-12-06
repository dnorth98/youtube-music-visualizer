"""Google Nest / Cast discovery, YouTube Music session matching, and state tracking."""

from __future__ import annotations

import logging
import threading
import time
from typing import Any
from uuid import UUID

from .models import ColorPalette, NowPlaying, PlayerState, SourceMode, SpeakerInfo

logger = logging.getLogger(__name__)

YOUTUBE_MUSIC_APP_IDS: frozenset[str] = frozenset({"2DB7CC49", "233637DE"})

_STATE_PRIORITY: dict[PlayerState, int] = {
    PlayerState.PLAYING: 3,
    PlayerState.BUFFERING: 2,
    PlayerState.PAUSED: 1,
    PlayerState.IDLE: 0,
    PlayerState.UNKNOWN: 0,
}


def is_youtube_music_app(app_id: str | None, app_name: str | None) -> bool:
    """Return True when Cast app metadata corresponds to YouTube Music."""
    if app_id and app_id.strip().upper() in YOUTUBE_MUSIC_APP_IDS:
        return True
    if app_name and "youtube music" in app_name.strip().lower():
        return True
    return False


def _normalize_player_state(raw_state: str | None) -> PlayerState:
    if not raw_state:
        return PlayerState.IDLE
    upper = raw_state.strip().upper()
    try:
        return PlayerState(upper)
    except ValueError:
        return PlayerState.UNKNOWN


def _has_active_session(speaker: SpeakerInfo) -> bool:
    return speaker.player_state in {
        PlayerState.PLAYING,
        PlayerState.BUFFERING,
        PlayerState.PAUSED,
    } or bool(speaker.title)


def get_active_speakers(
    speakers: list[SpeakerInfo],
    youtube_music_only: bool = True,
) -> list[SpeakerInfo]:
    """Return active (PLAYING/BUFFERING/PAUSED) speakers sorted deterministically for cycling."""
    active: list[SpeakerInfo] = []
    for speaker in speakers:
        if youtube_music_only and not speaker.is_youtube_music:
            continue
        if speaker.player_state in {
            PlayerState.PLAYING,
            PlayerState.BUFFERING,
            PlayerState.PAUSED,
        }:
            active.append(speaker)

    active.sort(
        key=lambda s: (
            -_STATE_PRIORITY.get(s.player_state, 0),
            not s.is_group,
            s.name.lower(),
        )
    )
    return active


def select_active_speaker(
    speakers: list[SpeakerInfo],
    selected_speaker_id: str | None = None,
    youtube_music_only: bool = True,
) -> SpeakerInfo | None:
    """Choose the best Google Nest speaker or group to display."""
    if selected_speaker_id:
        for speaker in speakers:
            if speaker.id == selected_speaker_id:
                return speaker
        # Never jump to another speaker when a specific speaker was chosen
        return None

    candidates: list[SpeakerInfo] = []
    for speaker in speakers:
        if youtube_music_only:
            if not speaker.is_youtube_music:
                continue
        else:
            if not _has_active_session(speaker):
                continue
        if _STATE_PRIORITY.get(speaker.player_state, 0) > 0:
            candidates.append(speaker)

    if not candidates:
        return None

    def sort_key(s: SpeakerInfo) -> tuple[int, int, float, str]:
        prio = _STATE_PRIORITY.get(s.player_state, 0)
        group_pref = 1 if s.is_group else 0
        updated = s.position_updated_at or 0.0
        # Invert name ordering only as deterministic tie-breaker
        return (prio, group_pref, updated, s.name.lower())

    # Sort descending by (prio, group_pref, updated), ascending by name on full tie
    candidates.sort(key=lambda s: (-sort_key(s)[0], -sort_key(s)[1], -sort_key(s)[2], sort_key(s)[3]))
    return candidates[0]


def _same_track(a: SpeakerInfo, b: SpeakerInfo) -> bool:
    if a.content_id and b.content_id and a.content_id == b.content_id:
        return True
    if a.title and b.title:
        return a.title == b.title and (a.artist or "") == (b.artist or "")
    return False


def build_now_playing(
    speakers: list[SpeakerInfo],
    selected_speaker_id: str | None = None,
    youtube_music_only: bool = True,
    palette: ColorPalette | None = None,
    source: SourceMode = SourceMode.CAST,
    now_ts: float | None = None,
) -> NowPlaying:
    """Convert current speaker list into unified NowPlaying state with interpolated position."""
    ts = now_ts if now_ts is not None else time.time()
    chosen = select_active_speaker(
        speakers=speakers,
        selected_speaker_id=selected_speaker_id,
        youtube_music_only=youtube_music_only,
    )
    resolved_palette = palette or ColorPalette()

    if chosen is None:
        return NowPlaying(
            active=False,
            palette=resolved_palette,
            source=source,
            updated_at=ts,
        )

    is_active = chosen.player_state in {
        PlayerState.PLAYING,
        PlayerState.BUFFERING,
        PlayerState.PAUSED,
    } and (not youtube_music_only or chosen.is_youtube_music or selected_speaker_id == chosen.id)

    if chosen.player_state in {PlayerState.IDLE, PlayerState.UNKNOWN}:
        return NowPlaying(
            active=False,
            speaker_id=chosen.id,
            speaker_name=chosen.name,
            speaker_model=chosen.model,
            is_group=chosen.is_group,
            app_name=chosen.app_name,
            is_youtube_music=chosen.is_youtube_music,
            player_state=chosen.player_state,
            palette=resolved_palette,
            source=source,
            updated_at=ts,
        )

    pos = chosen.position_sec
    if (
        chosen.player_state == PlayerState.PLAYING
        and pos is not None
        and chosen.position_updated_at is not None
    ):
        pos = max(0.0, pos + max(0.0, ts - chosen.position_updated_at))
        if chosen.duration_sec is not None and chosen.duration_sec > 0:
            pos = min(pos, chosen.duration_sec)

    active_speakers = [
        s.name
        for s in speakers
        if s.player_state in {PlayerState.PLAYING, PlayerState.BUFFERING, PlayerState.PAUSED}
        and _same_track(s, chosen)
    ]
    if not active_speakers:
        active_speakers = [chosen.name]

    return NowPlaying(
        active=bool(is_active),
        speaker_id=chosen.id,
        speaker_name=chosen.name,
        speaker_model=chosen.model,
        is_group=chosen.is_group,
        active_speakers=active_speakers,
        app_name=chosen.app_name,
        is_youtube_music=chosen.is_youtube_music,
        player_state=chosen.player_state,
        title=chosen.title or "",
        artist=chosen.artist or "",
        album=chosen.album or "",
        artwork_url=chosen.artwork_url,
        content_id=chosen.content_id,
        duration_sec=chosen.duration_sec,
        position_sec=pos,
        palette=resolved_palette,
        source=source,
        updated_at=ts,
    )


class _CastListenerBundle:
    """Per-Chromecast listener forwarding Cast, Media, and Connection events to CastMonitor."""

    def __init__(self, monitor: CastMonitor, speaker_id: str, cast: Any) -> None:
        self._monitor = monitor
        self._speaker_id = speaker_id
        self._cast = cast

    def new_cast_status(self, status: Any) -> None:
        self._monitor._on_cast_status(self._speaker_id, self._cast, status)

    def new_media_status(self, status: Any) -> None:
        self._monitor._on_media_status(self._speaker_id, self._cast, status)

    def load_media_failed(self, queue_item_id: int, error_code: int) -> None:
        logger.debug("Cast media load failed on %s: %s (%s)", self._speaker_id, queue_item_id, error_code)

    def new_connection_status(self, status: Any) -> None:
        self._monitor._on_connection_status(self._speaker_id, self._cast, status)


class CastMonitor:
    """Background mDNS discovery and live listener for Google Cast / Nest speakers."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._speakers: dict[str, SpeakerInfo] = {}
        self._casts: dict[str, Any] = {}
        self._connecting: set[str] = set()
        self._zconf: Any = None
        self._browser: Any = None
        self._browser_gen = 0
        self._running = False
        self._status_text = "stopped"
        self._last_error: str | None = None

    @property
    def status_text(self) -> str:
        with self._lock:
            return self._status_text

    @property
    def last_error(self) -> str | None:
        with self._lock:
            return self._last_error

    def get_speakers(self) -> list[SpeakerInfo]:
        with self._lock:
            speakers = [s.model_copy(deep=True) for s in self._speakers.values()]
        speakers.sort(key=lambda s: (not s.is_group, s.name.lower()))
        return speakers

    def _create_browser(self, zconf: Any, gen: int) -> Any:
        from pychromecast.discovery import CastBrowser, SimpleCastListener

        def on_add(uuid: UUID, service: str) -> None:
            with self._lock:
                if gen != self._browser_gen:
                    return
            self._on_device_added(uuid, service)

        def on_update(uuid: UUID, service: str) -> None:
            with self._lock:
                if gen != self._browser_gen:
                    return
            self._on_device_updated(uuid, service)

        def on_remove(uuid: UUID, service: str, cast_info: Any) -> None:
            with self._lock:
                if gen != self._browser_gen:
                    return
            self._on_device_removed(uuid, service, cast_info)

        listener = SimpleCastListener(
            add_callback=on_add,
            remove_callback=on_remove,
            update_callback=on_update,
        )
        return CastBrowser(listener, zconf)

    def start(self) -> None:
        with self._lock:
            if self._running:
                return
            self._running = True
            self._browser_gen += 1
            gen = self._browser_gen
            self._status_text = "starting"
            self._last_error = None

        try:
            from zeroconf import Zeroconf

            zconf = Zeroconf()
            browser = self._create_browser(zconf, gen)
            browser.start_discovery()

            with self._lock:
                if not self._running or gen != self._browser_gen:
                    browser.stop_discovery()
                    zconf.close()
                    return
                self._zconf = zconf
                self._browser = browser
                self._status_text = "scanning"
        except Exception as exc:
            logger.warning("Cast discovery failed to start: %s", exc)
            with self._lock:
                self._running = False
                self._status_text = "error"
                self._last_error = str(exc)

    def stop(self) -> None:
        with self._lock:
            self._running = False
            self._browser_gen += 1
            browser = self._browser
            zconf = self._zconf
            casts = list(self._casts.values())
            self._browser = None
            self._zconf = None
            self._casts.clear()
            self._connecting.clear()
            self._status_text = "stopped"

        if browser is not None:
            try:
                browser.stop_discovery()
            except Exception:
                pass
        for cast in casts:
            try:
                cast.disconnect(timeout=2.0)
            except Exception:
                pass
        if zconf is not None:
            try:
                zconf.close()
            except Exception:
                pass

    @staticmethod
    def _refresh_casts_worker(casts: list[Any]) -> None:
        """Passively refresh receiver & active-media status without EVER launching apps."""
        for cast in casts:
            try:
                sock = getattr(cast, "socket_client", None)
                if sock is None:
                    continue
                rc = getattr(sock, "receiver_controller", None)
                if rc is not None and hasattr(rc, "update_status"):
                    rc.update_status()

                # Only poll media status when a running app already exposes the media
                # namespace, and use send_message_nocheck so pychromecast NEVER launches
                # the Default Media Receiver (CC1AD845) on idle speakers, displays, or TVs.
                mc = getattr(cast, "media_controller", None)
                app_namespaces = getattr(sock, "app_namespaces", None) or ()
                mc_ns = getattr(mc, "namespace", None)
                if (
                    mc is not None
                    and mc_ns
                    and mc_ns in app_namespaces
                    and getattr(rc, "app_id", None)
                    and hasattr(mc, "send_message_nocheck")
                ):
                    mc.send_message_nocheck({"type": "GET_STATUS"})
            except Exception:
                pass

    def rescan(self) -> None:
        """Refresh mDNS Cast discovery without dropping active speakers or playback state."""
        with self._lock:
            if not self._running or self._zconf is None:
                need_start = True
            else:
                need_start = False
                zconf = self._zconf
                old_browser = self._browser
                self._browser_gen += 1
                gen = self._browser_gen
                casts = list(self._casts.values())

        if need_start:
            self.start()
            return

        try:
            new_browser = self._create_browser(zconf, gen)
            new_browser.start_discovery()
        except Exception as exc:
            logger.warning("Cast rescan failed: %s", exc)
            with self._lock:
                self._last_error = str(exc)
            return

        with self._lock:
            if not self._running or gen != self._browser_gen:
                try:
                    new_browser.stop_discovery()
                except Exception:
                    pass
                return
            self._browser = new_browser
            self._last_error = None
            if not casts:
                self._status_text = "scanning"

        if old_browser is not None:
            try:
                old_browser.stop_discovery()
            except Exception:
                pass

        if casts:
            threading.Thread(
                target=self._refresh_casts_worker,
                args=(casts,),
                name="ytm-cast-refresh",
                daemon=True,
            ).start()

    @classmethod
    def scan_once(cls, timeout: float = 8.0) -> list[SpeakerInfo]:
        """Discover Cast / Nest speakers for `timeout` seconds and return snapshot."""
        monitor = cls()
        monitor.start()
        try:
            deadline = time.monotonic() + max(0.5, timeout)
            while time.monotonic() < deadline:
                time.sleep(0.25)
            return monitor.get_speakers()
        finally:
            monitor.stop()

    def _on_device_added(self, uuid: UUID, _service: str) -> None:
        self._handle_discovery_event(uuid)

    def _on_device_updated(self, uuid: UUID, _service: str) -> None:
        self._handle_discovery_event(uuid)

    def _on_device_removed(self, uuid: UUID, _service: str, _cast_info: Any) -> None:
        speaker_id = str(uuid)
        with self._lock:
            cast = self._casts.pop(speaker_id, None)
            self._speakers.pop(speaker_id, None)
            self._connecting.discard(speaker_id)
        if cast is not None:
            try:
                cast.disconnect(timeout=1.0)
            except Exception:
                pass

    def _handle_discovery_event(self, uuid: UUID) -> None:
        speaker_id = str(uuid)
        with self._lock:
            if not self._running or self._browser is None:
                return
            cast_info = self._browser.devices.get(uuid)
            if cast_info is None:
                return

            cast_type = str(cast_info.cast_type or "audio")
            model_name = cast_info.model_name or "Google Cast"
            friendly_name = cast_info.friendly_name or speaker_id
            is_group = cast_type.lower() == "group" or "group" in model_name.lower()

            existing = self._speakers.get(speaker_id)
            if existing is None:
                self._speakers[speaker_id] = SpeakerInfo(
                    id=speaker_id,
                    name=friendly_name,
                    model=model_name,
                    cast_type=cast_type,
                    is_group=is_group,
                )
            else:
                existing.name = friendly_name
                existing.model = model_name
                existing.cast_type = cast_type
                existing.is_group = is_group

            if speaker_id in self._casts or speaker_id in self._connecting:
                return
            self._connecting.add(speaker_id)
            zconf = self._zconf

        worker = threading.Thread(
            target=self._connect_device_worker,
            args=(speaker_id, cast_info, zconf),
            name=f"ytm-cast-{speaker_id[:8]}",
            daemon=True,
        )
        worker.start()

    def _connect_device_worker(self, speaker_id: str, cast_info: Any, zconf: Any) -> None:
        cast = None
        try:
            import pychromecast

            cast = pychromecast.get_chromecast_from_cast_info(cast_info, zconf, timeout=10.0)
            bundle = _CastListenerBundle(self, speaker_id, cast)
            cast.socket_client.receiver_controller.register_status_listener(bundle)
            cast.media_controller.register_status_listener(bundle)
            cast.socket_client.register_connection_listener(bundle)

            cast.wait(timeout=10.0)

            with self._lock:
                if not self._running:
                    cast.disconnect(timeout=1.0)
                    return
                self._casts[speaker_id] = cast
                self._status_text = "connected"

            self._sync_speaker_from_cast(speaker_id, cast)
        except Exception as exc:
            logger.debug("Failed to connect to Cast device %s: %s", speaker_id, exc)
            if cast is not None:
                try:
                    cast.disconnect(timeout=1.0)
                except Exception:
                    pass
        finally:
            with self._lock:
                self._connecting.discard(speaker_id)

    def _sync_speaker_from_cast(self, speaker_id: str, cast: Any) -> None:
        cast_status = getattr(cast, "status", None)
        media_status = getattr(getattr(cast, "media_controller", None), "status", None)
        if cast_status is not None:
            self._on_cast_status(speaker_id, cast, cast_status)
        if media_status is not None:
            self._on_media_status(speaker_id, cast, media_status)
        with self._lock:
            speaker = self._speakers.get(speaker_id)
            if speaker is not None:
                speaker.connected = True

    def _on_connection_status(self, speaker_id: str, _cast: Any, status: Any) -> None:
        conn_state = str(getattr(status, "status", "") or "").upper()
        with self._lock:
            speaker = self._speakers.get(speaker_id)
            if speaker is not None:
                speaker.connected = conn_state == "CONNECTED"

    def _on_cast_status(self, speaker_id: str, _cast: Any, status: Any) -> None:
        app_id = getattr(status, "app_id", None)
        app_name = getattr(status, "display_name", None)
        vol = getattr(status, "volume_level", None)
        muted = getattr(status, "volume_muted", None)

        with self._lock:
            speaker = self._speakers.get(speaker_id)
            if speaker is None:
                return
            speaker.app_id = app_id
            speaker.app_name = app_name
            speaker.is_youtube_music = is_youtube_music_app(app_id, app_name)
            if isinstance(vol, (int, float)):
                speaker.volume_level = max(0.0, min(1.0, float(vol)))
            if isinstance(muted, bool):
                speaker.volume_muted = muted
            if not app_id:
                speaker.player_state = PlayerState.IDLE
                speaker.title = None
                speaker.artist = None
                speaker.album = None
                speaker.artwork_url = None
                speaker.duration_sec = None
                speaker.position_sec = None
                speaker.position_updated_at = None
                speaker.content_id = None

    def _on_media_status(self, speaker_id: str, _cast: Any, status: Any) -> None:
        meta = getattr(status, "media_metadata", None) or {}
        title = getattr(status, "title", None) or meta.get("title")
        artist = getattr(status, "artist", None) or meta.get("artist") or meta.get("subtitle")
        album = getattr(status, "album_name", None) or meta.get("albumName")

        images = getattr(status, "images", None) or []
        artwork_url: str | None = None
        if images:
            first = images[0]
            artwork_url = getattr(first, "url", None) or (
                first.get("url") if isinstance(first, dict) else None
            )

        duration = getattr(status, "duration", None)
        pos = getattr(status, "adjusted_current_time", None)
        if pos is None:
            pos = getattr(status, "current_time", None)

        last_updated = getattr(status, "last_updated", None)
        updated_ts = time.time()
        if last_updated is not None and hasattr(last_updated, "timestamp"):
            try:
                updated_ts = float(last_updated.timestamp())
            except Exception:
                pass

        player_state = _normalize_player_state(getattr(status, "player_state", None))
        content_id = getattr(status, "content_id", None)

        with self._lock:
            speaker = self._speakers.get(speaker_id)
            if speaker is None:
                return
            speaker.player_state = player_state
            speaker.title = str(title) if title else None
            speaker.artist = str(artist) if artist else None
            speaker.album = str(album) if album else None
            speaker.artwork_url = str(artwork_url) if artwork_url else None
            speaker.duration_sec = float(duration) if isinstance(duration, (int, float)) else None
            speaker.position_sec = float(pos) if isinstance(pos, (int, float)) else None
            speaker.position_updated_at = updated_ts
            speaker.content_id = str(content_id) if content_id else None
