"""Unit tests for /config.json persistence, captive DNS, mDNS parser, and SyncClient."""

import struct

import sync_client
from sync_client import (
    DeviceState,
    SyncClient,
    _is_http_response_complete,
    decode_chunked_body,
    parse_http_response,
    parse_http_url,
)
from wifi_provision import (
    build_captive_dns_response,
    build_mdns_ptr_query,
    default_config,
    handle_setup_post,
    load_config,
    normalize_backend_url,
    parse_form_urlencoded,
    parse_mdns_response,
    render_setup_html,
    save_config,
    urldecode,
)


def _encode_dns_name(name):
    out = bytearray()
    for part in name.strip(".").split("."):
        raw = part.encode("utf-8")
        out.append(len(raw))
        out.extend(raw)
    out.append(0)
    return bytes(out)


def test_config_roundtrip_and_corrupt_recovery(tmp_path):
    cfg_file = tmp_path / "config.json"
    loaded_default = load_config(str(cfg_file))
    assert loaded_default["ssid"] == ""
    assert loaded_default["brightness"] == 0.95

    save_config(
        {
            "ssid": "HomeWiFi",
            "password": "secret",
            "backend_url": "http://192.168.1.50:8000/",
            "device_name": "Desk Matrix",
            "brightness": 0.65,
            "rotation": 90,
            "force_setup": False,
        },
        str(cfg_file),
    )
    reloaded = load_config(str(cfg_file))
    assert reloaded["ssid"] == "HomeWiFi"
    assert reloaded["backend_url"] == "http://192.168.1.50:8000"
    assert reloaded["rotation"] == 90

    cfg_file.write_text("{corrupt", encoding="utf-8")
    recovered = load_config(str(cfg_file))
    assert recovered["ssid"] == ""


def test_url_form_decoding_and_portal_html(tmp_path):
    assert urldecode("My+Home+Wi%2DFi%21") == "My Home Wi-Fi!"
    parsed = parse_form_urlencoded(b"ssid=Nest+Net&password=p%40ss%261&rotation=180")
    assert parsed == {"ssid": "Nest Net", "password": "p@ss&1", "rotation": "180"}

    # Plain string list compatibility + Option A Matrix Studio UI assertions
    html = render_setup_html(
        "YTM-Matrix-1A2B",
        {"ssid": "Net", "backend_url": "http://192.168.1.50:8000", "rotation": 90},
        networks=["Net", "Guest"],
    )
    assert len(html.encode("utf-8")) < 6144
    assert "YTM Matrix Setup" in html
    assert "AP: <b>YTM-Matrix-1A2B</b>" in html
    assert "Visualizer Server URL" in html
    assert "name='backend_url' type='text' required" in html
    assert "http://192.168.1.50:8000" in html
    assert "pi 5" not in html.lower()
    assert "mdns" not in html.lower()
    assert "data-s=\"Guest\"" in html
    assert "togPw(this)" in html
    assert "<details><summary>Display Options</summary>" in html
    assert "name='rotation' type='hidden' value='90'" in html
    assert "data-r=\"180\"" in html

    # Tuple (ssid, rssi) compatibility
    tuple_html = render_setup_html("YTM-Matrix-1A2B", {}, networks=[("HomeNet", "-52dBm")])
    assert "HomeNet" in tuple_html
    assert "-52dBm" in tuple_html

    # /save validation rejects blank backend_url or blank ssid and saves when both are provided
    cfg_file = tmp_path / "config.json"
    base_cfg = default_config()
    ok, status, err_html, saved = handle_setup_post(
        {"ssid": "HomeWiFi", "backend_url": ""},
        base_cfg,
        "YTM-Matrix-1A2B",
        config_path=str(cfg_file),
    )
    assert ok is False
    assert status == 400
    assert saved is None
    assert "Visualizer Server URL" in err_html
    assert not cfg_file.exists()

    ok2, status2, _, saved2 = handle_setup_post(
        {
            "ssid": "HomeWiFi",
            "password": "secret",
            "backend_url": "http://192.168.1.50:8000/",
            "device_name": "Living Room",
            "rotation": "270",
        },
        base_cfg,
        "YTM-Matrix-1A2B",
        config_path=str(cfg_file),
    )
    assert ok2 is True
    assert status2 == 200
    assert saved2["backend_url"] == "http://192.168.1.50:8000"
    assert saved2["rotation"] == 270
    assert load_config(str(cfg_file))["backend_url"] == "http://192.168.1.50:8000"


def test_captive_dns_response_points_to_ap_ip():
    query = (
        b"\x12\x34\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00"
        + _encode_dns_name("captive.apple.com")
        + b"\x00\x01\x00\x01"
    )
    resp = build_captive_dns_response(query, ip="192.168.4.1")
    assert resp is not None
    assert resp[0:2] == b"\x12\x34"
    assert resp[-4:] == bytes([192, 168, 4, 1])


def test_mdns_ptr_query_and_compressed_response_parsing():
    q = build_mdns_ptr_query("_ytm-viz._tcp.local.")
    assert b"_ytm-viz" in q

    svc = "_ytm-viz._tcp.local."
    host = "pi5.local."

    header = struct.pack(">HHHHHH", 0, 0x8400, 0, 1, 0, 2)
    svc_offset = 12
    ptr_rdata = _encode_dns_name("ytm-visualizer-8000")[:-1] + struct.pack(">H", 0xC000 | svc_offset)
    rr_ptr = _encode_dns_name(svc) + struct.pack(">HHIH", 12, 1, 120, len(ptr_rdata)) + ptr_rdata

    inst_offset = 12 + len(_encode_dns_name(svc)) + 10
    srv_rdata = struct.pack(">HHH", 0, 0, 8000) + _encode_dns_name(host)
    rr_srv = struct.pack(">H", 0xC000 | inst_offset) + struct.pack(">HHIH", 33, 1, 120, len(srv_rdata)) + srv_rdata

    rr_a = _encode_dns_name(host) + struct.pack(">HHIH", 1, 1, 120, 4) + bytes([192, 168, 1, 88])
    pkt = header + rr_ptr + rr_srv + rr_a

    assert parse_mdns_response(pkt, service=svc) == "http://192.168.1.88:8000"


def test_http_url_and_response_parsing():
    assert normalize_backend_url("192.168.1.50:8000/") == "http://192.168.1.50:8000"
    assert normalize_backend_url("  http://192.168.1.50:8000/ ") == "http://192.168.1.50:8000"
    assert normalize_backend_url("") == ""

    assert parse_http_url("http://192.168.1.50:8000/") == ("192.168.1.50", 8000, "")
    assert parse_http_url("http://pi5.local/sub") == ("pi5.local", 80, "/sub")

    assert _is_http_response_complete(b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nhel") is False
    assert _is_http_response_complete(b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nhello") is True
    assert _is_http_response_complete(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n5\r\nhello\r\n") is False
    assert _is_http_response_complete(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n5\r\nhello\r\n0\r\n\r\n") is True

    chunked = b"5\r\nhello\r\n6\r\n world\r\n0\r\n\r\n"
    assert decode_chunked_body(chunked) == b"hello world"

    raw_resp = (
        b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nContent-Type: application/json\r\n\r\n"
        + b'10\r\n{"active": true}\r\n0\r\n\r\n'
    )
    status, headers, body = parse_http_response(raw_resp)
    assert status == 200
    assert "chunked" in headers["transfer-encoding"]
    assert body == b'{"active": true}'


def test_device_state_updates_interpolation_and_synced_overlays():
    state = DeviceState()
    base_payload = {
        "active": True,
        "state": "PLAYING",
        "title": "Midnight City",
        "artist": "M83",
        "album": "Hurry Up",
        "speaker": "Whole Home",
        "is_group": True,
        "position_sec": 30.0,
        "duration_sec": 100.0,
        "display_mode": "VISUALIZER_ONLY",
        "color_theme": "CYBERPUNK",
        "pixel_art_scene": "GALAGA",
        "text_style": "SCROLL",
        "brightness": 0.65,
        "active_speaker_count": 2,
        "palette": [[1, 2, 3], [4, 5, 6], [7, 8, 9]],
    }
    state.apply_now_playing(base_payload, now_ms=1000)
    assert state.interpolated_position(now_ms=3500) == 32.5
    assert state.display_mode == "VISUALIZER_ONLY"
    assert state.brightness == 0.65
    assert state.remote_overlay is None
    assert state.remote_theme_osd is None
    assert state.remote_mode_osd is None

    # Synced theme overlay
    state.apply_now_playing(
        dict(
            base_payload,
            overlay={
                "active": True,
                "overlay_type": "theme",
                "theme": "FIRE",
                "duration_sec": 2.5,
                "remaining_sec": 2.0,
            },
        ),
        now_ms=4000,
    )
    assert state.remote_theme_osd is not None
    assert state.remote_theme_osd["kind"] == "theme"
    assert state.remote_theme_osd["theme"] == "FIRE"
    assert state.remote_mode_osd is None
    assert state.remote_overlay is None

    # Synced mode overlay
    state.apply_now_playing(
        dict(
            base_payload,
            overlay={
                "active": True,
                "overlay_type": "mode",
                "mode": "VISUALIZER_ONLY",
                "index": 1,
                "total": 3,
                "duration_sec": 2.5,
                "remaining_sec": 2.2,
            },
        ),
        now_ms=5000,
    )
    assert state.remote_mode_osd is not None
    assert state.remote_mode_osd["kind"] == "mode"
    assert state.remote_mode_osd["mode"] == "VISUALIZER_ONLY"
    assert state.remote_mode_osd["index"] == 1
    assert state.remote_mode_osd["total"] == 3
    assert state.remote_theme_osd is None
    assert state.remote_overlay is None

    # Synced speaker overlay
    state.apply_now_playing(
        dict(
            base_payload,
            overlay={
                "active": True,
                "overlay_type": "speaker",
                "speaker_name": "Living Room",
                "is_group": False,
                "index": 0,
                "total": 2,
                "duration_sec": 3.0,
                "remaining_sec": 2.8,
            },
        ),
        now_ms=6000,
    )
    assert state.remote_overlay is not None
    assert state.remote_overlay["speaker_name"] == "Living Room"
    assert state.remote_mode_osd is None
    assert state.remote_theme_osd is None

    # Button A snapshot updates state and returns overlay
    overlay = state.apply_button_snapshot(
        "a",
        {
            "settings": {"display_mode": "VISUALIZER", "color_theme": "NEON", "brightness": 0.35},
            "now_playing": {"active": True, "player_state": "PAUSED", "speaker_name": "Kitchen"},
            "overlay": {
                "active": True,
                "speaker_name": "Kitchen",
                "is_group": False,
                "index": 1,
                "total": 3,
                "duration_sec": 3.0,
                "remaining_sec": 2.9,
            },
        },
        now_ms=7000,
    )
    assert overlay is not None
    assert overlay["speaker_name"] == "Kitchen"
    assert state.state == "PAUSED"
    assert state.interpolated_position(now_ms=9000) == 30.0

    # Synced no_music overlay from /api/device/now-playing
    state.apply_now_playing(
        dict(
            base_payload,
            active=False,
            active_speaker_count=0,
            overlay={
                "active": True,
                "overlay_type": "no_music",
                "mode": "VISUALIZER",
                "index": 0,
                "total": 3,
                "duration_sec": 3.0,
                "remaining_sec": 2.7,
            },
        ),
        now_ms=10000,
    )
    assert state.remote_mode_osd is not None
    assert state.remote_mode_osd["kind"] == "no_music"
    assert state.remote_mode_osd["mode"] == "VISUALIZER"
    assert state.remote_mode_osd["duration_sec"] == 3.0
    assert state.remote_theme_osd is None
    assert state.remote_overlay is None

    # Button B snapshot returns no_music OSD dict when server emits no_music
    b_osd = state.apply_button_snapshot(
        "b",
        {
            "settings": {"display_mode": "VISUALIZER"},
            "now_playing": {"active": False, "player_state": "IDLE"},
            "overlay": {
                "active": True,
                "overlay_type": "no_music",
                "mode": "VISUALIZER",
                "index": 0,
                "total": 3,
                "duration_sec": 3.0,
                "remaining_sec": 3.0,
            },
        },
        now_ms=11000,
    )
    assert b_osd is not None
    assert b_osd["kind"] == "no_music"
    assert b_osd["duration_sec"] == 3.0


def _run_coro(coro):
    try:
        while True:
            coro.send(None)
    except StopIteration as done:
        return done.value


def test_sync_client_retries_transient_timeout(monkeypatch):
    from types import SimpleNamespace

    attempts = {"count": 0}

    class FakeSocket:
        def __init__(self, *args, **kwargs):
            self._sent = False

        def setblocking(self, flag):
            pass

        def connect(self, addr):
            attempts["count"] += 1
            if attempts["count"] == 1:
                raise OSError(110, "ETIMEDOUT")

        def send(self, data):
            self._sent = True
            return len(data)

        def recv(self, n):
            if self._sent:
                self._sent = False
                return b'HTTP/1.1 200 OK\r\nContent-Length: 12\r\n\r\n{"ok": true}'
            return b""

        def close(self):
            pass

    async def _noop_sleep(_):
        return None

    fake_socket_mod = SimpleNamespace(
        AF_INET=sync_client.socket.AF_INET,
        SOCK_STREAM=sync_client.socket.SOCK_STREAM,
        getaddrinfo=lambda h, p: [(None, None, None, None, ("192.168.1.50", 8000))],
        socket=FakeSocket,
    )
    fake_select_mod = SimpleNamespace(
        select=lambda r, w, x, t=0: (list(r), list(w), []),
    )
    monkeypatch.setattr(sync_client, "socket", fake_socket_mod)
    monkeypatch.setattr(sync_client, "select", fake_select_mod)
    monkeypatch.setattr(sync_client.asyncio, "sleep", _noop_sleep)

    client = SyncClient("http://192.168.1.50:8000", device_id="i75w-test")
    resp = _run_coro(client.send_button("a"))

    assert resp == {"ok": True}
    assert attempts["count"] == 2


def test_sync_client_reuses_keepalive_and_reconnects_on_stale_eof(monkeypatch):
    from types import SimpleNamespace

    stats = {"connects": 0, "closes": 0}
    stale_on_third = {"armed": False}

    class KeepAliveFakeSocket:
        def __init__(self, *args, **kwargs):
            self._req_count = 0
            self._pending = b""

        def setblocking(self, flag):
            pass

        def connect(self, addr):
            stats["connects"] += 1

        def send(self, data):
            assert b"Connection: keep-alive" in data
            self._req_count += 1
            if stale_on_third["armed"]:
                stale_on_third["armed"] = False
                self._pending = b""  # simulate server closing idle socket
            else:
                self._pending = b'HTTP/1.1 200 OK\r\nContent-Length: 12\r\n\r\n{"ok": true}'
            return len(data)

        def recv(self, n):
            out = self._pending
            self._pending = b""
            return out

        def close(self):
            stats["closes"] += 1

    async def _noop_sleep(_):
        return None

    fake_socket_mod = SimpleNamespace(
        AF_INET=sync_client.socket.AF_INET,
        SOCK_STREAM=sync_client.socket.SOCK_STREAM,
        getaddrinfo=lambda h, p: [(None, None, None, None, ("192.168.1.50", 8000))],
        socket=KeepAliveFakeSocket,
    )
    fake_select_mod = SimpleNamespace(
        select=lambda r, w, x, t=0: (list(r), list(w), []),
    )
    monkeypatch.setattr(sync_client, "socket", fake_socket_mod)
    monkeypatch.setattr(sync_client, "select", fake_select_mod)
    monkeypatch.setattr(sync_client.asyncio, "sleep", _noop_sleep)

    client = SyncClient("http://192.168.1.50:8000", device_id="i75w-test")
    assert _run_coro(client.fetch_now_playing()) == {"ok": True}
    assert _run_coro(client.send_button("a")) == {"ok": True}
    assert stats["connects"] == 1  # single persistent socket reused

    # Stale EOF on next request transparently closes and reconnects once
    stale_on_third["armed"] = True
    assert _run_coro(client.fetch_now_playing()) == {"ok": True}
    assert stats["connects"] == 2
    assert stats["closes"] == 1


def test_skip_fields_and_settings_snapshot_handling():
    state = DeviceState()
    state.display_mode = "VISUALIZER_ONLY"
    state.color_theme = "NEON"
    state.brightness = 0.65

    # Even without active mark_local_override, skip_fields prevents server poll from reverting mode
    state.apply_now_playing(
        {
            "active": False,
            "state": "IDLE",
            "title": "New Title",
            "display_mode": "PIXEL_ART",
            "color_theme": "RAINBOW",
            "brightness": 0.95,
            "active_speaker_count": 2,
        },
        now_ms=10000,
        skip_fields={"display_mode": "VISUALIZER_ONLY"},
    )
    assert state.display_mode == "VISUALIZER_ONLY"
    assert state.color_theme == "RAINBOW"
    assert state.brightness == 0.95
    assert state.active_speaker_count == 2

    # apply_button_snapshot("settings", ...) updates active_speaker_count & returns mode/no_music OSD
    osd = state.apply_button_snapshot(
        "settings",
        {
            "active_speaker_count": 0,
            "settings": {"display_mode": "VISUALIZER"},
            "now_playing": {"active": False, "player_state": "IDLE"},
            "overlay": {
                "active": True,
                "overlay_type": "no_music",
                "mode": "VISUALIZER",
                "index": 0,
                "total": 3,
                "duration_sec": 3.0,
                "remaining_sec": 2.8,
            },
        },
        now_ms=12000,
    )
    assert state.active_speaker_count == 0
    assert osd is not None
    assert osd["kind"] == "no_music"
    assert osd["expires_ms"] == 14800


def test_sync_client_update_settings_retries_but_send_button_does_not_retry_after_send(monkeypatch):
    from types import SimpleNamespace
    import json

    sent_payloads = []
    recv_timeout_mode = {"fail_first": True, "recv_calls": 0}

    class FakeSocket:
        def __init__(self, *args, **kwargs):
            self._last_req = b""

        def setblocking(self, flag):
            pass

        def connect(self, addr):
            pass

        def send(self, data):
            self._last_req = data
            sent_payloads.append(data)
            return len(data)

        def recv(self, n):
            recv_timeout_mode["recv_calls"] += 1
            if recv_timeout_mode["fail_first"] and recv_timeout_mode["recv_calls"] == 1:
                raise OSError(110, "ETIMEDOUT")
            body = json.dumps({"settings": {"display_mode": "PIXEL_ART"}}).encode("utf-8")
            return (
                b"HTTP/1.1 200 OK\r\nContent-Length: "
                + str(len(body)).encode("ascii")
                + b"\r\n\r\n"
                + body
            )

        def close(self):
            pass

    async def _noop_sleep(_):
        return None

    fake_socket_mod = SimpleNamespace(
        AF_INET=sync_client.socket.AF_INET,
        SOCK_STREAM=sync_client.socket.SOCK_STREAM,
        getaddrinfo=lambda h, p: [(None, None, None, None, ("192.168.1.50", 8000))],
        socket=FakeSocket,
    )
    fake_select_mod = SimpleNamespace(
        select=lambda r, w, x, t=0: (list(r), list(w), []),
    )
    monkeypatch.setattr(sync_client, "socket", fake_socket_mod)
    monkeypatch.setattr(sync_client, "select", fake_select_mod)
    monkeypatch.setattr(sync_client.asyncio, "sleep", _noop_sleep)

    client = SyncClient("http://192.168.1.50:8000", device_id="i75w-test")

    # Idempotent update_settings retries recv timeout once and succeeds via compact endpoint
    resp = _run_coro(client.update_settings({"display_mode": "PIXEL_ART"}))
    assert resp == {"settings": {"display_mode": "PIXEL_ART"}}
    assert len(sent_payloads) == 2
    assert b"POST /api/device/settings HTTP/1.1" in sent_payloads[0]
    assert b'{"display_mode": "PIXEL_ART"}' in sent_payloads[0]

    # Non-idempotent send_button targets /api/device/button/a & does NOT re-send after recv timeout
    sent_payloads.clear()
    recv_timeout_mode["fail_first"] = True
    recv_timeout_mode["recv_calls"] = 0
    assert _run_coro(client.send_button("a")) is None
    assert len(sent_payloads) == 1
    assert b"POST /api/device/button/a HTTP/1.1" in sent_payloads[0]


def test_device_state_applies_compact_payloads_and_sync_client_404_fallback_and_econnreset(monkeypatch):
    from types import SimpleNamespace
    import json

    state = DeviceState()
    a_osd = state.apply_button_snapshot(
        "a",
        {
            "active": True,
            "state": "PLAYING",
            "title": "Song",
            "artist": "Band",
            "album": "LP",
            "speaker": "Kitchen",
            "is_group": False,
            "display_mode": "VISUALIZER",
            "color_theme": "CYBERPUNK",
            "pixel_art_scene": "GALAGA",
            "text_style": "SCROLL",
            "brightness": 0.65,
            "active_speaker_count": 2,
            "palette": [[10, 20, 30], [40, 50, 60], [70, 80, 90]],
            "overlay": {
                "active": True,
                "overlay_type": "speaker",
                "speaker_name": "Kitchen",
                "is_group": False,
                "index": 1,
                "total": 2,
                "duration_sec": 3.0,
                "remaining_sec": 2.9,
            },
        },
        now_ms=1000,
    )
    assert a_osd is not None and a_osd["speaker_name"] == "Kitchen"
    assert state.display_mode == "VISUALIZER"
    assert state.color_theme == "CYBERPUNK"
    assert state.active_speaker_count == 2
    assert state.palette == [[10, 20, 30], [40, 50, 60], [70, 80, 90]]

    s_osd = state.apply_button_snapshot(
        "settings",
        {
            "active": False,
            "state": "IDLE",
            "display_mode": "VISUALIZER",
            "active_speaker_count": 0,
            "overlay": {
                "active": True,
                "overlay_type": "no_music",
                "mode": "VISUALIZER",
                "index": 0,
                "total": 3,
                "duration_sec": 3.0,
                "remaining_sec": 2.8,
            },
        },
        now_ms=2000,
    )
    assert s_osd is not None and s_osd["kind"] == "no_music"
    assert state.active_speaker_count == 0

    sent_paths = []
    behavior = {"reset_once": True}

    class FallbackAndResetSocket:
        def __init__(self, *args, **kwargs):
            self._resp = b""

        def setblocking(self, flag):
            pass

        def connect(self, addr):
            pass

        def send(self, data):
            line = data.split(b"\r\n", 1)[0].decode("ascii")
            path = line.split(" ")[1]
            sent_paths.append(path)
            if path.startswith("/api/device/button/") and behavior["reset_once"]:
                behavior["reset_once"] = False
                raise OSError(104, "ECONNRESET")
            if path == "/api/device/settings":
                body = b'{"detail":"Not Found"}'
                self._resp = (
                    b"HTTP/1.1 404 Not Found\r\nContent-Length: "
                    + str(len(body)).encode("ascii")
                    + b"\r\n\r\n"
                    + body
                )
            else:
                body = json.dumps({"ok": True, "path": path}).encode("utf-8")
                self._resp = (
                    b"HTTP/1.1 200 OK\r\nContent-Length: "
                    + str(len(body)).encode("ascii")
                    + b"\r\n\r\n"
                    + body
                )
            return len(data)

        def recv(self, n):
            out = self._resp
            self._resp = b""
            return out

        def close(self):
            pass

    async def _noop_sleep(_):
        return None

    fake_socket_mod = SimpleNamespace(
        AF_INET=sync_client.socket.AF_INET,
        SOCK_STREAM=sync_client.socket.SOCK_STREAM,
        getaddrinfo=lambda h, p: [(None, None, None, None, ("192.168.1.50", 8000))],
        socket=FallbackAndResetSocket,
    )
    fake_select_mod = SimpleNamespace(
        select=lambda r, w, x, t=0: (list(r), list(w), []),
    )
    monkeypatch.setattr(sync_client, "socket", fake_socket_mod)
    monkeypatch.setattr(sync_client, "select", fake_select_mod)
    monkeypatch.setattr(sync_client.asyncio, "sleep", _noop_sleep)

    client = SyncClient("http://192.168.1.50:8000", device_id="i75w-test")
    # Warm keep-alive socket first, then ECONNRESET on reused send retries once and succeeds
    assert _run_coro(client.fetch_now_playing()) == {
        "ok": True,
        "path": "/api/device/now-playing?device_id=i75w-test",
    }
    assert _run_coro(client.send_button("a")) == {"ok": True, "path": "/api/device/button/a"}
    assert sent_paths[-2:] == ["/api/device/button/a", "/api/device/button/a"]

    # On 404 from an older server, update_settings falls back to /api/settings and remembers it
    sent_paths.clear()
    assert _run_coro(client.update_settings({"display_mode": "PIXEL_ART"})) == {
        "ok": True,
        "path": "/api/settings",
    }
    assert sent_paths == ["/api/device/settings", "/api/settings"]
    assert client._compact_endpoints is False
    assert _run_coro(client.send_button("b")) == {"ok": True, "path": "/api/hardware/button/b"}


def test_matrix_app_coalesces_button_b_and_guards_osd_echo():
    import app as main_mod

    app = main_mod.MatrixApp.__new__(main_mod.MatrixApp)
    app.cfg = {"brightness": 0.95}
    app.config_path = "/tmp/unused.json"
    app.state = DeviceState()
    app.speaker_overlay = None
    app.local_osd = None
    app.setup_requested = False
    app._bg_tasks = set()
    app._button_inflight = 0
    app._local_overlay_until_ms = None
    app._pending_settings = {}
    app._settings_gen = 0
    app._settings_flushing = False
    app._button_a_seq = 0

    spawned = []
    app._spawn = lambda coro: spawned.append(coro) or None

    class FakeClient:
        def __init__(self):
            self.patches = []
            self.fail_next = False
            self._responses = []

        async def update_settings(self, patch):
            self.patches.append(dict(patch))
            if self.fail_next:
                self.fail_next = False
                return None
            if self._responses:
                val = self._responses.pop(0)
                return val() if callable(val) else val
            return {
                "active_speaker_count": 0,
                "settings": {"display_mode": patch.get("display_mode", "VISUALIZER")},
                "now_playing": {"active": False, "player_state": "IDLE"},
                "overlay": {
                    "active": True,
                    "overlay_type": "mode",
                    "mode": patch.get("display_mode", "VISUALIZER"),
                    "index": 2,
                    "total": 3,
                    "duration_sec": 2.5,
                    "remaining_sec": 2.5,
                },
            }

    app.client = FakeClient()

    # Rapid double press of Button B: VISUALIZER -> VISUALIZER_ONLY -> PIXEL_ART
    app._handle_button_event("b_short", now_ms=1000)
    assert app.state.display_mode == "VISUALIZER_ONLY"
    assert app._pending_settings == {"display_mode": "VISUALIZER_ONLY"}
    assert app._settings_gen == 1

    app._handle_button_event("b_short", now_ms=1150)
    assert app.state.display_mode == "PIXEL_ART"
    assert app._pending_settings == {"display_mode": "PIXEL_ART"}
    assert app._settings_gen == 2
    assert len(spawned) == 2

    # When flushing the queued update, it sends PIXEL_ART directly (not two sequential button bumps)
    for coro in spawned:
        _run_coro(coro)
    spawned.clear()
    assert app.client.patches == [{"display_mode": "PIXEL_ART"}]
    assert app._pending_settings == {}
    assert app._button_inflight == 0
    # Echo guard extends past local OSD expiry to cover server overlay remaining time
    assert app._local_overlay_until_ms >= 3500

    # If Button B happens during a transient outage, _pending_settings persists until flush succeeds
    app.client.fail_next = True
    app._handle_button_event("b_short", now_ms=5000)
    assert app.state.display_mode == "VISUALIZER"
    assert app.local_osd["kind"] == "no_music"
    for coro in spawned:
        _run_coro(coro)
    spawned.clear()
    assert app._pending_settings == {"display_mode": "VISUALIZER"}

    # Stale server poll while _pending_settings is queued does NOT revert display_mode
    app.state.apply_now_playing(
        {"active": False, "state": "IDLE", "display_mode": "PIXEL_ART"},
        now_ms=12000,
        skip_fields=app._pending_settings,
    )
    assert app.state.display_mode == "VISUALIZER"

    # Next flush delivers the queued mode and clears _pending_settings
    app.client._responses.append(
        {
            "active_speaker_count": 0,
            "settings": {"display_mode": "VISUALIZER"},
            "now_playing": {"active": False, "player_state": "IDLE"},
            "overlay": {
                "active": True,
                "overlay_type": "no_music",
                "mode": "VISUALIZER",
                "index": 0,
                "total": 3,
                "duration_sec": 3.0,
                "remaining_sec": 3.0,
            },
        }
    )
    _run_coro(app._flush_pending_settings_async())
    assert app._pending_settings == {}
    assert app.state.display_mode == "VISUALIZER"


def test_matrix_app_mode_specific_button_a_in_pixel_art_and_visualizer_only():
    import app as main_mod

    app = main_mod.MatrixApp.__new__(main_mod.MatrixApp)
    app.cfg = {"brightness": 0.95}
    app.config_path = "/tmp/unused.json"
    app.state = DeviceState()
    app.speaker_overlay = None
    app.local_osd = None
    app.setup_requested = False
    app._boot_ms = 0
    app._bg_tasks = set()
    app._button_inflight = 0
    app._local_overlay_until_ms = None
    app._pending_settings = {}
    app._settings_gen = 0
    app._settings_flushing = False
    app._button_a_seq = 0

    spawned = []
    app._spawn = lambda coro: spawned.append(coro) or None

    class ModeAClient:
        def __init__(self):
            self.patches = []
            self.button_calls = []

        async def update_settings(self, patch):
            self.patches.append(dict(patch))
            return {
                "active": False,
                "state": "IDLE",
                "display_mode": app.state.display_mode,
                "pixel_art_scene": patch.get("pixel_art_scene", app.state.pixel_art_scene),
                "visualizer_style": patch.get("visualizer_style", app.state.visualizer_style),
                "active_speaker_count": 0,
            }

        async def send_button(self, action):
            self.button_calls.append(action)
            return None

    app.client = ModeAClient()

    # In PIXEL_ART mode, Button A cycles pixel_art_scene via update_settings (no speaker error)
    app.state.display_mode = "PIXEL_ART"
    app.state.pixel_art_scene = "MARIO"
    app._handle_button_event("a_short", now_ms=1000)
    assert app.state.pixel_art_scene == "ZELDA_CAVE"
    assert app.local_osd["kind"] == "art"
    assert app.local_osd["mode"] == "ZELDA_CAVE"
    assert app.speaker_overlay is None
    for coro in spawned:
        _run_coro(coro)
    spawned.clear()
    assert app.client.patches[-1] == {"pixel_art_scene": "ZELDA_CAVE"}
    assert app.client.button_calls == []

    # In VISUALIZER_ONLY mode, Button A cycles visualizer_style via update_settings
    app.state.display_mode = "VISUALIZER_ONLY"
    app.state.visualizer_style = "BARS"
    app._handle_button_event("a_short", now_ms=2000)
    assert app.state.visualizer_style == "MIRROR"
    assert app.local_osd["kind"] == "viz_style"
    assert app.local_osd["mode"] == "MIRROR"
    for coro in spawned:
        _run_coro(coro)
    spawned.clear()
    assert app.client.patches[-1] == {"visualizer_style": "MIRROR"}
    assert app.client.button_calls == []

    # In VISUALIZER mode, Button A calls send_button("a") for speaker cycling
    app.state.display_mode = "VISUALIZER"
    app._handle_button_event("a_short", now_ms=3000)
    assert app.speaker_overlay["speaker_name"] == "NEXT..."
    for coro in spawned:
        _run_coro(coro)
    spawned.clear()
    assert app.client.button_calls == ["a"]


def test_art_pack_sync_and_pack_scoped_button_a():
    import app as main_mod

    state = DeviceState()
    assert state.art_pack == "CLASSIC"
    assert state.to_render_dict()["art_pack"] == "CLASSIC"

    state.apply_registration({"art_pack": "BROFORCE"})
    assert state.art_pack == "BROFORCE"
    assert state.to_render_dict()["art_pack"] == "BROFORCE"

    # skip_fields guards pending art_pack; without it, now_playing updates cleanly
    state.apply_now_playing(
        {"active": False, "state": "IDLE", "art_pack": "SCIFI"},
        now_ms=10000,
        skip_fields={"art_pack": "BROFORCE"},
    )
    assert state.art_pack == "BROFORCE"
    state.apply_now_playing({"active": False, "state": "IDLE", "art_pack": "SYNTHWAVE"}, now_ms=11000)
    assert state.art_pack == "SYNTHWAVE"
    state.apply_now_playing({"active": False, "state": "IDLE", "art_pack": "CHRISTMAS"}, now_ms=11250)
    assert state.art_pack == "CHRISTMAS"
    state.apply_now_playing({"active": False, "state": "IDLE", "art_pack": "ALL"}, now_ms=11500)
    assert state.art_pack == "ALL"

    # Compact & legacy snapshots both update art_pack
    state.apply_button_snapshot("settings", {"art_pack": "SCIFI", "display_mode": "PIXEL_ART"}, now_ms=12000)
    assert state.art_pack == "SCIFI"
    state.apply_button_snapshot(
        "settings",
        {"settings": {"art_pack": "invalid_pack", "display_mode": "PIXEL_ART"}},
        now_ms=13000,
    )
    assert state.art_pack == "CLASSIC"

    # Button A in PIXEL_ART cycles the active pack's 9 scenes + AUTO
    app = main_mod.MatrixApp.__new__(main_mod.MatrixApp)
    app.cfg = {"brightness": 0.95}
    app.config_path = "/tmp/unused.json"
    app.state = DeviceState()
    app.state.display_mode = "PIXEL_ART"
    app.state.art_pack = "BROFORCE"
    app.state.pixel_art_scene = "RAMBRO"
    app.speaker_overlay = None
    app.local_osd = None
    app.setup_requested = False
    app._boot_ms = 0
    app._bg_tasks = set()
    app._button_inflight = 0
    app._local_overlay_until_ms = None
    app._pending_settings = {}
    app._settings_gen = 0
    app._settings_flushing = False
    app._button_a_seq = 0
    spawned = []
    app._spawn = lambda coro: spawned.append(coro) or None

    class PackClient:
        def __init__(self):
            self.patches = []

        async def update_settings(self, patch):
            self.patches.append(dict(patch))
            return {
                "active": False,
                "state": "IDLE",
                "display_mode": "PIXEL_ART",
                "art_pack": "BROFORCE",
                "pixel_art_scene": patch.get("pixel_art_scene", app.state.pixel_art_scene),
                "active_speaker_count": 0,
            }

    app.client = PackClient()

    app._handle_button_event("a_short", now_ms=1000)
    assert app.state.pixel_art_scene == "CHOPPER"
    assert app.local_osd["kind"] == "art"
    assert app.local_osd["mode"] == "CHOPPER"
    for coro in spawned:
        _run_coro(coro)
    spawned.clear()
    assert app.client.patches[-1] == {"pixel_art_scene": "CHOPPER"}

    app.state.pixel_art_scene = "HELLFIRE"
    app._handle_button_event("a_short", now_ms=2000)
    assert app.state.pixel_art_scene == "AUTO"
    assert app.local_osd["mode"] == "AUTO"
    for coro in spawned:
        _run_coro(coro)
    spawned.clear()
    assert app.client.patches[-1] == {"pixel_art_scene": "AUTO"}



def test_main_light_config_wifi_provision_unload_and_reuse(monkeypatch, tmp_path):
    import sys
    import app as main_mod

    orig_wp = sys.modules.get("wifi_provision")
    try:
        # Unloading wifi_provision evicts it from sys.modules
        main_mod._unload_wifi_provision()
        assert "wifi_provision" not in sys.modules

        # _save_config_light persists config without importing wifi_provision
        cfg_file = tmp_path / "config.json"
        main_mod._save_config_light(
            {
                "ssid": "HomeWiFi",
                "password": "secret",
                "backend_url": "http://192.168.1.50:8000",
                "device_name": "YTM Matrix",
                "brightness": 0.65,
                "rotation": 90,
                "force_setup": False,
            },
            str(cfg_file),
        )
        assert "wifi_provision" not in sys.modules
        loaded = load_config(str(cfg_file))
        assert loaded["ssid"] == "HomeWiFi"
        assert loaded["brightness"] == 0.65
        assert loaded["rotation"] == 90

        # _ensure_wifi_and_backend reuses existing Wi-Fi IP without loading wifi_provision
        app = main_mod.MatrixApp.__new__(main_mod.MatrixApp)
        app.cfg = {
            "ssid": "HomeWiFi",
            "password": "secret",
            "backend_url": "http://192.168.1.50:8000",
            "device_name": "YTM Matrix",
            "force_setup": False,
        }
        app.device_id = "i75w-test"
        app.client = None
        app.ip_addr = ""
        app._registered = False
        app._last_mdns_ms = None

        class PriorClient:
            def __init__(self):
                self.closed = False

            def close(self):
                self.closed = True

        prior = PriorClient()
        app.client = prior

        monkeypatch.setattr(main_mod, "_current_wifi_ip", lambda: "192.168.1.240")
        _run_coro(app._ensure_wifi_and_backend())

        assert app.ip_addr == "192.168.1.240"
        assert prior.closed is True
        assert isinstance(app.client, SyncClient)
        assert app.client.backend_url == "http://192.168.1.50:8000"
        assert "wifi_provision" not in sys.modules

        # _resolve_backend closes the active client if backend_url becomes empty
        current_client = app.client
        closed_flag = {"done": False}
        orig_close = current_client.close

        def track_close():
            closed_flag["done"] = True
            orig_close()

        current_client.close = track_close
        app.cfg["backend_url"] = "   "

        class FakeDisplay:
            def render_status_screen(self, *args, **kwargs):
                pass

        class FakeWP:
            async def async_discover_backend_mdns(self, timeout_ms=3000):
                return ""

        app.display = FakeDisplay()
        app.state = DeviceState()
        monkeypatch.setattr(main_mod, "_import_wifi_provision", lambda: FakeWP())
        _run_coro(app._resolve_backend())
        assert closed_flag["done"] is True
        assert app.client is None
    finally:
        if orig_wp is not None:
            sys.modules["wifi_provision"] = orig_wp


def test_device_state_remote_bands_parsing_and_expiration():
    state = DeviceState()
    payload = {
        "active": True,
        "state": "PLAYING",
        "title": "Song",
        "artist": "Artist",
        "remote_bands": [-0.2, 0.5, 1.5] + [0.25] * 13,
    }
    state.apply_now_playing(payload, now_ms=1000)
    assert state.remote_bands is not None
    assert len(state.remote_bands) == 16
    assert state.remote_bands[0] == 0.0
    assert state.remote_bands[1] == 0.5
    assert state.remote_bands[2] == 1.0
    assert state.has_fresh_remote_bands(now_ms=2000, max_age_ms=1500) is True
    assert state.has_fresh_remote_bands(now_ms=2500, max_age_ms=1500) is True
    assert state.has_fresh_remote_bands(now_ms=2501, max_age_ms=1500) is False

    state.apply_now_playing({"active": True, "state": "PLAYING", "remote_bands": [0.1, 0.2]}, now_ms=3000)
    assert state.remote_bands is None
    assert state.has_fresh_remote_bands(now_ms=3000) is False


def test_matrix_app_mic_gating_between_visualizer_and_visualizer_only(monkeypatch):
    import app as main_mod

    async def _noop_sleep(_ms):
        return None

    monkeypatch.setattr(main_mod, "_sleep_ms", _noop_sleep)

    class SpyAudio:
        def __init__(self):
            self.calls = []

        def step(self, dt=None, copy=True):
            self.calls.append(("step", dt))
            return [0.1] * 16, [0.1] * 16

        def apply_external_bands(self, target_bands, dt=0.025, copy=True):
            self.calls.append(("external", list(target_bands)))
            return list(target_bands), list(target_bands)

        def decay_to_zero(self, dt=None, copy=True):
            self.calls.append(("decay", dt))
            return [0.0] * 16, [0.0] * 16

    class DummyButtons:
        def poll(self, now_ms):
            return []

    class DummyDisplay:
        def __init__(self, app):
            self.app = app

        def render_frame(self, *args, **kwargs):
            self.app.setup_requested = True

    def _run_one_frame(mode, player_state, active, remote_bands, age_ms=0):
        app = main_mod.MatrixApp.__new__(main_mod.MatrixApp)
        app.setup_requested = False
        app._boot_ms = 0
        app.buttons = DummyButtons()
        app.audio = SpyAudio()
        app.display = DummyDisplay(app)
        app.speaker_overlay = None
        app.local_osd = None
        app.state = DeviceState()
        app.state.display_mode = mode
        app.state.active = active
        app.state.state = player_state
        now_ms = main_mod.ticks_ms()
        app.state.remote_bands = remote_bands
        app.state.remote_bands_ms = now_ms - age_ms
        _run_coro(app._render_loop())
        return app.audio.calls[0][0]

    bands = [0.4] * 16
    assert _run_one_frame("VISUALIZER", "PLAYING", True, bands, age_ms=0) == "external"
    assert _run_one_frame("VISUALIZER", "PLAYING", True, None, age_ms=0) == "step"
    assert _run_one_frame("VISUALIZER", "PLAYING", True, bands, age_ms=5000) == "step"
    assert _run_one_frame("VISUALIZER_ONLY", "PLAYING", True, bands, age_ms=0) == "step"
    assert _run_one_frame("VISUALIZER", "PAUSED", True, bands, age_ms=0) == "decay"


def test_device_state_remote_bands_seq_interpolation():
    import base64

    state = DeviceState()
    f0 = [0] * 16
    f1 = [255] * 16
    seq_b64 = base64.b64encode(bytes(f0 + f1)).decode("ascii")
    state.apply_now_playing(
        {
            "active": True,
            "state": "PLAYING",
            "remote_bands": [0.0] * 16,
            "remote_bands_seq_b64": seq_b64,
            "remote_bands_fps": 20,
        },
        now_ms=1000,
    )
    assert state.has_fresh_remote_bands(now_ms=1000) is True
    assert state.sample_remote_bands(now_ms=1000)[0] == 0.0
    # At 20 fps, frame 1 is at +50 ms; +25 ms is the exact midpoint (0.5)
    assert abs(state.sample_remote_bands(now_ms=1025)[0] - 0.5) < 1e-6
    # Past the end of the 2-frame sequence clamps to frame 1 (1.0)
    assert state.sample_remote_bands(now_ms=1200)[0] == 1.0

    # Fallback to remote_bands when sequence is absent
    state.apply_now_playing(
        {"active": True, "state": "PLAYING", "remote_bands": [0.25] * 16},
        now_ms=2000,
    )
    assert state.remote_bands_seq is None
    assert state.sample_remote_bands(now_ms=2000) == [0.25] * 16


def test_device_state_mic_sensitivity_sync_and_clamp():
    state = DeviceState()
    assert state.mic_sensitivity == 1.0

    state.apply_registration({"mic_sensitivity": 0.45})
    assert state.mic_sensitivity == 0.45

    state.apply_now_playing({"active": True, "state": "PLAYING", "mic_sensitivity": 5.0}, now_ms=1000)
    assert state.mic_sensitivity == 3.0

    state.apply_now_playing({"active": True, "state": "PLAYING", "mic_sensitivity": 0.05}, now_ms=2000)
    assert state.mic_sensitivity == 0.2
