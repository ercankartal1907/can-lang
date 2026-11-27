"""CAN IR system calls. Each one names the capability it needs.

A module declares the capabilities it uses (module.capabilities). The runtime is
given a separate grant set. A call runs only when the grant covers it, so a
declaration alone never authorizes anything. Effects happen in ir/host.py.
"""
from __future__ import annotations

from dataclasses import dataclass

from .core import CANType, TypeKind

TEXT = CANType(TypeKind.STRING)
BOOL = CANType(TypeKind.BOOL)
TEXT_LIST = CANType(TypeKind.ARRAY, element=TEXT)

PRINTABLE = frozenset({TypeKind.INT, TypeKind.FLOAT, TypeKind.BOOL, TypeKind.STRING, TypeKind.ARRAY})
TEXT_ONLY = frozenset({TypeKind.STRING})


@dataclass(frozen=True)
class SyscallSpec:
    name: str
    capability: str
    args: tuple          # one frozenset of accepted TypeKind per argument position
    arities: frozenset   # accepted argument counts
    result: CANType | None


SYSCALLS = {
    # yazdır / print
    "console.print": SyscallSpec("console.print", "console.write", (PRINTABLE,), frozenset({1}), None),
    # satır_oku / read_line: one line from the user (0.49.0, decision 0010)
    "console.read": SyscallSpec("console.read", "console.read", (), frozenset({0}), TEXT),
    # istem / prompt: text without a line break, flushed before the program reads (0.53.0, decision 0013)
    "console.prompt": SyscallSpec("console.prompt", "console.write", (TEXT_ONLY,), frozenset({1}), None),
    # dosya_oku / read_text
    "fs.read": SyscallSpec("fs.read", "filesystem.read", (TEXT_ONLY,), frozenset({1}), TEXT),
    # dosya_yaz / write_text
    "fs.write": SyscallSpec("fs.write", "filesystem.write", (TEXT_ONLY, TEXT_ONLY), frozenset({2}), BOOL),
    # dizin_listele / list_directory (no argument lists the sandbox root)
    "fs.list": SyscallSpec("fs.list", "filesystem.list", (TEXT_ONLY,), frozenset({0, 1}), TEXT_LIST),
}
