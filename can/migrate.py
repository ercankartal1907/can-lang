"""OMNIX -> CAN project migration.

Copies a project tree into a NEW directory. The source is never modified or
deleted, so old projects are kept as they were.

Renamed on the way:
- *.omnix          -> *.can           (file contents are copied byte for byte)
- omnix.permissions.json -> can.permissions.json, format id converted
- .omnix_sandbox   -> .can_sandbox
- omnix_*/OMNIX_* file-name prefix -> can_
Symlinks in the source are skipped and reported, never followed.
"""
from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from .errors import CANError
from .security import SecurityError, validate_capability_manifest

LEGACY_EXT, NEW_EXT = ".omnix", ".can"
LEGACY_MANIFEST, NEW_MANIFEST = "omnix.permissions.json", "can.permissions.json"
LEGACY_SANDBOX, NEW_SANDBOX = ".omnix_sandbox", ".can_sandbox"
LEGACY_FORMAT, NEW_FORMAT = "omnix-capabilities-v1", "can-capabilities-v1"


@dataclass
class MigrationReport:
    copied: list[str] = field(default_factory=list)
    renamed: list[tuple[str, str]] = field(default_factory=list)
    manifest_converted: bool = False
    warnings: list[str] = field(default_factory=list)


def _new_part_name(part: str) -> str:
    if part == LEGACY_MANIFEST:
        return NEW_MANIFEST
    if part == LEGACY_SANDBOX:
        return NEW_SANDBOX
    for prefix in ("omnix_", "OMNIX_"):
        if part.startswith(prefix):
            return "can_" + part[len(prefix):]
    return part


def _new_file_name(name: str) -> str:
    renamed = _new_part_name(name)
    if renamed.endswith(LEGACY_EXT):
        renamed = renamed[: -len(LEGACY_EXT)] + NEW_EXT
    return renamed


def _mentions_legacy_name(path: Path) -> bool:
    if path.suffix not in (NEW_EXT, ".json", ".md", ".txt", ".py"):
        return False
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    return "OMNIX" in text or "omnix" in text


def _convert_manifest(source: Path) -> bytes:
    try:
        manifest = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CANError(f"Yetenek bildirimi okunamadı: {source}: {exc}") from exc
    try:
        requested = validate_capability_manifest(manifest)
    except SecurityError as exc:
        raise CANError(f"Yetenek bildirimi geçersiz: {exc}") from exc
    converted = dict(manifest)
    converted["format"] = NEW_FORMAT
    # Keep the declared order where it was valid; the manifest still grants nothing.
    converted["capabilities"] = [c for c in manifest.get("capabilities", []) if c in requested]
    return (json.dumps(converted, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def migrate_project(src: str | Path, dst: str | Path) -> MigrationReport:
    src_path, dst_path = Path(src), Path(dst)
    if not src_path.is_dir():
        raise CANError(f"Kaynak klasör bulunamadı: {src_path}")
    if dst_path.exists():
        raise CANError(f"Hedef zaten var, üzerine yazılmaz: {dst_path}")
    src_resolved = src_path.resolve()
    dst_resolved = dst_path.resolve()
    if dst_resolved == src_resolved or src_resolved in dst_resolved.parents:
        raise CANError("Hedef klasör kaynağın içinde olamaz.")

    report = MigrationReport()
    dst_path.mkdir(parents=True)
    for path in sorted(src_path.rglob("*")):
        rel = path.relative_to(src_path)
        if path.is_symlink():
            report.warnings.append(f"Sembolik bağlantı atlandı: {rel}")
            continue
        if "__pycache__" in rel.parts or path.suffix == ".pyc":
            continue
        new_parts = [_new_part_name(p) for p in rel.parts[:-1]]
        new_name = _new_file_name(rel.parts[-1]) if path.is_file() else _new_part_name(rel.parts[-1])
        target = dst_path.joinpath(*new_parts, new_name)
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if path.name == LEGACY_MANIFEST:
            target.write_bytes(_convert_manifest(path))
            report.manifest_converted = True
        else:
            shutil.copy2(path, target)
        report.copied.append(str(rel))
        if target.relative_to(dst_path) != rel:
            report.renamed.append((str(rel), str(target.relative_to(dst_path))))
        if _mentions_legacy_name(target):
            report.warnings.append(
                f"{rel}: içerik değiştirilmedi; eski OMNIX adı geçen metinler elle gözden geçirilmeli."
            )
    return report


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Kullanım: can migrate <eski_klasör> <yeni_klasör>")
        return 2
    try:
        report = migrate_project(argv[0], argv[1])
    except CANError as exc:
        print("CAN migration hatası:", exc)
        return 1
    print(f"{len(report.copied)} dosya kopyalandı -> {argv[1]}")
    for old, new in report.renamed:
        print(f"  {old} -> {new}")
    for warning in report.warnings:
        print("  uyarı:", warning)
    return 0
