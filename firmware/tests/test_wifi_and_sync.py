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
        {"ssid": "Net", "backend_url": "http://192.168.1.163:8000", "rotation": 90},
        networks=["Net", "Guest"],
    )
    assert len(html.encode("utf-8")) < 6144
    assert "YTM Matrix Setup" in html
    assert "AP: <b>YTM-Matrix-1A2B</b>" in html
    assert "Visualizer Server URL" in html
    assert "name='backend_url' type='text' required" in html
    assert "http://192.168.1.163:8000" in html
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
            "backend_url": "http://192.168.1.163:8000/",
            "device_name": "Living Room",
            "rotation": "270",
        },
        base_cfg,
        "YTM-Matrix-1A2B",
        config_path=str(cfg_file),
    )
    assert ok2 is True
    assert status2 == 200
    assert saved2["backend_url"] == "http://192.168.1.163:8000"
    assert saved2["rotation"] == 270
    assert load_config(str(cfg_file))["backend_url"] == "http://192.168.1.163:8000"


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
    assert normalize_backend_url("192.168.1.163:8000/") == "http://192.168.1.163:8000"
    assert normalize_backend_url("  http://192.168.1.163:8000/ ") == "http://192.168.1.163:8000"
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
        getaddrinfo=lambda h, p: [(None, None, None, None, ("192.168.1.163", 8000))],
        socket=FakeSocket,
    )
    fake_select_mod = SimpleNamespace(
        select=lambda r, w, x, t=0: (list(r), list(w), []),
    )
    monkeypatch.setattr(sync_client, "socket", fake_socket_mod)
    monkeypatch.setattr(sync_client, "select", fake_select_mod)
    monkeypatch.setattr(sync_client.asyncio, "sleep", _noop_sleep)

    client = SyncClient("http://192.168.1.163:8000", device_id="i75w-test")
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
        getaddrinfo=lambda h, p: [(None, None, None, None, ("192.168.1.163", 8000))],
        socket=KeepAliveFakeSocket,
    )
    fake_select_mod = SimpleNamespace(
        select=lambda r, w, x, t=0: (list(r), list(w), []),
    )
    monkeypatch.setattr(sync_client, "socket", fake_socket_mod)
    monkeypatch.setattr(sync_client, "select", fake_select_mod)
    monkeypatch.setattr(sync_client.asyncio, "sleep", _noop_sleep)

    client = SyncClient("http://192.168.1.163:8000", device_id="i75w-test")
    assert _run_coro(client.fetch_now_playing()) == {"ok": True}
    assert _run_coro(client.send_button("a")) == {"ok": True}
    assert stats["connects"] == 1  # single persistent socket reused

    # Stale EOF on next request transparently closes and reconnects once
    stale_on_third["armed"] = True
    assert _run_coro(client.fetch_now_playing()) == {"ok": True}
    assert stats["connects"] == 2
    assert stats["closes"] == 1
