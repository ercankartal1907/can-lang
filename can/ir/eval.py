"""Reference evaluator for CAN IR. It checks lowering against the interpreter.

It is not a backend. It is slow, has a step budget and a call-depth limit, and
it traps on 64-bit integer overflow (the Python interpreter does not).
"""
from __future__ import annotations

import math

from dataclasses import dataclass

from .core import BlockRef, CANModule, FuncRef, IRRuntimeError, Literal, SysRef, TypeKind, VarRef
from .host import Host
from .syscalls import SYSCALLS
from .validate import validate_module

INT_MIN, INT_MAX = -(1 << 63), (1 << 63) - 1
MAX_STEPS = 1_000_000
MAX_DEPTH = 256


class IREvaluator:
    def __init__(self, module: CANModule, granted=frozenset(), output=None, sandbox=None, reader=None,
                 prompt_sink=None):
        validate_module(module)
        self.module = module
        self.functions = {fn.name: fn for fn in module.functions}
        self.steps = 0
        self.host = Host(granted, output, sandbox, reader, prompt_sink)
        self.granted = self.host.granted
        self.printed = self.host.printed

    def call(self, name: str, args: list):
        self.steps = 0
        return self._call(name, list(args), 0)

    def _call(self, name, args, depth):
        if depth > MAX_DEPTH:
            raise IRRuntimeError("Çağrı derinliği sınırı aşıldı.")
        fn = self.functions.get(name)
        if fn is None:
            raise IRRuntimeError(f"Tanımsız fonksiyon: {name}")
        if len(args) != len(fn.parameters):
            raise IRRuntimeError(f"{name}: {len(fn.parameters)} argüman bekleniyor.")
        env: dict = {}
        for (pname, ptype), value in zip(fn.parameters, args):
            _check_value(value, ptype, f"{name}/{pname}")
            env[pname] = value
        blocks = {b.name: b for b in fn.blocks}
        block, prev = fn.blocks[0], None
        while True:
            # All phis read the incoming values first, then write them together.
            phi_values = {}
            for ins in block.instructions:
                if ins.opcode != "phi":
                    break
                pairs = ins.operands[1:]
                chosen = None
                for i in range(0, len(pairs), 2):
                    if pairs[i + 1].name == prev:
                        chosen = pairs[i]
                        break
                if chosen is None:
                    raise IRRuntimeError(f"{name}/{block.name}: phi için öncül bulunamadı.")
                phi_values[ins.result] = self._value(chosen, env)
            env.update(phi_values)

            next_block = None
            for ins in block.instructions:
                self._tick()
                op = ins.opcode
                if op == "phi":
                    continue
                if op == "const":
                    env[ins.result] = ins.operands[0].value
                elif op in ("add", "sub", "mul", "div", "mod"):
                    a = self._value(ins.operands[0], env)
                    b = self._value(ins.operands[1], env)
                    env[ins.result] = _arith(op, a, b)
                elif op in ("eq", "ne", "lt", "le", "gt", "ge"):
                    a = self._value(ins.operands[0], env)
                    b = self._value(ins.operands[1], env)
                    env[ins.result] = {"eq": a == b, "ne": a != b, "lt": a < b,
                                       "le": a <= b, "gt": a > b, "ge": a >= b}[op]
                elif op == "and":
                    env[ins.result] = self._value(ins.operands[0], env) and self._value(ins.operands[1], env)
                elif op == "or":
                    env[ins.result] = self._value(ins.operands[0], env) or self._value(ins.operands[1], env)
                elif op == "not":
                    env[ins.result] = not self._value(ins.operands[0], env)
                elif op in ("text_starts", "text_ends"):
                    text = self._value(ins.operands[0], env)
                    part = self._value(ins.operands[1], env)
                    if not isinstance(text, str) or not isinstance(part, str):
                        raise IRRuntimeError("başlar/biter: argümanlar metin olmalı.")
                    env[ins.result] = text.startswith(part) if op == "text_starts" else text.endswith(part)
                elif op == "text_contains":
                    haystack = self._value(ins.operands[0], env)
                    needle = self._value(ins.operands[1], env)
                    if not isinstance(haystack, str) or not isinstance(needle, str):
                        raise IRRuntimeError("içerir: argümanlar metin olmalı.")
                    env[ins.result] = needle in haystack
                elif op == "make_closure":
                    target = self._value(ins.operands[0], env)
                    captured = tuple(self._value(o, env) for o in ins.operands[1:])
                    env[ins.result] = Closure(target, captured)
                elif op == "call_value":
                    name = self._value(ins.operands[0], env)
                    args_now = [self._value(o, env) for o in ins.operands[1:]]
                    if isinstance(name, Closure):
                        args_now = list(name.captured) + args_now
                        name = name.name
                    if not isinstance(name, str) or name not in self.functions:
                        raise IRRuntimeError(f"Tanımsız işlev değeri: {name!r}")
                    result = self._call(name, args_now, depth + 1)
                    if ins.result is not None:
                        env[ins.result] = result
                elif op == "call":
                    callee = ins.operands[0]
                    assert isinstance(callee, FuncRef)
                    args_now = [self._value(o, env) for o in ins.operands[1:]]
                    result = self._call(callee.name, args_now, depth + 1)
                    if ins.result is not None:
                        env[ins.result] = result
                elif op == "list_make":
                    items = [self._value(o, env) for o in ins.operands]
                    if len(items) > MAX_COLLECTION_ITEMS:
                        raise IRRuntimeError("Liste eleman sayısı sınırı aşıldı.")
                    env[ins.result] = items
                elif op == "list_get":
                    env[ins.result] = _index(self._value(ins.operands[0], env),
                                             self._value(ins.operands[1], env))
                elif op == "list_set":
                    env[ins.result] = _list_set(self._value(ins.operands[0], env),
                                                self._value(ins.operands[1], env),
                                                self._value(ins.operands[2], env))
                elif op == "len":
                    env[ins.result] = len(self._value(ins.operands[0], env))
                elif op in ("to_text", "to_int", "to_float", "text_upper", "text_lower", "text_trim"):
                    env[ins.result] = convert(op, self._value(ins.operands[0], env))
                elif op == "syscall":
                    self._syscall(ins, env)
                elif op == "branch":
                    next_block = ins.operands[0].name
                    break
                elif op == "conditional_branch":
                    cond = self._value(ins.operands[0], env)
                    next_block = (ins.operands[1] if cond else ins.operands[2]).name
                    break
                elif op == "return":
                    if not ins.operands:
                        return None
                    return self._value(ins.operands[0], env)
                else:
                    raise IRRuntimeError(f"Desteklenmeyen opcode: {op}")
            if next_block is None:
                raise IRRuntimeError(f"{name}/{block.name}: terminator yok.")
            prev, block = block.name, blocks[next_block]

    def _value(self, operand, env):
        if isinstance(operand, Literal):
            return operand.value
        if isinstance(operand, VarRef):
            if operand.name in env:
                return env[operand.name]
            if operand.name in self.module.constants:
                return self.module.constants[operand.name].value
        raise IRRuntimeError(f"Değer çözülemedi: {operand!r}")

    def _syscall(self, ins, env):
        spec = SYSCALLS[ins.operands[0].name]
        args = [self._value(o, env) for o in ins.operands[1:]]
        result = self.host.invoke(spec, args)
        if spec.result is not None:
            env[ins.result] = result

    def _tick(self):
        self.steps += 1
        if self.steps > MAX_STEPS:
            raise IRRuntimeError("İşlem bütçesi aşıldı.")


def _check_value(value, ctype, where):
    kind = ctype.kind
    if kind is TypeKind.ARRAY and isinstance(value, list):
        if len(value) > MAX_COLLECTION_ITEMS:
            raise IRRuntimeError(f"{where}: liste argümanı sınırı aşıyor.")
        for item in value:
            _check_value(item, ctype.element, where)
        return
    if kind is TypeKind.BOOL and isinstance(value, bool):
        return
    if kind is TypeKind.INT and isinstance(value, int) and not isinstance(value, bool):
        if not INT_MIN <= value <= INT_MAX:
            raise IRRuntimeError(f"{where}: tam sayı taşması.")
        return
    if kind is TypeKind.FLOAT and isinstance(value, float) and math.isfinite(value):
        return
    if kind is TypeKind.FUNCTION and (isinstance(value, str) or isinstance(value, Closure)):
        return  # a function value is the name of a top-level function (checked at the call)
    if kind is TypeKind.STRING and isinstance(value, str):
        if len(value) > MAX_STRING_CHARS:
            raise IRRuntimeError(f"{where}: metin argümanı sınırı aşıyor.")
        return
    raise IRRuntimeError(f"{where}: argüman türü {ctype.kind.value} bekleniyor.")


@dataclass(frozen=True)
class Closure:
    """A runtime function value with captured values (0.44.0, decision 0006). The captured
    values come first when the closure is called."""
    name: str
    captured: tuple


MAX_STRING_CHARS = 1_000_000
MAX_COLLECTION_ITEMS = 10_000


MAX_CONVERT_TEXT = 128  # same bound as the interpreter for numeric conversions


def turkish_upper(text: str) -> str:
    """Upper case with Turkish rules: i -> İ, ı -> I (0015)."""
    return text.replace("i", "İ").replace("ı", "I").upper()


def turkish_lower(text: str) -> str:
    """Lower case with Turkish rules: I -> ı, İ -> i (0015)."""
    return text.replace("I", "ı").replace("İ", "i").lower()


def convert(op, value):
    """Shared by the evaluator and the VM. Mirrors the interpreter's builtins."""
    if op == "text_trim":
        if not isinstance(value, str):
            raise IRRuntimeError("kırp: argüman metin olmalı.")
        return value.strip()
    if op in ("text_upper", "text_lower"):
        if not isinstance(value, str):
            raise IRRuntimeError("Büyük/küçük harf dönüşümü metin ister.")
        text = turkish_upper(value) if op == "text_upper" else turkish_lower(value)
        if len(text) > MAX_STRING_CHARS:
            raise IRRuntimeError("Metin dönüşümü sınırı aşıldı.")
        return text
    if op == "to_text":
        text = str(value)
        if len(text) > MAX_STRING_CHARS:
            raise IRRuntimeError("Metin dönüşümü sınırı aşıldı.")
        return text
    if op == "to_int":
        if isinstance(value, str):
            if len(value) > MAX_CONVERT_TEXT:
                raise IRRuntimeError("Sayısal dönüşüm girdisi sınırı aşıldı.")
            try:
                result = int(value)
            except ValueError as exc:
                raise IRRuntimeError("Tam sayıya dönüştürülemedi.") from exc
        elif isinstance(value, float):
            if not math.isfinite(value):
                raise IRRuntimeError("Sonlu olmayan ondalık tam sayıya dönüştürülemez.")
            result = int(value)
        else:
            result = int(value)
        if not INT_MIN <= result <= INT_MAX:
            raise IRRuntimeError("Tam sayı taşması (64 bit).")
        return result
    if op == "to_float":
        if isinstance(value, str):
            if len(value) > MAX_CONVERT_TEXT:
                raise IRRuntimeError("Sayısal dönüşüm girdisi sınırı aşıldı.")
            try:
                result = float(value)
            except ValueError as exc:
                raise IRRuntimeError("Ondalık sayıya dönüştürülemedi.") from exc
        else:
            result = float(value)
        if not math.isfinite(result):
            raise IRRuntimeError("Sonlu olmayan ondalık sonuç.")
        return result
    raise IRRuntimeError(f"Bilinmeyen dönüşüm: {op}")


def _list_set(container, index, value):
    """Copy-on-write: the input list is never changed."""
    _index(container, index)  # type and bounds check
    updated = list(container)
    updated[index] = value
    return updated


def _index(container, index):
    if isinstance(index, bool) or not isinstance(index, int):
        raise IRRuntimeError("Liste indeksi tam sayı olmalı.")
    if not 0 <= index < len(container):
        raise IRRuntimeError(f"Liste indeksi sınır dışı: {index}")
    return container[index]


def _arith(op, a, b):
    if isinstance(a, str):
        # only `add` (concatenation) reaches here; the verifier rejects the rest
        if len(a) + len(b) > MAX_STRING_CHARS:
            raise IRRuntimeError("Metin birleştirme sınırı aşıldı.")
        return a + b
    if isinstance(a, float):
        if op == "add": result = a + b
        elif op == "sub": result = a - b
        elif op == "mul": result = a * b
        elif op == "div":
            if b == 0:
                raise IRRuntimeError("Sıfıra bölme.")
            result = a / b
        else:
            raise IRRuntimeError("mod yalnızca tam sayılarda.")
        if not math.isfinite(result):
            raise IRRuntimeError("Sonlu olmayan ondalık sonuç.")
        return result
    if op == "add": result = a + b
    elif op == "sub": result = a - b
    elif op == "mul": result = a * b
    elif op == "div":
        if b == 0:
            raise IRRuntimeError("Sıfıra bölme.")
        # IR integer division truncates toward zero.
        quotient = abs(a) // abs(b)
        result = quotient if (a >= 0) == (b >= 0) else -quotient
    else:  # mod
        if b == 0:
            raise IRRuntimeError("Sıfıra bölme.")
        result = a % b
    if not INT_MIN <= result <= INT_MAX:
        raise IRRuntimeError("Tam sayı taşması (64 bit).")
    return result
