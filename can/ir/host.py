"""Host side of CAN IR system calls, shared by the evaluator and the VM.

Capability checks happen here, before any effect. File access goes through the
same SandboxFileSystem adapter the interpreter uses, so both engines apply the
same path, symlink, size and UTF-8 rules.
"""
from __future__ import annotations

from ..filesystem import SandboxFileSystem
from ..security import SecurityError, SecurityPolicy
from .core import IRRuntimeError


class Host:
    def __init__(self, granted=frozenset(), output=None, sandbox=None):
        self.granted = frozenset(granted)
        self.printed: list[str] = []
        self.output = output if output is not None else self.printed.append
        self.sandbox = sandbox
        self._filesystem_adapter = None

    def _filesystem(self) -> SandboxFileSystem:
        if self._filesystem_adapter is None:
            if self.sandbox is None:
                raise IRRuntimeError("Dosya sistemi kökü (sandbox) verilmedi.")
            policy = SecurityPolicy(granted_capabilities=self.granted)
            self._filesystem_adapter = SandboxFileSystem(policy, self.sandbox)
        return self._filesystem_adapter

    def invoke(self, spec, args: list):
        if spec.capability not in self.granted:
            raise IRRuntimeError(f"İzin reddedildi: '{spec.capability}' yeteneği verilmedi.")
        try:
            if spec.name == "console.print":
                self.output(str(args[0]))
                return None
            if spec.name == "fs.read":
                return self._filesystem().read_text(args[0])
            if spec.name == "fs.write":
                return self._filesystem().write_text(args[0], args[1])
            if spec.name == "fs.list":
                return self._filesystem().list_directory(args[0] if args else ".")
        except SecurityError as exc:
            raise IRRuntimeError(str(exc)) from exc
        raise IRRuntimeError(f"Uygulanmayan sistem çağrısı: {spec.name}")
