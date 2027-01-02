"""CAN Shield: default-deny capability policy and runtime resource limits.

This module is a first security layer for the Python-hosted prototype. It is
not an OS sandbox: process isolation and syscall mediation must be provided
by the eventual platform runtime/operating system.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import FrozenSet
import math


KNOWN_CAPABILITIES: FrozenSet[str] = frozenset({
    "filesystem.read", "filesystem.write", "filesystem.list", "network.connect",
    "process.spawn", "console.write", "console.read", "device.camera", "device.microphone",
    "device.location", "device.notifications", "device.bluetooth",
    "hardware.memory", "hardware.port", "hardware.cpu",
})


@dataclass(frozen=True)
class SecurityPolicy:
    """Least-privilege policy. No OS capabilities are granted by default."""
    max_steps: int = 100_000
    max_call_depth: int = 128
    max_collection_items: int = 10_000
    max_string_chars: int = 1_000_000
    max_integer_bits: int = 4_096
    max_source_chars: int = 2_000_000
    max_tokens: int = 200_000
    max_parse_depth: int = 128
    max_output_chars: int = 1_000_000
    granted_capabilities: FrozenSet[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        limits = {
            "max_steps": self.max_steps,
            "max_call_depth": self.max_call_depth,
            "max_collection_items": self.max_collection_items,
            "max_string_chars": self.max_string_chars,
            "max_integer_bits": self.max_integer_bits,
            "max_source_chars": self.max_source_chars,
            "max_tokens": self.max_tokens,
            "max_parse_depth": self.max_parse_depth,
            "max_output_chars": self.max_output_chars,
        }
        for name, value in limits.items():
            if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
                raise ValueError(f"{name} pozitif bir tam sayı olmalı.")
        unknown = set(self.granted_capabilities) - KNOWN_CAPABILITIES
        if unknown:
            raise ValueError("Bilinmeyen CAN yetenekleri: " + ", ".join(sorted(unknown)))

    def allows(self, capability: str) -> bool:
        return capability in self.granted_capabilities

    def require(self, capability: str) -> None:
        if capability not in KNOWN_CAPABILITIES:
            raise SecurityError(f"Tanınmayan yetenek: {capability}")
        if not self.allows(capability):
            raise SecurityError(
                f"İzin reddedildi: '{capability}' yeteneği proje tarafından talep edilmedi/izin verilmedi."
            )


class SecurityError(Exception):
    """Raised when a program violates CAN Shield policy."""


class SecurityContext:
    def __init__(self, policy: SecurityPolicy):
        self.policy = policy
        self.steps = 0
        self.call_depth = 0

    def tick(self, count: int = 1) -> None:
        self.steps += count
        if self.steps > self.policy.max_steps:
            raise SecurityError("İşlem bütçesi aşıldı; program durduruldu.")

    def enter_call(self) -> None:
        self.call_depth += 1
        if self.call_depth > self.policy.max_call_depth:
            self.call_depth -= 1
            raise SecurityError("Fonksiyon çağrı derinliği sınırını aştı.")

    def leave_call(self) -> None:
        self.call_depth = max(0, self.call_depth - 1)

    def validate_value(self, value) -> None:
        """Bound primitive values and recursively validate containers."""
        if isinstance(value, bool) or value is None:
            return
        if isinstance(value, int):
            if value.bit_length() > self.policy.max_integer_bits:
                raise SecurityError("Tam sayı boyutu güvenlik sınırını aştı.")
            return
        if isinstance(value, float):
            if not math.isfinite(value):
                raise SecurityError("Sonlu olmayan sayısal değer reddedildi.")
            return
        if isinstance(value, str):
            if len(value) > self.policy.max_string_chars:
                raise SecurityError("Metin boyutu güvenlik sınırını aştı.")
            return
        if isinstance(value, list):
            if len(value) > self.policy.max_collection_items:
                raise SecurityError("Liste eleman sayısı güvenlik sınırını aştı.")
            for item in value:
                self.validate_value(item)
            return
        # No user-defined Python objects may cross into the language runtime.
        raise SecurityError(f"Güvenli olmayan veri türü reddedildi: {type(value).__name__}")


def validate_capability_manifest(manifest: dict) -> FrozenSet[str]:
    """Validate the minimal, portable project permission manifest."""
    if not isinstance(manifest, dict):
        raise SecurityError("Güvenlik bildirimi bir nesne olmalı.")
    # The legacy OMNIX format id is accepted only so the migration tool can read old manifests.
    if manifest.get("format") not in ("can-capabilities-v1", "omnix-capabilities-v1"):
        raise SecurityError("Desteklenmeyen yetenek bildirimi biçimi.")
    requested = manifest.get("capabilities", [])
    if not isinstance(requested, list) or any(not isinstance(x, str) for x in requested):
        raise SecurityError("capabilities bir metin listesi olmalı.")
    if len(requested) != len(set(requested)):
        raise SecurityError("Aynı yetenek birden fazla kez yazılamaz.")
    unknown = set(requested) - KNOWN_CAPABILITIES
    if unknown:
        raise SecurityError("Bilinmeyen yetenek: " + ", ".join(sorted(unknown)))
    # A manifest only declares intent. It never grants permission by itself.
    return frozenset(requested)
