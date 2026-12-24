"""Non-blocking asyncio HTTP sync client and device state model for Pi 5 backend."""

import asyncio
import binascii
import gc
import json
import select
import socket
import time

FRAME_BYTE_LEN = 32 * 32 * 3
_NONBLOCK_ERRNOS = (11, 35, 36, 115, 119, 10035)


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


def _is_http_response_complete(raw_bytes):
    """Return True as soon as a complete HTTP/1.1 response body has been received."""
    sep = raw_bytes.find(b"\r\n\r\n")
    if sep < 0:
        return False
    head_raw = raw_bytes[:sep].decode("utf-8")
    body_start = sep + 4
    for line in head_raw.split("\r\n")[1:]:
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        kl = k.strip().lower()
        if kl == "content-length":
            try:
                expected = int(v.strip())
                return len(raw_bytes) - body_start >= expected
            except ValueError:
                return False
        if kl == "transfer-encoding" and "chunked" in v.lower():
            return raw_bytes.find(b"0\r\n\r\n", body_start) >= 0
    return False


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


VALID_ART_PACKS = ("ALL", "CLASSIC", "BROFORCE", "SCIFI", "SYNTHWAVE", "CHRISTMAS")


def _norm_art_pack(val):
    name = (val or "CLASSIC").strip().upper()
    return name if name in VALID_ART_PACKS else "CLASSIC"


class DeviceState:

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
        self.art_pack = "CLASSIC"
        self.pixel_art_scene = "AUTO"
        self.text_style = "STATIC"
        self.visualizer_style = "BARS"
        self.brightness = max(0.1, min(1.0, float(brightness)))
        self.mic_sensitivity = 1.0

        self.active_speaker_count = 0
        self.palette = [[255, 45, 95], [0, 235, 255], [255, 230, 80]]
        self.remote_overlay = None
        self.remote_theme_osd = None
        self.remote_mode_osd = None
        self.remote_bands = None
        self.remote_bands_seq = None
        self.remote_bands_fps = 30
        self.remote_bands_ms = 0
        self._interp_bands = [0.0] * 16
        self.ota_job_id = None
        self.needs_registration = False

        self._override_until_ms = {
            "display_mode": None,
            "color_theme": None,
            "art_pack": None,
            "pixel_art_scene": None,
            "visualizer_style": None,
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

    def apply_now_playing(self, payload, now_ms=None, skip_fields=None):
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
        self.ota_job_id = str(payload.get("ota_job_id") or "") or None
        self.needs_registration = bool(payload.get("needs_registration", False))

        pos = payload.get("position_sec")
        dur = payload.get("duration_sec")
        self.position_sec = float(pos) if pos is not None else None
        self.duration_sec = float(dur) if dur is not None else None
        self._pos_anchor_ms = now_ms

        if (
            (not skip_fields or "display_mode" not in skip_fields)
            and self._can_overwrite("display_mode", now_ms)
            and payload.get("display_mode")
        ):
            self.display_mode = str(payload["display_mode"]).upper()
        if (
            (not skip_fields or "color_theme" not in skip_fields)
            and self._can_overwrite("color_theme", now_ms)
            and payload.get("color_theme")
        ):
            self.color_theme = str(payload["color_theme"]).upper()
        if (
            (not skip_fields or "art_pack" not in skip_fields)
            and self._can_overwrite("art_pack", now_ms)
            and payload.get("art_pack")
        ):
            self.art_pack = _norm_art_pack(payload["art_pack"])
        if (
            (not skip_fields or "pixel_art_scene" not in skip_fields)
            and self._can_overwrite("pixel_art_scene", now_ms)
            and payload.get("pixel_art_scene")
        ):
            self.pixel_art_scene = str(payload["pixel_art_scene"]).upper()
        if payload.get("text_style"):
            self.text_style = str(payload["text_style"]).upper()
        if (
            (not skip_fields or "visualizer_style" not in skip_fields)
            and self._can_overwrite("visualizer_style", now_ms)
            and payload.get("visualizer_style")
        ):
            self.visualizer_style = str(payload["visualizer_style"]).upper()
        if (
            (not skip_fields or "brightness" not in skip_fields)
            and self._can_overwrite("brightness", now_ms)
            and payload.get("brightness") is not None
        ):
            try:
                self.brightness = max(0.1, min(1.0, float(payload["brightness"])))
            except (TypeError, ValueError):
                pass
        if payload.get("mic_sensitivity") is not None:
            try:
                self.mic_sensitivity = max(0.2, min(3.0, float(payload["mic_sensitivity"])))
            except (TypeError, ValueError):
                pass

        self.active_speaker_count = int(payload.get("active_speaker_count") or 0)
        pal = payload.get("palette")
        if isinstance(pal, list) and len(pal) >= 3:
            self.palette = pal[:3]

        rb = payload.get("remote_bands")
        if isinstance(rb, list) and len(rb) >= 16:
            try:
                self.remote_bands = [max(0.0, min(1.0, float(rb[i]))) for i in range(16)]
                self.remote_bands_ms = now_ms
            except (TypeError, ValueError):
                self.remote_bands = None
        else:
            self.remote_bands = None

        seq_b64 = payload.get("remote_bands_seq_b64")
        if isinstance(seq_b64, str) and seq_b64:
            try:
                raw_seq = binascii.a2b_base64(seq_b64)
                if len(raw_seq) >= 16 and (len(raw_seq) % 16) == 0:
                    self.remote_bands_seq = raw_seq
                    fps_val = payload.get("remote_bands_fps")
                    self.remote_bands_fps = max(1, min(60, int(fps_val or 30)))
                    self.remote_bands_ms = now_ms
                else:
                    self.remote_bands_seq = None
            except Exception:
                self.remote_bands_seq = None
        else:
            self.remote_bands_seq = None

        ov = payload.get("overlay")
        if isinstance(ov, dict) and ov.get("active"):
            dur = float(ov.get("duration_sec") or 3.0)
            rem = float(ov.get("remaining_sec") or dur)
            ov_type = ov.get("overlay_type")
            if ov_type == "theme" and ov.get("theme"):
                self.remote_overlay = None
                self.remote_mode_osd = None
                self.remote_theme_osd = {
                    "kind": "theme",
                    "theme": str(ov.get("theme")).upper(),
                    "palette": self.palette,
                    "duration_sec": dur,
                    "remaining_sec": rem,
                    "expires_ms": now_ms + int(rem * 1000),
                }
            elif ov_type == "no_music":
                self.remote_overlay = None
                self.remote_theme_osd = None
                self.remote_mode_osd = {
                    "kind": "no_music",
                    "mode": str(ov.get("mode") or "VISUALIZER").upper(),
                    "index": int(ov.get("index") or 0),
                    "total": int(ov.get("total") or 3),
                    "duration_sec": dur,
                    "remaining_sec": rem,
                    "expires_ms": now_ms + int(rem * 1000),
                }
            elif ov_type in ("mode", "viz_style", "art") and ov.get("mode"):
                self.remote_overlay = None
                self.remote_theme_osd = None
                self.remote_mode_osd = {
                    "kind": ov_type,
                    "mode": str(ov.get("mode")).upper(),
                    "index": int(ov.get("index") or 0),
                    "total": int(ov.get("total") or 3),
                    "duration_sec": dur,
                    "remaining_sec": rem,
                    "expires_ms": now_ms + int(rem * 1000),
                }
            else:
                self.remote_theme_osd = None
                self.remote_mode_osd = None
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
            self.remote_mode_osd = None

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
        if resp.get("art_pack"):
            self.art_pack = _norm_art_pack(resp["art_pack"])
        if resp.get("pixel_art_scene"):
            self.pixel_art_scene = str(resp["pixel_art_scene"]).upper()
        if resp.get("text_style"):
            self.text_style = str(resp["text_style"]).upper()
        if resp.get("visualizer_style"):
            self.visualizer_style = str(resp["visualizer_style"]).upper()
        if resp.get("brightness") is not None:
            try:
                self.brightness = max(0.1, min(1.0, float(resp["brightness"])))
            except (TypeError, ValueError):
                pass
        if resp.get("mic_sensitivity") is not None:
            try:
                self.mic_sensitivity = max(0.2, min(3.0, float(resp["mic_sensitivity"])))
            except (TypeError, ValueError):
                pass

    def apply_button_snapshot(self, action, snapshot, now_ms=None):
        """Apply a `DeviceNowPlayingPayload` or legacy `StateSnapshot` and return overlay."""
        if not isinstance(snapshot, dict):
            return None
        if now_ms is None:
            now_ms = _ticks_ms()

        self.online = True
        if "settings" in snapshot or "now_playing" in snapshot:
            settings = snapshot.get("settings") or {}
            if settings.get("display_mode"):
                self.display_mode = str(settings["display_mode"]).upper()
            if settings.get("color_theme"):
                self.color_theme = str(settings["color_theme"]).upper()
            if settings.get("art_pack"):
                self.art_pack = _norm_art_pack(settings["art_pack"])
            if settings.get("pixel_art_scene"):
                self.pixel_art_scene = str(settings["pixel_art_scene"]).upper()
            if settings.get("text_style"):
                self.text_style = str(settings["text_style"]).upper()
            if settings.get("visualizer_style"):
                self.visualizer_style = str(settings["visualizer_style"]).upper()
            if settings.get("brightness") is not None:
                try:
                    self.brightness = max(0.1, min(1.0, float(settings["brightness"])))
                except (TypeError, ValueError):
                    pass
            if settings.get("mic_sensitivity") is not None:
                try:
                    self.mic_sensitivity = max(0.2, min(3.0, float(settings["mic_sensitivity"])))
                except (TypeError, ValueError):
                    pass

            if snapshot.get("active_speaker_count") is not None:
                try:
                    self.active_speaker_count = int(snapshot["active_speaker_count"])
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
        else:
            if snapshot.get("display_mode"):
                self.display_mode = str(snapshot["display_mode"]).upper()
            if snapshot.get("color_theme"):
                self.color_theme = str(snapshot["color_theme"]).upper()
            if snapshot.get("art_pack"):
                self.art_pack = _norm_art_pack(snapshot["art_pack"])
            if snapshot.get("pixel_art_scene"):
                self.pixel_art_scene = str(snapshot["pixel_art_scene"]).upper()
            if snapshot.get("text_style"):
                self.text_style = str(snapshot["text_style"]).upper()
            if snapshot.get("visualizer_style"):
                self.visualizer_style = str(snapshot["visualizer_style"]).upper()
            if snapshot.get("brightness") is not None:
                try:
                    self.brightness = max(0.1, min(1.0, float(snapshot["brightness"])))
                except (TypeError, ValueError):
                    pass
            if snapshot.get("mic_sensitivity") is not None:
                try:
                    self.mic_sensitivity = max(0.2, min(3.0, float(snapshot["mic_sensitivity"])))
                except (TypeError, ValueError):
                    pass
            if snapshot.get("active_speaker_count") is not None:
                try:
                    self.active_speaker_count = int(snapshot["active_speaker_count"])
                except (TypeError, ValueError):
                    pass

            self.active = bool(snapshot.get("active", self.active))
            if snapshot.get("state"):
                self.state = str(snapshot["state"]).upper()
            self.title = str(snapshot.get("title") or "")
            self.artist = str(snapshot.get("artist") or "")
            self.album = str(snapshot.get("album") or "")
            self.speaker = str(snapshot.get("speaker") or "")
            self.is_group = bool(snapshot.get("is_group", False))
            if snapshot.get("position_sec") is not None:
                self.position_sec = float(snapshot["position_sec"])
                self._pos_anchor_ms = now_ms
            if snapshot.get("duration_sec") is not None:
                self.duration_sec = float(snapshot["duration_sec"])
            pal = snapshot.get("palette")
            if isinstance(pal, list) and len(pal) >= 3:
                self.palette = pal[:3]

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
        if action in ("b", "settings") and isinstance(overlay, dict) and overlay.get("active"):
            ov_type = overlay.get("overlay_type")
            dur = float(overlay.get("duration_sec") or 3.0)
            rem = float(overlay.get("remaining_sec") or dur)
            if ov_type == "no_music":
                return {
                    "kind": "no_music",
                    "mode": str(overlay.get("mode") or "VISUALIZER").upper(),
                    "index": int(overlay.get("index") or 0),
                    "total": int(overlay.get("total") or 3),
                    "duration_sec": dur,
                    "remaining_sec": rem,
                    "expires_ms": now_ms + int(rem * 1000),
                }
            if ov_type in ("mode", "viz_style", "art") and overlay.get("mode"):
                return {
                    "kind": ov_type,
                    "mode": str(overlay.get("mode")).upper(),
                    "index": int(overlay.get("index") or 0),
                    "total": int(overlay.get("total") or 3),
                    "duration_sec": dur,
                    "remaining_sec": rem,
                    "expires_ms": now_ms + int(rem * 1000),
                }
        return None

    def has_fresh_remote_bands(self, now_ms=None, max_age_ms=1500):
        if self.remote_bands is None and self.remote_bands_seq is None:
            return False
        if now_ms is None:
            now_ms = _ticks_ms()
        age_ms = _ticks_diff(now_ms, self.remote_bands_ms)
        return 0 <= age_ms <= max_age_ms

    def sample_remote_bands(self, now_ms=None):
        """Return linearly interpolated 16-band frame from `remote_bands_seq` or fallback."""
        seq = self.remote_bands_seq
        if seq is None:
            return self.remote_bands
        n_frames = len(seq) // 16
        if n_frames <= 0:
            return self.remote_bands
        if now_ms is None:
            now_ms = _ticks_ms()
        elapsed_ms = _ticks_diff(now_ms, self.remote_bands_ms)
        if elapsed_ms < 0:
            elapsed_ms = 0
        f_pos = (elapsed_ms * self.remote_bands_fps) / 1000.0
        if f_pos >= n_frames - 1:
            idx0 = n_frames - 1
            idx1 = idx0
            frac = 0.0
        else:
            idx0 = int(f_pos)
            idx1 = idx0 + 1
            frac = f_pos - idx0

        off0 = idx0 * 16
        off1 = idx1 * 16
        out = self._interp_bands
        inv255 = 1.0 / 255.0
        if frac <= 0.0:
            for i in range(16):
                out[i] = seq[off0 + i] * inv255
        else:
            one_m = 1.0 - frac
            for i in range(16):
                out[i] = (seq[off0 + i] * one_m + seq[off1 + i] * frac) * inv255
        return out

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
            "art_pack": self.art_pack,
            "pixel_art_scene": self.pixel_art_scene,
            "text_style": self.text_style,
            "visualizer_style": self.visualizer_style,
            "brightness": self.brightness,
            "palette": self.palette,
        }


def _wifi_diag():
    try:
        import network

        sta = network.WLAN(network.STA_IF)
        try:
            rssi = sta.status("rssi")
        except Exception:
            rssi = "?"
        return "conn=" + str(sta.isconnected()) + " st=" + str(sta.status()) + " rssi=" + str(rssi)
    except Exception:
        return "wifi=host"


class SyncClient:
    """Asyncio HTTP/1.1 client for the Raspberry Pi 5 YouTube Music backend."""

    def __init__(
        self,
        backend_url,
        device_id,
        device_name="YTM Matrix",
        firmware_version="0.1.0",
        firmware_build=None,
        timeout_sec=2.5,
    ):
        self.backend_url = (backend_url or "").strip().rstrip("/")
        self.device_id = device_id
        self.device_name = device_name
        self.firmware_version = firmware_version
        self.firmware_build = firmware_build
        self.timeout_sec = timeout_sec
        self.host, self.port, self.base_path = parse_http_url(self.backend_url)
        self._addr = None
        self._sock = None
        self._lock = asyncio.Lock()
        self._compact_endpoints = True
        self._last_status = None

    def close(self):
        """Close the persistent keep-alive socket if open."""
        sock = self._sock
        self._sock = None
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass

    def set_backend_url(self, backend_url):
        self.close()
        self.backend_url = (backend_url or "").strip().rstrip("/")
        self.host, self.port, self.base_path = parse_http_url(self.backend_url)
        self._addr = None

    async def _async_connect(self, addr, deadline_ms):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setblocking(False)
        try:
            try:
                sock.connect(addr)
            except OSError as exc:
                err = exc.args[0] if exc.args else None
                if err not in _NONBLOCK_ERRNOS:
                    raise

            while True:
                if _ticks_diff(_ticks_ms(), deadline_ms) >= 0:
                    raise OSError(110, "ETIMEDOUT")
                _, w, e = select.select([], [sock], [sock], 0)
                if e:
                    raise OSError(110, "ETIMEDOUT")
                if w:
                    return sock
                await asyncio.sleep(0.02)
        except Exception:
            try:
                sock.close()
            except Exception:
                pass
            raise

    async def _async_sendall(self, sock, data, deadline_ms):
        sent = 0
        total = len(data)
        while sent < total:
            if _ticks_diff(_ticks_ms(), deadline_ms) >= 0:
                raise OSError(110, "ETIMEDOUT")
            _, w, e = select.select([], [sock], [sock], 0)
            if e:
                raise OSError(104, "ECONNRESET")
            if not w:
                await asyncio.sleep(0.02)
                continue
            try:
                n = sock.send(data[sent:])
            except OSError as exc:
                err = exc.args[0] if exc.args else None
                if err in _NONBLOCK_ERRNOS:
                    await asyncio.sleep(0.02)
                    continue
                raise
            if not n:
                raise OSError(104, "ECONNRESET")
            sent += n

    async def _async_recv_response(self, sock, deadline_ms):
        buf = bytearray()
        eof = False
        while True:
            if _ticks_diff(_ticks_ms(), deadline_ms) >= 0:
                raise OSError(110, "ETIMEDOUT")
            r, _, e = select.select([sock], [], [sock], 0)
            if e:
                raise OSError(104, "ECONNRESET")
            if not r:
                await asyncio.sleep(0.02)
                continue
            try:
                chunk = sock.recv(1024)
            except OSError as exc:
                err = exc.args[0] if exc.args else None
                if err in _NONBLOCK_ERRNOS:
                    await asyncio.sleep(0.02)
                    continue
                raise
            if not chunk:
                eof = True
                break
            buf.extend(chunk)
            if _is_http_response_complete(buf):
                break
        return buf, eof

    async def _request_json(
        self,
        method,
        path,
        json_body=None,
        retries=1,
        idempotent=True,
        timeout_sec=None,
    ):
        self._last_status = None
        full_path = self.base_path + path
        body_bytes = b""
        headers = [
            method + " " + full_path + " HTTP/1.1",
            "Host: " + self.host + ":" + str(self.port),
            "Accept: application/json",
            "Connection: keep-alive",
        ]
        if json_body is not None:
            body_bytes = json.dumps(json_body).encode("utf-8")
            headers.append("Content-Type: application/json")
            headers.append("Content-Length: " + str(len(body_bytes)))
        elif method == "POST":
            headers.append("Content-Length: 0")

        req_bytes = ("\r\n".join(headers) + "\r\n\r\n").encode("utf-8") + body_bytes
        eff_timeout = self.timeout_sec if timeout_sec is None else timeout_sec
        timeout_ms = int(eff_timeout * 1000)

        async with self._lock:
            for attempt in range(retries + 1):
                stage = "dns"
                reused = self._sock is not None
                deadline_ms = _ticks_ms() + timeout_ms
                try:
                    if not reused:
                        if self._addr is None:
                            self._addr = socket.getaddrinfo(self.host, self.port)[0][-1]
                        stage = "connect"
                        self._sock = await self._async_connect(self._addr, deadline_ms)

                    stage = "send"
                    await self._async_sendall(self._sock, req_bytes, deadline_ms)

                    stage = "recv"
                    buf, eof = await self._async_recv_response(self._sock, deadline_ms)

                    if eof and len(buf) == 0:
                        self.close()
                        if attempt < retries and (idempotent or reused):
                            continue
                        print("Sync err: eof", self.host, self.port, full_path, _wifi_diag())
                        return None

                    stage = "parse"
                    if len(buf) > 4096 or (hasattr(gc, "mem_free") and gc.mem_free() < 32768):
                        gc.collect()
                    status, resp_headers, resp_body = parse_http_response(buf)
                    buf = None
                    self._last_status = status
                    conn_hdr = resp_headers.get("connection", "").lower()
                    has_len = (
                        "content-length" in resp_headers
                        or "chunked" in resp_headers.get("transfer-encoding", "").lower()
                    )
                    if eof or conn_hdr == "close" or not has_len:
                        self.close()

                    if status < 200 or status >= 300:
                        print("HTTP status:", status, full_path)
                        return None
                    if not resp_body:
                        return {}
                    return json.loads(resp_body.decode("utf-8"))
                except Exception as exc:
                    self.close()
                    self._addr = None
                    err = exc.args[0] if getattr(exc, "args", None) else None
                    can_retry = attempt < retries and (
                        idempotent
                        or stage in ("dns", "connect")
                        or (reused and stage in ("send", "recv") and err in (104, 32, 103))
                    )
                    if can_retry:
                        gc.collect()
                        await asyncio.sleep(0.05 if reused else 0.15)
                        continue
                    print("Sync err:", stage, self.host, self.port, full_path, exc, _wifi_diag())
                    return None

    async def register(self, ip_addr):
        """Send `POST /api/devices/register` and return registration config or None."""
        payload = {
            "device_id": self.device_id,
            "name": self.device_name,
            "ip": ip_addr or "",
            "firmware_version": self.firmware_version,
            "matrix": {"width": 32, "height": 32},
            "capabilities": ["rgb888_art", "max9814_mic", "ota"],
        }
        if self.firmware_build:
            payload["firmware_build"] = self.firmware_build
        return await self._request_json(
            "POST", "/api/devices/register", json_body=payload, retries=1, idempotent=True
        )

    async def fetch_now_playing(self):
        """Poll `GET /api/device/now-playing`."""
        path = "/api/device/now-playing"
        if self.device_id:
            path = path + "?device_id=" + str(self.device_id)
        return await self._request_json("GET", path, retries=1, idempotent=True)

    async def report_ota_status(self, job_id, status, detail="", version_str=""):
        """Best-effort `POST /api/ota/status` to report boot_ok or rollback."""
        payload = {
            "device_id": self.device_id,
            "job_id": job_id or "",
            "status": status,
            "detail": detail or "",
            "version": version_str or "",
        }
        return await self._request_json(
            "POST",
            "/api/ota/status",
            json_body=payload,
            retries=1,
            idempotent=True,
            timeout_sec=3.5,
        )

    async def send_button(self, action):
        """Send button action via compact `/api/device/button/{action}` with 404 fallback."""
        if self._compact_endpoints:
            resp = await self._request_json(
                "POST",
                "/api/device/button/" + action,
                retries=1,
                idempotent=False,
                timeout_sec=3.5,
            )
            if resp is not None or self._last_status != 404:
                return resp
            self._compact_endpoints = False
        return await self._request_json(
            "POST",
            "/api/hardware/button/" + action,
            retries=1,
            idempotent=False,
            timeout_sec=3.5,
        )

    async def update_settings(self, patch):
        """Send idempotent partial update via compact `/api/device/settings` with 404 fallback."""
        if self._compact_endpoints:
            resp = await self._request_json(
                "POST",
                "/api/device/settings",
                json_body=patch,
                retries=2,
                idempotent=True,
                timeout_sec=3.5,
            )
            if resp is not None or self._last_status != 404:
                return resp
            self._compact_endpoints = False
        return await self._request_json(
            "POST",
            "/api/settings",
            json_body=patch,
            retries=2,
            idempotent=True,
            timeout_sec=3.5,
        )
