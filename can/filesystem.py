"""Capability-gated filesystem adapter for the CAN 0.23.0 prototype.

This adapter is deliberately small: UTF-8 text files only, no shell access,
no arbitrary host paths, and no implicit directory creation.
"""
from __future__ import annotations

import os
import stat
from pathlib import Path, PurePosixPath, PureWindowsPath

from .security import SecurityError, SecurityPolicy


class SandboxFileSystem:
    def __init__(self, policy: SecurityPolicy, root: str | Path, max_file_bytes: int | None = None):
        self.policy = policy
        self.root = Path(root).expanduser().resolve()
        # The root is created on first use, not here: building a program must not touch the disk.
        self.max_file_bytes = max_file_bytes or policy.max_string_chars * 4
        if self.max_file_bytes <= 0:
            raise ValueError("max_file_bytes pozitif olmalı.")

    def _require(self, capability: str) -> None:
        self.policy.require(capability)

    def _resolve(self, name: str, *, must_exist: bool = False) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        if not isinstance(name, str) or not name or "\x00" in name:
            raise SecurityError("Dosya yolu boş veya geçersiz.")
        # Reject POSIX and Windows absolute paths/drives independent of host OS.
        posix = PurePosixPath(name)
        windows = PureWindowsPath(name)
        if posix.is_absolute() or windows.is_absolute() or windows.drive:
            raise SecurityError("Mutlak veya sürücü belirten yollar yasak.")
        parts = [p for p in name.replace("\\", "/").split("/") if p not in ("", ".")]
        for part in parts or [".."]:
            if part == "..":
                raise SecurityError("Sandbox dışına çıkış (..) engellendi.")
            if len(part.encode("utf-8", "surrogatepass")) > 255:        # longer than any file name
                raise SecurityError("Dosya yolu boş veya geçersiz.")

        current = self.root
        for part in parts:
            current = current / part
            # Refuse symlinks at every existing component, not just the leaf.
            if current.is_symlink():
                raise SecurityError("Sembolik bağlantılar üzerinden dosya erişimi yasak.")
        try:
            resolved = current.resolve(strict=must_exist)
        except (OSError, RuntimeError) as exc:       # not there, a file on the way, a name that is too long
            raise SecurityError("Dosya veya dizin bulunamadı.") from exc
        try:
            resolved.relative_to(self.root)
        except ValueError as exc:
            raise SecurityError("Sandbox dışına çıkış engellendi.") from exc
        if must_exist and not resolved.exists():
            raise SecurityError("Dosya veya dizin bulunamadı.")
        return resolved

    def file_exists(self, name: str) -> bool:
        self._require("filesystem.read")
        return self._resolve(name).is_file()

    def read_text(self, name: str) -> str:
        self._require("filesystem.read")
        path = self._resolve(name, must_exist=True)
        if not path.is_file():
            raise SecurityError("Yalnızca normal dosyalar okunabilir.")
        flags = os.O_RDONLY
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        if hasattr(os, "O_NONBLOCK"):
            flags |= os.O_NONBLOCK
        try:
            fd = os.open(path, flags)
            with os.fdopen(fd, "rb") as stream:
                metadata = os.fstat(stream.fileno())
                if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink > 1:
                    raise SecurityError("Yalnızca tek bağlantılı normal dosyalar okunabilir.")
                data = stream.read(self.max_file_bytes + 1)
        except OSError as exc:
            raise SecurityError(f"Dosya okunamadı: {exc}") from exc
        if len(data) > self.max_file_bytes:
            raise SecurityError("Dosya boyutu güvenlik sınırını aştı.")
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise SecurityError("Dosya geçerli UTF-8 metni değil.") from exc

    def write_text(self, name: str, content: str) -> bool:
        self._require("filesystem.write")
        if not isinstance(content, str):
            raise SecurityError("Dosyaya yalnızca metin yazılabilir.")
        data = content.encode("utf-8")
        if len(data) > self.max_file_bytes:
            raise SecurityError("Dosya boyutu güvenlik sınırını aştı.")
        path = self._resolve(name)
        if not path.parent.is_dir():
            raise SecurityError("Hedef klasör mevcut değil; CAN klasörleri kendiliğinden oluşturmaz.")
        if path.exists() and not path.is_file():
            raise SecurityError("Hedef normal bir dosya değil.")
        flags = os.O_WRONLY | os.O_CREAT
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        if hasattr(os, "O_NONBLOCK"):
            flags |= os.O_NONBLOCK
        try:
            fd = os.open(path, flags, 0o600)
            with os.fdopen(fd, "wb") as stream:
                metadata = os.fstat(stream.fileno())
                if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink > 1:
                    raise SecurityError("Yalnızca tek bağlantılı normal dosyalara yazılabilir.")
                os.ftruncate(stream.fileno(), 0)
                stream.write(data)
        except OSError as exc:
            raise SecurityError(f"Dosya yazılamadı: {exc}") from exc
        return True

    def list_directory(self, name: str = ".") -> list[str]:
        self._require("filesystem.list")
        if name in ("", "."):
            self.root.mkdir(parents=True, exist_ok=True)  # 2.10.1: an empty, not yet created sandbox lists as empty
            path = self.root
        else:
            path = self._resolve(name, must_exist=True)
        if not path.is_dir():
            raise SecurityError("Dizin listelenemedi: hedef bir klasör değil.")
        try:
            # Bound directory enumeration before constructing an unbounded list.
            names = []
            for entry in path.iterdir():
                if entry.is_symlink():
                    continue
                if len(names) >= self.policy.max_collection_items:
                    raise SecurityError("Dizin girdisi sayısı güvenlik sınırını aştı.")
                names.append(entry.name)
            # Return names only; no host paths are exposed to the program.
            return sorted(names)
        except OSError as exc:
            raise SecurityError(f"Dizin okunamadı: {exc}") from exc
