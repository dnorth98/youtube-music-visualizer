"""Non-blocking asyncio HTTP sync client and device state model for Pi 5 backend."""

import asyncio
import binascii
import json
import socket
import time

FRAME_BYTE_LEN = 32 * 32 * 3


def _ticks_ms():
    if hasattr(time, "ticks_ms"):
        return time.ticks_ms()
    return int(time.monotonic() * 1000)


def _ticks_diff(a, b):
    if hasattr(time, "ticks_diff"):
        return time.ticks_diff(a, b)
    return a - b


def parse_http_url(url):
    """Parse `http://host[:port][/base]` into `(host, port, base_path)`."""
    raw = (url or "").strip()
    if not raw.startswith("http://"):
        raise ValueError("Only http:// backend URLs are supported: " + raw)
    rest = raw[7:]
    if "/" in rest:
        host_port, path_part = rest.split("/", 1)
        base_path = "/" + path_part.strip("/")
        if base_path == "/":
            base_path = ""
    else:
        host_port = rest
        base_path = ""

    if not host_port:
        raise ValueError("Missing host in URL: " + raw)

    if ":" in host_port:
        host, port_str = host_port.rsplit(":", 1)
        port = int(port_str)
    else:
        host = host_port
        port = 80
    return host, port, base_path


def decode_chunked_body(raw_bytes):
    """Decode HTTP/1.1 `Transfer-Encoding: chunked` body."""
    out = bytearray()
    pos = 0
    n = len(raw_bytes)
    while pos < n:
        crlf = raw_bytes.find(b"\r\n", pos)
        if crlf < 0:
            break
        size_line = raw_bytes[pos:crlf].split(b";", 1)[0].strip()
        try:
            chunk_len = int(size_line, 16)
        except ValueError:
            break
        pos = crlf + 2
        if chunk_len == 0:
            break
        out.extend(raw_bytes[pos : pos + chunk_len])
        pos += chunk_len + 2
    return bytes(out)


def parse_http_response(raw_bytes):
    """Parse raw HTTP/1.1 response bytes into `(status_code, headers, body_bytes)`."""
    sep = raw_bytes.find(b"\r\n\r\n")
    if sep < 0:
        raise ValueError("Incomplete HTTP response")

    head_raw = raw_bytes[:sep].decode("utf-8")
    body = raw_bytes[sep + 4 :]

    lines = head_raw.split("\r\n")
    status_parts = lines[0].split(" ", 2)
    if len(status_parts) < 2:
        raise ValueError("Malformed HTTP status line")
    status_code = int(status_parts[1])

    headers = {}
    for line in lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            headers[k.strip().lower()] = v.strip()

    if "chunked" in headers.get("transfer-encoding", "").lower():
        body = decode_chunked_body(body)
    elif "content-length" in headers:
        try:
            expected = int(headers["content-length"])
            body = body[:expected]
        except ValueError:
            pass

    return status_code, headers, body


class DeviceState:
    """In-memory synchronized playback, settings, and artwork state for the matrix."""

    def __init__(self, brightness=0.95):
        self.online = False
        self.active = False
        self.state = "IDLE"
        self.title = ""
        self.artist = ""
        self.album = ""
        self.speaker = ""
        self.is_group = False
        self.position_sec = None
        self.duration_sec = None
        self._pos_anchor_ms = _ticks_ms()

        self.display_mode = "VISUALIZER"
        self.color_theme = "RAINBOW"
        self.pixel_art_scene = "AUTO"
        self.text_style = "STATIC"
        self.brightness = max(0.1, min(1.0, float(brightness)))

        self.active_speaker_count = 0
        self.palette = [[255, 45, 95], [0, 235, 255], [255, 230, 80]]
        self.artwork_rgb32 = None
        self.artwork_key = None
        self.remote_overlay = None
        self.remote_theme_osd = None

        self._override_until_ms = {
            "display_mode": None,
            "color_theme": None,
            "brightness": None,
        }

    def mark_local_override(self, field, duration_ms=1500, now_ms=None):
        if now_ms is None:
            now_ms = _ticks_ms()
        self._override_until_ms[field] = now_ms + duration_ms

    def _can_overwrite(self, field, now_ms):
        until = self._override_until_ms.get(field)
        if until is None:
            return True
        if _ticks_diff(now_ms, until) >= 0:
            self._override_until_ms[field] = None
            return True
        return False

    def track_signature(self):
        return (self.title, self.artist, self.album)

    def apply_now_playing(self, payload, now_ms=None):
        if not isinstance(payload, dict):
            return
        if now_ms is None:
            now_ms = _ticks_ms()

        self.online = True
        self.active = bool(payload.get("active", False))
        self.state = str(payload.get("state") or "IDLE").upper()
        self.title = str(payload.get("title") or "")
        self.artist = str(payload.get("artist") or "")
        self.album = str(payload.get("album") or "")
        self.speaker = str(payload.get("speaker") or "")
        self.is_group = bool(payload.get("is_group", False))

        pos = payload.get("position_sec")
        dur = payload.get("duration_sec")
        self.position_sec = float(pos) if pos is not None else None
        self.duration_sec = float(dur) if dur is not None else None
        self._pos_anchor_ms = now_ms

        if self._can_overwrite("display_mode", now_ms) and payload.get("display_mode"):
            self.display_mode = str(payload["display_mode"]).upper()
        if self._can_overwrite("color_theme", now_ms) and payload.get("color_theme"):
            self.color_theme = str(payload["color_theme"]).upper()
        if payload.get("pixel_art_scene"):
            self.pixel_art_scene = str(payload["pixel_art_scene"]).upper()
        if payload.get("text_style"):
            self.text_style = str(payload["text_style"]).upper()
        if self._can_overwrite("brightness", now_ms) and payload.get("brightness") is not None:
            try:
                self.brightness = max(0.1, min(1.0, float(payload["brightness"])))
            except (TypeError, ValueError):
                pass

        self.active_speaker_count = int(payload.get("active_speaker_count") or 0)
        pal = payload.get("palette")
        if isinstance(pal, list) and len(pal) >= 3:
            self.palette = pal[:3]

        art_b64 = payload.get("artwork_rgb888_b64")
        if art_b64:
            try:
                raw = binascii.a2b_base64(art_b64)
                if len(raw) == FRAME_BYTE_LEN:
                    self.artwork_rgb32 = raw
                    self.artwork_key = self.track_signature()
            except Exception:
                pass
        elif self.artwork_key is not None and self.artwork_key != self.track_signature():
            self.artwork_rgb32 = None
            self.artwork_key = None

        ov = payload.get("overlay")
        if isinstance(ov, dict) and ov.get("active"):
            dur = float(ov.get("duration_sec") or 3.0)
            rem = float(ov.get("remaining_sec") or dur)
            if ov.get("overlay_type") == "theme" and ov.get("theme"):
                self.remote_overlay = None
                self.remote_theme_osd = {
                    "kind": "theme",
                    "theme": str(ov.get("theme")).upper(),
                    "palette": self.palette,
                    "duration_sec": dur,
                    "remaining_sec": rem,
                    "expires_ms": now_ms + int(rem * 1000),
                }
            else:
                self.remote_theme_osd = None
                self.remote_overlay = {
                    "active": True,
                    "speaker_name": str(ov.get("speaker_name") or ""),
                    "is_group": bool(ov.get("is_group", False)),
                    "index": int(ov.get("index") or 0),
                    "total": int(ov.get("total") or 0),
                    "duration_sec": dur,
                    "remaining_sec": rem,
                    "expires_ms": now_ms + int(rem * 1000),
                    "message": ov.get("message"),
                }
        else:
            self.remote_overlay = None
            self.remote_theme_osd = None

    def apply_registration(self, resp, now_ms=None):
        if not isinstance(resp, dict):
            return
        if now_ms is None:
            now_ms = _ticks_ms()
        self.online = True
        if resp.get("display_mode"):
            self.display_mode = str(resp["display_mode"]).upper()
        if resp.get("color_theme"):
            self.color_theme = str(resp["color_theme"]).upper()
        if resp.get("pixel_art_scene"):
            self.pixel_art_scene = str(resp["pixel_art_scene"]).upper()
        if resp.get("text_style"):
            self.text_style = str(resp["text_style"]).upper()
        if resp.get("brightness") is not None:
            try:
                self.brightness = max(0.1, min(1.0, float(resp["brightness"])))
            except (TypeError, ValueError):
                pass

    def apply_button_snapshot(self, action, snapshot, now_ms=None):
        """Apply a `StateSnapshot` returned by `/api/hardware/button/*` and return overlay."""
        if not isinstance(snapshot, dict):
            return None
        if now_ms is None:
            now_ms = _ticks_ms()

        self.online = True
        settings = snapshot.get("settings") or {}
        if settings.get("display_mode"):
            self.display_mode = str(settings["display_mode"]).upper()
        if settings.get("color_theme"):
            self.color_theme = str(settings["color_theme"]).upper()
        if settings.get("pixel_art_scene"):
            self.pixel_art_scene = str(settings["pixel_art_scene"]).upper()
        if settings.get("text_style"):
            self.text_style = str(settings["text_style"]).upper()
        if settings.get("brightness") is not None:
            try:
                self.brightness = max(0.1, min(1.0, float(settings["brightness"])))
            except (TypeError, ValueError):
                pass

        np = snapshot.get("now_playing") or {}
        if np:
            self.active = bool(np.get("active", self.active))
            if np.get("player_state"):
                self.state = str(np["player_state"]).upper()
            self.title = str(np.get("title") or "")
            self.artist = str(np.get("artist") or "")
            self.album = str(np.get("album") or "")
            self.speaker = str(np.get("speaker_name") or "")
            self.is_group = bool(np.get("is_group", False))
            if np.get("position_sec") is not None:
                self.position_sec = float(np["position_sec"])
                self._pos_anchor_ms = now_ms
            if np.get("duration_sec") is not None:
                self.duration_sec = float(np["duration_sec"])

        overlay = snapshot.get("overlay")
        if action == "a" and isinstance(overlay, dict) and overlay.get("active"):
            dur = float(overlay.get("duration_sec") or 3.0)
            rem = float(overlay.get("remaining_sec") or dur)
            return {
                "active": True,
                "speaker_name": str(overlay.get("speaker_name") or ""),
                "is_group": bool(overlay.get("is_group", False)),
                "index": int(overlay.get("index") or 0),
                "total": int(overlay.get("total") or 0),
                "duration_sec": dur,
                "remaining_sec": rem,
                "expires_ms": now_ms + int(rem * 1000),
                "message": overlay.get("message"),
            }
        return None

    def interpolated_position(self, now_ms=None):
        if self.position_sec is None:
            return None
        if self.state != "PLAYING":
            return self.position_sec
        if now_ms is None:
            now_ms = _ticks_ms()
        elapsed_sec = max(0.0, _ticks_diff(now_ms, self._pos_anchor_ms) / 1000.0)
        pos = self.position_sec + elapsed_sec
        if self.duration_sec is not None and self.duration_sec > 0.0:
            pos = min(self.duration_sec, pos)
        return pos

    def to_render_dict(self, now_ms=None):
        return {
            "active": self.active,
            "state": self.state,
            "title": self.title,
            "artist": self.artist,
            "album": self.album,
            "speaker": self.speaker,
            "is_group": self.is_group,
            "position_sec": self.interpolated_position(now_ms),
            "duration_sec": self.duration_sec,
            "display_mode": self.display_mode,
            "color_theme": self.color_theme,
            "pixel_art_scene": self.pixel_art_scene,
            "text_style": self.text_style,
            "brightness": self.brightness,
            "palette": self.palette,
            "artwork_rgb32": self.artwork_rgb32,
        }


class SyncClient:
    """Asyncio HTTP/1.1 client for the Raspberry Pi 5 YouTube Music backend."""

    def __init__(
        self,
        backend_url,
        device_id,
        device_name="YTM Matrix",
        firmware_version="0.1.0",
        timeout_sec=3.0,
    ):
        self.backend_url = (backend_url or "").strip().rstrip("/")
        self.device_id = device_id
        self.device_name = device_name
        self.firmware_version = firmware_version
        self.timeout_sec = timeout_sec
        self.host, self.port, self.base_path = parse_http_url(self.backend_url)

    def set_backend_url(self, backend_url):
        self.backend_url = (backend_url or "").strip().rstrip("/")
        self.host, self.port, self.base_path = parse_http_url(self.backend_url)

    async def _request_json(self, method, path, json_body=None):
        full_path = self.base_path + path
        body_bytes = b""
        headers = [
            method + " " + full_path + " HTTP/1.1",
            "Host: " + self.host + ":" + str(self.port),
            "Accept: application/json",
            "Connection: close",
        ]
        if json_body is not None:
            body_bytes = json.dumps(json_body).encode("utf-8")
            headers.append("Content-Type: application/json")
            headers.append("Content-Length: " + str(len(body_bytes)))
        elif method == "POST":
            headers.append("Content-Length: 0")

        req_bytes = ("\r\n".join(headers) + "\r\n\r\n").encode("utf-8") + body_bytes

        sock = None
        try:
            addr = socket.getaddrinfo(self.host, self.port)[0][-1]
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(0.4)
            sock.connect(addr)
            sock.sendall(req_bytes)

            chunks = []
            while True:
                chunk = sock.recv(1024)
                if not chunk:
                    break
                chunks.append(chunk)

            status, _, resp_body = parse_http_response(b"".join(chunks))
            if status < 200 or status >= 300:
                print("HTTP status:", status, full_path)
                return None
            if not resp_body:
                return {}
            return json.loads(resp_body.decode("utf-8"))
        except Exception as exc:
            print("Sync err:", exc)
            return None
        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass

    async def register(self, ip_addr):
        """Send `POST /api/devices/register` and return registration config or None."""
        payload = {
            "device_id": self.device_id,
            "name": self.device_name,
            "ip": ip_addr or "",
            "firmware_version": self.firmware_version,
            "matrix": {"width": 32, "height": 32},
            "capabilities": ["rgb888_art", "max9814_mic"],
        }
        return await self._request_json("POST", "/api/devices/register", json_body=payload)

    async def fetch_now_playing(self, include_art=False):
        """Poll `GET /api/device/now-playing`."""
        path = "/api/device/now-playing"
        if include_art:
            path += "?include_art=true"
        return await self._request_json("GET", path)

    async def send_button(self, action):
        """Send `POST /api/hardware/button/{action}` (`a`, `b`, `a-long`, `b-long`)."""
        return await self._request_json("POST", "/api/hardware/button/" + action)
