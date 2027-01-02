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

PRINTABLE = frozenset({TypeKind.INT, TypeKind.FLOAT, TypeKind.BOOL, TypeKind.STRING, TypeKind.ARRAY, TypeKind.STRUCT, TypeKind.RESULT, TypeKind.MAP})
TEXT_ONLY = frozenset({TypeKind.STRING})
INT_ONLY = frozenset({TypeKind.INT})
INT = CANType(TypeKind.INT, bits=64, signed=True)


@dataclass(frozen=True)
class SyscallSpec:
    name: str
    capability: str | None   # None: a pure operation that needs no permission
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
    "fs.exists": SyscallSpec("fs.exists", "filesystem.read", (TEXT_ONLY,), frozenset({1}), BOOL),
    # dosya_oku / read_text
    "fs.read": SyscallSpec("fs.read", "filesystem.read", (TEXT_ONLY,), frozenset({1}), TEXT),
    # dosya_yaz / write_text
    "fs.write": SyscallSpec("fs.write", "filesystem.write", (TEXT_ONLY, TEXT_ONLY), frozenset({2}), BOOL),
    # dizin_listele / list_directory (no argument lists the sandbox root)
    "fs.list": SyscallSpec("fs.list", "filesystem.list", (TEXT_ONLY,), frozenset({0, 1}), TEXT_LIST),
    # 2.8.5, decision 0109: web_al (network.connect) and simdi (the clock, no permission)
    "net.get": SyscallSpec("net.get", "network.connect", (TEXT_ONLY,), frozenset({1}), TEXT),
    "net.post": SyscallSpec("net.post", "network.connect", (TEXT_ONLY, TEXT_ONLY), frozenset({2}), TEXT),
    "time.now": SyscallSpec("time.now", None, (), frozenset({0}), INT),
    # 0.92.0, decision 0034: raw memory and I/O ports (for kernels), pure text/byte helpers
    **{f"mem.read{w}": SyscallSpec(f"mem.read{w}", "hardware.memory", (INT_ONLY,), frozenset({1}), INT) for w in (8, 16, 32)},
    **{f"mem.write{w}": SyscallSpec(f"mem.write{w}", "hardware.memory", (INT_ONLY, INT_ONLY), frozenset({2}), None) for w in (8, 16, 32)},
    **{f"port.read{w}": SyscallSpec(f"port.read{w}", "hardware.port", (INT_ONLY,), frozenset({1}), INT) for w in (8, 16, 32)},
    **{f"port.write{w}": SyscallSpec(f"port.write{w}", "hardware.port", (INT_ONLY, INT_ONLY), frozenset({2}), None) for w in (8, 16, 32)},
    "mem.text": SyscallSpec("mem.text", "hardware.memory", (INT_ONLY, INT_ONLY), frozenset({2}), TEXT),
    # 0.101.0, decision 0042: interrupts, halting, task switching and function addresses (freestanding native code only)
    "cpu.sti": SyscallSpec("cpu.sti", "hardware.cpu", (), frozenset({0}), None),
    "cpu.cli": SyscallSpec("cpu.cli", "hardware.cpu", (), frozenset({0}), None),
    "cpu.hlt": SyscallSpec("cpu.hlt", "hardware.cpu", (), frozenset({0}), None),
    "task.switch": SyscallSpec("task.switch", "hardware.cpu", (INT_ONLY, INT_ONLY), frozenset({2}), None),
    "fn.addr": SyscallSpec("fn.addr", "hardware.cpu", (TEXT_ONLY,), frozenset({1}), INT),
    "text.byte": SyscallSpec("text.byte", None, (TEXT_ONLY, INT_ONLY), frozenset({2}), INT),
    "text.bytes": SyscallSpec("text.bytes", None, (TEXT_ONLY,), frozenset({1}), INT),
    "text.chr": SyscallSpec("text.chr", None, (INT_ONLY,), frozenset({1}), TEXT),
}
