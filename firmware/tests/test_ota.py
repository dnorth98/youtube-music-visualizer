"""Unit tests for firmware/ota.py and the immutable safe-boot watchdog in firmware/main.py."""

import hashlib
import json
import sys

import ota


def test_is_safe_ota_filename():
    assert ota.is_safe_ota_filename("app.py") is True
    assert ota.is_safe_ota_filename("art_new.py") is True
    assert ota.is_safe_ota_filename("version.py") is True

    assert ota.is_safe_ota_filename("main.py") is False
    assert ota.is_safe_ota_filename("boot.py") is False
    assert ota.is_safe_ota_filename("config.json") is False
    assert ota.is_safe_ota_filename("../evil.py") is False
    assert ota.is_safe_ota_filename("sub/file.py") is False
    assert ota.is_safe_ota_filename("notes.txt") is False
    assert ota.is_safe_ota_filename("") is False


def test_compute_local_build_id_deterministic_and_sensitive(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "app.py").write_text("print('v1')\n", encoding="utf-8")
    (tmp_path / "version.py").write_text("FIRMWARE_VERSION = '0.2.0'\n", encoding="utf-8")

    b1 = ota.compute_local_build_id(("app.py", "version.py"))
    b2 = ota.compute_local_build_id(("version.py", "app.py"))
    assert len(b1) == 12
    assert b1 == b2

    (tmp_path / "app.py").write_text("print('v2')\n", encoding="utf-8")
    b3 = ota.compute_local_build_id(("app.py", "version.py"))
    assert b3 != b1


def test_confirm_boot_ok_and_consume_rollback(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "app.py.bak").write_text("old", encoding="utf-8")
    (tmp_path / ota.OTA_PENDING_FILE).write_text(
        json.dumps({"job_id": "0.2.0-abc123", "files": [{"name": "app.py", "existed": True}]}),
        encoding="utf-8",
    )
    (tmp_path / ota.OTA_BLOCKED_FILE).write_text(
        json.dumps({"job_id": "0.1.9-old", "reported": False, "error": "boom"}),
        encoding="utf-8",
    )

    rollback = ota.consume_unreported_rollback()
    assert rollback["job_id"] == "0.1.9-old"
    assert ota.consume_unreported_rollback() is None

    confirmed = ota.confirm_boot_ok()
    assert confirmed == "0.2.0-abc123"
    assert not (tmp_path / "app.py.bak").exists()
    assert not (tmp_path / ota.OTA_PENDING_FILE).exists()
    assert not (tmp_path / ota.OTA_BLOCKED_FILE).exists()


class _FakeSocket:
    def __init__(self, response_bytes):
        self._data = response_bytes
        self._pos = 0
        self.sent = b""
        self.closed = False

    def settimeout(self, _t):
        pass

    def connect(self, _addr):
        pass

    def sendall(self, data):
        self.sent += data

    def recv(self, size):
        if self._pos >= len(self._data):
            return b""
        chunk = self._data[self._pos : self._pos + size]
        self._pos += len(chunk)
        return chunk

    def close(self):
        self.closed = True


def _http_resp(body_bytes, status="200 OK", chunked=False):
    if not chunked:
        hdr = (
            f"HTTP/1.1 {status}\r\n"
            f"Content-Length: {len(body_bytes)}\r\n"
            "Connection: close\r\n\r\n"
        ).encode("utf-8")
        return hdr + body_bytes
    half = max(1, len(body_bytes) // 2)
    p1 = body_bytes[:half]
    p2 = body_bytes[half:]
    chunked_body = (
        f"{len(p1):x}\r\n".encode("ascii")
        + p1
        + b"\r\n"
        + (f"{len(p2):x}\r\n".encode("ascii") + p2 + b"\r\n" if p2 else b"")
        + b"0\r\n\r\n"
    )
    hdr = f"HTTP/1.1 {status}\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n".encode("utf-8")
    return hdr + chunked_body


def test_http_ota_updater_downloads_changed_files_and_resets(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "app.py").write_bytes(b"old app\n")
    unchanged_bytes = b"unchanged\n"
    (tmp_path / "version.py").write_bytes(unchanged_bytes)
    new_app_bytes = b"new app v2\n"

    manifest = {
        "available": True,
        "version": "0.2.0",
        "build_id": "abc123def456",
        "job_id": "0.2.0-abc123def456",
        "files": [
            {
                "name": "app.py",
                "sha256": hashlib.sha256(new_app_bytes).hexdigest(),
                "size": len(new_app_bytes),
            },
            {
                "name": "version.py",
                "sha256": hashlib.sha256(unchanged_bytes).hexdigest(),
                "size": len(unchanged_bytes),
            },
        ],
    }

    responses = [
        _http_resp(json.dumps(manifest).encode("utf-8")),
        _http_resp(b'{"ok":true}'),
        _http_resp(new_app_bytes, chunked=True),
        _http_resp(b'{"ok":true}'),
    ]
    opened = []

    def fake_open(_self, timeout=None):
        sock = _FakeSocket(responses.pop(0))
        opened.append(sock)
        return sock

    reset_called = []
    monkeypatch.setattr(ota.HttpOtaUpdater, "_open_socket", fake_open)
    monkeypatch.setattr(ota, "_reset_device", lambda: reset_called.append(True))
    monkeypatch.setattr(ota.time, "sleep", lambda _s: None)

    updater = ota.HttpOtaUpdater("http://192.168.1.50:8000", "dev-1")
    ok = updater.run(job_id="0.2.0-abc123def456")

    assert ok is True
    assert reset_called == [True]
    assert (tmp_path / "app.py").read_bytes() == new_app_bytes
    assert (tmp_path / "app.py.bak").read_bytes() == b"old app\n"
    pending = json.loads((tmp_path / ota.OTA_PENDING_FILE).read_text(encoding="utf-8"))
    assert pending["job_id"] == "0.2.0-abc123def456"
    assert pending["files"] == [{"name": "app.py", "existed": True}]


def test_http_ota_updater_checksum_mismatch_aborts_cleanly(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "app.py").write_bytes(b"original\n")
    manifest = {
        "available": True,
        "version": "0.2.0",
        "build_id": "abc",
        "job_id": "0.2.0-abc",
        "files": [{"name": "app.py", "sha256": "0" * 64, "size": 9}],
    }
    responses = [
        _http_resp(json.dumps(manifest).encode("utf-8")),
        _http_resp(b'{"ok":true}'),
        _http_resp(b"corrupted\n"),
        _http_resp(b'{"ok":true}'),
    ]
    monkeypatch.setattr(ota.HttpOtaUpdater, "_open_socket", lambda _s, timeout=None: _FakeSocket(responses.pop(0)))
    monkeypatch.setattr(ota, "_reset_device", lambda: (_ for _ in ()).throw(AssertionError("should not reset")))
    monkeypatch.setattr(ota.time, "sleep", lambda _s: None)

    updater = ota.HttpOtaUpdater("http://192.168.1.50:8000", "dev-1")
    ok = updater.run()

    assert ok is False
    assert (tmp_path / "app.py").read_bytes() == b"original\n"
    assert not (tmp_path / "app.py.new").exists()
    assert not (tmp_path / ota.OTA_PENDING_FILE).exists()


def test_http_ota_updater_up_to_date_and_blocked(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    data = b"same\n"
    (tmp_path / "app.py").write_bytes(data)
    manifest = {
        "available": True,
        "version": "0.2.0",
        "build_id": "abc",
        "job_id": "0.2.0-abc",
        "files": [{"name": "app.py", "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}],
    }

    responses = [
        _http_resp(json.dumps(manifest).encode("utf-8")),
        _http_resp(b'{"ok":true}'),
    ]
    monkeypatch.setattr(ota.HttpOtaUpdater, "_open_socket", lambda _s, timeout=None: _FakeSocket(responses.pop(0)))
    monkeypatch.setattr(ota.time, "sleep", lambda _s: None)

    updater = ota.HttpOtaUpdater("http://192.168.1.50:8000", "dev-1")
    assert updater.run() is False

    # Now mark job_id as blocked
    (tmp_path / ota.OTA_BLOCKED_FILE).write_text(json.dumps({"job_id": "0.2.0-abc"}), encoding="utf-8")
    responses2 = [
        _http_resp(json.dumps(manifest).encode("utf-8")),
        _http_resp(b'{"ok":true}'),
    ]
    monkeypatch.setattr(ota.HttpOtaUpdater, "_open_socket", lambda _s, timeout=None: _FakeSocket(responses2.pop(0)))
    assert updater.run(job_id="0.2.0-abc") is False


def test_watchdog_rollback_on_boot_crash_and_attempts_exceeded(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    import main as watchdog

    (tmp_path / "app.py").write_text("broken\n", encoding="utf-8")
    (tmp_path / "app.py.bak").write_text("good\n", encoding="utf-8")
    (tmp_path / watchdog.OTA_PENDING_FILE).write_text(
        json.dumps(
            {
                "job_id": "0.2.0-bad",
                "version": "0.2.0",
                "attempts": 2,
                "files": [{"name": "app.py", "existed": True}],
            }
        ),
        encoding="utf-8",
    )

    resets = []
    monkeypatch.setattr(watchdog, "_reset", lambda: resets.append(True))

    watchdog._boot()
    assert resets == [True]
    assert (tmp_path / "app.py").read_text(encoding="utf-8") == "good\n"
    assert not (tmp_path / watchdog.OTA_PENDING_FILE).exists()
    blocked = json.loads((tmp_path / watchdog.OTA_BLOCKED_FILE).read_text(encoding="utf-8"))
    assert blocked["job_id"] == "0.2.0-bad"
    assert blocked["error"] == "boot_attempts_exceeded"
    assert blocked["reported"] is False
