"""Engine selection for running a .can file (0.15.0).

- auto (default): lower the program to CAN IR and run it on the bytecode VM when it
  is inside the lowered subset. Otherwise run it on the interpreter.
- interp: always the interpreter (the reference engine).
- vm: the VM only. A program outside the lowered subset is an error.

Syntax and IR verification errors are not hidden by the fallback: they are CANError
and propagate. Only LowerError ("valid CAN, not in the lowered subset") falls back.
"""
from __future__ import annotations

from .bytecode import VM, compile_module
from .ir.core import CANModule
from pathlib import Path

from .imports import expand_imports
from .lower import TOPLEVEL, LowerError, lower_statements
from .compiler.lexer import lex
from .compiler.parser import Parser
from .runtime import Interpreter
from .security import SecurityPolicy

PROGRAM_STEPS = 200_000_000   # for a program someone started: a loop that never ends stops after a few seconds (2.18.18)
ENGINES = ("auto", "interp", "vm", "wasm", "native")


def load_program(source: str, root=None) -> list:
    """Parse a program and expand its imports (imports need a project root)."""
    tokens = lex(source)
    program = Parser(tokens).parse()
    if root is not None:
        program = expand_imports(program, Path(root), tokens)
    return program


def try_lower(source: str, root=None) -> CANModule | None:
    """The verified IR module, or None when the program is outside the lowered subset."""
    try:
        return lower_statements(load_program(source, root))
    except LowerError:
        return None


def run_program(source: str, grants=frozenset(), sandbox=".can_sandbox",
                output=print, engine: str = "auto", root=None, reader=None, prompt_sink=None, machine=None, max_steps=None) -> str:
    """Run a whole program. Returns the engine that ran it: 'interp' or 'vm'.

    root: the project directory; imports are resolved inside it."""
    if engine not in ENGINES:
        raise ValueError(f"Bilinmeyen motor: {engine}")
    if engine == "native":
        from .native.x86 import run_x86
        module = lower_statements(load_program(source, root))
        run_x86(module, frozenset(grants), output, sandbox=sandbox)
        return "native"
    if engine == "wasm":
        from .native.wasm import run_wasm
        module = lower_statements(load_program(source, root))
        run_wasm(module, frozenset(grants), output)
        return "wasm"
    if engine != "interp":
        module = try_lower(source, root) if engine == "auto" else lower_statements(load_program(source, root))
        if module is not None:
            vm = VM(compile_module(module), granted=frozenset(grants), output=output, sandbox=sandbox, reader=reader,
                    prompt_sink=prompt_sink, machine=machine, max_steps=max_steps)
            vm.call(TOPLEVEL, [])
            return "vm"
        if engine == "vm":
            raise LowerError("Bu program VM alt kümesinin dışında; --engine interp kullanın.")
    policy = SecurityPolicy(granted_capabilities=frozenset(grants))
    Interpreter(output=output, policy=policy, filesystem_root=sandbox, reader=reader,
                prompt_sink=prompt_sink).run_statements(
        load_program(source, root))
    return "interp"
