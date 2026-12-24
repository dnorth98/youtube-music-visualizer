"""Backend OTA firmware manifest, file serving, and version comparison."""

from __future__ import annotations

import ast
import hashlib
import os
from pathlib import Path

from .models import OtaFileEntry, OtaManifest

IMMUTABLE_FILES: frozenset[str] = frozenset({"main.py", "boot.py", "config.json"})


def resolve_firmware_dir(override: str | Path | None = None) -> Path:
    """Locate the bundled MicroPython firmware directory."""
    if override is not None:
        return Path(override).expanduser()
    env_dir = os.environ.get("YTM_VIZ_FIRMWARE_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser()
    repo_path = Path(__file__).resolve().parents[3] / "firmware"
    if repo_path.exists():
        return repo_path
    cwd_path = Path.cwd() / "firmware"
    if cwd_path.exists():
        return cwd_path
    return repo_path


def _parse_version_module(version_py: Path) -> tuple[str, tuple[str, ...]]:
    """Safely extract FIRMWARE_VERSION and OTA_ALLOWED_FILES via AST without executing."""
    tree = ast.parse(version_py.read_text(encoding="utf-8"), filename=str(version_py))
    fw_version = ""
    allowed_files: tuple[str, ...] = ()
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name == "FIRMWARE_VERSION":
                val = ast.literal_eval(node.value)
                if isinstance(val, str):
                    fw_version = val.strip()
            elif name == "OTA_ALLOWED_FILES":
                val = ast.literal_eval(node.value)
                if isinstance(val, (tuple, list)):
                    allowed_files = tuple(str(x) for x in val if isinstance(x, str))
    return fw_version, allowed_files


def compute_build_id(file_hashes: dict[str, str], allowed_files: tuple[str, ...]) -> str:
    """Compute a deterministic 12-char build ID matching firmware/ota.py."""
    h = hashlib.sha256()
    for name in sorted(allowed_files):
        digest = file_hashes.get(name, "")
        h.update(f"{name}:{digest}\n".encode("utf-8"))
    return h.hexdigest()[:12]


class OtaManager:
    """Reads bundled firmware/version.py and serves allowlisted OTA files."""

    def __init__(self, firmware_dir: str | Path | None = None) -> None:
        self.firmware_dir = resolve_firmware_dir(firmware_dir)

    def get_manifest(self) -> OtaManifest:
        version_py = self.firmware_dir / "version.py"
        if not version_py.is_file():
            return OtaManifest(available=False)
        try:
            fw_ver, allowed = _parse_version_module(version_py)
        except Exception:
            return OtaManifest(available=False)
        if not fw_ver or not allowed:
            return OtaManifest(available=False)

        entries: list[OtaFileEntry] = []
        hashes: dict[str, str] = {}
        for name in allowed:
            if name in IMMUTABLE_FILES:
                continue
            path = self.firmware_dir / name
            if not path.is_file():
                continue
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            hashes[name] = digest
            entries.append(OtaFileEntry(name=name, sha256=digest, size=len(data)))

        build_id = compute_build_id(hashes, allowed)
        return OtaManifest(
            available=True,
            version=fw_ver,
            build_id=build_id,
            job_id=f"{fw_ver}-{build_id}",
            files=entries,
        )

    def resolve_file_path(self, filename: str) -> Path | None:
        if not filename or filename in IMMUTABLE_FILES:
            return None
        version_py = self.firmware_dir / "version.py"
        if not version_py.is_file():
            return None
        try:
            _, allowed = _parse_version_module(version_py)
        except Exception:
            return None
        if filename not in allowed:
            return None
        base_resolved = self.firmware_dir.resolve()
        candidate = (self.firmware_dir / filename).resolve()
        if candidate.parent != base_resolved or not candidate.is_file():
            return None
        return candidate

    @staticmethod
    def is_update_available(
        device_version: str,
        device_build: str | None,
        manifest: OtaManifest,
    ) -> bool:
        if not manifest.available:
            return False
        if (device_version or "").strip() != manifest.version:
            return True
        if device_build and device_build.strip() != manifest.build_id:
            return True
        return False
