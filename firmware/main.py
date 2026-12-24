"""Immutable Safe-Boot Watchdog (NEVER overwritten by OTA).

If an OTA update crashes on boot, restores .bak files, blacklists the broken
job_id in ota_blocked.json, and reboots.
"""

import json
import os
import time

OTA_PENDING_FILE = "ota_pending.json"
OTA_BLOCKED_FILE = "ota_blocked.json"


def _exists(path):
    try:
        os.stat(path)
        return True
    except OSError:
        return False


def _reset():
    from machine import reset

    reset()


def _rollback(pending, error=""):
    for entry in pending.get("files", []):
        name = entry.get("name", "")
        if not name:
            continue
        bak = name + ".bak"
        if entry.get("existed") and _exists(bak):
            if _exists(name):
                try:
                    os.remove(name)
                except Exception:
                    pass
            try:
                os.rename(bak, name)
            except Exception:
                pass
        elif _exists(name):
            try:
                os.remove(name)
            except Exception:
                pass
    try:
        with open(OTA_BLOCKED_FILE, "w") as bf:
            json.dump(
                {
                    "job_id": pending.get("job_id", ""),
                    "version": pending.get("version", ""),
                    "error": str(error)[:120],
                    "reported": False,
                },
                bf,
            )
    except Exception:
        pass
    try:
        os.remove(OTA_PENDING_FILE)
    except Exception:
        pass


def _boot():
    pending = None
    if _exists(OTA_PENDING_FILE):
        try:
            with open(OTA_PENDING_FILE, "r") as pf:
                pending = json.load(pf)
            attempts = int(pending.get("attempts", 0))
            if attempts >= 2:
                _rollback(pending, "boot_attempts_exceeded")
                _reset()
                return
            pending["attempts"] = attempts + 1
            with open(OTA_PENDING_FILE, "w") as pf:
                json.dump(pending, pf)
        except Exception:
            pending = None

    try:
        import app

        app.run_app()
    except Exception as exc:
        print("Boot crash:", exc)
        if pending is not None:
            _rollback(pending, "{}: {}".format(type(exc).__name__, exc))
            _reset()
            return
        time.sleep(3)
        _reset()


if __name__ == "__main__":
    _boot()
