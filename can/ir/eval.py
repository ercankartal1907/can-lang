"""Reference evaluator for CAN IR. It checks lowering against the interpreter.

It is not a backend. It is slow, has a step budget and a call-depth limit, and
it traps on 64-bit integer overflow (the Python interpreter does not).
"""
from __future__ import annotations

import math
import operator

from dataclasses import dataclass

from .core import (BIT_OPS, BlockRef, CANModule, FuncRef, IRRuntimeError, Literal, Record, Result, SysRef, TypeKind,
                   VarRef, int_range, int_type_name)
from .host import Host
from .syscalls import SYSCALLS
from .validate import validate_module

INT_MIN, INT_MAX = -(1 << 63), (1 << 63) - 1
_COMPARE = {"eq": operator.eq, "ne": operator.ne, "lt": operator.lt,
            "le": operator.le, "gt": operator.gt, "ge": operator.ge}
MAX_STEPS = 1_000_000
MAX_DEPTH = 256


class IREvaluator:
    def __init__(self, module: CANModule, granted=frozenset(), output=None, sandbox=None, reader=None,
                 prompt_sink=None, machine=None):
        validate_module(module)
        self.module = module
        self.functions = {fn.name: fn for fn in module.functions}
        self.steps = 0
        self.host = Host(granted, output, sandbox, reader, prompt_sink, machine)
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
                elif op in ("add", "sub", "mul", "div", "mod", "floordiv"):
                    a = self._value(ins.operands[0], env)
                    b = self._value(ins.operands[1], env)
                    env[ins.result] = _arith(op, a, b)
                elif op in ("eq", "ne", "lt", "le", "gt", "ge"):
                    a = self._value(ins.operands[0], env)
                    b = self._value(ins.operands[1], env)
                    env[ins.result] = _COMPARE[op](a, b)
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
                elif op == "result_ok":
                    env[ins.result] = make_ok(self._value(ins.operands[1], env))
                elif op == "result_err":
                    env[ins.result] = make_err(self._value(ins.operands[1], env))
                elif op == "result_is_ok":
                    env[ins.result] = result_is_ok(self._value(ins.operands[0], env))
                elif op == "result_value":
                    env[ins.result] = result_value(self._value(ins.operands[0], env))
                elif op == "result_error":
                    env[ins.result] = result_error(self._value(ins.operands[0], env))
                elif op in ("try_int", "try_float"):
                    env[ins.result] = try_convert(op, self._value(ins.operands[0], env))
                elif op == "map_make":
                    env[ins.result] = make_map([self._value(o, env) for o in ins.operands[1:]])
                elif op in _MAP_OPS:
                    env[ins.result] = _MAP_OPS[op](*[self._value(o, env) for o in ins.operands])
                elif op == "int_cast":
                    env[ins.result] = int_cast(self._value(ins.operands[1], env), ins.operands[0].type)
                elif op in BIT_OPS:
                    values = [self._value(o, env) for o in ins.operands[1:]]
                    env[ins.result] = bit_op(op, ins.operands[0].type, *values)
                elif op == "record_make":
                    env[ins.result] = make_record(ins.operands[0].type,
                                                  [self._value(o, env) for o in ins.operands[1:]])
                elif op == "record_get":
                    env[ins.result] = record_get(self._value(ins.operands[0], env), ins.operands[1].value)
                elif op == "record_set":
                    env[ins.result] = record_set(self._value(ins.operands[0], env), ins.operands[1].value,
                                                 self._value(ins.operands[2], env))
                elif op == "list_make":
                    items = [self._value(o, env) for o in ins.operands]
                    if len(items) > MAX_COLLECTION_ITEMS:
                        raise IRRuntimeError("Liste eleman sayısı sınırı aşıldı.")
                    env[ins.result] = items
                elif op in ("list_fill", "list_append"):
                    env[ins.result] = _list_grow(op, self._value(ins.operands[0], env), self._value(ins.operands[1], env))
                elif op == "list_get":
                    env[ins.result] = _index(self._value(ins.operands[0], env),
                                             self._value(ins.operands[1], env))
                elif op == "slice":
                    env[ins.result] = _slice(*(self._value(o, env) for o in ins.operands[1:]))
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


def make_map(flat):
    """A map from a flat [key, value, key, value, ...] list. A repeated key is a mistake (decision 0023)."""
    if len(flat) // 2 > MAX_COLLECTION_ITEMS:
        raise IRRuntimeError("Sözlük eleman sayısı sınırı aşıldı.")
    result = {}
    for key, value in zip(flat[0::2], flat[1::2]):
        if key in result:
            raise IRRuntimeError(f"Sözlük değerinde yinelenen anahtar: {key!r}")
        result[key] = value
    return result


def map_get(table, key):
    if key not in table:
        raise IRRuntimeError(f"Sözlükte anahtar yok: {key!r}")
    return table[key]


def map_set(table, key, value):
    if key not in table and len(table) >= MAX_COLLECTION_ITEMS:
        raise IRRuntimeError("Sözlük eleman sayısı sınırı aşıldı.")
    result = dict(table)
    result[key] = value
    return result


def map_remove(table, key):
    result = dict(table)
    result.pop(key, None)  # removing a key that is not there changes nothing
    return result


_MAP_OPS = {"map_get": lambda t, k: map_get(t, k), "map_set": lambda t, k, v: map_set(t, k, v),
            "map_has": lambda t, k: k in t, "map_remove": lambda t, k: map_remove(t, k),
            "map_keys": lambda t: list(t), "map_values": lambda t: list(t.values())}


def int_cast(value, ctype):
    """A checked conversion to an integer type: a value that does not fit traps (decision 0021)."""
    low, high = int_range(ctype)
    if not low <= value <= high:
        raise IRRuntimeError(f"Tam sayı taşması ({int_type_name(ctype)}).")
    return value


def _wrap(value, ctype):
    value &= (1 << ctype.bits) - 1
    if ctype.signed and value >= 1 << (ctype.bits - 1):
        value -= 1 << ctype.bits
    return value


def bit_op(op, ctype, a, b=None):
    """Bit operations. Shifting left drops the bits shifted out (the one operation that does not trap)."""
    if op == "bit_and": return a & b
    if op == "bit_or": return a | b
    if op == "bit_xor": return a ^ b
    if op == "bit_not": return _wrap(~a, ctype)
    if not 0 <= b < ctype.bits:
        raise IRRuntimeError(f"Kaydırma miktarı 0..{ctype.bits - 1} aralığında olmalı.")
    return _wrap(a << b, ctype) if op == "bit_shl" else a >> b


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
        low, high = int_range(ctype)
        if not low <= value <= high:
            raise IRRuntimeError(f"{where}: tam sayı taşması.")
        return
    if kind is TypeKind.FLOAT and isinstance(value, float) and math.isfinite(value):
        return
    if kind is TypeKind.MAP and isinstance(value, dict):
        if len(value) > MAX_COLLECTION_ITEMS:
            raise IRRuntimeError(f"{where}: sözlük argümanı sınırı aşıyor.")
        for key, item in value.items():
            _check_value(key, ctype.key, where)
            _check_value(item, ctype.element, where)
        return
    if kind is TypeKind.STRUCT and isinstance(value, Record) and value.name == ctype.name \
            and value.fields == tuple(n for n, _ in ctype.fields):
        for (fname, ftype), item in zip(ctype.fields, value.values):
            _check_value(item, ftype, f"{where}.{fname}")
        return
    if kind is TypeKind.RESULT and isinstance(value, Result):
        if value.ok:
            _check_value(value.value, ctype.element, where)
        elif not isinstance(value.value, str):
            raise IRRuntimeError(f"{where}: sonuç hata metni metin olmalı.")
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


def make_ok(value):
    return Result(True, value)


def make_err(message):
    if not isinstance(message, str):
        raise IRRuntimeError("hata: neden metin olmalı.")
    return Result(False, message)


def _result(value, where):
    if not isinstance(value, Result):
        raise IRRuntimeError(f"{where}: argüman bir sonuç olmalı.")
    return value


def result_is_ok(value):
    return _result(value, "başarılı").ok


def result_value(value):
    r = _result(value, "değer")
    if not r.ok:
        raise IRRuntimeError(f"değer: sonuç başarısız: {r.value}")
    return r.value


def result_error(value):
    r = _result(value, "hata_metni")
    if r.ok:
        raise IRRuntimeError("hata_metni: sonuç başarılı, hata metni yok.")
    return r.value


def try_convert(op, text):
    """`tam_dene` / `ondalık_dene`: the conversion of `tam_sayı` / `ondalık_sayı`, as a result."""
    if not isinstance(text, str):
        raise IRRuntimeError("tam_dene/ondalık_dene: argüman metin olmalı.")
    try:
        if len(text) > MAX_CONVERT_TEXT:
            raise ValueError
        if op == "try_int":
            number = int(text)
            if not INT_MIN <= number <= INT_MAX:
                raise ValueError
        else:
            number = float(text)
            if not math.isfinite(number):
                raise ValueError
    except ValueError:
        return Result(False, "Tam sayıya dönüştürülemedi." if op == "try_int" else "Ondalık sayıya dönüştürülemedi.")
    return Result(True, number)


def make_record(rtype, values):
    """Shared by the evaluator and the VM (0.77.0)."""
    return Record(rtype.name, tuple(n for n, _ in rtype.fields), tuple(values))


def record_get(record, field):
    if not isinstance(record, Record) or field not in record.fields:
        raise IRRuntimeError(f"Kayıt alanı okunamadı: {field}")
    return record.values[record.fields.index(field)]


def record_set(record, field, value):
    """A new record; the input is never changed."""
    if not isinstance(record, Record) or field not in record.fields:
        raise IRRuntimeError(f"Kayıt alanı değiştirilemedi: {field}")
    index = record.fields.index(field)
    return Record(record.name, record.fields, record.values[:index] + (value,) + record.values[index + 1:])


def _list_set(container, index, value):
    """Copy-on-write: the input list is never changed."""
    _index(container, index)  # type and bounds check
    updated = list(container)
    updated[index] = value
    return updated


def _list_grow(op, first, second):
    """list_fill(n, value) and list_append(list, value) (2.8.0, decision 0105)."""
    if op == "list_fill":
        if first < 0 or first > MAX_COLLECTION_ITEMS:
            raise IRRuntimeError("Liste eleman sayısı sınırı aşıldı." if first > 0 else "liste_yap: eleman sayısı eksi olamaz.")
        return [second] * first
    if len(first) >= MAX_COLLECTION_ITEMS:
        raise IRRuntimeError("Liste eleman sayısı sınırı aşıldı.")
    return first + [second]


def _slice(container, start, stop):
    """container[start:stop] (2.18.18, decision 0143): past the end is cut, a negative bound is an index error."""
    if start < 0 or stop < 0:
        raise IRRuntimeError(f"Liste indeksi sınır dışı: {start if start < 0 else stop}")
    return container[start:stop]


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
    else:  # mod, floordiv: they round down, like Python
        if b == 0:
            raise IRRuntimeError("Sıfıra bölme.")
        result = a % b if op == "mod" else a // b
    if not INT_MIN <= result <= INT_MAX:
        raise IRRuntimeError("Tam sayı taşması (64 bit).")
    return result
