"""CAN project files: `*.canproj` (0.25.0).

A project is a JSON file in the project directory:

  {
    "format": "canproj-v1",
    "name": "demo",
    "version": "1.0.0",
    "entry": "main.can",            // relative, inside the project directory
    "sandbox": ".can_sandbox",      // relative, inside the project directory
    "permissions": ["filesystem.read"]  // REQUESTED capabilities only
  }

The manifest never grants anything. Capabilities are granted by the command line
(`--allow`), and console output is granted by default in the CLI. Requested but
ungranted capabilities are reported as a warning before the program runs.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .errors import CANError
from .security import KNOWN_CAPABILITIES

PROJECT_FORMAT = "canproj-v1"
_KEYS = {"format", "name", "version", "entry", "sandbox", "permissions"}
_REQUIRED = {"format", "name", "version", "entry"}


@dataclass(frozen=True)
class Project:
    name: str
    version: str
    root: Path
    entry: Path
    sandbox: Path
    permissions: frozenset


def _inside(root: Path, relative: str, what: str) -> Path:
    if not isinstance(relative, str):
        raise CANError(f"{what} metin olmalı.")
    if "\x00" in relative:
        raise CANError(f"{what} NUL karakteri içeremez.")
    path = Path(relative)
    if path.is_absolute() or path.drive or ".." in path.parts or not relative:
        raise CANError(f"{what} proje klasörünün içinde göreli bir yol olmalı: {relative!r}")
    resolved = (root / path).resolve()
    if root.resolve() not in resolved.parents and resolved != root.resolve():
        raise CANError(f"{what} proje klasörünün dışına çıkıyor: {relative!r}")
    return resolved


def load_project(path) -> Project:
    manifest_path = Path(path).resolve()
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CANError(f"Proje dosyası okunamadı: {exc}") from exc
    if not isinstance(data, dict):
        raise CANError("Proje dosyası bir nesne olmalı.")
    unknown = set(data) - _KEYS
    if unknown:
        raise CANError("Bilinmeyen proje alanı: " + ", ".join(sorted(unknown)))
    missing = _REQUIRED - set(data)
    if missing:
        raise CANError("Proje dosyasında eksik alan: " + ", ".join(sorted(missing)))
    if data["format"] != PROJECT_FORMAT:
        raise CANError(f"Desteklenmeyen proje biçimi: {data['format']!r} (beklenen {PROJECT_FORMAT})")
    for key in ("name", "version", "entry"):
        if not isinstance(data[key], str):
            raise CANError(f"Proje alanı metin olmalı: {key}")
    root = manifest_path.parent
    permissions = data.get("permissions", [])
    if not isinstance(permissions, list) or not all(isinstance(p, str) for p in permissions):
        raise CANError("permissions bir metin listesi olmalı.")
    unknown_caps = set(permissions) - KNOWN_CAPABILITIES
    if unknown_caps:
        raise CANError("Bilinmeyen izin: " + ", ".join(sorted(unknown_caps)))
    entry = _inside(root, data["entry"], "entry")
    if not entry.is_file():
        raise CANError(f"Giriş dosyası bulunamadı: {data['entry']}")
    sandbox = _inside(root, data.get("sandbox", ".can_sandbox"), "sandbox")
    return Project(name=data["name"], version=data["version"], root=root, entry=entry,
                   sandbox=sandbox, permissions=frozenset(permissions))
