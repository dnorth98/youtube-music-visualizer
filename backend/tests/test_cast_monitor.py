"""Unit tests for Google Nest Cast speaker selection and NowPlaying construction."""

from types import SimpleNamespace
from uuid import uuid4

from ytm_visualizer.cast_monitor import (
    CastMonitor,
    build_now_playing,
    get_active_speakers,
    is_youtube_music_app,
    select_active_speaker,
)
from ytm_visualizer.models import PlayerState, SourceMode, SpeakerInfo


def _make_speaker(
    sid: str,
    name: str,
    *,
    is_group: bool = False,
    is_ytm: bool = True,
    state: PlayerState = PlayerState.PLAYING,
    title: str | None = "Song A",
    artist: str | None = "Artist A",
    content_id: str | None = "track-1",
    pos: float | None = 10.0,
    dur: float | None = 100.0,
    updated_at: float | None = 1000.0,
) -> SpeakerInfo:
    return SpeakerInfo(
        id=sid,
        name=name,
        model="Google Cast Group" if is_group else "Nest Audio",
        cast_type="group" if is_group else "audio",
        is_group=is_group,
        app_id="2DB7CC49" if is_ytm else "CC1AD845",
        app_name="YouTube Music" if is_ytm else "Spotify",
        is_youtube_music=is_ytm,
        player_state=state,
        title=title,
        artist=artist,
        content_id=content_id,
        position_sec=pos,
        duration_sec=dur,
        position_updated_at=updated_at,
    )


def test_is_youtube_music_app():
    assert is_youtube_music_app("2DB7CC49", None) is True
    assert is_youtube_music_app("233637de", None) is True
    assert is_youtube_music_app(None, "YouTube Music") is True
    assert is_youtube_music_app("CC1AD845", "Spotify") is False
    assert is_youtube_music_app(None, None) is False


def test_select_active_speaker_prefers_playing_and_groups():
    paused_speaker = _make_speaker("sp-1", "Bedroom", state=PlayerState.PAUSED)
    playing_single = _make_speaker("sp-2", "Kitchen", state=PlayerState.PLAYING)
    playing_group = _make_speaker("grp-1", "Whole Home", is_group=True, state=PlayerState.PLAYING)

    # Playing beats paused; group beats individual speaker on tie
    chosen = select_active_speaker([paused_speaker, playing_single, playing_group])
    assert chosen is not None
    assert chosen.id == "grp-1"

    # Explicit speaker pinning overrides auto ranking
    pinned = select_active_speaker(
        [paused_speaker, playing_single, playing_group],
        selected_speaker_id="sp-1",
    )
    assert pinned is not None
    assert pinned.id == "sp-1"


def test_select_active_speaker_respects_youtube_music_only_filter():
    spotify = _make_speaker("sp-spot", "Living Room", is_ytm=False, state=PlayerState.PLAYING)
    assert select_active_speaker([spotify], youtube_music_only=True) is None

    chosen_all = select_active_speaker([spotify], youtube_music_only=False)
    assert chosen_all is not None
    assert chosen_all.id == "sp-spot"


def test_build_now_playing_interpolates_and_clamps_position_and_active_speakers():
    group = _make_speaker(
        "grp-1",
        "Whole Home",
        is_group=True,
        pos=95.0,
        dur=100.0,
        updated_at=1000.0,
    )
    kitchen = _make_speaker(
        "sp-2",
        "Kitchen",
        is_group=False,
        pos=95.0,
        dur=100.0,
        updated_at=1000.0,
    )
    idle_other = _make_speaker(
        "sp-3",
        "Office",
        state=PlayerState.IDLE,
        title=None,
        artist=None,
        content_id=None,
        is_ytm=False,
    )

    np = build_now_playing(
        speakers=[kitchen, group, idle_other],
        source=SourceMode.CAST,
        now_ts=1003.0,
    )
    assert np.active is True
    assert np.speaker_id == "grp-1"
    assert np.is_group is True
    assert np.position_sec == 98.0
    assert set(np.active_speakers) == {"Whole Home", "Kitchen"}

    # Clamps at duration
    np_clamped = build_now_playing(
        speakers=[kitchen, group],
        source=SourceMode.CAST,
        now_ts=1025.0,
    )
    assert np_clamped.position_sec == 100.0


def test_get_active_speakers_skips_idle_and_sorts_deterministically():
    idle = _make_speaker("sp-idle", "Bedroom", state=PlayerState.IDLE, title=None, is_ytm=False)
    paused = _make_speaker("sp-paused", "Study", state=PlayerState.PAUSED)
    playing_single = _make_speaker("sp-play", "Kitchen", state=PlayerState.PLAYING)
    playing_group = _make_speaker("grp-1", "Whole Home", is_group=True, state=PlayerState.PLAYING)
    other_app = _make_speaker("sp-spot", "Living", is_ytm=False, state=PlayerState.PLAYING)

    active_ytm = get_active_speakers(
        [idle, paused, playing_single, playing_group, other_app],
        youtube_music_only=True,
    )
    assert [s.id for s in active_ytm] == ["grp-1", "sp-play", "sp-paused"]

    active_all = get_active_speakers(
        [idle, paused, playing_single, playing_group, other_app],
        youtube_music_only=False,
    )
    assert [s.id for s in active_all] == ["grp-1", "sp-play", "sp-spot", "sp-paused"]


def test_pinned_speaker_stays_idle_and_never_jumps_to_other_playing_speaker():
    # Chosen speaker stopped (IDLE even with stale title still present) while another speaker plays
    stopped_pinned = _make_speaker(
        "sp-pinned",
        "Living Room",
        state=PlayerState.IDLE,
        title="Stale Track",
        artist="Old Artist",
    )
    other_playing = _make_speaker(
        "sp-other",
        "Kitchen",
        state=PlayerState.PLAYING,
        title="Live Track",
        artist="Live Artist",
    )

    np_stopped = build_now_playing(
        speakers=[stopped_pinned, other_playing],
        selected_speaker_id="sp-pinned",
        source=SourceMode.CAST,
    )
    assert np_stopped.active is False
    assert np_stopped.speaker_id == "sp-pinned"

    # Chosen speaker drops off the speakers list while another speaker plays -> still inactive
    assert select_active_speaker([other_playing], selected_speaker_id="sp-pinned") is None
    np_missing = build_now_playing(
        speakers=[other_playing],
        selected_speaker_id="sp-pinned",
        source=SourceMode.CAST,
    )
    assert np_missing.active is False
    assert np_missing.speaker_id is None


def test_pinned_speaker_stays_active_when_paused():
    paused_pinned = _make_speaker(
        "sp-pinned",
        "Living Room",
        state=PlayerState.PAUSED,
        title="Paused Track",
        artist="Artist",
    )
    np_paused = build_now_playing(
        speakers=[paused_pinned],
        selected_speaker_id="sp-pinned",
        source=SourceMode.CAST,
    )
    assert np_paused.active is True
    assert np_paused.player_state == PlayerState.PAUSED


def test_rescan_preserves_existing_playing_speakers_without_dropping_active_state(monkeypatch):
    import pychromecast.discovery as discovery

    uid = uuid4()
    sid = str(uid)
    playing = _make_speaker(sid, "Living Room", state=PlayerState.PLAYING, title="Midnight City")

    class _FakeBrowser:
        def __init__(self, listener, zconf):
            self.listener = listener
            self.zconf = zconf
            self.devices = {}
            self.started = False
            self.stopped = False

        def start_discovery(self):
            self.started = True

        def stop_discovery(self):
            self.stopped = True
            # Simulate a late remove event from the old browser during teardown
            if self.listener is not None and self.listener.remove_callback is not None:
                self.listener.remove_callback(uid, "_googlecast._tcp.local.", None)

    created: list[_FakeBrowser] = []

    def _fake_browser_factory(listener, zconf):
        b = _FakeBrowser(listener, zconf)
        created.append(b)
        return b

    monkeypatch.setattr(discovery, "CastBrowser", _fake_browser_factory)

    monitor = CastMonitor()
    monitor._running = True
    monitor._zconf = object()
    monitor._browser_gen = 1
    old_browser = _FakeBrowser(
        discovery.SimpleCastListener(
            remove_callback=lambda u, s, c: monitor._on_device_removed(u, s, c)
            if monitor._browser_gen == 1
            else None
        ),
        monitor._zconf,
    )
    monitor._browser = old_browser
    monitor._speakers[sid] = playing

    monitor.rescan()

    # Old browser stopped cleanly, new browser started, active speaker untouched!
    assert old_browser.stopped is True
    assert len(created) == 1
    assert created[0].started is True
    speakers = monitor.get_speakers()
    assert len(speakers) == 1
    assert speakers[0].id == sid
    np = build_now_playing(speakers, selected_speaker_id=sid, source=SourceMode.CAST)
    assert np.active is True
    assert np.title == "Midnight City"


def test_refresh_casts_worker_is_passive_and_never_launches_idle_devices():
    media_ns = "urn:x-cast:com.google.cast.media"

    def _make_fake_cast(app_id: str | None, namespaces: list[str]):
        rc_calls: list[str] = []
        mc_nocheck_calls: list[dict] = []

        rc = SimpleNamespace(
            app_id=app_id,
            update_status=lambda: rc_calls.append("GET_STATUS"),
        )

        def _forbid_update_status():
            raise AssertionError("must never call media_controller.update_status")

        mc = SimpleNamespace(
            namespace=media_ns,
            update_status=_forbid_update_status,
            send_message_nocheck=lambda msg: mc_nocheck_calls.append(msg),
        )
        sock = SimpleNamespace(receiver_controller=rc, app_namespaces=namespaces)
        cast = SimpleNamespace(socket_client=sock, media_controller=mc)
        return cast, rc_calls, mc_nocheck_calls

    idle_tv, tv_rc_calls, tv_mc_calls = _make_fake_cast(None, [])
    playing_sp, sp_rc_calls, sp_mc_calls = _make_fake_cast("2DB7CC49", [media_ns])

    CastMonitor._refresh_casts_worker([idle_tv, playing_sp])

    # Both devices receive a strictly read-only platform ReceiverController status query
    assert tv_rc_calls == ["GET_STATUS"]
    assert sp_rc_calls == ["GET_STATUS"]
    # Idle TV / display has no media app open -> ZERO media messages sent (no launch!)
    assert tv_mc_calls == []
    # Active media speaker uses send_message_nocheck directly without launching anything
    assert sp_mc_calls == [{"type": "GET_STATUS"}]
