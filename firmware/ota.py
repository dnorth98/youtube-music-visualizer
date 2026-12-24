"""Lightweight HTTP LAN OTA updater with SHA-256 verification and rollback support."""

import binascii
import gc
import hashlib
import json
import os
import socket
import time

from sync_client import parse_http_url
import version

OTA_PENDING_FILE = "ota_pending.json"
OTA_BLOCKED_FILE = "ota_blocked.json"
IMMUTABLE_FILES = ("main.py", "boot.py", "config.json")
_ALLOWED_NAME_CHARS = "abcdefghijklmnopqrstuvwxyz0123456789_."


def file_exists(path):
    try:
        os.stat(path)
        return True
    except OSError:
        return False


def is_safe_ota_filename(name):
    if not isinstance(name, str) or not (1 <= len(name) <= 48):
        return False
    if not name.endswith(".py") or name in IMMUTABLE_FILES:
        return False
    if "/" in name or "\\" in name or ".." in name:
        return False
    for ch in name:
        if ch not in _ALLOWED_NAME_CHARS:
            return False
    return True


def sha256_file(path):
    if not file_exists(path):
        return None
    h = hashlib.sha256()
    try:
        with open(path, "rb") as handle:
            while True:
                buf = handle.read(512)
                if not buf:
                    break
                h.update(buf)
        return binascii.hexlify(h.digest()).decode()
    except Exception:
        return None


def compute_local_build_id(file_names=None):
    names = sorted(file_names if file_names is not None else version.OTA_ALLOWED_FILES)
    h = hashlib.sha256()
    for name in names:
        digest = sha256_file(name) or ""
        h.update((name + ":" + digest + "\n").encode("utf-8"))
    return binascii.hexlify(h.digest()).decode()[:12]


def get_blocked_job():
    try:
        with open(OTA_BLOCKED_FILE, "r") as handle:
            data = json.load(handle)
        return str(data.get("job_id", "")) or None
    except Exception:
        return None


def consume_unreported_rollback():
    """Return and mark as reported any rollback recorded in ota_blocked.json."""
    try:
        with open(OTA_BLOCKED_FILE, "r") as handle:
            data = json.load(handle)
        if not isinstance(data, dict) or not data.get("job_id") or data.get("reported"):
            return None
        data["reported"] = True
        with open(OTA_BLOCKED_FILE, "w") as handle:
            json.dump(data, handle)
        return data
    except Exception:
        return None


def confirm_boot_ok():
    """Clear pending OTA marker and .bak files after a clean boot + registration."""
    if not file_exists(OTA_PENDING_FILE):
        return None
    job_id = None
    try:
        with open(OTA_PENDING_FILE, "r") as handle:
            pending = json.load(handle)
        job_id = str(pending.get("job_id", "")) or None
        for entry in pending.get("files", []):
            bak = str(entry.get("name", "")) + ".bak"
            if bak and file_exists(bak):
                try:
                    os.remove(bak)
                except Exception:
                    pass
    except Exception:
        pass
    try:
        os.remove(OTA_PENDING_FILE)
    except Exception:
        pass
    if file_exists(OTA_BLOCKED_FILE):
        try:
            os.remove(OTA_BLOCKED_FILE)
        except Exception:
            pass
    return job_id


def _reset_device():
    from machine import reset

    reset()


def _decode_chunked(body_bytes):
    out = bytearray()
    idx = 0
    total = len(body_bytes)
    while idx < total:
        line_end = body_bytes.find(b"\r\n", idx)
        if line_end < 0:
            break
        size_hex = body_bytes[idx:line_end].split(b";", 1)[0].strip()
        if not size_hex:
            break
        chunk_size = int(size_hex, 16)
        idx = line_end + 2
        if chunk_size == 0:
            break
        out.extend(body_bytes[idx : idx + chunk_size])
        idx += chunk_size + 2
    return bytes(out)


class HttpOtaUpdater:
    """Downloads changed firmware files over plain LAN HTTP from the backend."""

    def __init__(self, backend_url, device_id, display=None, brightness=0.8, timeout_sec=10):
        self.backend_url = (backend_url or "").strip().rstrip("/")
        self.host, self.port, self.base_path = parse_http_url(self.backend_url)
        self.device_id = device_id
        self.display = display
        self.brightness = brightness
        self.timeout_sec = timeout_sec

    def _open_socket(self, timeout=None):
        gc.collect()
        addr = socket.getaddrinfo(self.host, self.port)[0][-1]
        sock = socket.socket()
        sock.settimeout(self.timeout_sec if timeout is None else timeout)
        sock.connect(addr)
        return sock

    def _recv_some(self, sock, size):
        if hasattr(sock, "recv"):
            return sock.recv(size)
        return sock.read(size)

    def _send_all(self, sock, data):
        if hasattr(sock, "sendall"):
            sock.sendall(data)
        else:
            sock.write(data)

    def _read_http_head(self, sock):
        buf = bytearray()
        while b"\r\n\r\n" not in buf:
            chunk = self._recv_some(sock, 256)
            if not chunk:
                raise OSError("OTA HTTP EOF")
            buf.extend(chunk)
            if len(buf) > 4096:
                raise OSError("OTA header too large")
        hdr_end = buf.find(b"\r\n\r\n")
        head_bytes = bytes(buf[:hdr_end])
        rest = bytes(buf[hdr_end + 4 :])
        lines = head_bytes.split(b"\r\n")
        parts = lines[0].split(b" ", 2)
        status_code = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 0
        headers = {}
        for line in lines[1:]:
            if b":" in line:
                k, v = line.split(b":", 1)
                headers[k.strip().lower().decode("utf-8", "ignore")] = v.strip().decode(
                    "utf-8", "ignore"
                )
        return status_code, headers, rest

    def _fetch_json(self, path):
        sock = None
        try:
            sock = self._open_socket()
            full_path = self.base_path + path
            req = (
                "GET {} HTTP/1.1\r\n"
                "Host: {}:{}\r\n"
                "Accept: application/json\r\n"
                "Connection: close\r\n\r\n"
            ).format(full_path, self.host, self.port)
            self._send_all(sock, req.encode("utf-8"))
            status, headers, rest = self._read_http_head(sock)
            chunks = [rest] if rest else []
            while True:
                data = self._recv_some(sock, 1024)
                if not data:
                    break
                chunks.append(data)
            body = b"".join(chunks)
            if "chunked" in headers.get("transfer-encoding", "").lower():
                body = _decode_chunked(body)
            if status != 200:
                raise ValueError("HTTP {}".format(status))
            return json.loads(body.decode("utf-8"))
        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass
            gc.collect()

    def _post_status(self, job_id, status, detail="", version_str="", progress=None):
        sock = None
        try:
            payload = {
                "device_id": self.device_id,
                "job_id": job_id or "",
                "status": status,
                "detail": detail or "",
                "version": version_str or "",
            }
            if progress is not None:
                payload["progress"] = progress
            body_bytes = json.dumps(payload).encode("utf-8")
            sock = self._open_socket(timeout=4)
            full_path = self.base_path + "/api/ota/status"
            req = (
                "POST {} HTTP/1.1\r\n"
                "Host: {}:{}\r\n"
                "Content-Type: application/json\r\n"
                "Content-Length: {}\r\n"
                "Connection: close\r\n\r\n"
            ).format(full_path, self.host, self.port, len(body_bytes))
            self._send_all(sock, req.encode("utf-8") + body_bytes)
            self._recv_some(sock, 256)
        except Exception:
            pass
        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass
            gc.collect()

    def _download_file(self, name, new_path):
        sock = None
        h = hashlib.sha256()
        try:
            sock = self._open_socket(timeout=12)
            full_path = self.base_path + "/api/ota/file/" + name
            req = (
                "GET {} HTTP/1.1\r\n"
                "Host: {}:{}\r\n"
                "Connection: close\r\n\r\n"
            ).format(full_path, self.host, self.port)
            self._send_all(sock, req.encode("utf-8"))
            status, headers, rest = self._read_http_head(sock)
            if status != 200:
                raise ValueError("HTTP {}".format(status))
            is_chunked = "chunked" in headers.get("transfer-encoding", "").lower()

            with open(new_path, "wb") as out_f:
                if not is_chunked:
                    if rest:
                        out_f.write(rest)
                        h.update(rest)
                    while True:
                        data = self._recv_some(sock, 1024)
                        if not data:
                            break
                        out_f.write(data)
                        h.update(data)
                else:
                    cbuf = bytearray(rest)
                    while True:
                        while b"\r\n" not in cbuf:
                            more = self._recv_some(sock, 512)
                            if not more:
                                break
                            cbuf.extend(more)
                        le = cbuf.find(b"\r\n")
                        if le < 0:
                            break
                        sz_hex = bytes(cbuf[:le]).split(b";", 1)[0].strip()
                        cbuf = bytearray(cbuf[le + 2 :])
                        if not sz_hex:
                            continue
                        csz = int(sz_hex, 16)
                        if csz == 0:
                            break
                        while len(cbuf) < csz + 2:
                            more = self._recv_some(sock, min(1024, (csz + 2) - len(cbuf)))
                            if not more:
                                raise OSError("Chunked EOF")
                            cbuf.extend(more)
                        piece = bytes(cbuf[:csz])
                        cbuf = bytearray(cbuf[csz + 2 :])
                        out_f.write(piece)
                        h.update(piece)
        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass
            gc.collect()
        return binascii.hexlify(h.digest()).decode()

    def _cleanup_new(self, files):
        for entry in files:
            new_path = str(entry.get("name", "")) + ".new"
            if new_path != ".new" and file_exists(new_path):
                try:
                    os.remove(new_path)
                except Exception:
                    pass

    def _draw_progress(self, done, total):
        if self.display is None:
            return
        c = self.display.canvas
        c.clear()
        cyan = (0, 235, 255)
        self.display._draw_corner_brackets(cyan, (255, 255, 255), bottom_y=31)
        c.draw_centered_text("OTA", 4, cyan)
        c.draw_centered_text("{}/{}".format(done, total), 12, (255, 255, 255))
        c.fill_rect(4, 22, 24, 5, (40, 48, 64))
        fill_w = 24 if total <= 0 else min(24, max(0, (done * 24) // total))
        if fill_w > 0:
            c.fill_rect(4, 22, fill_w, 5, cyan)
        self.display._present_canvas(self.brightness)

    def _draw_status(self, line1, line2, color):
        if self.display is None:
            return
        self.display.render_status_screen(
            line1, line2, color=color, t_sec=0.0, brightness=self.brightness
        )

    def run(self, job_id=None):
        needed = []
        target_job_id = str(job_id or "")
        try:
            manifest = self._fetch_json("/api/ota/manifest")
            target_job_id = str(job_id or manifest.get("job_id") or "")
            if not target_job_id:
                return False

            blocked = get_blocked_job()
            if blocked and blocked == target_job_id:
                self._post_status(target_job_id, "rollback_blocked", "previously_rolled_back")
                return False

            for entry in manifest.get("files", []):
                name = entry.get("name", "")
                if not is_safe_ota_filename(name):
                    continue
                if sha256_file(name) != entry.get("sha256"):
                    needed.append(entry)

            manifest_ver = str(manifest.get("version", "") or "")
            if not needed:
                self._post_status(target_job_id, "up_to_date", version_str=manifest_ver)
                self._draw_status("OTA", "CURRENT", (45, 230, 120))
                time.sleep(1)
                return False

            self._post_status(
                target_job_id,
                "downloading",
                detail="{} files".format(len(needed)),
                version_str=manifest_ver,
                progress=0.0,
            )
            self._draw_progress(0, len(needed))

            for idx, entry in enumerate(needed):
                name = entry["name"]
                new_path = name + ".new"
                digest = self._download_file(name, new_path)
                if digest != entry.get("sha256"):
                    self._cleanup_new(needed)
                    self._post_status(
                        target_job_id, "error", detail="sha256_mismatch:" + name
                    )
                    self._draw_status("OTA ERR", "CHECKSUM", (255, 60, 60))
                    time.sleep(2)
                    return False
                self._draw_progress(idx + 1, len(needed))

            pending_files = []
            for entry in needed:
                name = entry["name"]
                bak_path = name + ".bak"
                new_path = name + ".new"
                existed = file_exists(name)
                if file_exists(bak_path):
                    os.remove(bak_path)
                if existed:
                    os.rename(name, bak_path)
                os.rename(new_path, name)
                pending_files.append({"name": name, "existed": existed})

            pending = {
                "job_id": target_job_id,
                "version": manifest_ver,
                "build_id": str(manifest.get("build_id", "") or ""),
                "attempts": 0,
                "files": pending_files,
            }
            with open(OTA_PENDING_FILE, "w") as handle:
                json.dump(pending, handle)

            self._post_status(
                target_job_id, "rebooting", version_str=manifest_ver, progress=1.0
            )
            self._draw_status("OTA OK", "REBOOT", (45, 230, 120))
            time.sleep(1)
            _reset_device()
            return True
        except Exception as exc:
            self._cleanup_new(needed)
            self._post_status(target_job_id, "error", detail=str(exc)[:120])
            self._draw_status("OTA ERR", "FAILED", (255, 60, 60))
            time.sleep(2)
            return False
