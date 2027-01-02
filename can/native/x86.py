"""Native x86 (32-bit) back end (0.91.0, decision 0033).

Compiles verified CAN IR to NASM assembly for 32-bit x86, then assembles and links it with `nasm` and `ld`.
Two platforms share one code generator:

- `linux`: a hosted ELF program (`int 0x80` for output and exit). It runs on any x86-64 Linux kernel that
  allows 32-bit programs, so it is how the test suite checks the generated code against the VM.
- `bare`: a freestanding image with no operating system under it (see `can/native/image.py`, 0.93.0).

Why 32-bit: the OS built on this back end is checked by booting it in an emulator, and the emulator in this
project (v86) emulates 32-bit x86 only. A `tam` is still a 64-bit integer: every value is an 8-byte slot
(low dword, high dword) and the arithmetic uses register pairs, with the same overflow and division traps as
the VM. Lists, maps, results, `metin[i]`, `biter` and `küçük_harf` are in `x86_heap.py` (2.18.16, decision 0140).
Records, floats and closures are there too (2.18.18, 2.18.21). Console input and files of a Linux program are in
`x86_io.py` (2.18.21, decision 0150). The network and the clock are not supported (X86Error).

Memory: text is [byte length][character length][UTF-8 bytes] like the WASM back end. A concatenation takes
memory from a bump allocator that never frees (a program that concatenates in a long loop runs out of its
heap and stops with "Bellek sınırı aşıldı."). The kernel work of 0.93.0 and later does its own memory
management on raw memory instead.
"""
from __future__ import annotations

import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

from ..errors import CANError
from ..ir.core import (BIT_OPS, BlockRef, CANModule, CANType, FuncRef, IRRuntimeError, Literal, SysRef, TypeKind,
                       VarRef, int_range, int_type_name)
from ..ir.validate import validate_module
from . import x86_float, x86_heap, x86_io


class X86Error(CANError):
    """The program uses something the x86 back end cannot represent yet."""


OVERFLOW = "Tam sayı taşması (64 bit)."
ZERO_DIV = x86_heap.ZERO_DIV
DEPTH = "Çağrı derinliği sınırı aşıldı."
CONCAT = "Metin birleştirme sınırı aşıldı."
MEMORY = "Bellek sınırı aşıldı."
DENIED = "İzin reddedildi: 'console.write' yeteneği verilmedi."
ASCII_ONLY = "Bellek metni UTF-8 olmalı."
ADDRESS_PREFIX = "Bellek adresi sınır dışı: "
PORT_PREFIX = "Port numarası sınır dışı: "
BYTE_PREFIX = "Bayt indeksi sınır dışı: "
CHAR_PREFIX = "Geçersiz karakter kodu: "
COUNT_PREFIX = "Bellek metni uzunluğu sınır dışı: "
MAX_DEPTH = 256
MAX_TEXT_CHARS = 1_000_000
_INT = CANType(TypeKind.INT, bits=64, signed=True)
_BOOL = CANType(TypeKind.BOOL)
_TEXT = CANType(TypeKind.STRING)
_CMP = {"eq": "e", "ne": "ne", "lt": "l", "le": "le", "gt": "g", "ge": "ge"}


def _check_type(ctype):
    if ctype.kind in (TypeKind.INT, TypeKind.FLOAT, TypeKind.BOOL, TypeKind.STRING):
        return
    if ctype.kind is TypeKind.VOID:
        return
    if ctype.kind is TypeKind.STRUCT:
        for _, field in ctype.fields: _check_type(field)
        return
    if ctype.kind is TypeKind.FUNCTION:
        for part in (*ctype.signature[0], ctype.signature[1]): _check_type(part)
        return
    if x86_heap.counted(ctype):
        _check_type(ctype.element)
        return
    raise X86Error(f"x86 motoru bu türü henüz desteklemiyor: {ctype.kind.value}")


class _Strings:
    """Text literals and trap messages: label -> bytes laid out as [byte length][character length][bytes]."""

    def __init__(self):
        self.index: dict[str, str] = {}

    def label(self, text: str) -> str:
        if text not in self.index:
            self.index[text] = f"str_{len(self.index)}"
        return self.index[text]

    def emit(self) -> list[str]:
        lines = []
        for text, label in self.index.items():
            raw = text.encode("utf-8")
            lines.append(f"{label}: dd {len(raw)}, {len(text)}")
            if raw:
                lines.append("    db " + ", ".join(str(b) for b in raw))
            lines.append("    align 4, db 0")
        return lines


class _Function(x86_heap.Structures):
    refused = X86Error

    def __init__(self, gen, module, fn, index):
        self.gen, self.module, self.fn, self.index = gen, module, fn, index
        self.lines: list[str] = []
        self.ctype: dict[str, CANType] = {}
        self.slot: dict[str, int] = {}
        self.edge_count = 0
        for k, (name, ctype) in enumerate(fn.parameters):
            _check_type(ctype)
            self.slot[name] = 8 + 8 * k
            self.ctype[name] = ctype
        self.block_index = {b.name: i for i, b in enumerate(fn.blocks)}

    # -- helpers
    def e(self, text): self.lines.append("    " + text)
    def label(self, name): self.lines.append(f"{name}:")

    def mem(self, name, high=False):
        off = self.slot[name] + (4 if high else 0)
        return f"[ebp{off:+d}]" if off else "[ebp]"

    def operand_type(self, operand):
        if isinstance(operand, Literal): return operand.type
        if isinstance(operand, VarRef) and operand.name in self.ctype: return self.ctype[operand.name]
        raise X86Error("x86 motoru bu değeri tanımıyor.")

    def load(self, operand, lo="eax", hi="edx"):
        if isinstance(operand, Literal):
            kind = operand.type.kind
            if kind is TypeKind.STRING:
                self.e(f"mov {lo}, {self.gen.strings.label(operand.value)}"); self.e(f"xor {hi}, {hi}")
                return
            if kind is TypeKind.FUNCTION:        # a named function as a value: a block that is never freed
                label = self.gen.function_value(operand.value)
                self.e(f"mov dword [{label}-8], 0x40000000"); self.e(f"mov {lo}, {label}"); self.e(f"xor {hi}, {hi}")
                return
            if kind is TypeKind.FLOAT: value = int.from_bytes(struct.pack("<d", operand.value), "little")
            else: value = int(operand.value) if kind is TypeKind.INT else (1 if operand.value else 0)
            if value < -(1 << 63) or value >= 1 << 64: raise X86Error("Sayı sabiti 64 bite sığmıyor.")
            value &= (1 << 64) - 1
            self.e(f"mov {lo}, {value & 0xFFFFFFFF}")
            if value >> 32: self.e(f"mov {hi}, {value >> 32}")
            else: self.e(f"xor {hi}, {hi}")
            return
        if isinstance(operand, VarRef) and operand.name in self.slot:
            self.e(f"mov {lo}, dword {self.mem(operand.name)}")
            self.e(f"mov {hi}, dword {self.mem(operand.name, True)}")
            return
        raise X86Error("x86 motoru bu değeri tanımıyor.")

    def store(self, name, lo="eax", hi="edx"):
        self.e(f"mov dword {self.mem(name)}, {lo}")
        self.e(f"mov dword {self.mem(name, True)}, {hi}")

    def trap(self, message):
        self.e(f"mov eax, {self.gen.strings.label(message)}")
        self.e("jmp __trap")

    def trap_if(self, cc, message):
        """Stop with `message` when condition code `cc` holds (after a compare or arithmetic instruction)."""
        skip = self.gen.fresh("ok")
        self.e(f"j{_NEGATE[cc]} {skip}")
        self.trap(message)
        self.label(skip)

    def wrap(self, ctype):
        bits = ctype.bits
        if bits >= 64: return
        if ctype.signed:
            self.e({8: "movsx eax, al", 16: "movsx eax, ax", 32: "nop"}[bits]); self.e("cdq")
        else:
            self.e({8: "movzx eax, al", 16: "movzx eax, ax", 32: "nop"}[bits]); self.e("xor edx, edx")

    # -- compile
    def compile(self):
        fn = self.fn
        _check_type(fn.return_type)
        offset = 0
        for block in fn.blocks:
            for ins in block.instructions:
                if ins.result is not None:
                    offset += 8
                    self.slot[ins.result] = -offset
                    self.ctype[ins.result] = self.result_type(ins)
                    _check_type(self.ctype[ins.result])
        self.frame = offset
        self.label(f"f_{self.index}")
        self.e("push ebp"); self.e("mov ebp, esp"); self.e(f"sub esp, {offset}")
        self.e("inc dword [depth]")
        self.e(f"cmp dword [depth], {getattr(self.gen.platform, 'max_depth', MAX_DEPTH)}")
        skip = self.gen.fresh("ok")
        self.e(f"jle {skip}")
        self.trap(DEPTH)
        self.label(skip)
        self.counts = any(x86_heap.counted(t) for t in self.ctype.values())
        if self.counts:
            self.analyse()
            for name in self.used_params: self.retain_var(name)
        for i, block in enumerate(fn.blocks):
            self.label(f"L{self.index}_{i}")
            if self.counts:
                for name in self.top_deaths[block.name]: self.drop_var(name)
            for k, ins in enumerate(block.instructions):
                self.dying = self.deaths.get((block.name, k), ()) if self.counts else ()
                self.used_up = set()
                self.instruction(ins, block)
                for name in self.dying:
                    if name not in self.used_up: self.drop_var(name)
        return self.lines

    def result_type(self, ins):
        op, o = ins.opcode, ins.operands
        if op == "const": return o[0].type
        if op == "phi": return o[0].type
        if op in ("add", "sub", "mul", "div", "mod", "floordiv"):
            t = self.operand_type(o[0])
            if t.kind not in (TypeKind.INT, TypeKind.FLOAT, TypeKind.STRING): raise X86Error("x86 motoru bu işlenen türünü desteklemiyor.")
            return t
        if op in _CMP or op in ("and", "or", "not"): return _BOOL
        if op in ("int_cast", "bit_not", "bit_shl", "bit_shr", "bit_and", "bit_or", "bit_xor"): return o[0].type
        if op in ("len", "to_int"): return _INT
        if op == "to_text": return _TEXT
        if op == "to_float": return x86_heap._FLOAT
        if op == "call":
            callee = next((f for f in self.module.functions if f.name == o[0].name), None)
            if callee is None: raise X86Error(f"Bilinmeyen işlev: {o[0].name}")
            return callee.return_type
        if op == "syscall":
            from ..ir.syscalls import SYSCALLS
            return SYSCALLS[o[0].name].result
        if op in self.OPS: return self.structure_type(ins)
        if op in self.gen.extra_ops: return self.gen.extra_ops[op](self, ins)
        raise X86Error(f"x86 motoru bu işlemi henüz desteklemiyor: {op}")

    def edge(self, source, target_name):
        """Parallel phi copy for the edge source -> target, then the jump."""
        target = self.fn.blocks[self.block_index[target_name]]
        phis = [i for i in target.instructions if i.opcode == "phi"]
        if self.counts: self.edge_references(source, target_name, phis)
        for phi in phis:
            inc = phi.operands[1:]
            value = next((inc[k] for k in range(0, len(inc), 2) if inc[k + 1].name == source.name), None)
            if value is None: raise X86Error("phi için gelen kenar yok.")
            self.load(value); self.e("push edx"); self.e("push eax")
        for phi in reversed(phis):
            self.e("pop eax"); self.e("pop edx"); self.store(phi.result)
        self.e(f"jmp L{self.index}_{self.block_index[target_name]}")

    def instruction(self, ins, block):
        op, o = ins.opcode, ins.operands
        if op == "phi":
            return
        if op == "branch":
            return self.edge(block, o[0].name)
        if op == "conditional_branch":
            then_label = self.gen.fresh("then")
            if isinstance(o[0], VarRef):
                self.e(f"cmp dword {self.mem(o[0].name)}, 0")
            else:
                self.e(f"mov eax, {1 if o[0].value else 0}"); self.e("test eax, eax")
            self.e(f"jne {then_label}")
            self.edge(block, o[2].name)
            self.label(then_label)
            self.edge(block, o[1].name)
            return
        if op == "return":
            if o: self.load(o[0])
            self.e("dec dword [depth]"); self.e("mov esp, ebp"); self.e("pop ebp"); self.e("ret")
            return
        if op == "syscall":
            return self.syscall(ins)
        if op == "const":
            self.load(o[0]); self.store(ins.result)
        elif op in ("add", "sub", "mul", "div", "mod", "floordiv"):
            self.arith(ins)
        elif op in _CMP:
            self.compare(ins)
        elif op in ("and", "or"):
            self.load(o[0]); self.e("mov ecx, eax"); self.load(o[1]); self.e(f"{op} eax, ecx"); self.store(ins.result)
        elif op == "not":
            self.load(o[0]); self.e("xor eax, 1"); self.store(ins.result)
        elif op == "call":
            self.call(ins)
        elif op == "int_cast":
            low, high = int_range(o[0].type)
            self.load(o[1])
            self.e(f"mov ecx, {low & 0xFFFFFFFF}"); self.e(f"mov ebx, {(low >> 32) & 0xFFFFFFFF}")
            self.e("cmp eax, ecx"); self.e("mov esi, edx"); self.e("sbb esi, ebx")        # x < low
            self.trap_if("l", f"Tam sayı taşması ({int_type_name(o[0].type)}).")
            self.e(f"mov ecx, {high & 0xFFFFFFFF}"); self.e(f"mov ebx, {(high >> 32) & 0xFFFFFFFF}")
            self.e("cmp ecx, eax"); self.e("mov esi, ebx"); self.e("sbb esi, edx")        # high < x
            self.trap_if("l", f"Tam sayı taşması ({int_type_name(o[0].type)}).")
            self.store(ins.result)
        elif op in BIT_OPS:
            self.bit(ins)
        elif op == "len":
            kind = self.operand_type(o[0]).kind
            if kind not in (TypeKind.STRING, TypeKind.ARRAY, TypeKind.MAP): raise X86Error("Bu türün uzunluğu desteklenmiyor.")
            self.load(o[0]); self.e("mov esi, eax")
            self.e(f"mov eax, dword [esi{'+4' if kind is TypeKind.STRING else ''}]"); self.e("xor edx, edx"); self.store(ins.result)
        elif op == "to_int":
            kind = self.operand_type(o[0]).kind
            if kind is TypeKind.STRING: return self.text_to_number(ins, o[0], "number", "__parse_int")
            self.load(o[0])
            if kind is TypeKind.FLOAT: self.gen.need("float"); self.e("call __float_int")
            self.store(ins.result)
        elif op == "to_float":
            kind = self.operand_type(o[0]).kind
            if kind is TypeKind.STRING: return self.text_to_number(ins, o[0], "float", "__parse_float")
            self.load(o[0])
            if kind is not TypeKind.FLOAT: self.gen.need("float"); self.e("call __int_float")
            self.store(ins.result)
        elif op == "to_text":
            self.to_text(ins)
        elif op in self.OPS:
            self.structure(ins)
        elif op in self.gen.extra_ops:
            self.gen.extra_emit[op](self, ins)
        else:
            raise X86Error(f"x86 motoru bu işlemi henüz desteklemiyor: {op}")

    def syscall(self, ins):
        o = ins.operands
        name = o[0].name
        if name == "console.print":
            ct = self.operand_type(o[1])
            if "console.write" not in self.gen.grants:
                return self.trap(DENIED)
            if x86_heap.counted(ct): return self.structure_print(o[1])
            self.load(o[1])
            if ct.kind is TypeKind.INT: self.e("call __print_i64")
            elif ct.kind is TypeKind.BOOL: self.e("call __print_bool")
            elif ct.kind is TypeKind.FLOAT:
                self.gen.need("float"); self.e("call __float_text"); self.e("mov byte [esi+ecx], 10"); self.e("inc ecx"); self.e("call __write")
            elif ct.kind is TypeKind.STRING: self.e("mov esi, eax"); self.e("call __print_text")
            else: raise X86Error("x86 motoru bu türü yazdıramıyor.")
            return
        if name.startswith(("mem.", "port.", "text.", "cpu.", "task.", "fn.")):
            return self.hardware(ins)
        if name == "console.prompt" and "console.write" not in self.gen.grants:
            return self.trap(DENIED)
        if self.gen.platform.name == "linux" and (name in x86_io.CAPABILITY or name == "console.prompt"):
            capability = x86_io.CAPABILITY.get(name)
            if capability and capability not in self.gen.grants:
                raise X86Error(f"Program '{capability}' izni ister; yerel derlemede izin baştan verilir: --allow {capability}")
            return x86_io.emit(self, ins)
        if name in self.gen.extra_syscalls:
            return self.gen.extra_syscalls[name](self, ins)
        raise X86Error(f"x86 motoru bu sistem çağrısını henüz desteklemiyor: {name}")

    # -- raw memory, ports and byte-level text (decision 0034)
    def trap_val(self, prefix):
        """Stop with `prefix` followed by the 64-bit value in edx:eax."""
        self.e(f"mov esi, {self.gen.strings.label(prefix)}")
        self.e("jmp __trap_val")

    def checked(self, cc, prefix):
        """When condition `cc` holds, stop with prefix + value (edx:eax is untouched)."""
        skip = self.gen.fresh("ok")
        self.e(f"j{_NEGATE[cc]} {skip}")
        self.trap_val(prefix)
        self.label(skip)

    def address(self, operand, width):
        """Load a memory address and leave the usable machine address in ebx (traps when out of range)."""
        self.load(operand)
        self.e("test edx, edx"); self.checked("ne", ADDRESS_PREFIX)
        self.gen.platform.memory_address(self, width)

    def port(self, operand):
        self.load(operand)
        self.e("test edx, edx"); self.checked("ne", PORT_PREFIX)
        self.e("cmp eax, 65536"); self.checked("ae", PORT_PREFIX)
        self.e("mov ebx, eax")

    def fits(self, width):
        """The value in edx:eax must be in 0 .. 2^width - 1."""
        message = f"Tam sayı taşması (u{width})."
        self.e("test edx, edx")
        skip = self.gen.fresh("ok")
        bad = self.gen.fresh("bad")
        self.e(f"jne {bad}")
        if width < 32: self.e(f"cmp eax, {1 << width}"); self.e(f"jb {skip}")
        else: self.e(f"jmp {skip}")
        self.label(bad); self.trap(message)
        self.label(skip)

    def need(self, capability):
        if capability not in self.gen.grants:
            self.trap(f"İzin reddedildi: '{capability}' yeteneği verilmedi.")
            return False
        return True

    def hardware(self, ins):
        o = ins.operands
        name = o[0].name
        kind, _, op = name.partition(".")
        if kind in ("cpu", "task", "fn"):
            if not self.need("hardware.cpu"): return
            if self.gen.platform.name != "bare":
                raise X86Error("İşlemci denetimi (kesme, görev geçişi, işlev adresi) yalnızca freestanding platformda desteklenir.")
            if name in ("cpu.sti", "cpu.cli", "cpu.hlt"):
                self.e(name[4:])
            elif name == "task.switch":
                self.load(o[1]); self.e("push eax"); self.load(o[2])
                self.e("mov ecx, eax"); self.e("pop esi")
                self.e("call __task_switch")
            else:
                text = o[1].value if isinstance(o[1], Literal) else None
                if text is None:
                    raise X86Error("islev_adresi yalnızca bir metin sabitiyle çağrılabilir.")
                names = [f.name for f in self.module.functions]
                if text not in names:
                    raise X86Error(f"islev_adresi: '{text}' adlı bir işlev yok.")
                self.e(f"mov eax, f_{names.index(text)}"); self.e("xor edx, edx"); self.store(ins.result)
            return
        if kind == "mem" and op != "text" or kind == "port":
            if not self.need("hardware.memory" if kind == "mem" else "hardware.port"): return
        if name == "mem.text":
            if not self.need("hardware.memory"): return
        if kind in ("mem", "port") and op != "text":
            width = int(op.lstrip("readwit"))
            if kind == "port" and not self.gen.platform.has_ports:
                raise X86Error("Port işlemleri yalnızca freestanding platformda desteklenir.")
            if op.startswith("read"):
                (self.address(o[1], width // 8) if kind == "mem" else self.port(o[1]))
                if kind == "mem":
                    self.e({8: "movzx eax, byte [ebx]", 16: "movzx eax, word [ebx]", 32: "mov eax, [ebx]"}[width])
                else:
                    self.e("mov edx, ebx"); self.e("xor eax, eax")
                    self.e({8: "in al, dx", 16: "in ax, dx", 32: "in eax, dx"}[width])
                self.e("xor edx, edx"); self.store(ins.result)
                return
            (self.address(o[1], width // 8) if kind == "mem" else self.port(o[1]))
            self.e("push ebx")
            self.load(o[2]); self.fits(width)
            self.e("pop ebx")
            if kind == "mem":
                self.e({8: "mov [ebx], al", 16: "mov [ebx], ax", 32: "mov [ebx], eax"}[width])
            else:
                self.e("mov edx, ebx")
                self.e({8: "out dx, al", 16: "out dx, ax", 32: "out dx, eax"}[width])
            return
        if name == "mem.text":
            self.load(o[2])                                   # count
            self.e("test edx, edx"); self.checked("ne", COUNT_PREFIX)
            self.e(f"cmp eax, {MAX_TEXT_CHARS}"); self.checked("a", COUNT_PREFIX)
            self.e("push eax")
            self.load(o[1])
            self.e("test edx, edx"); self.checked("ne", ADDRESS_PREFIX)
            self.gen.platform.memory_range(self)              # ebx = machine address; the count is on the stack
            self.e("mov esi, ebx"); self.e("pop ecx")
            self.e("call __mem_text"); self.e("xor edx, edx"); self.store(ins.result)
            return
        if name == "text.bytes":
            self.load(o[1]); self.e("mov esi, eax"); self.e("mov eax, [esi]"); self.e("xor edx, edx"); self.store(ins.result)
            return
        if name == "text.byte":
            self.load(o[1]); self.e("mov esi, eax"); self.load(o[2])
            self.e("test edx, edx"); self.checked("ne", BYTE_PREFIX)
            self.e("cmp eax, [esi]"); self.checked("ae", BYTE_PREFIX)
            self.e("movzx eax, byte [esi+eax+8]"); self.e("xor edx, edx"); self.store(ins.result)
            return
        if name == "text.chr":
            self.load(o[1])
            self.e("test edx, edx"); self.checked("ne", CHAR_PREFIX)
            self.e("cmp eax, 0x10FFFF"); self.checked("a", CHAR_PREFIX)
            self.e("lea ecx, [eax-0xD800]"); self.e("cmp ecx, 0x7FF"); self.checked("be", CHAR_PREFIX)
            self.e("call __chr"); self.e("xor edx, edx"); self.store(ins.result)
            return
        raise X86Error(f"x86 motoru bu sistem çağrısını henüz desteklemiyor: {name}")

    def arith(self, ins):
        op, o = ins.opcode, ins.operands
        if self.operand_type(o[0]).kind is TypeKind.STRING:
            if op != "add": raise X86Error("Metinlerde yalnızca + var.")
            self.load(o[0], "esi", "edx"); self.load(o[1], "edi", "edx")
            self.e("call __concat"); self.e("xor edx, edx"); self.store(ins.result)
            return
        self.load(o[0]); self.load(o[1], "ecx", "ebx")
        if self.operand_type(o[0]).kind is TypeKind.FLOAT:
            if op not in ("add", "sub", "mul", "div"): raise X86Error("Ondalık sayılarda bu işlem yok.")
            self.gen.need("float"); self.e("xchg ecx, ebx"); self.e(f"call __f{op}"); self.store(ins.result)
            return
        # now a = edx:eax, b = ebx:ecx (low dword in ecx) -> helpers expect b = ecx:ebx (high:low) so swap names
        self.e("xchg ecx, ebx")                # b = ecx:ebx  (ecx high, ebx low)
        if op == "add":
            self.e("add eax, ebx"); self.e("adc edx, ecx"); self.trap_if("o", OVERFLOW)
        elif op == "sub":
            self.e("sub eax, ebx"); self.e("sbb edx, ecx"); self.trap_if("o", OVERFLOW)
        elif op == "mul": self.e("call __mul64")
        elif op == "div": self.e("call __sdiv64")
        elif op == "floordiv": self.gen.need("floordiv"); self.e("call __fdiv64")
        else: self.e("call __smod64")
        self.store(ins.result)

    def compare(self, ins):
        op, o = ins.opcode, ins.operands
        if x86_heap.counted(self.operand_type(o[0])): return self.structure_equal(ins, o, op == "ne")
        kind = self.operand_type(o[0]).kind
        first, second = (o[1], o[0]) if op in ("gt", "le") else (o[0], o[1])
        cc = {"lt": "l", "ge": "ge", "gt": "l", "le": "ge", "eq": "e", "ne": "ne"}[op]
        if kind is TypeKind.STRING:
            self.load(o[0], "esi", "edx"); self.load(o[1], "edi", "edx"); self.e("call __tcmp"); self.e("cmp eax, 0")
            cc = {"lt": "l", "le": "le", "gt": "g", "ge": "ge", "eq": "e", "ne": "ne"}[op]
        elif kind is TypeKind.BOOL:
            self.load(o[0]); self.load(o[1], "ecx", "ebx"); self.e("cmp eax, ecx")
            cc = {"lt": "l", "le": "le", "gt": "g", "ge": "ge", "eq": "e", "ne": "ne"}[op]
        else:
            if kind is TypeKind.FLOAT:
                self.gen.need("float")
                self.load(second); self.e("call __fkey"); self.e("push edx"); self.e("push eax")
                self.load(first); self.e("call __fkey"); self.e("pop ebx"); self.e("pop ecx")
            else: self.load(first); self.load(second, "ebx", "ecx")  # second = ecx:ebx (high:low)
            if op in ("eq", "ne"):
                self.e("xor eax, ebx"); self.e("xor edx, ecx"); self.e("or eax, edx")
            else:
                self.e("cmp eax, ebx"); self.e("mov esi, edx"); self.e("sbb esi, ecx")
        self.e(f"set{cc} al"); self.e("movzx eax, al"); self.e("xor edx, edx"); self.store(ins.result)

    def call(self, ins):
        o = ins.operands
        callee = next((f for f in self.module.functions if f.name == o[0].name), None)
        args = o[1:]
        n = len(args)
        if n: self.e(f"sub esp, {8 * n}")
        for k, a in enumerate(args):
            self.load(a)
            self.e(f"mov dword [esp+{8 * k}], eax"); self.e(f"mov dword [esp+{8 * k + 4}], edx")
        self.e(f"call f_{self.module.functions.index(callee)}")
        if n: self.e(f"add esp, {8 * n}")
        if ins.result is not None: self.store(ins.result)

    def bit(self, ins):
        op, o = ins.opcode, ins.operands
        ctype = o[0].type
        if op in ("bit_and", "bit_or", "bit_xor"):
            self.load(o[1]); self.load(o[2], "ecx", "ebx")
            word = op[4:]
            self.e(f"{word} eax, ecx"); self.e(f"{word} edx, ebx")
        elif op == "bit_not":
            self.load(o[1]); self.e("not eax"); self.e("not edx"); self.wrap(ctype)
        else:
            self.load(o[1]); self.load(o[2], "ecx", "ebx")
            message = f"Kaydırma miktarı 0..{ctype.bits - 1} aralığında olmalı."
            bad, ok = self.gen.fresh("bad"), self.gen.fresh("ok")
            self.e("test ebx, ebx"); self.e(f"jnz {bad}")               # a count with a high dword is out of range
            self.e(f"cmp ecx, {ctype.bits}"); self.e(f"jb {ok}")
            self.label(bad); self.trap(message)
            self.label(ok)
            if ctype.bits > 32:
                big, done = self.gen.fresh("big"), self.gen.fresh("done")
                self.e("cmp ecx, 32"); self.e(f"jae {big}")
                if op == "bit_shl": self.e("shld edx, eax, cl"); self.e("shl eax, cl")
                else: self.e("shrd eax, edx, cl"); self.e("sar edx, cl" if ctype.signed else "shr edx, cl")
                self.e(f"jmp {done}")
                self.label(big)                                          # count 32..63: the hardware masks cl to 0..31
                if op == "bit_shl": self.e("mov edx, eax"); self.e("xor eax, eax"); self.e("shl edx, cl")
                elif ctype.signed: self.e("mov eax, edx"); self.e("sar edx, 31"); self.e("sar eax, cl")
                else: self.e("mov eax, edx"); self.e("xor edx, edx"); self.e("shr eax, cl")
                self.label(done)
            else:
                # 0 <= count < bits <= 32, so one 64-bit shift is enough
                if op == "bit_shl": self.e("shld edx, eax, cl"); self.e("shl eax, cl"); self.wrap(ctype)
                else: self.e("shrd eax, edx, cl"); self.e("sar edx, cl")
        self.store(ins.result)

    def to_text(self, ins):
        o = ins.operands
        ct = self.operand_type(o[0])
        if x86_heap.counted(ct): return self.structure_text(ins, o[0])
        self.load(o[0])
        if ct.kind is TypeKind.STRING:
            pass
        elif ct.kind is TypeKind.BOOL:
            self.e(f"mov ecx, {self.gen.strings.label('True')}"); self.e(f"mov ebx, {self.gen.strings.label('False')}")
            self.e("test eax, eax"); self.e("mov eax, ebx"); self.e("cmovne eax, ecx"); self.e("xor edx, edx")
        elif ct.kind is TypeKind.INT:
            self.e("call __int_text"); self.e("xor edx, edx")
        elif ct.kind is TypeKind.FLOAT:
            self.gen.need("float"); self.e("call __float_text"); self.e("push ecx"); self.e("push esi")
            self.e("lea eax, [ecx+8]"); self.e("call __alloc"); self.e("pop esi"); self.e("pop ecx")
            self.e("mov [eax], ecx"); self.e("mov [eax+4], ecx"); self.e("lea edi, [eax+8]"); self.e("rep movsb"); self.e("xor edx, edx")
        else:
            raise X86Error("x86 motoru metin_yap işlevini bu tür için desteklemiyor.")
        self.store(ins.result)


_NEGATE = {"e": "ne", "ne": "e", "l": "ge", "ge": "l", "le": "g", "g": "le", "no": "o", "o": "no",
           "a": "be", "be": "a", "ae": "b", "b": "ae"}


class Generator:
    """One program -> one assembly text for a platform."""

    def __init__(self, module: CANModule, grants, platform):
        self.module, self.grants, self.platform = module, frozenset(grants), platform
        self.start_over()
        self.extra_ops: dict = {}
        self.extra_emit: dict = {}
        self.extra_syscalls: dict = {}

    def start_over(self):
        self.strings, self.needs = _Strings(), set()
        self.types = x86_heap.Types(self.strings)
        self.function_values: dict = {}
        self.counter = 0

    def need(self, part):
        """The program uses this part of the `x86_heap` runtime."""
        self.needs.add(part)

    def function_value(self, name):
        """The label of the function `name` as a value that captured nothing."""
        self.need("heap")
        self.function_values[name] = self.types.label(CANType(TypeKind.STRUCT, name="", fields=()))
        return f"value_{[f.name for f in self.module.functions].index(name)}"

    def fresh(self, kind):
        self.counter += 1
        return f"{kind}_{self.counter}"

    def functions(self, indexes):
        return [line for k in indexes for line in _Function(self, self.module, self.module.functions[k], k).compile()]

    def reached(self, names):
        """Functions the top level or an interrupt handler can call, directly or by address."""
        seen: set = set()
        waiting = [k for k, name in enumerate(names) if name == "__can_toplevel__" or re.fullmatch(r"kesme_\d{1,3}", name)]
        while waiting:
            k = waiting.pop()
            if k in seen: continue
            seen.add(k)
            for ins in (i for b in self.module.functions[k].blocks for i in b.instructions):
                called = {o.name for o in ins.operands if isinstance(o, FuncRef)}
                called |= {o.value for o in ins.operands if isinstance(o, Literal) and (o.type.kind is TypeKind.FUNCTION or o is ins.operands[0]
                                                                                        and ins.opcode == "make_closure")}
                if ins.opcode == "syscall" and ins.operands[0].name.startswith("fn."):
                    called |= {o.value for o in ins.operands if isinstance(o, Literal)}
                waiting += [names.index(name) for name in called if name in names]
        return seen

    def generate(self) -> str:
        validate_module(self.module)
        module = self.module
        names = [f.name for f in module.functions]
        if "__can_toplevel__" not in names: raise X86Error("Üst düzey kod bulunamadı.")
        try:
            body = self.functions(range(len(names)))
        except X86Error:
            # What the program never reaches (the rest of an imported library) may use something not supported here.
            self.start_over()
            body = self.functions(sorted(self.reached(names)))
        for message in (OVERFLOW, ZERO_DIV, DEPTH, CONCAT, MEMORY, "True", "False", ASCII_ONLY):
            self.strings.label(message)
        top = names.index("__can_toplevel__")
        out = [self.platform.header(), "section .text"]
        handlers = {}
        for index, fn in enumerate(module.functions):
            m = re.fullmatch(r"kesme_(\d{1,3})", fn.name)
            if m and not fn.parameters and int(m.group(1)) < 256:
                handlers[int(m.group(1))] = index
        extra_text, extra_data = [], []
        if handlers and self.platform.name == "bare":
            start, extra_text, extra_data = self.platform.interrupts(handlers)
            lines = self.platform.start(top)
            at = lines.index(f"    call f_{top}")
            out += lines[:at] + start + lines[at:]
        else:
            out += self.platform.start(top)
        out += extra_text
        out += body
        out += _RUNTIME
        bare = self.platform.name == "bare"
        more_text, more_data = x86_heap.runtime(self.needs, self.strings, self.types, bare)
        if bare and "float" in self.needs:
            at = out.index(f"    call f_{top}")
            out[at:at] = x86_float.START
        out += more_text
        io_text, io_data, io_bss = x86_io.runtime(self.needs, self.strings, "\n".join(_RUNTIME), getattr(self.platform, "sandbox", ""))
        out += io_text
        out += self.platform.runtime()
        out += ["section .data", "align 4"]
        out += self.strings.emit()
        out += more_data
        out += io_data
        for name, captured in self.function_values.items():
            out += ["align 4, db 0", "    dd 0x40000000, 0", f"value_{names.index(name)}: dd f_{names.index(name)}, {captured}"]
        out += self.platform.data()
        out += extra_data
        out += self.platform.bss()
        out += io_bss
        return "\n".join(out) + "\n"


# Runtime routines shared by every platform. Registers: eax, ebx, ecx, edx, esi, edi are free between IR
# operations; ebp and esp belong to the compiled code. `__write` and `__trap_exit` come from the platform.
_RUNTIME = r"""
__trap:                          ; eax = message text; shows it, then the platform stops the program
    mov esi, eax
    call __trap_show
    jmp __trap_exit

__alloc:                         ; eax = bytes -> eax = 8-aligned block from the bump heap
    add eax, 7
    and eax, -8
    mov ecx, [heap_ptr]
    add eax, ecx
    jc .oom
    cmp eax, [heap_end]
    ja .oom
    mov [heap_ptr], eax
    mov eax, ecx
    ret
.oom:
    mov eax, str_MEMORY
    jmp __trap

__concat:                        ; esi = a, edi = b -> eax = new text
    mov eax, [esi+4]
    add eax, [edi+4]
    cmp eax, 1000000
    ja .toolong
    push eax                     ; characters
    mov ecx, [esi]
    add ecx, [edi]
    push ecx                     ; bytes
    lea eax, [ecx+8]
    call __alloc
    pop ecx
    pop edx
    mov [eax], ecx
    mov [eax+4], edx
    push eax
    mov ebx, edi
    lea edi, [eax+8]
    mov ecx, [esi]
    add esi, 8
    rep movsb
    mov esi, ebx
    mov ecx, [esi]
    add esi, 8
    rep movsb
    pop eax
    ret
.toolong:
    mov eax, str_CONCAT
    jmp __trap

__tcmp:                          ; esi = a, edi = b -> eax = -1, 0 or 1 (byte order = code point order)
    push ebx
    mov ebx, [esi]
    mov edx, [edi]
    mov ecx, ebx
    cmp ecx, edx
    jbe .m
    mov ecx, edx
.m:
    add esi, 8
    add edi, 8
    xor eax, eax
    repe cmpsb
    je .tie
    mov eax, -1
    jb .done
    mov eax, 1
    jmp .done
.tie:
    xor eax, eax
    cmp ebx, edx
    je .done
    mov eax, -1
    jb .done
    mov eax, 1
.done:
    pop ebx
    ret

__fmt_i64:                       ; edx:eax signed -> esi = digits, ecx = count (in numbuf)
    push ebx
    push edi
    lea edi, [numbuf+32]
    xor ebx, ebx
    test edx, edx
    jns .pos
    neg eax
    adc edx, 0
    neg edx
    mov ebx, 1
.pos:
    mov esi, 10
.loop:
    mov ecx, eax
    mov eax, edx
    xor edx, edx
    div esi
    xchg eax, ecx
    div esi
    add dl, '0'
    dec edi
    mov [edi], dl
    mov edx, ecx
    mov ecx, eax
    or ecx, edx
    jnz .loop
    test ebx, ebx
    jz .nosign
    dec edi
    mov byte [edi], '-'
.nosign:
    lea ecx, [numbuf+32]
    sub ecx, edi
    mov esi, edi
    pop edi
    pop ebx
    ret

__print_i64:
    call __fmt_i64
    call __write
    mov esi, newline
    mov ecx, 1
    jmp __write

__print_bool:
    mov esi, str_True
    test eax, eax
    jnz __print_text
    mov esi, str_False
__print_text:                    ; esi = text
    mov ecx, [esi]
    add esi, 8
    call __write
    mov esi, newline
    mov ecx, 1
    jmp __write

__int_text:                      ; edx:eax = integer -> eax = new text
    call __fmt_i64
    push esi
    push ecx
    lea eax, [ecx+8]
    call __alloc
    pop ecx
    pop esi
    mov [eax], ecx
    mov [eax+4], ecx
    lea edi, [eax+8]
    push eax
    rep movsb
    pop eax
    ret

__trap_val:                      ; esi = message prefix, edx:eax = value -> "prefix" + decimal
    push esi
    call __int_text
    mov edi, eax
    pop esi
    call __concat
    jmp __trap

__mem_text:                      ; esi = address, ecx = count -> eax = new text (UTF-8, validated)
    push esi
    push ecx
    xor edx, edx
    mov edi, ecx
.scan:
    test edi, edi
    jz .made
    movzx eax, byte [esi]
    inc esi
    dec edi
    inc edx
    cmp eax, 0x80
    jb .scan
    cmp eax, 0xC2
    jb .bad
    cmp eax, 0xE0
    jb .c1
    cmp eax, 0xF0
    jb .c2
    cmp eax, 0xF5
    jb .c3
    jmp .bad
.c1:
    mov ecx, 1
    jmp .cont
.c2:
    mov ecx, 2
    jmp .cont
.c3:
    mov ecx, 3
.cont:
    cmp edi, ecx
    jb .bad
    cmp eax, 0xE0
    jne .n1
    cmp byte [esi], 0xA0
    jb .bad
.n1:
    cmp eax, 0xED
    jne .n2
    cmp byte [esi], 0xA0
    jae .bad
.n2:
    cmp eax, 0xF0
    jne .n3
    cmp byte [esi], 0x90
    jb .bad
.n3:
    cmp eax, 0xF4
    jne .n4
    cmp byte [esi], 0x90
    jae .bad
.n4:
.loop:
    cmp byte [esi], 0x80
    jb .bad
    cmp byte [esi], 0xC0
    jae .bad
    inc esi
    dec edi
    dec ecx
    jnz .loop
    jmp .scan
.made:
    pop ecx
    pop esi
    push esi
    push ecx
    push edx
    lea eax, [ecx+8]
    call __alloc
    pop edx
    pop ecx
    pop esi
    mov [eax], ecx
    mov [eax+4], edx
    lea edi, [eax+8]
    push eax
    rep movsb
    pop eax
    ret
.bad:
    mov eax, str_ASCII
    jmp __trap

__chr:                           ; eax = code point (checked) -> eax = new one-character text
    push eax
    mov ecx, 1
    cmp eax, 0x80
    jb .size
    mov ecx, 2
    cmp eax, 0x800
    jb .size
    mov ecx, 3
    cmp eax, 0x10000
    jb .size
    mov ecx, 4
.size:
    push ecx
    lea eax, [ecx+8]
    call __alloc
    pop ecx
    pop edx
    mov [eax], ecx
    mov dword [eax+4], 1
    lea edi, [eax+8]
    cmp ecx, 1
    jne .two
    mov [edi], dl
    ret
.two:
    cmp ecx, 2
    jne .three
    mov ebx, edx
    shr ebx, 6
    or bl, 0xC0
    mov [edi], bl
    and dl, 0x3F
    or dl, 0x80
    mov [edi+1], dl
    ret
.three:
    cmp ecx, 3
    jne .four
    mov ebx, edx
    shr ebx, 12
    or bl, 0xE0
    mov [edi], bl
    mov ebx, edx
    shr ebx, 6
    and bl, 0x3F
    or bl, 0x80
    mov [edi+1], bl
    and dl, 0x3F
    or dl, 0x80
    mov [edi+2], dl
    ret
.four:
    mov ebx, edx
    shr ebx, 18
    or bl, 0xF0
    mov [edi], bl
    mov ebx, edx
    shr ebx, 12
    and bl, 0x3F
    or bl, 0x80
    mov [edi+1], bl
    mov ebx, edx
    shr ebx, 6
    and bl, 0x3F
    or bl, 0x80
    mov [edi+2], bl
    and dl, 0x3F
    or dl, 0x80
    mov [edi+3], dl
    ret

__mul64:                         ; a = edx:eax, b = ecx:ebx -> edx:eax, trap on overflow
    xor esi, esi
    test edx, edx
    jns .a_pos
    neg eax
    adc edx, 0
    neg edx
    xor esi, 1
.a_pos:
    test ecx, ecx
    jns .b_pos
    neg ebx
    adc ecx, 0
    neg ecx
    xor esi, 1
.b_pos:
    test edx, edx
    jnz .a_big
    test ecx, ecx
    jnz .b_big
    mul ebx
    jmp .check
.a_big:
    test ecx, ecx
    jnz .ovf
    push eax
    mov eax, edx
    mul ebx
    test edx, edx
    jnz .ovf
    mov edi, eax
    pop eax
    mul ebx
    add edx, edi
    jc .ovf
    jmp .check
.b_big:
    mov edi, eax
    mov eax, ecx
    mul edi
    test edx, edx
    jnz .ovf
    mov ecx, eax
    mov eax, edi
    mul ebx
    add edx, ecx
    jc .ovf
.check:
    test esi, esi
    jnz .neg
    test edx, edx
    js .ovf
    ret
.neg:
    cmp edx, 0x80000000
    ja .ovf
    jb .negate
    test eax, eax
    jnz .ovf
.negate:
    neg eax
    adc edx, 0
    neg edx
    ret
.ovf:
    mov eax, str_OVERFLOW
    jmp __trap

__udivmod64:                     ; unsigned edx:eax / ecx:ebx -> quotient edx:eax, remainder esi:edi (high:low)
    xor esi, esi
    xor edi, edi
    push 64
.loop:
    shl eax, 1
    rcl edx, 1
    rcl edi, 1
    rcl esi, 1                   ; no carry out: both inputs are at most 2^63, so the remainder stays below 2^63
    cmp esi, ecx
    jb .no
    ja .sub
    cmp edi, ebx
    jb .no
.sub:
    sub edi, ebx
    sbb esi, ecx
    or eax, 1
.no:
    dec dword [esp]
    jnz .loop
    add esp, 4
    ret

__sdiv64:                        ; a = edx:eax, b = ecx:ebx -> trunc quotient edx:eax
    mov esi, ecx
    or esi, ebx
    jz .zero
    cmp edx, 0x80000000
    jne .ok
    test eax, eax
    jnz .ok
    cmp ecx, -1
    jne .ok
    cmp ebx, -1
    je .ovf
.ok:
    mov esi, edx
    shr esi, 31
    mov edi, ecx
    shr edi, 31
    push esi
    push edi
    test edx, edx
    jns .a
    neg eax
    adc edx, 0
    neg edx
.a:
    test ecx, ecx
    jns .b
    neg ebx
    adc ecx, 0
    neg ecx
.b:
    call __udivmod64
    pop ecx
    pop ebx
    xor ebx, ecx
    jz .done
    neg eax
    adc edx, 0
    neg edx
.done:
    ret
.zero:
    mov eax, str_ZERO_DIV
    jmp __trap
.ovf:
    mov eax, str_OVERFLOW
    jmp __trap

__smod64:                        ; a = edx:eax, b = ecx:ebx -> floor modulo edx:eax (sign of b, like Python)
    mov esi, ecx
    or esi, ebx
    jz .zero
    push ecx                     ; original b (high), then low
    push ebx
    mov esi, edx
    shr esi, 31
    mov edi, ecx
    shr edi, 31
    push esi                     ; sign a
    push edi                     ; sign b
    test edx, edx
    jns .a
    neg eax
    adc edx, 0
    neg edx
.a:
    test ecx, ecx
    jns .b
    neg ebx
    adc ecx, 0
    neg ecx
.b:
    call __udivmod64
    mov eax, edi
    mov edx, esi
    pop ecx                      ; sign b
    pop ebx                      ; sign a
    test ebx, ebx
    jz .r_done
    neg eax
    adc edx, 0
    neg edx
.r_done:
    pop esi                      ; original b low
    pop edi                      ; original b high
    cmp ebx, ecx
    je .done                     ; same signs: already right
    mov ecx, eax
    or ecx, edx
    jz .done                     ; remainder 0
    add eax, esi
    adc edx, edi
.done:
    ret
.zero:
    mov eax, str_ZERO_DIV
    jmp __trap
""".split("\n")


def _fix_labels(lines, strings: _Strings):
    """The runtime refers to messages by name (str_OVERFLOW...); point those names at the real labels."""
    names = {"str_OVERFLOW": OVERFLOW, "str_ZERO_DIV": ZERO_DIV, "str_DEPTH": DEPTH, "str_CONCAT": CONCAT,
             "str_MEMORY": MEMORY, "str_True": "True", "str_False": "False", "str_ASCII": ASCII_ONLY}
    out = []
    for line in lines:
        for alias, text in names.items():
            if alias in line: line = line.replace(alias, strings.label(text))
        out.append(line)
    return out


class LinuxPlatform:
    """A hosted 32-bit ELF program."""

    name = "linux"

    def __init__(self, sandbox=".can_sandbox"):
        self.sandbox = sandbox              # the directory the program's files live in; relative: from where it is started

    def header(self): return "bits 32\ndefault rel" if False else "bits 32"

    def start(self, top):
        return ["global _start", "_start:",
                "    mov dword [heap_ptr], heap", "    mov dword [heap_end], heap_top",
                "    mov dword [depth], -1",
                f"    call f_{top}",
                "    xor ebx, ebx", "    mov eax, 1", "    int 0x80"]

    def runtime(self):
        return """
__write:                         ; esi = bytes, ecx = count (stdout)
    mov edx, ecx
    mov ecx, esi
    mov ebx, 1
    mov eax, 4
    int 0x80
    ret
__trap_show:                     ; esi = message text; goes to stderr
    mov ecx, [esi]
    mov edx, ecx
    lea ecx, [esi+8]
    mov ebx, 2
    mov eax, 4
    int 0x80
    mov ecx, newline
    mov edx, 1
    mov ebx, 2
    mov eax, 4
    int 0x80
    ret
__trap_exit:
    mov ebx, 1
    mov eax, 1
    int 0x80
""".split("\n")

    has_ports = False
    RAM_SIZE = 1 << 24                  # the same 16 MiB the VM's simulated machine has

    def memory_address(self, f, width):
        """Hosted programs see a 16 MiB array as 'memory', like the VM's simulated machine."""
        f.e(f"cmp eax, {self.RAM_SIZE - width}"); f.checked("a", ADDRESS_PREFIX)
        f.e("lea ebx, [ram+eax]")

    def memory_range(self, f):
        f.e("mov ecx, [esp]"); f.e("lea esi, [eax+ecx]"); f.e(f"cmp esi, {self.RAM_SIZE}")
        f.checked("a", ADDRESS_PREFIX); f.e("lea ebx, [ram+eax]")

    def data(self): return ["newline: db 10"]

    def bss(self):
        return ["section .bss", "align 8", "heap_ptr: resd 1", "heap_end: resd 1", "depth: resd 1",
                "numbuf: resb 40", "align 16", "ram: resb 16777216", "heap: resb 33554432", "heap_top:"]


def generate_assembly(module: CANModule, grants=frozenset(), platform=None) -> str:
    gen = Generator(module, grants, platform or LinuxPlatform())
    text = gen.generate()
    return "\n".join(_fix_labels(text.split("\n"), gen.strings))


def _is_file(stream):
    try: return stream.fileno() >= 0
    except (AttributeError, OSError, ValueError): return False


def _tool(name):
    path = shutil.which(name)
    if path is None:
        raise X86Error(f"x86 motoru için '{name}' bulunamadı (nasm ve ld gerekir).")
    return path


def build_linux(module: CANModule, grants, directory, sandbox=".can_sandbox") -> str:
    """Assemble and link into `directory`; returns the executable's path."""
    asm = generate_assembly(module, grants, LinuxPlatform(sandbox))
    asm_path, obj_path, exe_path = (os.path.join(directory, n) for n in ("prog.asm", "prog.o", "prog"))
    with open(asm_path, "w", encoding="utf-8") as fh: fh.write(asm)
    for cmd in ([_tool("nasm"), "-f", "elf32", asm_path, "-o", obj_path],
                [_tool("ld"), "-m", "elf_i386", "-o", exe_path, obj_path]):
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise X86Error(f"{os.path.basename(cmd[0])} hatası: {proc.stderr.strip()}")
    return exe_path


def run_x86(module: CANModule, grants=frozenset(), output=print, timeout=30, sandbox=".can_sandbox", typed=None):
    """Compile for Linux, run, and print through `output` (one call per output line).
    A trap stops the program like in the VM and raises IRRuntimeError with the same text.
    `typed`: bytes for the program's input. Without it a program that reads talks to the terminal itself."""
    validate_module(module)
    used = {i.operands[0].name for f in module.functions for b in f.blocks for i in b.instructions if i.opcode == "syscall"}
    if any(name.startswith("fs.") for name in used):
        sandbox = os.path.abspath(sandbox)
        os.makedirs(os.path.dirname(sandbox), exist_ok=True)
    live = "console.read" in used and output is print and typed is None and _is_file(sys.stdout)
    if live: sys.stdout.flush()
    with tempfile.TemporaryDirectory() as tmp:
        exe = build_linux(module, grants, tmp, sandbox)
        try:
            proc = subprocess.run([exe], input=typed, stdout=None if live else subprocess.PIPE, stderr=subprocess.PIPE,
                                  timeout=None if live else timeout)
        except subprocess.TimeoutExpired as exc:
            raise IRRuntimeError("Yerel çalıştırma süresi aşıldı.") from exc
    text = (proc.stdout or b"").decode("utf-8", errors="replace")
    if text:
        for line in (text[:-1] if text.endswith("\n") else text).split("\n"):
            output(line)
    if proc.returncode == 0:
        return
    if proc.returncode == 1:
        raise IRRuntimeError(proc.stderr.decode("utf-8", errors="replace").rstrip("\n"))
    raise X86Error(f"Yerel program beklenmedik şekilde bitti (durum {proc.returncode}).")
