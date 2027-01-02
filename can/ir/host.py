"""Host side of CAN IR system calls, shared by the evaluator and the VM.

Capability checks happen here, before any effect. File access goes through the
same SandboxFileSystem adapter the interpreter uses, so both engines apply the
same path, symlink, size and UTF-8 rules.
"""
from __future__ import annotations

from ..filesystem import SandboxFileSystem
from ..security import SecurityError, SecurityPolicy
from .core import IRRuntimeError
from .machine import Machine

MAX_TEXT_CHARS = 1_000_000


def stdin_line() -> str:
    """One line from standard input, without its line break. End of input is a runtime error."""
    import sys
    try:
        line = sys.stdin.readline()
    except UnicodeDecodeError as exc:
        raise IRRuntimeError("Girdi geçerli UTF-8 metni değil.") from exc
    if line == "":
        raise IRRuntimeError("Girdi sonuna ulaşıldı (EOF).")
    return line.rstrip("\r\n")


def stdout_prompt(text: str) -> None:
    """Write a prompt without a line break, then flush so the user sees it before typing."""
    import sys
    sys.stdout.write(text)
    sys.stdout.flush()


class Host:
    def __init__(self, granted=frozenset(), output=None, sandbox=None, reader=None, prompt_sink=None, machine=None):
        self.reader = reader or stdin_line
        self.prompt_sink = prompt_sink or stdout_prompt
        self.granted = frozenset(granted)
        self.printed: list[str] = []
        self.output = output if output is not None else self.printed.append
        self.sandbox = sandbox
        self._machine = machine
        self._filesystem_adapter = None

    @property
    def machine(self):
        # Ordinary programs never touch the simulated 16 MiB memory.
        if self._machine is None:
            self._machine = Machine()
        return self._machine

    @machine.setter
    def machine(self, value):
        self._machine = value

    def _filesystem(self) -> SandboxFileSystem:
        if self._filesystem_adapter is None:
            if self.sandbox is None:
                raise IRRuntimeError("Dosya sistemi kökü (sandbox) verilmedi.")
            policy = SecurityPolicy(granted_capabilities=self.granted)
            self._filesystem_adapter = SandboxFileSystem(policy, self.sandbox)
        return self._filesystem_adapter

    def invoke(self, spec, args: list):
        if spec.capability is not None and spec.capability not in self.granted:
            raise IRRuntimeError(f"İzin reddedildi: '{spec.capability}' yeteneği verilmedi.")
        if spec.name.startswith(("mem.", "port.", "text.")):
            return self._hardware(spec.name, args)
        try:
            if spec.name == "console.read":
                return self.reader()
            if spec.name == "console.prompt":
                self.prompt_sink(str(args[0]))
                return None
            if spec.name == "console.print":
                self.output(str(args[0]))
                return None
            if spec.name == "fs.exists":
                return self._filesystem().file_exists(args[0])
            if spec.name == "fs.read":
                return self._filesystem().read_text(args[0])
            if spec.name == "fs.write":
                return self._filesystem().write_text(args[0], args[1])
            if spec.name == "net.get":
                from ..netclient import NetError, http_get
                try:
                    return http_get(args[0])
                except NetError as exc:
                    raise IRRuntimeError(f"web_al: {exc}") from exc
            if spec.name == "net.post":
                from ..netclient import NetError, http_post
                try:
                    return http_post(args[0], args[1])
                except NetError as exc:
                    raise IRRuntimeError(f"web_gonder: {exc}") from exc
            if spec.name == "time.now":
                import time
                return int(time.time())
            if spec.name == "fs.list":
                return self._filesystem().list_directory(args[0] if args else ".")
        except SecurityError as exc:
            raise IRRuntimeError(str(exc)) from exc
        raise IRRuntimeError(f"Uygulanmayan sistem çağrısı: {spec.name}")

    def _hardware(self, name, args):
        """Memory, ports and byte-level text helpers (decision 0034)."""
        kind, _, op = name.partition(".")
        if kind in ("cpu", "task", "fn"):
            raise IRRuntimeError(f"'{name}' yalnızca freestanding yerel kodda çalışır (--engine native ile önyüklenen çekirdek).")
        if kind == "text":
            if op == "bytes":
                return len(args[0].encode("utf-8"))
            if op == "byte":
                raw = args[0].encode("utf-8")
                if not 0 <= args[1] < len(raw):
                    raise IRRuntimeError(f"Bayt indeksi sınır dışı: {args[1]}")
                return raw[args[1]]
            if not 0 <= args[0] <= 0x10FFFF or 0xD800 <= args[0] <= 0xDFFF:
                raise IRRuntimeError(f"Geçersiz karakter kodu: {args[0]}")
            return chr(args[0])
        if op == "text":
            address, count = args
            if not 0 <= count <= MAX_TEXT_CHARS:
                raise IRRuntimeError("Bellek metni uzunluğu sınır dışı: " + str(count))
            self.machine._check(address, count)
            raw = bytes(self.machine.ram[address:address + count])
            try:
                return raw.decode("utf-8")
            except UnicodeDecodeError:
                raise IRRuntimeError("Bellek metni UTF-8 olmalı.") from None
        width = int(op.lstrip("readwit")) // 8
        if kind == "port" and not 0 <= args[0] < 65536:
            raise IRRuntimeError(f"Port numarası sınır dışı: {args[0]}")
        if op.startswith("read"):
            return self.machine.read(args[0], width) if kind == "mem" else self.machine.port_read(args[0], width)
        value = args[1]
        if kind == "mem":
            self.machine._check(args[0], width)
        if not 0 <= value < 1 << (8 * width):
            raise IRRuntimeError(f"Tam sayı taşması (u{8 * width}).")
        if kind == "mem":
            self.machine.write(args[0], width, value)
        else:
            self.machine.port_write(args[0], width, value)
        return None
