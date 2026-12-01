"""Unit tests for /config.json persistence, captive DNS, mDNS parser, and SyncClient."""

import base64
import struct

from sync_client import DeviceState, decode_chunked_body, parse_http_response, parse_http_url
from wifi_provision import (
    build_captive_dns_response,
    build_mdns_ptr_query,
    load_config,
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


def test_url_form_decoding_and_portal_html():
    assert urldecode("My+Home+Wi%2DFi%21") == "My Home Wi-Fi!"
    parsed = parse_form_urlencoded(b"ssid=Nest+Net&password=p%40ss%261&rotation=180")
    assert parsed == {"ssid": "Nest Net", "password": "p@ss&1", "rotation": "180"}

    html = render_setup_html("YTM-Matrix-1A2B", {"ssid": "Net"}, networks=["Net", "Guest"])
    assert "YTM-Matrix-1A2B" in html
    assert "Guest" in html


def test_captive_dns_response_points_to_ap_ip():
    query = b"\x12\x34\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00" + _encode_dns_name("captive.apple.com") + b"\x00\x01\x00\x01"
    resp = build_captive_dns_response(query, ip="192.168.4.1")
    assert resp is not None
    assert resp[0:2] == b"\x12\x34"
    assert resp[-4:] == bytes([192, 168, 4, 1])


def test_mdns_ptr_query_and_compressed_response_parsing():
    q = build_mdns_ptr_query("_ytm-viz._tcp.local.")
    assert b"_ytm-viz" in q

    # Construct an mDNS response containing PTR -> SRV -> A with pointer compression
    svc = "_ytm-viz._tcp.local."
    inst = "ytm-visualizer-8000._ytm-viz._tcp.local."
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
    assert parse_http_url("http://192.168.1.50:8000/") == ("192.168.1.50", 8000, "")
    assert parse_http_url("http://pi5.local/sub") == ("pi5.local", 80, "/sub")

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


def test_device_state_updates_interpolation_and_button_overlay():
    state = DeviceState()
    art_raw = bytes([120] * (32 * 32 * 3))
    state.apply_now_playing(
        {
            "active": True,
            "state": "PLAYING",
            "title": "Midnight City",
            "artist": "M83",
            "album": "Hurry Up",
            "speaker": "Whole Home",
            "is_group": True,
            "position_sec": 30.0,
            "duration_sec": 100.0,
            "display_mode": "ARTWORK",
            "color_theme": "CYBERPUNK",
            "pixel_art_scene": "GALAGA",
            "text_style": "SCROLL",
            "brightness": 0.65,
            "active_speaker_count": 2,
            "palette": [[1, 2, 3], [4, 5, 6], [7, 8, 9]],
            "artwork_rgb888_b64": base64.b64encode(art_raw).decode("ascii"),
        },
        now_ms=1000,
    )
    assert state.interpolated_position(now_ms=3500) == 32.5
    assert state.artwork_rgb32 == art_raw
    assert state.brightness == 0.65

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
        now_ms=5000,
    )
    assert overlay is not None
    assert overlay["speaker_name"] == "Kitchen"
    assert state.state == "PAUSED"
    assert state.interpolated_position(now_ms=9000) == 30.0
