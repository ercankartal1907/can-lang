"""WebAssembly back end (0.83.0, decision 0025).

Compiles the numeric subset of verified CAN IR (tam, ondalık, mantıksal, sabit genişlikli tam sayılar,
control flow, function calls, console.print) to a WebAssembly binary written by hand (no external
toolchain) and runs it under node. Arithmetic traps carry the same messages as the VM.

Memory (0.87.0, decision 0029): every heap value (text, list, record) carries a reference count in an
8-byte header just before the pointer. Each pointer-typed SSA value owns one reference; the compiler
drops it after its last use (found by liveness analysis) and the block goes back to a size-class free list.
"""
from __future__ import annotations

import json
import os
import shutil
import struct
import subprocess
import tempfile

from ..errors import CANError
from ..ir.core import (CANType, BIT_OPS, BlockRef, CANModule, FuncRef, Literal, SysRef, TypeKind, TypeOperand, VarRef,
                       IRRuntimeError, int_range, int_type_name)
from ..ir.eval import MAX_STRING_CHARS
from ..ir.validate import validate_module

I32, I64, F64 = 0x7F, 0x7E, 0x7C
INT_MIN = -(1 << 63)


class NativeError(CANError):
    """The program uses something the WebAssembly back end cannot represent yet."""


def _uleb(n: int) -> bytes:
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def _sleb(n: int) -> bytes:
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if (n == 0 and not b & 0x40) or (n == -1 and b & 0x40):
            out.append(b)
            return bytes(out)
        out.append(b | 0x80)


def _vec(items) -> bytes:
    items = list(items)
    return _uleb(len(items)) + b"".join(items)


def _section(sid: int, payload: bytes) -> bytes:
    return bytes([sid]) + _uleb(len(payload)) + payload


def _name(text: str) -> bytes:
    raw = text.encode()
    return _uleb(len(raw)) + raw


def _valtype(ctype) -> int:
    kind = ctype.kind
    if kind is TypeKind.INT: return I64
    if kind is TypeKind.FLOAT: return F64
    if kind is TypeKind.BOOL: return I32
    if kind is TypeKind.STRING: return I32
    if kind is TypeKind.ARRAY and ctype.element is not None:
        _valtype(ctype.element)
        return I32
    if kind is TypeKind.STRUCT:
        for _, field_type in ctype.fields: _valtype(field_type)
        return I32
    if kind is TypeKind.MAP:
        _valtype(ctype.key); _valtype(ctype.element)
        return I32
    if kind is TypeKind.RESULT:
        _valtype(ctype.element)
        return I32
    raise NativeError(f"WASM motoru bu türü henüz desteklemiyor: {kind.value}")


def _is_pointer(ctype) -> bool:
    return ctype.kind in (TypeKind.STRING, TypeKind.ARRAY, TypeKind.STRUCT, TypeKind.MAP, TypeKind.RESULT)


def _describe(ctype):
    kind = ctype.kind
    if kind is TypeKind.INT: return {"k": "int"}
    if kind is TypeKind.FLOAT: return {"k": "float"}
    if kind is TypeKind.BOOL: return {"k": "bool"}
    if kind is TypeKind.STRING: return {"k": "string"}
    if kind is TypeKind.ARRAY: return {"k": "list", "e": _describe(ctype.element)}
    if kind is TypeKind.STRUCT: return {"k": "record", "n": ctype.name, "f": [[n, _describe(t)] for n, t in ctype.fields]}
    if kind is TypeKind.MAP: return {"k": "map", "key": _describe(ctype.key), "v": _describe(ctype.element)}
    if kind is TypeKind.RESULT: return {"k": "result", "e": _describe(ctype.element)}
    raise NativeError("WASM motoru bu türü yazdıramıyor.")


class _Data:
    """Text literals: each is [byte length][char length][UTF-8 bytes], padded to 8, placed from address 8."""
    BASE = 8

    def __init__(self):
        self.blob = bytearray()
        self.index: dict[str, int] = {}
        self.types: list = []

    def addr(self, text: str) -> int:
        if text not in self.index:
            raw = text.encode()
            self.index[text] = self.BASE + len(self.blob)
            self.blob += struct.pack("<II", len(raw), len(text)) + raw
            self.blob += b"\x00" * (-len(self.blob) % 8)
        return self.index[text]

    def type_id(self, ctype) -> int:
        desc = _describe(ctype)
        if desc not in self.types: self.types.append(desc)
        return self.types.index(desc)

    def heap_start(self) -> int:
        return self.BASE + len(self.blob)

    def free_table(self) -> int:
        """Address of the free-list heads, one i32 per size class, right after the literals."""
        return self.heap_start()

    def heap_base(self) -> int:
        """First heap address. Every pointer below it is a literal and is never counted or freed."""
        return self.free_table() + 4 * SIZE_CLASSES


class _Traps:
    def __init__(self):
        self.messages: list[str] = []

    def code(self, message: str) -> int:
        if message not in self.messages:
            self.messages.append(message)
        return self.messages.index(message)


class _Drops:
    """Per-type helper functions, made on demand: drop_T(p) gives back one reference to a T and frees it
    (and drops its children) when that was the last; retain_children_T(p) adds one reference to every
    pointer inside a T, used after a copy-on-write copy."""

    def __init__(self, first_index):
        self.first = first_index
        self.entries: list[tuple[str, object]] = []
        self.index: dict[tuple[str, str], int] = {}

    def _get(self, kind, ctype):
        key = (kind, json.dumps(_describe(ctype), sort_keys=True))
        if key not in self.index:
            self.index[key] = self.first + len(self.entries)
            self.entries.append((kind, ctype))
        return self.index[key]

    def drop(self, ctype): return self._get("drop", ctype)
    def retain_children(self, ctype): return self._get("retain", ctype)


IMPORTS = [("print_i64", [I64], []), ("print_f64", [F64], []), ("print_bool", [I32], []), ("trap", [I32], []),
           ("print_list", [I32, I32], []), ("trap_at", [I32, I64], []), ("print_text", [I32], []),
           ("trap_text", [I32, I32, I32], []), ("parse_num", [I32, I32], [I32]),
           ("fmt_num", [I32, I64], [I32]), ("case_text", [I32, I32], [I32]), ("take", [I32], [I32]),
           ("eq_deep", [I32, I32, I32], [I32]), ("fmt_value", [I32, I32], [I32])]
_TRAP, _PRINT_LIST, _TRAP_AT, _PRINT_TEXT, _TRAP_TEXT, _PARSE, _FMT, _CASE, _TAKE, _EQ_DEEP, _FMT_VALUE = 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13
# internal helpers after alloc (alloc is helpers + 0); the per-type drop helpers start after them
_H_SEARCH, _H_SUBSTR, _H_WIDTH, _H_DECODE, _H_SPACE, _H_TRIM, _H_CHAR, _H_HOST = 9, 10, 11, 12, 13, 14, 15, 16
_H_DROPS = 17
CONVERT_LIMIT_MESSAGE = "Sayısal dönüşüm girdisi sınırı aşıldı."
TEXT_CONVERT_MESSAGE = "Metin dönüşümü sınırı aşıldı."
# code points Python's str.strip() removes (str.isspace): ranges (low, high)
SPACE_RANGES = [(0x09, 0x0D), (0x1C, 0x20), (0x85, 0x85), (0xA0, 0xA0), (0x1680, 0x1680), (0x2000, 0x200A),
                (0x2028, 0x2029), (0x202F, 0x202F), (0x205F, 0x205F), (0x3000, 0x3000)]
CONCAT_MESSAGE = "Metin birleştirme sınırı aşıldı."
MEMORY_LIMIT = 1 << 28
INDEX_MESSAGE = "Liste indeksi sınır dışı: {}"
MEMORY_MESSAGE = "Bellek sınırı aşıldı."
COUNT_MESSAGE = "İç bellek hatası: serbest bırakılmış değer kullanıldı."
MAP_LIMIT = 10_000         # the VM's MAX_COLLECTION_ITEMS
MAP_FULL_MESSAGE = "Sözlük eleman sayısı sınırı aşıldı."
MAP_MISSING_MESSAGE = "Sözlükte anahtar yok: {}"
MAP_DUPLICATE_MESSAGE = "Sözlük değerinde yinelenen anahtar: {}"
RESULT_FAILED_MESSAGE = "değer: sonuç başarısız: {}"
RESULT_OK_MESSAGE = "hata_metni: sonuç başarılı, hata metni yok."
TRY_INT_ERROR = "Tam sayıya dönüştürülemedi."
TRY_FLOAT_ERROR = "Ondalık sayıya dönüştürülemedi."
_TEXT = CANType(TypeKind.STRING)
_INTT = CANType(TypeKind.INT, bits=64, signed=True)
_FLOATT = CANType(TypeKind.FLOAT, bits=64, signed=True)
SIZE_CLASSES = 32          # block sizes 2**4 .. 2**28 bytes, header included
HEADER = 8                 # [reference count i32][size class i32] before every heap value

_CMP = {
    I64: {"eq": 0x51, "ne": 0x52, "lt": 0x53, "gt": 0x55, "le": 0x57, "ge": 0x59},
    F64: {"eq": 0x61, "ne": 0x62, "lt": 0x63, "gt": 0x64, "le": 0x65, "ge": 0x66},
    I32: {"eq": 0x46, "ne": 0x47},
}
OVERFLOW = "Tam sayı taşması (64 bit)."


class _FunctionCompiler:
    def __init__(self, module, function, func_index, traps, helpers):
        self.module, self.function, self.func_index, self.traps, self.helpers = module, function, func_index, traps, helpers
        self.ctype: dict = {}
        self.code = bytearray()
        self.local_index: dict[str, int] = {}
        self.local_types: list[int] = []   # types of non-parameter locals
        self.var_type: dict[str, int] = {}
        self.nparams = len(function.parameters)
        for name, ctype in function.parameters:
            self.local_index[name] = len(self.local_index)
            self.var_type[name] = _valtype(ctype)
            self.ctype[name] = ctype
        self.block_index = {b.name: i for i, b in enumerate(function.blocks)}

    # -- reference counts (decision 0029)
    def retain_index(self): return self.helpers + 3

    def is_ptr_var(self, name):
        return name in self.ctype and _is_pointer(self.ctype[name])

    def drop_var(self, name):
        if name in self.static: return
        self.get(self.local_index[name]); self.call(self.drops.drop(self.ctype[name]))

    def retain_top(self):
        """Adds a reference to the pointer on top of the stack, keeping it there."""
        self.code += b"\x22" + _uleb(self.t); self.call(self.retain_index()); self.get(self.t)

    def ptr_uses(self, ins):
        if ins.opcode == "phi": return set()
        return {o.name for o in ins.operands if isinstance(o, VarRef) and self.is_ptr_var(o.name)}

    def analyse(self):
        """Liveness of pointer values, then where each one dies. Every pointer SSA value owns one reference."""
        fn = self.function
        blocks = fn.blocks
        succ = {b.name: [] for b in blocks}
        for b in blocks:
            term = b.instructions[-1] if b.instructions else None
            if term is not None and term.opcode in ("branch", "conditional_branch"):
                succ[b.name] = [o.name for o in term.operands if isinstance(o, BlockRef)]
        if any(blocks[0].name in s for s in succ.values()):
            raise NativeError("WASM motoru giriş bloğuna dönen dalı desteklemiyor.")
        phi_defs = {b.name: {i.result for i in b.instructions if i.opcode == "phi" and self.is_ptr_var(i.result)}
                    for b in blocks}
        params = {n for n, t in fn.parameters if _is_pointer(t)}
        self.phi_uses = {}
        for b in blocks:
            for s in succ[b.name]:
                uses = set()
                for phi in (i for i in self.function.blocks[self.block_index[s]].instructions if i.opcode == "phi"):
                    inc = phi.operands[1:]
                    for k in range(0, len(inc), 2):
                        if inc[k + 1].name == b.name and isinstance(inc[k], VarRef) and self.is_ptr_var(inc[k].name):
                            uses.add(inc[k].name)
                self.phi_uses[(b.name, s)] = uses
        gen, kill = {}, {}
        for b in blocks:
            g, k = set(), set(phi_defs[b.name]) | (params if b is blocks[0] else set())
            for ins in b.instructions:
                g |= self.ptr_uses(ins) - k
                if ins.result is not None and self.is_ptr_var(ins.result): k.add(ins.result)
            gen[b.name], kill[b.name] = g, k
        live_in = {b.name: set() for b in blocks}
        live_out = {b.name: set() for b in blocks}
        changed = True
        while changed:
            changed = False
            for b in reversed(blocks):
                out = set()
                for s in succ[b.name]: out |= live_in[s] | self.phi_uses[(b.name, s)]
                inn = gen[b.name] | (out - kill[b.name])
                if out != live_out[b.name] or inn != live_in[b.name]:
                    live_out[b.name], live_in[b.name], changed = out, inn, True
        self.live_in, self.live_out = live_in, live_out
        self.deaths, self.top_deaths = {}, {}
        for b in blocks:
            live = set(live_out[b.name])
            for k in range(len(b.instructions) - 1, -1, -1):
                ins = b.instructions[k]
                if ins.opcode == "phi": continue
                uses = self.ptr_uses(ins)
                defs = {ins.result} if ins.result is not None and self.is_ptr_var(ins.result) else set()
                if ins.opcode not in ("branch", "conditional_branch", "return"):
                    self.deaths[(b.name, k)] = sorted((uses | defs) - live)
                live = (live - defs) | uses
            self.top_deaths[b.name] = sorted(phi_defs[b.name] - live)
            if b is blocks[0]:
                self.used_params = [n for n, _ in fn.parameters if n in live]
        self.static = {ins.result for b in blocks for ins in b.instructions
                       if ins.opcode == "const" and ins.result is not None and self.is_ptr_var(ins.result)}

    # -- emit helpers
    def op(self, *bytes_): self.code += bytes(bytes_)
    def get(self, i): self.code += b"\x20" + _uleb(i)
    def set(self, i): self.code += b"\x21" + _uleb(i)
    def i64c(self, v): self.code += b"\x42" + _sleb(v)
    def i32c(self, v): self.code += b"\x41" + _sleb(v)
    def f64c(self, v): self.code += b"\x44" + struct.pack("<d", v)
    def call(self, i): self.code += b"\x10" + _uleb(i)
    def new_local(self, vt):
        self.local_types.append(vt)
        return self.nparams + len(self.local_types) - 1

    def trap(self, message):
        self.i32c(self.traps.code(message))
        self.call(_TRAP)

    def trap_if(self, cond_emit, message):
        cond_emit()
        self.op(0x04, 0x40)
        self.trap(message)
        self.op(0x0B)

    # -- operands
    def operand_type(self, operand):
        if isinstance(operand, Literal): return _valtype(operand.type)
        if isinstance(operand, VarRef):
            if operand.name not in self.var_type:
                raise NativeError(f"WASM motoru bu değeri tanımıyor: {operand.name}")
            return self.var_type[operand.name]
        raise NativeError("Beklenmeyen işlenen.")

    def push(self, operand):
        if isinstance(operand, Literal):
            vt = _valtype(operand.type)
            if operand.type.kind is TypeKind.STRING: self.i32c(self.data.addr(operand.value))
            elif vt == I64: self.i64c(int(operand.value))
            elif vt == F64: self.f64c(float(operand.value))
            else: self.i32c(1 if operand.value else 0)
        elif isinstance(operand, VarRef):
            self.operand_type(operand)
            self.get(self.local_index[operand.name])
        else:
            raise NativeError("Beklenmeyen işlenen.")

    # -- whole function
    def compile(self):
        fn = self.function
        for block in fn.blocks:
            for ins in block.instructions:
                if ins.result is not None:
                    self.local_index[ins.result] = self.nparams + len(self.local_types)
                    ct = self.result_ctype(ins)
                    self.ctype[ins.result] = ct
                    self.local_types.append(_valtype(ct))
                    self.var_type[ins.result] = self.local_types[-1]
        self.pc = self.new_local(I32)
        self.p, self.q = self.new_local(I32), self.new_local(I32)
        self.a, self.b, self.r = self.new_local(I64), self.new_local(I64), self.new_local(I64)
        self.fa, self.fb, self.fr = self.new_local(F64), self.new_local(F64), self.new_local(F64)
        self.t = self.new_local(I32)
        self.n, self.s = self.new_local(I32), self.new_local(I32)
        self.analyse()
        for name in self.used_params:             # the callee owns its own reference to each argument
            self.get(self.local_index[name]); self.call(self.retain_index())
        n = len(fn.blocks)
        self.op(0x03, 0x40)                       # loop
        for _ in range(n): self.op(0x02, 0x40)    # blocks b(n-1) .. b0
        self.get(self.pc)
        self.code += b"\x0e" + _vec(_uleb(i) for i in range(n)) + _uleb(n - 1)
        for i, block in enumerate(fn.blocks):
            self.op(0x0B)                         # end of b_i
            self.block_depth = n - 1 - i
            for name in self.top_deaths[block.name]:
                self.drop_var(name)
            for k, ins in enumerate(block.instructions):
                self.instruction(ins, block)
                if ins.opcode in ("list_get", "record_get", "map_get", "result_value", "result_error") \
                        and self.is_ptr_var(ins.result) \
                        and not (ins.opcode == "list_get" and self.ctype_of(ins.operands[0]).kind is TypeKind.STRING):
                    self.get(self.local_index[ins.result]); self.call(self.retain_index())   # borrowed -> owned
                for name in self.deaths.get((block.name, k), ()):
                    self.drop_var(name)
        self.op(0x0B)                             # end loop
        self.op(0x00)                             # unreachable
        groups, last = [], None
        for t in self.local_types:
            if groups and groups[-1][1] == t: groups[-1][0] += 1
            else: groups.append([1, t])
        body = _vec(_uleb(c) + bytes([t]) for c, t in groups) + bytes(self.code) + b"\x0b"
        return _uleb(len(body)) + body

    def ctype_of(self, operand):
        if isinstance(operand, Literal): return operand.type
        if isinstance(operand, VarRef) and operand.name in self.ctype: return self.ctype[operand.name]
        raise NativeError("WASM motoru bu değeri tanımıyor.")

    def result_ctype(self, ins):
        op, o = ins.opcode, ins.operands
        if op in ("const", "phi"): return o[0].type if op == "phi" else o[0].type
        if op in ("add", "sub", "mul", "div"): return self.ctype_of(o[0])
        if op in ("mod", "len", "to_int", "bit_and", "bit_or", "bit_xor"):
            if op in ("bit_and", "bit_or", "bit_xor"): return o[0].type
            return CANType(TypeKind.INT, bits=64, signed=True)
        if op in _CMP[I64] or op in ("and", "or", "not"): return CANType(TypeKind.BOOL)
        if op in ("int_cast", "bit_not", "bit_shl", "bit_shr"): return o[0].type
        if op == "to_float": return CANType(TypeKind.FLOAT)
        if op == "record_make": return o[0].type
        if op == "record_get": return self.field(self.ctype_of(o[0]), o[1])[1]
        if op == "record_set": return self.ctype_of(o[0])
        if op == "list_make":
            if not o: raise NativeError("WASM motoru boş listeyi henüz desteklemiyor.")
            return CANType(TypeKind.ARRAY, element=self.ctype_of(o[0]))
        if op in ("result_ok", "result_err", "map_make"): return o[0].type
        if op == "result_is_ok" or op == "map_has": return CANType(TypeKind.BOOL)
        if op == "result_value": return self.ctype_of(o[0]).element
        if op == "result_error": return _TEXT
        if op == "try_int": return CANType(TypeKind.RESULT, element=_INTT)
        if op == "try_float": return CANType(TypeKind.RESULT, element=_FLOATT)
        if op == "map_get": return self.ctype_of(o[0]).element
        if op in ("map_set", "map_remove"): return self.ctype_of(o[0])
        if op == "map_keys": return CANType(TypeKind.ARRAY, element=self.ctype_of(o[0]).key)
        if op == "map_values": return CANType(TypeKind.ARRAY, element=self.ctype_of(o[0]).element)
        if op == "list_get":
            container = self.ctype_of(o[0])
            return _TEXT if container.kind is TypeKind.STRING else container.element
        if op in ("text_contains", "text_starts", "text_ends"): return CANType(TypeKind.BOOL)
        if op in ("text_trim", "text_upper", "text_lower", "to_text"): return _TEXT
        if op == "list_set": return self.ctype_of(o[0])
        if op == "call":
            callee = next((f for f in self.module.functions if f.name == o[0].name), None)
            if callee is None: raise NativeError(f"Bilinmeyen işlev: {o[0].name}")
            return callee.return_type
        raise NativeError(f"WASM motoru bu işlemi henüz desteklemiyor: {op}")

    def edge(self, source, target_name, extra):
        target = self.function.blocks[self.block_index[target_name]]
        phis = [i for i in target.instructions if i.opcode == "phi"]
        moved = set()
        for phi in phis:                          # a phi takes over the incoming reference, or copies it
            incoming = phi.operands[1:]
            value = next((incoming[k] for k in range(0, len(incoming), 2) if incoming[k + 1].name == source.name), None)
            if isinstance(value, VarRef) and self.is_ptr_var(value.name):
                if value.name in self.live_in[target_name] or value.name in moved:
                    self.get(self.local_index[value.name]); self.call(self.retain_index())
                else:
                    moved.add(value.name)
        for name in sorted(self.live_out[source.name] - self.live_in[target_name] - moved):
            self.drop_var(name)                   # live on the other edge only
        for phi in phis:
            incoming = phi.operands[1:]
            value = next((incoming[k] for k in range(0, len(incoming), 2) if incoming[k + 1].name == source.name), None)
            if value is None: raise NativeError("phi için gelen kenar yok.")
            self.push(value)
        for phi in reversed(phis):
            self.set(self.local_index[phi.result])
        self.i32c(self.block_index[target_name]); self.set(self.pc)
        self.code += b"\x0c" + _uleb(self.block_depth + extra)

    def instruction(self, ins, block):
        op, o = ins.opcode, ins.operands
        if op == "phi":
            return
        if op == "branch":
            return self.edge(block, o[0].name, 0)
        if op == "conditional_branch":
            self.push(o[0]); self.op(0x04, 0x40)
            self.edge(block, o[1].name, 1)
            self.op(0x05)
            self.edge(block, o[2].name, 1)
            self.op(0x0B)
            return
        if op == "return":
            if o: self.push(o[0])
            self.op(0x0F)
            return
        if op == "syscall":
            if o[0].name != "console.print":
                raise NativeError(f"WASM motoru bu sistem çağrısını henüz desteklemiyor: {o[0].name}")
            ct = self.ctype_of(o[1])
            vt = self.operand_type(o[1])
            self.push(o[1])
            if ct.kind is TypeKind.STRING:
                self.call(_PRINT_TEXT)
            elif ct.kind in (TypeKind.ARRAY, TypeKind.STRUCT, TypeKind.MAP, TypeKind.RESULT):
                self.i32c(self.data.type_id(ct)); self.call(_PRINT_LIST)
            else:
                self.call({I64: 0, F64: 1, I32: 2}[vt])
            return
        if op == "const":
            self.push(o[0])
        elif op in ("add", "sub", "mul", "div", "mod"):
            self.arith(op, o)
        elif op in _CMP[I64]:
            vt = self.operand_type(o[0])
            kind = self.ctype_of(o[0]).kind
            if kind in (TypeKind.ARRAY, TypeKind.STRUCT, TypeKind.MAP):
                if op not in ("eq", "ne"): raise NativeError("Liste, kayıt ve sözlükler yalnızca == ve != ile karşılaştırılır.")
                self.push(o[0]); self.push(o[1]); self.i32c(self.data.type_id(self.ctype_of(o[0]))); self.call(_EQ_DEEP)
                if op == "ne": self.op(0x45)
                if ins.result is not None: self.set(self.local_index[ins.result])
                return
            if kind is TypeKind.RESULT:
                if op not in ("eq", "ne"): raise NativeError("Sonuçlar yalnızca == ve != ile karşılaştırılır.")
                self.result_equal(o, op == "ne")
                if ins.result is not None: self.set(self.local_index[ins.result])
                return
            if kind is TypeKind.STRING:
                self.push(o[0]); self.push(o[1]); self.call(self.helpers + 1); self.i32c(0)
                self.op({"eq": 0x46, "ne": 0x47, "lt": 0x48, "gt": 0x4A, "le": 0x4C, "ge": 0x4E}[op])
                if ins.result is not None: self.set(self.local_index[ins.result])
                return
            if op not in _CMP[vt]: raise NativeError("Bu türde sıralı karşılaştırma desteklenmiyor.")
            self.push(o[0]); self.push(o[1]); self.op(_CMP[vt][op])
        elif op == "and": self.push(o[0]); self.push(o[1]); self.op(0x71)
        elif op == "or": self.push(o[0]); self.push(o[1]); self.op(0x72)
        elif op == "not": self.push(o[0]); self.op(0x45)
        elif op == "call":
            self.call_op(o)
        elif op == "int_cast":
            low, high = int_range(o[0].type)
            self.push(o[1]); self.set(self.a)
            msg = f"Tam sayı taşması ({int_type_name(o[0].type)})."
            self.trap_if(lambda: (self.get(self.a), self.i64c(low), self.op(0x53), self.get(self.a), self.i64c(high),
                                  self.op(0x55), self.op(0x72)), msg)
            self.get(self.a)
        elif op in BIT_OPS or op.startswith("bit_"):
            self.bit(op, o)
        elif op == "record_make": self.record_make(o)
        elif op == "record_get": self.record_get(o)
        elif op == "record_set": self.record_set(o)
        elif op == "list_make": self.list_make(o)
        elif op == "list_get": self.list_get(o)
        elif op == "list_set": self.list_set(o)
        elif op in ("result_ok", "result_err"): self.result_make(op == "result_ok", o)
        elif op == "result_is_ok": self.push(o[0]); self.mem(0x28, 2, 0)
        elif op == "result_value": self.result_value(o)
        elif op == "result_error": self.result_error(o)
        elif op in ("try_int", "try_float"): self.try_parse(op == "try_int", o)
        elif op == "map_make": self.map_make(o)
        elif op == "map_get": self.map_get(o)
        elif op == "map_has":
            self.push(o[0]); self.push(o[1]); self.call(self.find_index(o[0])); self.i32c(0); self.op(0x4E)
        elif op == "map_set": self.map_set(o, ins)
        elif op == "map_remove": self.map_remove(o, ins)
        elif op in ("map_keys", "map_values"):
            self.push(o[0]); self.i32c(0 if op == "map_keys" else 1); self.call(self.helpers + 8); self.set(self.p)
            if _is_pointer(self.ctype[ins.result].element):
                self.get(self.p); self.call(self.drops.retain_children(self.ctype[ins.result]))
            self.get(self.p)
        elif op in ("text_contains", "text_starts", "text_ends"):
            self.push(o[0]); self.push(o[1]); self.i32c({"text_contains": 0, "text_starts": 1, "text_ends": 2}[op])
            self.call(self.helpers + _H_SEARCH)
        elif op == "text_trim":
            self.push(o[0]); self.call(self.helpers + _H_TRIM)
        elif op in ("text_upper", "text_lower"):
            self.push(o[0]); self.i32c(0 if op == "text_upper" else 1); self.call(_CASE); self.set(self.n)
            self.trap_if(lambda: (self.get(self.n), self.i32c(0), self.op(0x48)), TEXT_CONVERT_MESSAGE)
            self.get(self.n); self.call(self.helpers + _H_HOST)
        elif op == "to_text":
            self.to_text(o[0])
        elif op == "len":
            kind = self.ctype_of(o[0]).kind
            if kind not in (TypeKind.ARRAY, TypeKind.STRING, TypeKind.MAP): raise NativeError("Bu türün uzunluğu desteklenmiyor.")
            self.push(o[0]); self.op(0x28, 2, 4 if kind is TypeKind.STRING else 0); self.op(0xAD)
        elif op == "to_int":
            self.to_int(o[0])
        elif op == "to_float" and self.ctype_of(o[0]).kind is TypeKind.STRING:
            self.parse_text(False, o[0])
        elif op == "to_float":
            vt = self.operand_type(o[0])
            self.push(o[0])
            if vt == I64: self.op(0xB9)
            elif vt == I32: self.op(0xB8)
            self.op(*[]) if vt == F64 else None
        else:
            raise NativeError(f"WASM motoru bu işlemi henüz desteklemiyor: {op}")
        if ins.result is not None:
            self.set(self.local_index[ins.result])

    def mem(self, opcode, align, offset=0):
        self.code += bytes([opcode, align]) + _uleb(offset)

    def store_slot(self, ctype, offset):
        vt = _valtype(ctype)
        self.mem({I64: 0x37, F64: 0x39, I32: 0x36}[vt], 2 if vt == I32 else 3, offset)

    def load_slot(self, ctype, offset):
        vt = _valtype(ctype)
        self.mem({I64: 0x29, F64: 0x2B, I32: 0x28}[vt], 2 if vt == I32 else 3, offset)

    def field(self, rtype, operand):
        name = operand.value
        for k, (fname, ftype) in enumerate(rtype.fields):
            if fname == name: return k, ftype
        raise NativeError(f"Kayıt alanı yok: {name}")

    def record_make(self, o):
        rtype = o[0].type
        self.i32c(8 * len(rtype.fields)); self.call(self.helpers); self.set(self.p)
        for k, (_, ftype) in enumerate(rtype.fields):
            self.get(self.p); self.push(o[1 + k])
            if _is_pointer(ftype): self.retain_top()
            self.store_slot(ftype, 8 * k)
        self.get(self.p)

    def record_get(self, o):
        k, ftype = self.field(self.ctype_of(o[0]), o[1])
        self.push(o[0]); self.load_slot(ftype, 8 * k)

    def record_set(self, o):
        rtype = self.ctype_of(o[0])
        k, ftype = self.field(rtype, o[1])
        size = 8 * len(rtype.fields)
        self.i32c(size); self.call(self.helpers); self.set(self.p)
        self.get(self.p); self.push(o[0]); self.i32c(size); self.code += b"\xfc\x0a\x00\x00"
        if any(_is_pointer(t) for _, t in rtype.fields):
            self.get(self.p); self.call(self.drops.retain_children(rtype))
        if _is_pointer(ftype):
            self.get(self.p); self.load_slot(ftype, 8 * k); self.call(self.drops.drop(ftype))
        self.get(self.p); self.push(o[2])
        if _is_pointer(ftype): self.retain_top()
        self.store_slot(ftype, 8 * k)
        self.get(self.p)

    def list_make(self, o):
        etype = self.ctype_of(o[0])
        self.i32c(8 + 8 * len(o)); self.call(self.helpers); self.set(self.p)
        self.get(self.p); self.i32c(len(o)); self.mem(0x36, 2, 0)
        for k, item in enumerate(o):
            self.get(self.p); self.push(item)
            if _is_pointer(etype): self.retain_top()
            self.store_slot(etype, 8 + 8 * k)
        self.get(self.p)

    def bounds_check(self, index_operand):
        self.push(index_operand); self.set(self.a)
        self.push(self.list_operand); self.op(0x28, 2, 0); self.op(0xAD); self.set(self.b)
        cond = lambda: (self.get(self.a), self.get(self.b), self.op(0x5A))
        cond()
        self.op(0x04, 0x40)
        self.i32c(self.traps.code(INDEX_MESSAGE)); self.get(self.a); self.call(_TRAP_AT)
        self.op(0x0B)

    def text_get(self, o):
        """text[i]: the character at i as a new text. Indexes count characters (code points)."""
        self.push(o[1]); self.set(self.a)
        self.push(o[0]); self.op(0x28, 2, 4); self.op(0xAD); self.set(self.b)
        self.get(self.a); self.get(self.b); self.op(0x5A)
        self.op(0x04, 0x40)
        self.i32c(self.traps.code(INDEX_MESSAGE)); self.get(self.a); self.call(_TRAP_AT)
        self.op(0x0B)
        self.push(o[0]); self.get(self.a); self.op(0xA7); self.call(self.helpers + _H_CHAR)

    def to_text(self, operand):
        """metin_yap for numbers, bool and text. The host formats numbers the way Python's str() does."""
        ct = self.ctype_of(operand)
        if ct.kind is TypeKind.STRING:
            self.push(operand); self.retain_top()
            return
        if ct.kind is TypeKind.BOOL:
            self.i32c(self.data.addr("True")); self.i32c(self.data.addr("False")); self.push(operand); self.op(0x1B)
            return
        if ct.kind is TypeKind.INT:
            self.i32c(0); self.push(operand)
        elif ct.kind is TypeKind.FLOAT:
            self.i32c(1); self.push(operand); self.op(0xBD)
        elif ct.kind in (TypeKind.ARRAY, TypeKind.STRUCT, TypeKind.MAP, TypeKind.RESULT):
            self.push(operand); self.i32c(self.data.type_id(ct)); self.call(_FMT_VALUE); self.set(self.n)
            self.trap_if(lambda: (self.get(self.n), self.i32c(0), self.op(0x48)), TEXT_CONVERT_MESSAGE)
            self.get(self.n); self.call(self.helpers + _H_HOST)
            return
        else:
            raise NativeError("WASM motoru metin_yap işlevini bu tür için desteklemiyor.")
        self.call(_FMT); self.set(self.n)
        self.get(self.n); self.call(self.helpers + _H_HOST)

    def parse_text(self, is_int, operand):
        """tam_sayı / ondalık_sayı on a text: the host parses (as for tam_dene) and the failures stop the program."""
        self.push(operand); self.set(self.p)
        self.trap_if(lambda: (self.get(self.p), self.op(0x28, 2, 4), self.i32c(128), self.op(0x4B)), CONVERT_LIMIT_MESSAGE)
        self.i32c(0 if is_int else 1); self.get(self.p); self.call(_PARSE); self.set(self.q)
        self.trap_if(lambda: (self.get(self.q), self.op(0x45)), TRY_INT_ERROR if is_int else TRY_FLOAT_ERROR)
        self.trap_if(lambda: (self.get(self.q), self.i32c(2), self.op(0x46)),
                     OVERFLOW if is_int else "Sonlu olmayan ondalık sonuç.")
        self.i32c(0); self.load_slot(_INTT if is_int else _FLOATT, 0)

    def list_get(self, o):
        if self.ctype_of(o[0]).kind is TypeKind.STRING:
            return self.text_get(o)
        self.list_operand = o[0]
        etype = self.ctype_of(o[0]).element
        self.bounds_check(o[1])
        self.push(o[0]); self.get(self.a); self.op(0xA7); self.i32c(8); self.op(0x6C); self.op(0x6A)
        self.load_slot(etype, 8)

    def list_set(self, o):
        self.list_operand = o[0]
        etype = self.ctype_of(o[0]).element
        self.bounds_check(o[1])
        self.get(self.b); self.op(0xA7); self.i32c(8); self.op(0x6C); self.i32c(8); self.op(0x6A); self.set(self.q)
        self.get(self.q); self.call(self.helpers); self.set(self.p)
        self.get(self.p); self.push(o[0]); self.get(self.q); self.code += b"\xfc\x0a\x00\x00"
        if _is_pointer(etype):
            self.get(self.p); self.call(self.drops.retain_children(self.ctype_of(o[0])))
            self.get(self.p); self.get(self.a); self.op(0xA7); self.i32c(8); self.op(0x6C); self.op(0x6A)
            self.load_slot(etype, 8); self.call(self.drops.drop(etype))
        self.get(self.p); self.get(self.a); self.op(0xA7); self.i32c(8); self.op(0x6C); self.op(0x6A)
        self.push(o[2])
        if _is_pointer(etype): self.retain_top()
        self.store_slot(etype, 8)
        self.get(self.p)

    # -- results (decision 0030): [tag i32 (1 = ok)][pad][payload slot], payload is the value or the error text
    def result_make(self, ok, o):
        ptype = o[0].type.element if ok else _TEXT
        self.i32c(16); self.call(self.helpers); self.set(self.p)
        self.get(self.p); self.i32c(1 if ok else 0); self.mem(0x36, 2, 0)
        self.get(self.p); self.push(o[1])
        if _is_pointer(ptype): self.retain_top()
        self.store_slot(ptype, 8)
        self.get(self.p)

    def result_value(self, o):
        self.push(o[0]); self.set(self.p)
        self.get(self.p); self.mem(0x28, 2, 0); self.op(0x45); self.op(0x04, 0x40)
        self.i32c(self.traps.code(RESULT_FAILED_MESSAGE)); self.get(self.p); self.mem(0x28, 2, 8); self.i32c(0)
        self.call(_TRAP_TEXT)
        self.op(0x0B)
        self.get(self.p); self.load_slot(self.ctype_of(o[0]).element, 8)

    def result_error(self, o):
        self.push(o[0]); self.set(self.p)
        self.get(self.p); self.mem(0x28, 2, 0); self.op(0x04, 0x40)
        self.trap(RESULT_OK_MESSAGE)
        self.op(0x0B)
        self.get(self.p); self.mem(0x28, 2, 8)

    def try_parse(self, is_int, o):
        """tam_dene / ondalık_dene: the host parses with Python's rules and leaves the number at address 0."""
        ptype = _INTT if is_int else _FLOATT
        self.i32c(0 if is_int else 1); self.push(o[0]); self.call(_PARSE); self.set(self.q)
        self.i32c(16); self.call(self.helpers); self.set(self.p)
        self.get(self.q); self.i32c(1); self.op(0x46); self.op(0x04, 0x40)
        self.get(self.p); self.i32c(1); self.mem(0x36, 2, 0)
        self.get(self.p); self.i32c(0); self.load_slot(ptype, 0); self.store_slot(ptype, 8)
        self.op(0x05)
        self.get(self.p); self.i32c(0); self.mem(0x36, 2, 0)
        self.get(self.p); self.i32c(self.data.addr(TRY_INT_ERROR if is_int else TRY_FLOAT_ERROR)); self.mem(0x36, 2, 8)
        self.op(0x0B)
        self.get(self.p)

    def result_equal(self, o, negate):
        """Two results of one type: same tag and same payload. Equal text compares by bytes."""
        etype = self.ctype_of(o[0]).element
        self.push(o[0]); self.set(self.p); self.push(o[1]); self.set(self.q)
        self.get(self.p); self.mem(0x28, 2, 0); self.get(self.q); self.mem(0x28, 2, 0); self.op(0x46)
        self.op(0x04, I32)                                   # same tag
        self.get(self.p); self.mem(0x28, 2, 0); self.op(0x04, I32)
        self.get(self.p); self.load_slot(etype, 8); self.get(self.q); self.load_slot(etype, 8)
        if etype.kind is TypeKind.STRING: self.call(self.helpers + 1); self.op(0x45)
        else: self.op({I64: 0x51, F64: 0x61, I32: 0x46}[_valtype(etype)])
        self.op(0x05)
        self.get(self.p); self.mem(0x28, 2, 8); self.get(self.q); self.mem(0x28, 2, 8); self.call(self.helpers + 1); self.op(0x45)
        self.op(0x0B)
        self.op(0x05); self.i32c(0); self.op(0x0B)
        if negate: self.op(0x45)

    # -- maps (decision 0030): [count i32][pad] then 16-byte entries (key slot, value slot) in insertion order
    def find_index(self, map_operand):
        return self.helpers + (7 if self.ctype_of(map_operand).key.kind is TypeKind.STRING else 6)

    def trap_with_key(self, message, ktype, push_key):
        self.i32c(self.traps.code(message)); push_key()
        if ktype.kind is TypeKind.STRING: self.i32c(1); self.call(_TRAP_TEXT)
        else: self.call(_TRAP_AT)

    def map_make(self, o):
        mtype = o[0].type
        n = (len(o) - 1) // 2
        if n > MAP_LIMIT: self.trap(MAP_FULL_MESSAGE)
        find = self.helpers + (7 if mtype.key.kind is TypeKind.STRING else 6)
        self.i32c(8 + 16 * n); self.call(self.helpers); self.set(self.p)
        self.get(self.p); self.i32c(0); self.mem(0x36, 2, 0)
        for k in range(n):
            key, value = o[1 + 2 * k], o[2 + 2 * k]
            self.get(self.p); self.push(key); self.call(find); self.i32c(0); self.op(0x4E); self.op(0x04, 0x40)
            self.trap_with_key(MAP_DUPLICATE_MESSAGE, mtype.key, lambda key=key: self.push(key))
            self.op(0x0B)
            self.get(self.p); self.push(key)
            if _is_pointer(mtype.key): self.retain_top()
            self.store_slot(mtype.key, 8 + 16 * k)
            self.get(self.p); self.push(value)
            if _is_pointer(mtype.element): self.retain_top()
            self.store_slot(mtype.element, 16 + 16 * k)
            self.get(self.p); self.i32c(k + 1); self.mem(0x36, 2, 0)
        self.get(self.p)

    def map_get(self, o):
        mtype = self.ctype_of(o[0])
        self.push(o[0]); self.push(o[1]); self.call(self.find_index(o[0])); self.set(self.q)
        self.get(self.q); self.i32c(0); self.op(0x48); self.op(0x04, 0x40)
        self.trap_with_key(MAP_MISSING_MESSAGE, mtype.key, lambda: self.push(o[1]))
        self.op(0x0B)
        self.push(o[0]); self.get(self.q); self.i32c(4); self.op(0x74); self.op(0x6A)
        self.load_slot(mtype.element, 16)

    def entry_address(self, index_local):
        self.get(self.p); self.get(index_local); self.i32c(4); self.op(0x74); self.op(0x6A)

    def map_set(self, o, ins):
        mtype = self.ctype_of(o[0])
        pointers = _is_pointer(mtype.key) or _is_pointer(mtype.element)
        self.push(o[0]); self.mem(0x28, 2, 0); self.set(self.n)
        self.push(o[0]); self.push(o[1]); self.call(self.find_index(o[0])); self.set(self.q)
        self.get(self.q); self.i32c(0); self.op(0x4E); self.op(0x04, 0x40)          # the key is there: replace its value
        self.get(self.n); self.i32c(4); self.op(0x74); self.i32c(8); self.op(0x6A); self.set(self.s)
        self.get(self.s); self.call(self.helpers); self.set(self.p)
        self.get(self.p); self.push(o[0]); self.get(self.s); self.code += b"\xfc\x0a\x00\x00"
        if pointers: self.get(self.p); self.call(self.drops.retain_children(mtype))
        if _is_pointer(mtype.element):
            self.entry_address(self.q); self.load_slot(mtype.element, 16); self.call(self.drops.drop(mtype.element))
        self.entry_address(self.q); self.push(o[2])
        if _is_pointer(mtype.element): self.retain_top()
        self.store_slot(mtype.element, 16)
        self.op(0x05)                                                                  # a new key goes last
        self.trap_if(lambda: (self.get(self.n), self.i32c(MAP_LIMIT), self.op(0x4F)), MAP_FULL_MESSAGE)
        self.get(self.n); self.i32c(4); self.op(0x74); self.i32c(24); self.op(0x6A); self.set(self.s)
        self.get(self.s); self.call(self.helpers); self.set(self.p)
        self.get(self.p); self.push(o[0]); self.get(self.s); self.i32c(16); self.op(0x6B); self.code += b"\xfc\x0a\x00\x00"
        if pointers: self.get(self.p); self.call(self.drops.retain_children(mtype))
        self.get(self.p); self.get(self.n); self.i32c(1); self.op(0x6A); self.mem(0x36, 2, 0)
        self.entry_address(self.n); self.push(o[1])
        if _is_pointer(mtype.key): self.retain_top()
        self.store_slot(mtype.key, 8)
        self.entry_address(self.n); self.push(o[2])
        if _is_pointer(mtype.element): self.retain_top()
        self.store_slot(mtype.element, 16)
        self.op(0x0B)
        self.get(self.p)

    def map_remove(self, o, ins):
        mtype = self.ctype_of(o[0])
        pointers = _is_pointer(mtype.key) or _is_pointer(mtype.element)
        self.push(o[0]); self.mem(0x28, 2, 0); self.set(self.n)
        self.push(o[0]); self.push(o[1]); self.call(self.find_index(o[0])); self.set(self.q)
        self.get(self.q); self.i32c(0); self.op(0x48); self.op(0x04, 0x40)          # no such key: the same map
        self.push(o[0]); self.retain_top(); self.set(self.p)
        self.op(0x05)
        self.get(self.n); self.i32c(4); self.op(0x74); self.i32c(-8); self.op(0x6A); self.call(self.helpers); self.set(self.p)
        self.get(self.p); self.get(self.n); self.i32c(1); self.op(0x6B); self.mem(0x36, 2, 0)
        self.get(self.p); self.i32c(8); self.op(0x6A)                                    # entries before it
        self.push(o[0]); self.i32c(8); self.op(0x6A)
        self.get(self.q); self.i32c(4); self.op(0x74); self.code += b"\xfc\x0a\x00\x00"
        self.entry_address(self.q); self.i32c(8); self.op(0x6A)                          # entries after it
        self.push(o[0]); self.get(self.q); self.i32c(4); self.op(0x74); self.op(0x6A); self.i32c(24); self.op(0x6A)
        self.get(self.n); self.get(self.q); self.op(0x6B); self.i32c(1); self.op(0x6B); self.i32c(4); self.op(0x74)
        self.code += b"\xfc\x0a\x00\x00"
        if pointers: self.get(self.p); self.call(self.drops.retain_children(mtype))
        self.op(0x0B)
        self.get(self.p)

    def call_op(self, o):
        callee = next(f for f in self.module.functions if f.name == o[0].name)
        for arg in o[1:]:
            self.push(arg)
        self.call(len(IMPORTS) + self.module.functions.index(callee))

    def finite_check(self):
        self.trap_if(lambda: (self.get(self.fr), self.get(self.fr), self.op(0xA1), self.f64c(0.0), self.op(0x62)),
                     "Sonlu olmayan ondalık sonuç.")

    def arith(self, op, o):
        if self.ctype_of(o[0]).kind is TypeKind.STRING:
            self.push(o[0]); self.push(o[1]); self.call(self.helpers + 2)
            return
        vt = self.operand_type(o[0])
        if vt == F64:
            self.push(o[0]); self.push(o[1]); self.set(self.fb); self.set(self.fa)
            if op == "div":
                self.trap_if(lambda: (self.get(self.fb), self.f64c(0.0), self.op(0x61)), "Sıfıra bölme.")
            if op == "mod": raise NativeError("mod yalnızca tam sayılarda.")
            self.get(self.fa); self.get(self.fb)
            self.op({"add": 0xA0, "sub": 0xA1, "mul": 0xA2, "div": 0xA3}[op])
            self.set(self.fr); self.finite_check(); self.get(self.fr)
            return
        a, b, r = self.a, self.b, self.r
        self.push(o[0]); self.push(o[1]); self.set(b); self.set(a)
        if op == "add":
            self.get(a); self.get(b); self.op(0x7C); self.set(r)
            self.trap_if(lambda: (self.get(a), self.get(r), self.op(0x85), self.get(b), self.get(r), self.op(0x85),
                                  self.op(0x83), self.i64c(0), self.op(0x53)), OVERFLOW)
            self.get(r)
        elif op == "sub":
            self.get(a); self.get(b); self.op(0x7D); self.set(r)
            self.trap_if(lambda: (self.get(a), self.get(b), self.op(0x85), self.get(a), self.get(r), self.op(0x85),
                                  self.op(0x83), self.i64c(0), self.op(0x53)), OVERFLOW)
            self.get(r)
        elif op == "mul":
            self.get(a); self.get(b); self.op(0x7E); self.set(r)
            self.get(a); self.i64c(-1); self.op(0x51); self.op(0x04, 0x40)
            self.trap_if(lambda: (self.get(b), self.i64c(INT_MIN), self.op(0x51)), OVERFLOW)
            self.op(0x05)
            self.get(a); self.i64c(0); self.op(0x52); self.op(0x04, 0x40)
            self.trap_if(lambda: (self.get(r), self.get(a), self.op(0x7F), self.get(b), self.op(0x52)), OVERFLOW)
            self.op(0x0B)
            self.op(0x0B)
            self.get(r)
        elif op == "div":
            self.trap_if(lambda: (self.get(b), self.i64c(0), self.op(0x51)), "Sıfıra bölme.")
            self.trap_if(lambda: (self.get(a), self.i64c(INT_MIN), self.op(0x51), self.get(b), self.i64c(-1), self.op(0x51),
                                  self.op(0x71)), OVERFLOW)
            self.get(a); self.get(b); self.op(0x7F)
        else:  # mod: Python floor semantics
            self.trap_if(lambda: (self.get(b), self.i64c(0), self.op(0x51)), "Sıfıra bölme.")
            self.get(a); self.get(b); self.op(0x81); self.set(r)
            self.get(r); self.i64c(0); self.op(0x52)
            self.get(r); self.get(b); self.op(0x85); self.i64c(0); self.op(0x53)
            self.op(0x71); self.op(0x04, 0x40)
            self.get(r); self.get(b); self.op(0x7C); self.set(r)
            self.op(0x0B)
            self.get(r)

    def wrap(self, ctype):
        bits = ctype.bits
        if bits >= 64: return
        if ctype.signed:
            self.i64c(64 - bits); self.op(0x86); self.i64c(64 - bits); self.op(0x87)
        else:
            self.i64c((1 << bits) - 1); self.op(0x83)

    def bit(self, op, o):
        ctype = o[0].type
        a = o[1]
        if op in ("bit_and", "bit_or", "bit_xor"):
            self.push(a); self.push(o[2]); self.op({"bit_and": 0x83, "bit_or": 0x84, "bit_xor": 0x85}[op])
        elif op == "bit_not":
            self.push(a); self.i64c(-1); self.op(0x85); self.wrap(ctype)
        else:
            self.push(a); self.set(self.a); self.push(o[2]); self.set(self.b)
            self.trap_if(lambda: (self.get(self.b), self.i64c(ctype.bits), self.op(0x5A)),
                         f"Kaydırma miktarı 0..{ctype.bits - 1} aralığında olmalı.")
            self.get(self.a); self.get(self.b)
            if op == "bit_shl":
                self.op(0x86); self.wrap(ctype)
            else:
                self.op(0x87)

    def to_int(self, operand):
        if self.ctype_of(operand).kind is TypeKind.STRING:
            return self.parse_text(True, operand)
        vt = self.operand_type(operand)
        self.push(operand)
        if vt == I64: return
        if vt == I32:
            self.op(0xAD); return
        self.set(self.fa)
        self.trap_if(lambda: (self.get(self.fa), self.get(self.fa), self.op(0xA1), self.f64c(0.0), self.op(0x62)),
                     "Sonlu olmayan ondalık tam sayıya dönüştürülemez.")
        self.trap_if(lambda: (self.get(self.fa), self.f64c(9223372036854775808.0), self.op(0x66), self.get(self.fa),
                              self.f64c(-9223372036854775808.0), self.op(0x63), self.op(0x72)), OVERFLOW)
        self.get(self.fa); self.op(0xB0)


class _Asm:
    """Tiny emitter for the internal helper functions."""

    def __init__(self):
        self.c = bytearray()

    def __call__(self, *ops):
        self.c += bytes(ops); return self
    def get(self, i): self.c += b"\x20" + _uleb(i); return self
    def set(self, i): self.c += b"\x21" + _uleb(i); return self
    def i32(self, v): self.c += b"\x41" + _sleb(v); return self
    def gget(self, i): self.c += b"\x23" + _uleb(i); return self
    def gset(self, i): self.c += b"\x24" + _uleb(i); return self
    def load(self, off=0): self.c += b"\x28\x02" + _uleb(off); return self
    def store(self, off=0): self.c += b"\x36\x02" + _uleb(off); return self
    def call(self, i): self.c += b"\x10" + _uleb(i); return self
    def trap(self, traps, msg): return self.i32(traps.code(msg)).call(_TRAP)


_G_BUMP, _G_LIVE = 0, 1


def _alloc_body(traps, free_table):
    """alloc(size) -> pointer to the payload. The block is a power of two (header included), taken from its
    size class's free list, else from the bump pointer; growth is capped at MEMORY_LIMIT. Count starts at 1."""
    a = _Asm()   # locals: 0 size, 1 total, 2 class, 3 block, 4 head address, 5 end
    a.get(0).i32(HEADER)(0x6A).set(1)
    a.get(1).i32(MEMORY_LIMIT)(0x4B, 0x04, 0x40); a.trap(traps, MEMORY_MESSAGE)(0x0B)
    a.i32(32).get(1).i32(1)(0x6B, 0x67, 0x6B).set(2)                          # class = 32 - clz(total - 1)
    a.get(2).i32(4)(0x49, 0x04, 0x40).i32(4).set(2)(0x0B)                     # at least 16 bytes
    a.i32(free_table).get(2).i32(4)(0x6C, 0x6A).set(4)
    a.get(4).load().set(3)
    a.get(3)(0x04, 0x40)                                                      # reuse a freed block
    a.get(4).get(3).load().store()
    a(0x05)                                                                   # or bump
    a.gget(_G_BUMP).set(3)
    a.get(3).i32(1).get(2)(0x74, 0x6A).set(5)
    a.get(5).i32(MEMORY_LIMIT)(0x4B, 0x04, 0x40); a.trap(traps, MEMORY_MESSAGE)(0x0B)
    a.get(5)(0x3F, 0x00).i32(16)(0x74, 0x4B, 0x04, 0x40)
    a.get(5)(0x3F, 0x00).i32(16)(0x74, 0x6B).i32(0xFFFF)(0x6A).i32(16)(0x76, 0x40, 0x00).i32(-1)(0x46, 0x04, 0x40)
    a.trap(traps, MEMORY_MESSAGE)(0x0B, 0x0B)
    a.get(5).gset(_G_BUMP)
    a(0x0B)
    a.get(3).i32(1).store(0).get(3).get(2).store(4)
    a.gget(_G_LIVE).i32(1)(0x6A).gset(_G_LIVE)
    a.get(3).i32(HEADER)(0x6A)
    return _body([(5, I32)], a.c)


def _retain_body(traps, heap_base):
    """retain(p): one more reference. Literals (below the heap) are not counted."""
    a = _Asm()   # locals: 0 p, 1 header
    a.get(0).i32(heap_base)(0x4F, 0x04, 0x40)
    a.get(0).i32(HEADER)(0x6B).set(1)
    a.get(1).load().i32(0)(0x4C, 0x04, 0x40); a.trap(traps, COUNT_MESSAGE)(0x0B)
    a.get(1).get(1).load().i32(1)(0x6A).store()
    a(0x0B)
    return _body([(1, I32)], a.c)


def _release_body(traps, heap_base):
    """release(p) -> 1 when that was the last reference (the caller then frees it), else 0."""
    a = _Asm()   # locals: 0 p, 1 header, 2 count
    a.get(0).i32(heap_base)(0x49, 0x04, 0x40).i32(0)(0x0F, 0x0B)
    a.get(0).i32(HEADER)(0x6B).set(1)
    a.get(1).load().set(2)
    a.get(2).i32(0)(0x4C, 0x04, 0x40); a.trap(traps, COUNT_MESSAGE)(0x0B)
    a.get(1).get(2).i32(1)(0x6B).store()
    a.get(2).i32(1)(0x46)
    return _body([(2, I32)], a.c)


def _free_body(free_table):
    """free(p): the block goes to the front of its size class's free list (its count slot holds the link)."""
    a = _Asm()   # locals: 0 p, 1 block, 2 head address
    a.get(0).i32(HEADER)(0x6B).set(1)
    a.i32(free_table).get(1).load(4).i32(4)(0x6C, 0x6A).set(2)
    a.get(1).get(2).load().store()
    a.get(2).get(1).store()
    a.gget(_G_LIVE).i32(1)(0x6B).gset(_G_LIVE)
    return _body([(2, I32)], a.c)


def _children(a, ctype, each):
    """Emits `each(ctype_of_child)` with the child pointer on the stack, for every pointer inside a value at local 0."""
    if ctype.kind is TypeKind.ARRAY and _is_pointer(ctype.element):
        a.get(0).load().set(2).i32(0).set(1)                                  # n = len, i = 0
        a(0x02, 0x40, 0x03, 0x40)
        a.get(1).get(2)(0x4F, 0x0D, 0x01)
        a.get(0).get(1).i32(8)(0x6C, 0x6A).load(8)
        each(ctype.element)
        a.get(1).i32(1)(0x6A).set(1)(0x0C, 0x00, 0x0B, 0x0B)
    elif ctype.kind is TypeKind.STRUCT:
        for k, (_, ftype) in enumerate(ctype.fields):
            if _is_pointer(ftype):
                a.get(0).load(8 * k); each(ftype)
    elif ctype.kind is TypeKind.MAP and (_is_pointer(ctype.key) or _is_pointer(ctype.element)):
        a.get(0).load().set(2).i32(0).set(1)                                  # n = count, i = 0
        a(0x02, 0x40, 0x03, 0x40)
        a.get(1).get(2)(0x4F, 0x0D, 0x01)
        if _is_pointer(ctype.key):
            a.get(0).get(1).i32(4)(0x74, 0x6A).load(8); each(ctype.key)
        if _is_pointer(ctype.element):
            a.get(0).get(1).i32(4)(0x74, 0x6A).load(16); each(ctype.element)
        a.get(1).i32(1)(0x6A).set(1)(0x0C, 0x00, 0x0B, 0x0B)
    elif ctype.kind is TypeKind.RESULT:                                       # tag 1: the value, tag 0: the error text
        if _is_pointer(ctype.element):
            a.get(0).load()(0x04, 0x40); a.get(0).load(8); each(ctype.element)
            a(0x05); a.get(0).load(8); each(_TEXT); a(0x0B)
        else:
            a.get(0).load()(0x45, 0x04, 0x40); a.get(0).load(8); each(_TEXT); a(0x0B)


def _drop_body(ctype, drops, release_index, free_index):
    a = _Asm()   # locals: 0 p, 1 i, 2 n
    a.get(0).call(release_index)(0x04, 0x40)
    _children(a, ctype, lambda t: a.call(drops.drop(t)))
    a.get(0).call(free_index)
    a(0x0B)
    return _body([(2, I32)], a.c)


def _retain_children_body(ctype, retain_index):
    a = _Asm()
    _children(a, ctype, lambda t: a.call(retain_index))
    return _body([(2, I32)], a.c)


def _map_find_body(text_keys, cmp_index):
    """find(map, key) -> index of the entry whose key equals `key`, or -1. A linear scan in insertion order."""
    a = _Asm()   # locals: 0 map, 1 key, 2 i, 3 n
    a.get(0).load().set(3).i32(0).set(2)
    a(0x02, 0x40, 0x03, 0x40)
    a.get(2).get(3)(0x4F, 0x0D, 0x01)
    a.get(0).get(2).i32(4)(0x74, 0x6A)
    if text_keys:
        a.load(8).get(1).call(cmp_index).i32(0)(0x46)
    else:
        a(0x29, 0x03, 0x08).get(1)(0x51)
    a(0x04, 0x40).get(2)(0x0F, 0x0B)
    a.get(2).i32(1)(0x6A).set(2)(0x0C, 0x00, 0x0B, 0x0B)
    a.i32(-1)
    return _body([(2, I32)], a.c)


def _map_column_body(alloc_index):
    """column(map, which) -> a new list of the keys (0) or the values (1), in insertion order. The caller
    adds a reference to every pointer the list now holds."""
    a = _Asm()   # locals: 0 map, 1 which, 2 n, 3 list, 4 i
    a.get(0).load().set(2)
    a.get(2).i32(3)(0x74).i32(8)(0x6A).call(alloc_index).set(3)
    a.get(3).get(2).store()
    a.i32(0).set(4)
    a(0x02, 0x40, 0x03, 0x40)
    a.get(4).get(2)(0x4F, 0x0D, 0x01)
    a.get(3).get(4).i32(3)(0x74, 0x6A)
    a.get(0).get(4).i32(4)(0x74, 0x6A).get(1).i32(3)(0x74, 0x6A)(0x29, 0x03, 0x08)
    a(0x37, 0x03, 0x08)
    a.get(4).i32(1)(0x6A).set(4)(0x0C, 0x00, 0x0B, 0x0B)
    a.get(3)
    return _body([(3, I32)], a.c)


def _ld8(a, offset):
    """i32.load8_u with the address on the stack."""
    a(0x2D, 0x00, offset)
    return a


def _search_body():
    """search(h, n, mode) -> 1 when text n occurs in h (mode 0), is its prefix (1) or its suffix (2). By UTF-8
    bytes, which gives the same answer as comparing characters. An empty n is always found."""
    a = _Asm()   # locals: 0 h, 1 n, 2 mode, 3 hl, 4 nl, 5 i, 6 j, 7 last
    a.get(0).load().set(3).get(1).load().set(4)
    a.get(4).get(3)(0x4B, 0x04, 0x40).i32(0)(0x0F, 0x0B)                       # n longer than h: no
    a.i32(0).set(5).get(3).get(4)(0x6B).set(7)                                  # i = 0, last = hl - nl
    a.get(2).i32(1)(0x46, 0x04, 0x40).i32(0).set(7)(0x0B)                       # prefix: only i = 0
    a.get(2).i32(2)(0x46, 0x04, 0x40).get(7).set(5)(0x0B)                       # suffix: only i = last
    a(0x02, 0x40, 0x03, 0x40)
    a.get(5).get(7)(0x4B, 0x0D, 0x01)
    a.i32(0).set(6)
    a(0x02, 0x40, 0x03, 0x40)
    a.get(6).get(4)(0x4F, 0x0D, 0x01)                                           # all of n matched
    _ld8(a.get(0).get(5)(0x6A).get(6)(0x6A), 8)
    _ld8(a.get(1).get(6)(0x6A), 8)
    a(0x47, 0x04, 0x40)(0x0C, 0x02)(0x0B)                                       # a byte differs: next i
    a.get(6).i32(1)(0x6A).set(6)(0x0C, 0x00, 0x0B, 0x0B)
    a.get(6).get(4)(0x46, 0x04, 0x40).i32(1)(0x0F, 0x0B)
    a.get(5).i32(1)(0x6A).set(5)(0x0C, 0x00, 0x0B, 0x0B)
    a.i32(0)
    return _body([(5, I32)], a.c)


def _substr_body(alloc_index):
    """substr(h, s, e) -> a new text of the bytes s..e of h (offsets into the UTF-8 bytes, on character edges)."""
    a = _Asm()   # locals: 0 h, 1 s, 2 e, 3 len, 4 r, 5 i, 6 chars
    a.get(2).get(1)(0x6B).set(3)
    a.get(3).i32(15)(0x6A).i32(-8)(0x71).call(alloc_index).set(4)
    a.get(4).get(3).store()
    a.i32(0).set(5).i32(0).set(6)
    a(0x02, 0x40, 0x03, 0x40)
    a.get(5).get(3)(0x4F, 0x0D, 0x01)
    a.get(6)
    _ld8(a.get(0).get(1)(0x6A).get(5)(0x6A), 8)
    a.i32(0xC0)(0x71).i32(0x80)(0x47)(0x6A).set(6)                              # count bytes that start a character
    a.get(5).i32(1)(0x6A).set(5)(0x0C, 0x00, 0x0B, 0x0B)
    a.get(4).get(6).store(4)
    a.get(4).i32(8)(0x6A).get(0).get(1)(0x6A).i32(8)(0x6A).get(3)(0xFC, 0x0A, 0x00, 0x00)
    a.get(4)
    return _body([(4, I32)], a.c)


def _width_body():
    """width(b) -> bytes in the UTF-8 character that starts with byte b."""
    a = _Asm()
    a.i32(1).get(0).i32(0xC0)(0x4F, 0x6A).get(0).i32(0xE0)(0x4F, 0x6A).get(0).i32(0xF0)(0x4F, 0x6A)
    return _body([], a.c)


def _decode_body(width_index):
    """decode(h, i) -> the code point at byte i (0x110000 for anything above U+FFFF: never white space)."""
    a = _Asm()   # locals: 0 h, 1 i, 2 b0, 3 p, 4 width
    a.get(0).get(1)(0x6A).i32(8)(0x6A).set(3)
    _ld8(a.get(3), 0).set(2)
    a.get(2).call(width_index).set(4)
    a.get(4).i32(1)(0x46, 0x04, 0x40).get(2)(0x0F, 0x0B)
    a.get(4).i32(2)(0x46, 0x04, 0x40)
    a.get(2).i32(0x1F)(0x71).i32(6)(0x74)
    _ld8(a.get(3), 1).i32(0x3F)(0x71)(0x72)(0x0F, 0x0B)
    a.get(4).i32(3)(0x46, 0x04, 0x40)
    a.get(2).i32(0x0F)(0x71).i32(12)(0x74)
    _ld8(a.get(3), 1).i32(0x3F)(0x71).i32(6)(0x74)(0x72)
    _ld8(a.get(3), 2).i32(0x3F)(0x71)(0x72)(0x0F, 0x0B)
    a.i32(0x110000)
    return _body([(3, I32)], a.c)


def _space_body():
    """is_space(cp) -> 1 for the code points Python's str.strip() removes."""
    a = _Asm()
    for k, (low, high) in enumerate(SPACE_RANGES):
        a.get(0).i32(low)(0x6B).i32(high - low)(0x4D)
        if k: a(0x72)
    return _body([], a.c)


def _trim_body(substr_index, decode_index, space_index, width_index):
    """trim(h) -> h without the white space at both ends, as a new text."""
    a = _Asm()   # locals: 0 h, 1 s, 2 e, 3 p
    a.i32(0).set(1).get(0).load().set(2)
    a(0x02, 0x40, 0x03, 0x40)
    a.get(1).get(2)(0x4F, 0x0D, 0x01)
    a.get(0).get(1).call(decode_index).call(space_index)(0x45, 0x0D, 0x01)
    _ld8(a.get(1).get(0).get(1)(0x6A), 8).call(width_index)(0x6A).set(1)
    a(0x0C, 0x00, 0x0B, 0x0B)
    a(0x02, 0x40, 0x03, 0x40)
    a.get(2).get(1)(0x4D, 0x0D, 0x01)
    a.get(2).i32(1)(0x6B).set(3)
    a(0x02, 0x40, 0x03, 0x40)
    _ld8(a.get(0).get(3)(0x6A), 8).i32(0xC0)(0x71).i32(0x80)(0x47, 0x0D, 0x01)        # back to the character's first byte
    a.get(3).i32(1)(0x6B).set(3)(0x0C, 0x00, 0x0B, 0x0B)
    a.get(0).get(3).call(decode_index).call(space_index)(0x45, 0x0D, 0x01)
    a.get(3).set(2)
    a(0x0C, 0x00, 0x0B, 0x0B)
    a.get(0).get(1).get(2).call(substr_index)
    return _body([(3, I32)], a.c)


def _char_at_body(substr_index, width_index):
    """char_at(h, i) -> the character number i (already checked to be inside h) as a new text."""
    a = _Asm()   # locals: 0 h, 1 idx, 2 byte length, 3 characters, 4 byte offset, 5 k
    a.get(0).load().set(2).get(0).load(4).set(3)
    a.get(2).get(3)(0x47, 0x04, 0x40)                                           # not all ASCII: walk to the character
    a.i32(0).set(4).i32(0).set(5)
    a(0x02, 0x40, 0x03, 0x40)
    a.get(5).get(1)(0x4F, 0x0D, 0x01)
    _ld8(a.get(4).get(0).get(4)(0x6A), 8).call(width_index)(0x6A).set(4)
    a.get(5).i32(1)(0x6A).set(5)(0x0C, 0x00, 0x0B, 0x0B)
    a(0x05).get(1).set(4)(0x0B)
    _ld8(a.get(0).get(4).get(4).get(0).get(4)(0x6A), 8).call(width_index)(0x6A).call(substr_index)
    return _body([(4, I32)], a.c)


def _host_text_body(alloc_index):
    """host_text(n) -> a new text made of the n bytes the host has ready (see `take` in the harness)."""
    a = _Asm()   # locals: 0 n, 1 r
    a.get(0).i32(15)(0x6A).i32(-8)(0x71).call(alloc_index).set(1)
    a.get(1).get(0).store()
    a.get(1).get(1).call(_TAKE).store(4)
    a.get(1)
    return _body([(1, I32)], a.c)


def _compile_one(module, fn, index, traps, alloc_index, data, drops):
    fc = _FunctionCompiler(module, fn, index, traps, alloc_index)
    fc.data, fc.drops = data, drops
    return fc.compile()


def _body(locals_, code):
    body = _vec(_uleb(c) + bytes([t]) for c, t in locals_) + bytes(code) + b"\x0b"
    return _uleb(len(body)) + body


def _cmp_body():
    """compare(a, b) -> -1, 0, 1 by UTF-8 bytes (equals code point order)."""
    c = bytearray()
    g = lambda i: b"\x20" + bytes([i])
    st = lambda i: b"\x21" + bytes([i])
    ld = lambda off: b"\x28\x02" + bytes([off])
    c += g(0) + ld(0) + g(1) + ld(0) + g(0) + ld(0) + g(1) + ld(0) + b"\x49" + b"\x1b" + st(2)       # n = min
    c += b"\x41\x00" + st(3)
    c += b"\x02\x40\x03\x40" + g(3) + g(2) + b"\x4f\x0d\x01"                                    # exit if i >= n
    c += g(0) + g(3) + b"\x6a\x2d\x00\x08" + st(4) + g(1) + g(3) + b"\x6a\x2d\x00\x08" + st(5)
    c += g(4) + g(5) + b"\x47\x04\x40" + g(4) + g(5) + b"\x49\x04\x7f\x41\x7f\x05\x41\x01\x0b\x0f\x0b"
    c += g(3) + b"\x41\x01\x6a" + st(3) + b"\x0c\x00\x0b\x0b"
    c += g(0) + ld(0) + g(1) + ld(0) + b"\x4b" + g(0) + ld(0) + g(1) + ld(0) + b"\x49\x6b"       # (la>lb) - (la<lb)
    return _body([(4, I32)], c)


def _concat_body(traps, alloc_index):
    c = bytearray()
    g = lambda i: b"\x20" + bytes([i])
    st = lambda i: b"\x21" + bytes([i])
    ld = lambda off: b"\x28\x02" + bytes([off])
    c += g(0) + ld(4) + g(1) + ld(4) + b"\x6a" + st(3)
    c += g(3) + b"\x41" + _sleb(MAX_STRING_CHARS) + b"\x4b\x04\x40\x41" + _sleb(traps.code(CONCAT_MESSAGE)) + b"\x10" + _uleb(_TRAP) + b"\x0b"
    c += g(0) + ld(0) + g(1) + ld(0) + b"\x6a" + st(2)
    c += g(2) + b"\x41\x0f\x6a\x41\x78\x71\x10" + _uleb(alloc_index) + st(4)                  # r = alloc((bl + 15) & -8)
    c += g(4) + g(2) + b"\x36\x02\x00" + g(4) + g(3) + b"\x36\x02\x04"
    c += g(4) + b"\x41\x08\x6a" + g(0) + b"\x41\x08\x6a" + g(0) + ld(0) + b"\xfc\x0a\x00\x00"
    c += g(4) + b"\x41\x08\x6a" + g(0) + ld(0) + b"\x6a" + g(1) + b"\x41\x08\x6a" + g(1) + ld(0) + b"\xfc\x0a\x00\x00"
    c += g(4)
    return _body([(3, I32)], c)


def compile_to_wasm(module: CANModule):
    """Returns (wasm bytes, trap message table, print type table). Raises NativeError outside the supported subset."""
    validate_module(module)
    for fn in module.functions:
        for _, ctype in fn.parameters: _valtype(ctype)
        if fn.return_type.kind is not TypeKind.VOID: _valtype(fn.return_type)
    traps = _Traps()
    types, import_entries = [], []
    for i, (name, params, results) in enumerate(IMPORTS):
        types.append(b"\x60" + _vec(bytes([p]) for p in params) + _vec(bytes([r]) for r in results))
        import_entries.append(_name("env") + _name(name) + b"\x00" + _uleb(i))
    bodies, func_types = [], []
    alloc_index = len(IMPORTS) + len(module.functions)
    retain_index, release_index, free_index = alloc_index + 3, alloc_index + 4, alloc_index + 5
    data = _Data()
    drops = _Drops(alloc_index + _H_DROPS)
    for fn in module.functions:
        ret = b"" if fn.return_type.kind is TypeKind.VOID else bytes([_valtype(fn.return_type)])
        types.append(b"\x60" + _vec(bytes([_valtype(t)]) for _, t in fn.parameters) + _uleb(len(ret)) + ret)
        func_types.append(_uleb(len(types) - 1))
    for index, fn in enumerate(module.functions):
        bodies.append(_compile_one(module, fn, index, traps, alloc_index, data, drops))
    free_table, heap_base = data.free_table(), data.heap_base()
    t_i_i, t_ii_i, t_i = len(types), len(types) + 1, len(types) + 2
    t_il_i = t_i + 1
    t_iii_i = t_il_i + 1
    types += [b"\x60\x01\x7f\x01\x7f", b"\x60\x02\x7f\x7f\x01\x7f", b"\x60\x01\x7f\x00", b"\x60\x02\x7f\x7e\x01\x7f",
              b"\x60\x03\x7f\x7f\x7f\x01\x7f"]
    func_types += [_uleb(t_i_i), _uleb(t_ii_i), _uleb(t_ii_i), _uleb(t_i), _uleb(t_i_i), _uleb(t_i),
                   _uleb(t_il_i), _uleb(t_ii_i), _uleb(t_ii_i),
                   _uleb(t_iii_i), _uleb(t_iii_i), _uleb(t_i_i), _uleb(t_ii_i), _uleb(t_i_i), _uleb(t_i_i),
                   _uleb(t_ii_i), _uleb(t_i_i)]
    bodies += [_alloc_body(traps, free_table), _cmp_body(), _concat_body(traps, alloc_index),
               _retain_body(traps, heap_base), _release_body(traps, heap_base), _free_body(free_table),
               _map_find_body(False, alloc_index + 1), _map_find_body(True, alloc_index + 1), _map_column_body(alloc_index),
               _search_body(), _substr_body(alloc_index), _width_body(),
               _decode_body(alloc_index + _H_WIDTH), _space_body(),
               _trim_body(alloc_index + _H_SUBSTR, alloc_index + _H_DECODE, alloc_index + _H_SPACE, alloc_index + _H_WIDTH),
               _char_at_body(alloc_index + _H_SUBSTR, alloc_index + _H_WIDTH), _host_text_body(alloc_index)]
    k = 0
    while k < len(drops.entries):                 # drop bodies may ask for their children's drops
        kind, ctype = drops.entries[k]
        bodies.append(_drop_body(ctype, drops, release_index, free_index) if kind == "drop"
                      else _retain_children_body(ctype, retain_index))
        func_types.append(_uleb(t_i))
        k += 1
    names = [f.name for f in module.functions]
    main = len(IMPORTS) + names.index("__can_toplevel__") if "__can_toplevel__" in names else None
    if main is None: raise NativeError("Üst düzey kod bulunamadı.")
    glob = lambda v: b"\x7f\x01\x41" + _sleb(v) + b"\x0b"
    wasm = (b"\x00asm\x01\x00\x00\x00" + _section(1, _vec(types)) + _section(2, _vec(import_entries))
            + _section(3, _vec(func_types)) + _section(5, _vec([b"\x00" + _uleb(max(1, -(-heap_base // 65536)))]))
            + _section(6, _vec([glob(heap_base), glob(0)]))
            + _section(7, _vec([_name("main") + b"\x00" + _uleb(main), _name("mem") + b"\x02\x00",
                                _name("heap_top") + b"\x03" + _uleb(_G_BUMP), _name("live") + b"\x03" + _uleb(_G_LIVE)]))
            + _section(10, _vec(bodies))
            + (_section(11, _vec([b"\x00\x41" + _sleb(_Data.BASE) + b"\x0b" + _uleb(len(data.blob)) + bytes(data.blob)])) if data.blob else b""))
    return wasm, traps.messages, data.types


HARNESS = r"""
const fs = require('fs');
const [,, file, allowed, typesFile, caseFile] = process.argv;
const types = JSON.parse(fs.readFileSync(typesFile, 'utf8'));
const caseTable = JSON.parse(fs.readFileSync(caseFile, 'utf8'));
const out = [];
let denied = false;
const dv = new DataView(new ArrayBuffer(8));
function trap(code) { throw {can: code}; }
// tam_dene / ondalık_dene with Python's rules: surrounding whitespace, a sign, single underscores between
// digits, any Unicode decimal digit, at most 128 characters; the number must fit (int) or be finite (float).
const SPACE = '[\\t\\n\\v\\f\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]';
const STRIP = new RegExp('^' + SPACE + '+|' + SPACE + '+$', 'g');
const isNd = cp => cp >= 0 && /^\p{Nd}$/u.test(String.fromCodePoint(cp));
function digitValue(cp) { let k = 0; while (isNd(cp - k - 1)) k++; return k % 10; }
function ascii(s) {
  let o = '';
  for (const ch of s) { const cp = ch.codePointAt(0); o += cp > 127 && isNd(cp) ? String(digitValue(cp)) : ch; }
  return o;
}
const INT_RE = /^[+-]?\d+(?:_\d+)*$/;
const FLOAT_RE = /^[+-]?(?:\d+(?:_\d+)*(?:\.(?:\d+(?:_\d+)*)?)?|\.\d+(?:_\d+)*)(?:[eE][+-]?\d+(?:_\d+)*)?$/;
const NONFINITE_RE = /^[+-]?(?:inf|infinity|nan)$/i;
// null: not a number; RANGE: a number that does not fit (or is not finite); else the value
const RANGE = Symbol('range');
function parseNumber(kind, text) {
  if ([...text].length > 128) return null;
  const t = ascii(text.replace(STRIP, ''));
  if (kind === 0) {
    if (!INT_RE.test(t)) return null;
    const neg = t[0] === '-', digits = t.replace(/^[+-]/, '').replace(/_/g, '');
    const n = neg ? -BigInt(digits) : BigInt(digits);
    return n >= -(1n << 63n) && n < (1n << 63n) ? n : RANGE;
  }
  if (NONFINITE_RE.test(t)) return RANGE;
  if (!FLOAT_RE.test(t)) return null;
  const f = Number(t.replace(/_/g, ''));
  return Number.isFinite(f) ? f : RANGE;
}
// Python's repr(float): the shortest digits that read back the same, in fixed notation for 1e-4 <= |x| < 1e16
function pyFloat(x) {
  if (Number.isNaN(x)) return 'nan';
  if (x === Infinity) return 'inf';
  if (x === -Infinity) return '-inf';
  if (x === 0) return Object.is(x, -0) ? '-0.0' : '0.0';
  const [mant, exp] = Math.abs(x).toExponential().split('e');
  const e = parseInt(exp, 10), digits = mant.replace('.', ''), sign = x < 0 ? '-' : '';
  if (e >= -4 && e < 16) {
    if (e >= 0) {
      const whole = digits.length > e + 1 ? digits.slice(0, e + 1) : digits.padEnd(e + 1, '0');
      return sign + whole + '.' + (digits.length > e + 1 ? digits.slice(e + 1) : '0');
    }
    return sign + '0.' + '0'.repeat(-e - 1) + digits;
  }
  return sign + digits[0] + (digits.length > 1 ? '.' + digits.slice(1) : '') + 'e' + (e < 0 ? '-' : '+') + String(Math.abs(e)).padStart(2, '0');
}
// Upper and lower case with CAN's Turkish rules (decision 0015). The per-character mappings come from the
// compiler's own Python (`caseTable`), so they are the ones the VM uses whatever Unicode version node has.
// Only the final-sigma rule needs context; it follows Python: a capital sigma becomes the final form when a
// cased letter comes before it and none after it, case-ignorable characters being skipped in both directions.
const CASED = /^\p{Cased}$/u, IGNORABLE = /^\p{Case_Ignorable}$/u;
function changeCase(text, mode) {
  const table = mode === 0 ? caseTable.u : caseTable.l;
  const cps = [...text];
  const out = [];
  for (let k = 0; k < cps.length; k++) {
    const ch = cps[k];
    if (mode === 1 && ch === '\u03a3') {
      let j = k - 1;
      while (j >= 0 && IGNORABLE.test(cps[j])) j--;
      let final = j >= 0 && CASED.test(cps[j]);
      if (final) {
        j = k + 1;
        while (j < cps.length && IGNORABLE.test(cps[j])) j++;
        final = j === cps.length || !CASED.test(cps[j]);
      }
      out.push(final ? '\u03c2' : '\u03c3');
      continue;
    }
    const r = table[ch.codePointAt(0)];
    out.push(r === undefined ? ch : r);
  }
  return out.join('');
}
// A text the host made (case change, number formatting) waits here until the program asks for it with `take`.
let stash = Buffer.alloc(0), stashChars = 0;
function readText(ptr) {
  const m = new DataView(inst.exports.mem.buffer);
  return Buffer.from(inst.exports.mem.buffer, ptr + 8, m.getUint32(ptr, true)).toString('utf8');
}
function stage(text) {
  stash = Buffer.from(text, 'utf8');
  stashChars = [...text].length;
  return stash.length;
}

// Reading values out of linear memory with the type table (decision 0032).
function mview() { return new DataView(inst.exports.mem.buffer); }
function textAt(p) { const m = mview(); return Buffer.from(inst.exports.mem.buffer, p + 8, m.getUint32(p, true)).toString('utf8'); }
function dump(ptr, desc) {
  const m = mview();
  const slot = (a, d) => {
    switch (d.k) {
      case 'int': return {i: m.getBigInt64(a, true).toString()};
      case 'float': return {f: m.getBigUint64(a, true).toString(16).padStart(16, '0')};
      case 'bool': return {b: m.getInt32(a, true)};
      default: return obj(m.getUint32(a, true), d);
    }
  };
  const obj = (p, d) => {
    if (d.k === 'map') {
      const n = m.getUint32(p, true), es = [];
      for (let k = 0; k < n; k++) es.push([slot(p + 8 + 16 * k, d.key), slot(p + 16 + 16 * k, d.v)]);
      return {m: es};
    }
    if (d.k === 'result') return m.getUint32(p, true) ? {ok: slot(p + 8, d.e)} : {err: slot(p + 8, {k: 'string'})};
    if (d.k === 'string') return {s: textAt(p)};
    if (d.k === 'list') { const n = m.getUint32(p, true), l = []; for (let k = 0; k < n; k++) l.push(slot(p + 8 + 8 * k, d.e)); return {l}; }
    return {r: d.n, fl: d.f.map(([name, t], k) => [name, slot(p + 8 * k, t)])};
  };
  return obj(ptr, desc);
}
// Python's repr(str): single quotes unless the text has ' and no ", backslash escapes, \x \u \U for unprintable characters
const UNPRINTABLE = /^[\p{Cc}\p{Cf}\p{Cs}\p{Co}\p{Cn}\p{Zl}\p{Zp}\p{Zs}]$/u;
function pyRepr(text) {
  const q = text.includes("'") && !text.includes('"') ? '"' : "'";
  let o = q;
  for (const ch of text) {
    const cp = ch.codePointAt(0);
    if (ch === q || ch === '\\') o += '\\' + ch;
    else if (ch === '\n') o += '\\n';
    else if (ch === '\r') o += '\\r';
    else if (ch === '\t') o += '\\t';
    else if (ch !== ' ' && UNPRINTABLE.test(ch)) o += cp < 0x100 ? '\\x' + cp.toString(16).padStart(2, '0') : cp < 0x10000 ? '\\u' + cp.toString(16).padStart(4, '0') : '\\U' + cp.toString(16).padStart(8, '0');
    else o += ch;
  }
  return o + q;
}
function showValue(n, top) {
  if (n.r !== undefined) return n.r + '(' + n.fl.map(([k, v]) => k + ': ' + showValue(v)).join(', ') + ')';
  if (n.m) return '{' + n.m.map(([k, v]) => showValue(k) + ': ' + showValue(v)).join(', ') + '}';
  if (n.ok) return 'tamam(' + showValue(n.ok) + ')';
  if (n.err) return 'hata(' + showValue(n.err) + ')';
  if (n.i !== undefined) return n.i;
  if (n.f !== undefined) { dv.setBigUint64(0, BigInt('0x' + n.f)); return pyFloat(dv.getFloat64(0)); }
  if (n.b !== undefined) return n.b ? 'True' : 'False';
  if (n.s !== undefined) return top ? n.s : pyRepr(n.s);
  return '[' + n.l.map(x => showValue(x)).join(', ') + ']';
}
// == on two values of one type, like Python's: floats by value (nan differs from itself), maps without regard to order
function equalValues(a, b, d) {
  const m = mview();
  const slotEq = (x, y, t) => {
    switch (t.k) {
      case 'int': return m.getBigInt64(x, true) === m.getBigInt64(y, true);
      case 'float': return m.getFloat64(x, true) === m.getFloat64(y, true);
      case 'bool': return m.getInt32(x, true) === m.getInt32(y, true);
      default: return equalValues(m.getUint32(x, true), m.getUint32(y, true), t);
    }
  };
  if (d.k === 'string') return textAt(a) === textAt(b);
  if (d.k === 'list') {
    const n = m.getUint32(a, true);
    if (n !== m.getUint32(b, true)) return false;
    for (let k = 0; k < n; k++) if (!slotEq(a + 8 + 8 * k, b + 8 + 8 * k, d.e)) return false;
    return true;
  }
  if (d.k === 'record') return d.f.every(([, t], k) => slotEq(a + 8 * k, b + 8 * k, t));
  if (d.k === 'result') {
    if (m.getUint32(a, true) !== m.getUint32(b, true)) return false;
    return slotEq(a + 8, b + 8, m.getUint32(a, true) ? d.e : {k: 'string'});
  }
  if (d.k === 'map') {
    const n = m.getUint32(a, true);
    if (n !== m.getUint32(b, true)) return false;
    for (let i = 0; i < n; i++) {
      let found = false;
      for (let j = 0; j < n && !found; j++)
        if (slotEq(a + 8 + 16 * i, b + 8 + 16 * j, d.key)) found = slotEq(a + 16 + 16 * i, b + 16 + 16 * j, d.v);
      if (!found) return false;
    }
    return true;
  }
  return false;
}
function guard() { if (allowed !== '1') throw {can: -2}; }
const env = {
  print_i64: v => { guard(); out.push('i ' + v.toString()); },
  print_f64: v => { guard(); dv.setFloat64(0, v); out.push('f ' + dv.getBigUint64(0).toString(16).padStart(16, '0')); },
  print_bool: v => { guard(); out.push('b ' + v); },
  trap,
  trap_text: (code, ptr, mode) => {
    const m = new DataView(inst.exports.mem.buffer);
    throw {can: code, text: Buffer.from(inst.exports.mem.buffer, ptr + 8, m.getUint32(ptr, true)).toString('hex'), mode};
  },
  parse_num: (kind, ptr) => {
    const m = new DataView(inst.exports.mem.buffer);
    const text = Buffer.from(inst.exports.mem.buffer, ptr + 8, m.getUint32(ptr, true)).toString('utf8');
    const v = parseNumber(kind, text);
    if (v === null) return 0;
    if (v === RANGE) return 2;
    if (kind === 0) m.setBigInt64(0, v, true); else m.setFloat64(0, v, true);
    return 1;
  },
  fmt_num: (kind, bits) => {
    if (kind === 1) { dv.setBigInt64(0, bits); return stage(pyFloat(dv.getFloat64(0))); }
    return stage(bits.toString());
  },
  case_text: (ptr, mode) => {
    const out = changeCase(readText(ptr), mode);
    if ([...out].length > 1000000) return -1;
    return stage(out);
  },
  take: dst => {
    new Uint8Array(inst.exports.mem.buffer).set(stash, dst + 8);
    return stashChars;
  },
  trap_at: (code, v) => { throw {can: code, at: v.toString()}; },
  print_text: ptr => {
    guard();
    const m = new DataView(inst.exports.mem.buffer);
    const n = m.getUint32(ptr, true);
    out.push('s ' + Buffer.from(inst.exports.mem.buffer, ptr + 8, n).toString('hex'));
  },
  print_list: (ptr, id) => { guard(); out.push('V ' + JSON.stringify(dump(ptr, types[id]))); },
  eq_deep: (a, b, id) => (equalValues(a, b, types[id]) ? 1 : 0),
  fmt_value: (ptr, id) => {
    const text = showValue(dump(ptr, types[id]));
    if ([...text].length > 1000000) return -1;
    return stage(text);
  },
};
let inst;
let status = 'ok';
let memory = '';
try {
  inst = new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(file)), {env});
  inst.exports.main();
  memory = '%' + inst.exports.live.value + ' ' + inst.exports.heap_top.value;
} catch (e) {
  if (e && e.can !== undefined) status = 'T ' + e.can + (e.at !== undefined ? ' ' + e.at : '') + (e.text !== undefined ? ' @' + e.mode + ':' + e.text : '');
  else if (e instanceof RangeError) status = 'T -1';
  else status = 'E ' + String(e);
}
fs.writeSync(1, out.join('\n') + (out.length ? '\n' : '') + (memory ? memory + '\n' : '') + '#' + status + '\n');
"""

NODE = shutil.which("node") or "/opt/node22/bin/node"


def _format(node, top=False):
    """Formats a value dumped by the host the way the VM's print does (repr inside containers)."""
    if "r" in node:
        return node["r"] + "(" + ", ".join(f"{n}: {_format(v)}" for n, v in node["fl"]) + ")"
    if "m" in node: return "{" + ", ".join(f"{_format(k)}: {_format(v)}" for k, v in node["m"]) + "}"
    if "ok" in node: return "tamam(" + _format(node["ok"]) + ")"
    if "err" in node: return "hata(" + _format(node["err"]) + ")"
    if "i" in node: return node["i"]
    if "f" in node: return repr(struct.unpack(">d", bytes.fromhex(node["f"]))[0])
    if "b" in node: return "True" if node["b"] else "False"
    if "s" in node: return node["s"] if top else repr(node["s"])
    if "l" in node: return "[" + ", ".join(_format(x) for x in node["l"]) + "]"
    raise NativeError("Bilinmeyen değer.")


_CASE_TABLES = None


def _case_tables():
    """Code point -> text for every character the VM's Turkish upper/lower case changes, from this Python's own
    Unicode data (only the final-sigma rule is left to the host). Made once, on first use."""
    global _CASE_TABLES
    if _CASE_TABLES is None:
        from ..ir.eval import turkish_lower, turkish_upper
        upper, lower = {}, {}
        for cp in range(0x110000):
            if 0xD800 <= cp <= 0xDFFF: continue
            ch = chr(cp)
            up, low = turkish_upper(ch), turkish_lower(ch)
            if up != ch: upper[cp] = up
            if low != ch: lower[cp] = low
        _CASE_TABLES = {"u": upper, "l": lower}
    return _CASE_TABLES


def run_wasm(module: CANModule, grants=frozenset(), output=print, timeout=30, stats=None):
    """Compile and run. Prints through `output`; traps raise IRRuntimeError like the VM.
    `stats`, when a dict, receives `live` (heap blocks still held after a normal end, 0 when nothing
    leaked) and `heap_top` (highest heap address the bump pointer reached)."""
    wasm, messages, types = compile_to_wasm(module)
    with tempfile.TemporaryDirectory() as tmp:
        wasm_path, js_path = os.path.join(tmp, "m.wasm"), os.path.join(tmp, "h.js")
        with open(wasm_path, "wb") as fh: fh.write(wasm)
        with open(js_path, "w") as fh: fh.write(HARNESS)
        types_path, case_path = os.path.join(tmp, "t.json"), os.path.join(tmp, "c.json")
        with open(types_path, "w") as fh: json.dump(types, fh)
        uses_case = any(i.opcode in ("text_upper", "text_lower") for f in module.functions for b in f.blocks for i in b.instructions)
        with open(case_path, "w") as fh: json.dump(_case_tables() if uses_case else {"u": {}, "l": {}}, fh)
        try:
            proc = subprocess.run([NODE, js_path, wasm_path, "1" if "console.write" in grants else "0", types_path, case_path],
                                  capture_output=True, text=True, timeout=timeout)
        except FileNotFoundError as exc:
            raise NativeError("WASM motoru için node bulunamadı.") from exc
        except subprocess.TimeoutExpired as exc:
            raise IRRuntimeError("WASM çalıştırma süresi aşıldı.") from exc
    lines = proc.stdout.split("\n")
    status = "E no output"
    for line in lines:
        if not line: continue
        if line.startswith("#"):
            status = line[1:]; continue
        if line.startswith("%"):
            live, _, top = line[1:].partition(" ")
            if stats is not None: stats.update(live=int(live), heap_top=int(top))
            continue
        kind, _, text = line.partition(" ")
        if kind == "i": output(str(int(text)))
        elif kind == "f": output(str(struct.unpack(">d", bytes.fromhex(text))[0]))
        elif kind == "s": output(bytes.fromhex(text).decode())
        elif kind == "V": output(_format(json.loads(text), True))
        else: output(str(text == "1"))
    if status == "ok":
        return
    if status.startswith("T "):
        code, _, at = status[2:].partition(" ")
        code = int(code)
        if at.startswith("@"):                     # a text from the program: shown as is, or as a repr for keys
            mode, _, hexed = at[1:].partition(":")
            text = bytes.fromhex(hexed).decode()
            at = repr(text) if mode == "1" else text
        if code == -1: raise IRRuntimeError("Çağrı derinliği sınırı aşıldı.")
        if code == -2: raise IRRuntimeError("İzin reddedildi: 'console.write' yeteneği verilmedi.")
        raise IRRuntimeError(messages[code].format(at) if at else messages[code])
    raise NativeError(f"WASM çalıştırma hatası: {status[2:] or proc.stderr.strip()}")
