"""Lists, maps, results and the wider text operations of the x86 back end (2.18.16, decision 0140).

A list, map or result is a counted block: [reference count][size class] then the payload the pointer names.
- list:   [length][-] then one 8-byte slot per element
- map:    [count][-] then 16-byte entries (key slot, value slot) in insertion order
- result: [1 when ok][-] then one slot: the value or the error text
- record: one slot per field, in declaration order (2.18.18, decision 0144)
Every counted SSA value owns one reference (`liveness.py`); a block whose last reference is given back goes to the
free list of its size. A change to a list or map writes in place when nobody else holds the block and it has room,
and works on a copy otherwise, so values keep the VM's meaning. Text stays as it was: bump-allocated, never freed.

The runtime knows a type by its descriptor `[kind][element type][key type]`, a record by `[kind][field count][fields][name]`
with `[text before the value][type]` for each field. Only the parts a program uses are added,
so a program without these operations (the CAN OS kernel) compiles to the same code as before.
"""
from __future__ import annotations

from ..ir.core import CANType, Literal, TypeKind
from ..ir.eval import MAX_COLLECTION_ITEMS, MAX_CONVERT_TEXT, MAX_STRING_CHARS, turkish_lower, turkish_upper
from . import x86_float
from .liveness import Liveness

_TEXT = CANType(TypeKind.STRING)
_INT = CANType(TypeKind.INT, bits=64, signed=True)
_BOOL = CANType(TypeKind.BOOL)
_FLOAT = CANType(TypeKind.FLOAT, bits=64, signed=True)
KINDS = {TypeKind.INT: 0, TypeKind.BOOL: 1, TypeKind.STRING: 2, TypeKind.ARRAY: 3, TypeKind.MAP: 4, TypeKind.RESULT: 5,
         TypeKind.STRUCT: 6, TypeKind.FUNCTION: 7, TypeKind.FLOAT: -1}
INDEX_PREFIX = "Liste indeksi sınır dışı: "
LIST_FULL = "Liste eleman sayısı sınırı aşıldı."
LIST_NEGATIVE = "liste_yap: eleman sayısı eksi olamaz."
MAP_FULL = "Sözlük eleman sayısı sınırı aşıldı."
MAP_MISSING = "Sözlükte anahtar yok: "
MAP_DUPLICATE = "Sözlük değerinde yinelenen anahtar: "
ZERO_DIV = "Sıfıra bölme."
RESULT_FAILED = "değer: sonuç başarısız: "
RESULT_OK = "hata_metni: sonuç başarılı, hata metni yok."
TEXT_CONVERT = "Metin dönüşümü sınırı aşıldı."
NUMBER_LONG = "Sayısal dönüşüm girdisi sınırı aşıldı."
NUMBER_BAD = "Tam sayıya dönüştürülemedi."
NUMBER_RANGE = "Tam sayı taşması (64 bit)."


def counted(ctype) -> bool:
    return ctype.kind in (TypeKind.ARRAY, TypeKind.MAP, TypeKind.RESULT, TypeKind.STRUCT, TypeKind.FUNCTION)


class Types:
    """Type descriptors, made on demand."""

    def __init__(self, strings):
        self.strings = strings
        self.labels: dict = {}
        self.lines = ["align 4, db 0"]

    def label(self, ctype) -> str:
        kind = ctype.kind
        if kind is TypeKind.STRUCT: return self.record(ctype)
        if kind is TypeKind.FUNCTION: ctype = CANType(kind, element=_INT)        # what it captured stands in the value itself
        element = self.label(ctype.element) if counted(ctype) else "0"
        key = self.label(ctype.key) if kind is TypeKind.MAP else "0"
        name = {TypeKind.INT: "type_int", TypeKind.BOOL: "type_bool", TypeKind.STRING: "type_text",
                TypeKind.FLOAT: "type_float"}.get(kind)
        ident = (kind, element, key)
        if ident not in self.labels:
            self.labels[ident] = name or f"type_{len(self.labels)}"
            self.lines.append(f"{self.labels[ident]}: dd {KINDS[kind]}, {element}, {key}")
        return self.labels[ident]

    def record(self, ctype) -> str:
        fields = [(self.strings.label((", " if k else "") + name + ": "), self.label(t)) for k, (name, t) in enumerate(ctype.fields)]
        ident = (ctype.name, *fields)
        if ident not in self.labels:
            label = self.labels[ident] = f"type_{len(self.labels)}"
            self.lines.append(f"{label}: dd {KINDS[TypeKind.STRUCT]}, {len(fields)}, {label}_fields, {self.strings.label(ctype.name + '(')}")
            self.lines += _dd(f"{label}_fields", fields)
        return self.labels[ident]


class Structures(Liveness):
    """The part of the x86 function compiler for the operations above."""
    counted = staticmethod(counted)
    OPS = {"list_make", "list_fill", "list_append", "list_get", "list_set", "map_make", "map_get", "map_set", "map_has", "map_remove",
           "map_keys", "map_values", "result_ok", "result_err", "result_is_ok", "result_value", "result_error", "text_ends", "text_lower",
           "record_make", "record_get", "record_set", "try_int", "try_float",
           "text_upper", "text_trim", "text_starts", "text_contains", "slice", "make_closure", "call_value"}

    @property
    def function(self): return self.fn

    def structure_type(self, ins):
        op, o = ins.opcode, ins.operands
        if op in ("result_ok", "result_err", "map_make", "record_make", "slice"): return o[0].type
        if op in ("try_int", "try_float"): return CANType(TypeKind.RESULT, element=_INT if op == "try_int" else _FLOAT)
        if op in ("result_is_ok", "map_has", "text_ends", "text_starts", "text_contains"): return _BOOL
        if op in ("result_error", "text_lower", "text_upper", "text_trim"): return _TEXT
        if op == "list_make": return CANType(TypeKind.ARRAY, element=self.operand_type(o[0]))
        if op == "list_fill": return CANType(TypeKind.ARRAY, element=self.operand_type(o[1]))
        if op == "make_closure":
            target = self.closure_target(o[0])
            return CANType(TypeKind.FUNCTION, signature=(tuple(t for _, t in target.parameters[len(o) - 1:]), target.return_type))
        first = self.operand_type(o[0])
        if op == "call_value": return first.signature[1]
        if op == "list_get": return _TEXT if first.kind is TypeKind.STRING else first.element
        if op in ("map_get", "result_value"): return first.element
        if op == "record_get": return dict(first.fields)[o[1].value]
        if op == "map_keys": return CANType(TypeKind.ARRAY, element=first.key)
        if op == "map_values": return CANType(TypeKind.ARRAY, element=first.element)
        return first                                       # list_set, list_append, map_set, map_remove, record_set

    # -- references
    def type_label(self, ctype):
        self.gen.need("heap")
        return self.gen.types.label(ctype)

    def drop_var(self, name):
        self.e(f"mov eax, dword {self.mem(name)}"); self.e(f"mov ebx, {self.type_label(self.ctype[name])}"); self.e("call __drop")

    def retain_var(self, name):
        self.e(f"mov eax, dword {self.mem(name)}"); self.e("inc dword [eax-8]")

    def edge_references(self, source, target_name, phis):
        """A phi takes over the incoming reference, or copies it; values live on the other edge only are dropped."""
        moved = set()
        for phi in phis:
            inc = phi.operands[1:]
            value = next((inc[k] for k in range(0, len(inc), 2) if inc[k + 1].name == source.name), None)
            if value is not None and not isinstance(value, Literal) and self.is_ptr_var(value.name):
                if value.name in self.live_in[target_name] or value.name in moved: self.retain_var(value.name)
                else: moved.add(value.name)
        for name in sorted(self.live_out[source.name] - self.live_in[target_name] - moved):
            self.drop_var(name)

    def own(self, operand, spare=0):
        """eax = the list or map in `operand` as a block only this value holds, with `spare` bytes of room. The operand's
        reference is used up when this is its last use."""
        self.load(operand)
        if operand.name in self.dying: self.used_up.add(operand.name)
        else: self.e("inc dword [eax-8]")
        self.e(f"mov ebx, {self.type_label(self.operand_type(operand))}"); self.e(f"mov edx, {spare}"); self.e("call __own")

    def put_slot(self, operand, address, replaces=False):
        """Store `operand` (one more reference when counted) in the slot at `address`; `replaces`: give back what was there."""
        ctype = self.operand_type(operand)
        self.load(operand, "ecx", "edx")
        if counted(ctype): self.e("inc dword [ecx-8]")
        if replaces and counted(ctype): self.e(f"mov eax, [{address}]")
        self.e(f"mov [{address}], ecx"); self.e(f"mov [{address}+4], edx")
        if replaces and counted(ctype): self.e(f"mov ebx, {self.type_label(ctype)}"); self.e("call __drop")

    def finish(self, ins, ctype=None):
        """The result is in eax; `ctype`: it was borrowed from a container and needs its own reference."""
        if ctype is not None and counted(ctype): self.e("inc dword [eax-8]")
        self.e("xor edx, edx"); self.store(ins.result)

    # -- operations
    def structure(self, ins):
        op, o = ins.opcode, ins.operands
        getattr(self, "op_" + op)(ins, o)

    def check_index(self, container, index):
        """esi = container, eax = index, checked against the length."""
        text = self.operand_type(container).kind is TypeKind.STRING
        self.load(index); self.load(container, "esi", "ecx")
        self.e("test edx, edx"); self.checked("ne", INDEX_PREFIX)
        self.e(f"cmp eax, [esi{'+4' if text else ''}]"); self.checked("ae", INDEX_PREFIX)

    def op_list_make(self, ins, o):
        if len(o) > MAX_COLLECTION_ITEMS: return self.trap(LIST_FULL)
        self.gen.need("heap")
        self.e(f"mov eax, {8 + 8 * len(o)}"); self.e("call __new"); self.e(f"mov dword [eax], {len(o)}")
        for k, item in enumerate(o): self.put_slot(item, f"eax+{8 + 8 * k}")
        self.finish(ins)

    def op_list_fill(self, ins, o):
        self.gen.need("heap")
        self.load(o[0])
        self.e("test edx, edx"); self.trap_if("l", LIST_NEGATIVE); self.e("test edx, edx"); self.trap_if("ne", LIST_FULL)
        self.e(f"cmp eax, {MAX_COLLECTION_ITEMS}"); self.trap_if("a", LIST_FULL)
        self.load(o[1], "esi", "edx")
        if counted(self.operand_type(o[1])): self.e("add [esi-8], eax")
        self.e("call __fill"); self.finish(ins)

    def op_list_append(self, ins, o):
        self.load(o[0]); self.e(f"cmp dword [eax], {MAX_COLLECTION_ITEMS}"); self.trap_if("ae", LIST_FULL)
        self.own(o[0], 8)
        self.e("mov edi, [eax]"); self.e("inc dword [eax]"); self.put_slot(o[1], "eax+edi*8+8"); self.finish(ins)

    def op_list_get(self, ins, o):
        self.check_index(o[0], o[1])
        if self.operand_type(o[0]).kind is TypeKind.STRING:
            self.gen.need("text_at"); self.e("call __text_at"); return self.finish(ins)
        self.take_slot(ins, "esi+eax*8+8")

    def take_slot(self, ins, address):
        """The result is the value in the slot at `address`."""
        self.e(f"mov edx, [{address}+4]"); self.e(f"mov eax, [{address}]")
        if counted(self.ctype[ins.result]): self.e("inc dword [eax-8]")
        self.store(ins.result)

    def op_list_set(self, ins, o):
        self.check_index(o[0], o[1])
        self.own(o[0])
        self.load(o[1], "edi", "edx"); self.e("lea edi, [eax+edi*8+8]"); self.e("push eax")
        self.put_slot(o[2], "edi", True)
        self.e("pop eax"); self.finish(ins)

    # -- maps
    def find(self, table, key):
        """edi = the entry of `key` in `table`, 0 when it is not there."""
        self.gen.need("heap")
        self.load(table, "esi", "ecx"); self.load(key)
        self.e("call __find_text" if self.operand_type(key).kind is TypeKind.STRING else "call __find_int")

    def trap_key(self, prefix, key):
        self.load(key)
        if self.operand_type(key).kind is not TypeKind.STRING: return self.trap_val(prefix)
        self.gen.need("show")
        self.e("push edx"); self.e("push eax"); self.e("mov esi, esp"); self.e(f"mov ebx, {self.type_label(_TEXT)}"); self.e("call __text_of")
        self.e("mov edi, eax"); self.e(f"mov esi, {self.gen.strings.label(prefix)}"); self.e("call __concat"); self.e("jmp __trap")

    def op_map_make(self, ins, o):
        self.gen.need("heap")
        n = (len(o) - 1) // 2
        if n > MAX_COLLECTION_ITEMS: return self.trap(MAP_FULL)
        self.e(f"mov eax, {8 + 16 * n}"); self.e("call __new"); self.e("mov dword [eax], 0"); self.e("push eax")
        for k in range(n):
            key, value = o[1 + 2 * k], o[2 + 2 * k]
            fresh = self.gen.fresh("ok")
            self.load(key); self.e("mov esi, [esp]")
            self.e("call __find_text" if self.operand_type(key).kind is TypeKind.STRING else "call __find_int")
            self.e("test edi, edi"); self.e(f"jz {fresh}"); self.trap_key(MAP_DUPLICATE, key); self.label(fresh)
            self.e("mov eax, [esp]"); self.put_slot(key, f"eax+{8 + 16 * k}"); self.put_slot(value, f"eax+{16 + 16 * k}")
            self.e("inc dword [eax]")
        self.e("pop eax"); self.finish(ins)

    def op_map_get(self, ins, o):
        there = self.gen.fresh("ok")
        self.find(o[0], o[1]); self.e("test edi, edi"); self.e(f"jnz {there}")
        self.trap_key(MAP_MISSING, o[1]); self.label(there)
        self.take_slot(ins, "edi+8")

    def op_map_has(self, ins, o):
        self.find(o[0], o[1]); self.e("xor eax, eax"); self.e("test edi, edi"); self.e("setne al"); self.finish(ins)

    def own_entry(self, table):
        """edi = an entry of `table` -> eax = the owned map, edi = the same entry in it."""
        self.load(table); self.e("sub edi, eax"); self.e("push edi"); self.own(table); self.e("pop edi"); self.e("add edi, eax")

    def op_map_set(self, ins, o):
        new, end = self.gen.fresh("new"), self.gen.fresh("end")
        self.find(o[0], o[1]); self.e("test edi, edi"); self.e(f"jz {new}")
        self.own_entry(o[0]); self.e("push eax"); self.put_slot(o[2], "edi+8", True); self.e("pop eax"); self.e(f"jmp {end}")
        self.label(new)
        self.load(o[0]); self.e(f"cmp dword [eax], {MAX_COLLECTION_ITEMS}"); self.trap_if("ae", MAP_FULL)
        self.own(o[0], 16)
        self.e("mov edi, [eax]"); self.e("inc dword [eax]"); self.e("shl edi, 4"); self.e("lea edi, [eax+edi+8]")
        self.put_slot(o[1], "edi"); self.put_slot(o[2], "edi+8")
        self.label(end); self.finish(ins)

    def op_map_remove(self, ins, o):
        absent, end = self.gen.fresh("absent"), self.gen.fresh("end")
        element = self.operand_type(o[0]).element
        self.find(o[0], o[1]); self.e("test edi, edi"); self.e(f"jz {absent}")
        self.own_entry(o[0]); self.e("push eax")
        if counted(element):
            self.e("push edi"); self.e("mov eax, [edi+8]"); self.e(f"mov ebx, {self.type_label(element)}"); self.e("call __drop")
            self.e("pop edi"); self.e("mov eax, [esp]")
        self.e("call __cut"); self.e("pop eax"); self.e(f"jmp {end}")
        self.label(absent); self.load(o[0])
        if o[0].name not in self.dying: self.e("inc dword [eax-8]")
        self.label(end); self.finish(ins)

    def op_map_keys(self, ins, o): self.column(ins, o, 8)
    def op_map_values(self, ins, o): self.column(ins, o, 16)

    def column(self, ins, o, offset):
        self.gen.need("heap")
        self.load(o[0], "esi", "ecx"); self.e(f"mov edx, {offset}"); self.e(f"mov ebx, {self.type_label(self.ctype[ins.result])}")
        self.e("call __column"); self.finish(ins)

    # -- results
    def op_result_ok(self, ins, o): self.make_result(ins, o, 1)
    def op_result_err(self, ins, o): self.make_result(ins, o, 0)

    def make_result(self, ins, o, ok):
        self.gen.need("heap")
        self.e("mov eax, 16"); self.e("call __new"); self.e(f"mov dword [eax], {ok}"); self.put_slot(o[1], "eax+8"); self.finish(ins)

    def op_result_is_ok(self, ins, o):
        self.load(o[0]); self.e("mov eax, [eax]"); self.finish(ins)

    def op_result_value(self, ins, o):
        ok = self.gen.fresh("ok")
        self.load(o[0], "esi", "ecx"); self.e("cmp dword [esi], 0"); self.e(f"jne {ok}")
        self.e("mov edi, [esi+8]"); self.e(f"mov esi, {self.gen.strings.label(RESULT_FAILED)}"); self.e("call __concat"); self.e("jmp __trap")
        self.label(ok); self.take_slot(ins, "esi+8")

    def op_result_error(self, ins, o):
        self.load(o[0], "esi", "ecx"); self.e("cmp dword [esi], 0"); self.trap_if("ne", RESULT_OK)
        self.e("mov eax, [esi+8]"); self.finish(ins)

    def op_try_int(self, ins, o): self.try_number(ins, o[0], "number", "__parse_int", NUMBER_BAD)
    def op_try_float(self, ins, o): self.try_number(ins, o[0], "float", "__parse_float", x86_float.FLOAT_BAD)

    def try_number(self, ins, operand, part, reader, message):
        self.gen.need("heap"); self.gen.need(part)
        self.load(operand, "esi", "edx"); self.e(f"call {reader}")
        self.e("push edx"); self.e("push eax"); self.e("push ecx"); self.e("mov eax, 16"); self.e("call __new")
        self.e("pop dword [eax]"); self.e("pop dword [eax+8]"); self.e("pop dword [eax+12]")
        good = self.gen.fresh("ok")
        self.e("cmp dword [eax], 0"); self.e(f"jne {good}"); self.e(f"mov dword [eax+8], {self.gen.strings.label(message)}")
        self.label(good); self.finish(ins)

    def text_to_number(self, ins, operand, part, reader):
        self.gen.need(part)
        good = self.gen.fresh("ok")
        self.load(operand, "esi", "edx"); self.e(f"call {reader}"); self.e("test ecx, ecx"); self.e(f"jnz {good}"); self.e("jmp __trap")
        self.label(good); self.store(ins.result)

    # -- records
    def op_record_make(self, ins, o):
        self.gen.need("heap")
        self.e(f"mov eax, {8 * len(o) - 8}"); self.e("call __new")
        for k, value in enumerate(o[1:]): self.put_slot(value, f"eax+{8 * k}")
        self.finish(ins)

    def closure_target(self, operand):
        return next(f for f in self.module.functions if f.name == operand.value)

    def op_make_closure(self, ins, o):
        """A function value: its code, the types of what it captured, then the captured values."""
        self.gen.need("heap")
        target = self.closure_target(o[0])
        captured = CANType(TypeKind.STRUCT, name="", fields=tuple(target.parameters[:len(o) - 1]))
        self.e(f"mov eax, {8 + 8 * len(o[1:])}"); self.e("call __new")
        self.e(f"mov dword [eax], f_{self.module.functions.index(target)}")
        self.e(f"mov dword [eax+4], {self.gen.types.label(captured)}")
        for k, item in enumerate(o[1:]): self.put_slot(item, f"eax+{8 + 8 * k}")
        self.finish(ins)

    def op_call_value(self, ins, o):
        """The captured values are the first arguments; how many there are is known only when it runs."""
        for item in reversed(o[1:]):
            self.load(item); self.e("push edx"); self.e("push eax")
        more, go = self.gen.fresh("more"), self.gen.fresh("go")
        self.load(o[0], "esi", "ecx")
        self.e("mov ecx, [esi+4]"); self.e("mov ecx, [ecx+4]")
        self.label(more)
        self.e("test ecx, ecx"); self.e(f"jz {go}"); self.e("dec ecx")
        self.e("push dword [esi+ecx*8+12]"); self.e("push dword [esi+ecx*8+8]"); self.e(f"jmp {more}")
        self.label(go)
        self.e("call [esi]"); self.e(f"lea esp, [ebp-{self.frame}]")
        if ins.result is not None: self.store(ins.result)

    def field_offset(self, record, field):
        return 8 * [name for name, _ in self.operand_type(record).fields].index(field.value)

    def op_record_get(self, ins, o):
        self.load(o[0], "esi", "ecx"); self.take_slot(ins, f"esi+{self.field_offset(o[0], o[1])}")

    def op_record_set(self, ins, o):
        self.own(o[0])
        self.e(f"lea edi, [eax+{self.field_offset(o[0], o[1])}]"); self.e("push eax"); self.put_slot(o[2], "edi", True)
        self.e("pop eax"); self.finish(ins)

    # -- text
    def op_text_ends(self, ins, o):
        self.gen.need("text_ends")
        self.load(o[0], "esi", "edx"); self.load(o[1], "edi", "edx"); self.e("call __text_ends"); self.finish(ins)

    def op_text_starts(self, ins, o): self.text_pair(ins, o, "__text_starts")
    def op_text_contains(self, ins, o): self.text_pair(ins, o, "__text_contains")

    def text_pair(self, ins, o, routine):
        self.gen.need("text_find")
        self.load(o[0], "esi", "edx"); self.load(o[1], "edi", "edx"); self.e(f"call {routine}"); self.finish(ins)

    def op_text_lower(self, ins, o): self.changed_text(ins, o, "text_lower")
    def op_text_upper(self, ins, o): self.changed_text(ins, o, "text_upper")
    def op_text_trim(self, ins, o): self.changed_text(ins, o, "text_trim")

    def changed_text(self, ins, o, part):
        self.gen.need(part)
        self.load(o[0], "esi", "edx"); self.e(f"call __{part}"); self.finish(ins)

    def op_slice(self, ins, o):
        """`container[start:stop]`: a negative bound is an index error, one past the end is cut."""
        text = o[0].type.kind is TypeKind.STRING
        for bound in o[2:]:
            self.load(bound); self.e("test edx, edx"); self.checked("l", INDEX_PREFIX)
            near = self.gen.fresh("ok")
            self.e("test edx, edx"); self.e(f"jz {near}"); self.e("mov eax, 0x7FFFFFFF"); self.label(near)
            self.e("push eax")
        self.load(o[1], "esi", "edx")
        if text: self.gen.need("text_slice")
        else: self.gen.need("list_slice"); self.e(f"mov ebx, {self.type_label(o[0].type)}")
        self.e("pop ecx"); self.e("pop eax"); self.e("call __text_slice" if text else "call __list_slice"); self.finish(ins)

    # -- shared operations on these types
    def slot_address(self, operand, register):
        self.e(f"lea {register}, {self.mem(operand.name)}")

    def structure_print(self, operand):
        self.gen.need("show")
        self.slot_address(operand, "esi"); self.e(f"mov ebx, {self.type_label(self.operand_type(operand))}"); self.e("call __print_value")

    def structure_text(self, ins, operand):
        self.gen.need("show")
        self.slot_address(operand, "esi"); self.e(f"mov ebx, {self.type_label(self.operand_type(operand))}"); self.e("call __text_of"); self.finish(ins)

    def structure_equal(self, ins, o, negate):
        self.slot_address(o[0], "esi"); self.slot_address(o[1], "edi"); self.e(f"mov ebx, {self.type_label(self.operand_type(o[0]))}")
        self.e("call __equal")
        if negate: self.e("xor eax, 1")
        self.finish(ins)


# Registers as in the other routines: all but ebp and esp are free, except where a line says it keeps one.
HEAP = r"""
__new:                           ; eax = payload bytes -> eax = block with one reference
    add eax, 8
    cmp eax, 16
    jae .sized
    mov eax, 16
.sized:
    dec eax
    bsr ecx, eax
    inc ecx                      ; size class: 2^ecx bytes hold it
    mov eax, [free_blocks+ecx*4]
    test eax, eax
    jz .fresh
    mov edx, [eax+8]
    mov [free_blocks+ecx*4], edx
    jmp .made
.fresh:
    push ecx
    mov eax, 1
    shl eax, cl
    call __alloc
    pop ecx
.made:
    mov dword [eax], 1
    mov [eax+4], ecx
    add eax, 8
    ret

__children:                      ; eax = block, ebx = type -> esi = first counted slot, edi = step, ecx = how many, ebx = their type
    mov ecx, [eax]               ; length, count, or 1 for a result that is ok (an error text is not counted)
    lea esi, [eax+8]
    mov edi, 8
    cmp dword [ebx], 4
    jne .typed
    add esi, edi
    add edi, edi
.typed:
    mov ebx, [ebx+4]
    cmp dword [ebx], 3           ; signed: a decimal is -1
    jge .done
    xor ecx, ecx
.done:
    ret

__drop:                          ; eax = block, ebx = type: gives one reference back
    dec dword [eax-8]
    jnz .held
    push eax
    cmp dword [ebx], 6
    je .record
    ja .function
    call __children
    test ecx, ecx
    jz .free
.next:
    push ebx
    push ecx
    push esi
    push edi
    mov eax, [esi]
    call __drop
    pop edi
    pop esi
    pop ecx
    pop ebx
    add esi, edi
    dec ecx
    jnz .next
.free:
    pop eax
    mov ecx, [eax-4]
    mov edx, [free_blocks+ecx*4]
    mov [eax], edx
    sub eax, 8
    mov [free_blocks+ecx*4], eax
.held:
    ret
.function:                       ; its code, the type of what it captured, the captured values
    mov ebx, [eax+4]
    add eax, 8
.record:
    mov esi, eax
    mov ecx, [ebx+4]
    mov edi, [ebx+8]
.field:
    test ecx, ecx
    jz .free
    mov ebx, [edi+4]
    cmp dword [ebx], 3
    jl .plain
    push ecx
    push esi
    push edi
    mov eax, [esi]
    call __drop
    pop edi
    pop esi
    pop ecx
.plain:
    add esi, 8
    add edi, 8
    dec ecx
    jmp .field

__retain_children:               ; eax = block, ebx = type: one more reference to everything counted in it (keeps eax)
    cmp dword [ebx], 6
    je .record
    call __children
    test ecx, ecx
    jz .done
.next:
    mov edx, [esi]
    inc dword [edx-8]
    add esi, edi
    dec ecx
    jnz .next
.done:
    ret
.record:
    mov ecx, [ebx+4]
    mov edi, [ebx+8]
    mov esi, eax
.field:
    test ecx, ecx
    jz .done
    mov edx, [edi+4]
    cmp dword [edx], 3
    jl .plain
    mov edx, [esi]
    inc dword [edx-8]
.plain:
    add esi, 8
    add edi, 8
    dec ecx
    jmp .field

__own:                           ; eax = list, map or record (its reference is handed over), ebx = type, edx = spare bytes -> eax = a block of its own
    cmp dword [ebx], 6
    je .record
    mov ecx, [eax]
    shl ecx, 3
    cmp dword [ebx], 4
    jne .bytes
    add ecx, ecx
.bytes:
    add ecx, 8                   ; payload in use
.sized:
    cmp dword [eax-8], 1
    jne .copy
    lea esi, [ecx+edx+8]
    push ecx
    mov ecx, [eax-4]
    mov edi, 1
    shl edi, cl
    pop ecx
    cmp esi, edi
    jbe .same
.copy:
    push eax
    push ebx
    push ecx
    lea eax, [ecx+edx]
    call __new
    pop ecx
    mov esi, [esp+4]
    mov edi, eax
    shr ecx, 2
    rep movsd
    mov ebx, [esp]
    call __retain_children
    pop ebx
    pop ecx
    push eax
    mov eax, ecx
    call __drop
    pop eax
.same:
    ret
.record:
    mov ecx, [ebx+4]
    shl ecx, 3
    jmp .sized

__fill:                          ; eax = length, edx:esi = value -> eax = new list
    push esi
    push edx
    push eax
    lea eax, [eax*8+8]
    call __new
    pop ecx
    pop edx
    pop esi
    mov [eax], ecx
    lea edi, [eax+8]
.next:
    test ecx, ecx
    jz .done
    mov [edi], esi
    mov [edi+4], edx
    add edi, 8
    dec ecx
    jmp .next
.done:
    ret

__find_int:                      ; esi = map, edx:eax = key -> edi = its entry or 0
    mov ecx, [esi]
    lea edi, [esi+8]
    test ecx, ecx
    jz .none
.next:
    cmp [edi], eax
    jne .step
    cmp [edi+4], edx
    je .found
.step:
    add edi, 16
    dec ecx
    jnz .next
.none:
    xor edi, edi
.found:
    ret

__find_text:                     ; esi = map, eax = key text -> edi = its entry or 0
    mov ecx, [esi]
    lea edi, [esi+8]
    test ecx, ecx
    jz .none
    mov edx, [eax]
.next:
    mov ebx, [edi]
    cmp [ebx], edx
    jne .step
    push ecx
    push edi
    lea esi, [ebx+8]
    lea edi, [eax+8]
    mov ecx, edx
    cmp ecx, ecx                 ; an empty text is equal
    repe cmpsb
    pop edi
    pop ecx
    je .found
.step:
    add edi, 16
    dec ecx
    jnz .next
.none:
    xor edi, edi
.found:
    ret

__cut:                           ; eax = owned map, edi = an entry: the entries after it move up
    mov ecx, [eax]
    dec dword [eax]
    shl ecx, 4
    lea ecx, [eax+ecx+8]
    lea esi, [edi+16]
    sub ecx, esi
    shr ecx, 2
    rep movsd
    ret

__column:                        ; esi = map, edx = 8 (keys) or 16 (values), ebx = the list's type -> eax = new list
    push ebx
    push edx
    push esi
    mov eax, [esi]
    lea eax, [eax*8+8]
    call __new
    pop esi
    pop edx
    mov ecx, [esi]
    mov [eax], ecx
    add esi, edx
    lea edi, [eax+8]
.next:
    test ecx, ecx
    jz .copied
    mov edx, [esi]
    mov [edi], edx
    mov edx, [esi+4]
    mov [edi+4], edx
    add esi, 16
    add edi, 8
    dec ecx
    jmp .next
.copied:
    pop ebx
    jmp __retain_children

__equal:                         ; esi, edi = two slots, ebx = their type -> eax = 1 when equal
    mov ecx, [ebx]
    cmp ecx, 2
    jg .block
    je .text
    mov eax, [esi]
    test ecx, ecx
    js .decimal
    cmp eax, [edi]
    jne .no
    mov eax, [esi+4]
    cmp eax, [edi+4]
    jne .no
.yes:
    mov eax, 1
    ret
.no:
    xor eax, eax
    ret
.decimal:                        ; the same bits, or 0.0 and -0.0
    mov edx, [esi+4]
    mov ecx, eax
    or ecx, [edi]
    xor eax, [edi]
    mov ebx, edx
    or ebx, [edi+4]
    add ebx, ebx
    or ecx, ebx
    jz .yes
    xor edx, [edi+4]
    or eax, edx
    jz .yes
    jmp .no
.text:
    mov esi, [esi]
    mov edi, [edi]
    call __tcmp
    test eax, eax
    jz .yes
    jmp .no
.block:
    mov esi, [esi]
    mov edi, [edi]
    cmp esi, edi
    je .yes
    cmp ecx, 6
    je .record
    mov eax, [esi]
    cmp eax, [edi]
    jne .no
    cmp ecx, 4
    je .map
    ja .result
    mov ebx, [ebx+4]
.item:
    test eax, eax
    jz .yes
    add esi, 8
    add edi, 8
    push ebx
    push esi
    push edi
    push eax
    call __equal
    mov edx, eax
    pop eax
    pop edi
    pop esi
    pop ebx
    dec eax
    test edx, edx
    jnz .item
    jmp .no
.result:
    add esi, 8
    add edi, 8
    mov ebx, [ebx+4]
    test eax, eax
    jnz __equal
    mov ebx, type_text
    jmp __equal
.map:                            ; the same keys with equal values, in any order
    add esi, 8
.entry:
    test eax, eax
    jz .yes
    push ebx
    push esi
    push edi
    push eax
    mov edx, [ebx+8]
    mov ecx, [edx]
    mov eax, [esi]
    mov edx, [esi+4]
    mov esi, edi
    cmp ecx, 2
    je .text_key
    call __find_int
    jmp .looked
.text_key:
    call __find_text
.looked:
    test edi, edi
    jz .missing
    mov esi, [esp+8]
    mov ebx, [esp+12]
    mov ebx, [ebx+4]
    add esi, 8
    add edi, 8
    call __equal
    test eax, eax
    jz .missing
    pop eax
    pop edi
    pop esi
    pop ebx
    add esi, 16
    dec eax
    jmp .entry
.missing:
    add esp, 16
    jmp .no
.record:
    mov eax, [ebx+4]
    mov ebx, [ebx+8]
.field:
    test eax, eax
    jz .yes
    push ebx
    push esi
    push edi
    push eax
    mov ebx, [ebx+4]
    call __equal
    mov edx, eax
    pop eax
    pop edi
    pop esi
    pop ebx
    add ebx, 8
    add esi, 8
    add edi, 8
    dec eax
    test edx, edx
    jnz .field
    jmp .no
"""

SHOW = r"""
__print_value:                   ; esi = slot, ebx = type: the value and a new line, written piece by piece
    mov dword [put_at], -1
    call __show
    mov esi, newline
    mov ecx, 1
    jmp __write

__text_of:                       ; esi = slot, ebx = type -> eax = the value as a new text (measured first, then written)
    push esi
    push ebx
    xor eax, eax
    mov [put_at], eax
    mov [put_bytes], eax
    mov [put_chars], eax
    call __show
    cmp dword [put_chars], 1000000
    ja .too_long
    mov eax, [put_bytes]
    add eax, 8
    call __alloc
    mov ecx, [put_bytes]
    mov [eax], ecx
    mov ecx, [put_chars]
    mov [eax+4], ecx
    pop ebx
    pop esi
    push eax
    add eax, 8
    mov [put_at], eax
    call __show
    pop eax
    ret
.too_long:
    mov eax, @TEXT_CONVERT@
    jmp __trap

__put_text:                      ; esi = text, as it is
    mov ecx, [esi]
    mov edx, [esi+4]
    add esi, 8
__put:                           ; esi = bytes, ecx = how many, edx = characters: to the output, the buffer, or only counted
    mov edi, [put_at]
    cmp edi, -1
    je __write
    add [put_bytes], ecx
    add [put_chars], edx
    test edi, edi
    jz .done
    rep movsb
    mov [put_at], edi
.done:
    ret

__show:                          ; esi = slot, ebx = type: the value the way the VM prints it inside a list
    mov ecx, [ebx]
    cmp ecx, 2
    jg .block
    mov eax, [esi]
    je .text
    test ecx, ecx
    js __show_float
    jnz .bool
    mov edx, [esi+4]
    call __fmt_i64
    mov edx, ecx
    jmp __put
.bool:
    mov esi, str_True
    test eax, eax
    jnz __put_text
    mov esi, str_False
    jmp __put_text
.text:
    mov esi, eax
    jmp __show_text
.block:
    mov esi, [esi]
    cmp ecx, 6
    je .record
    cmp ecx, 4
    ja .result
    push dword [esi]             ; [esp+8] items left
    push ebx                     ; [esp+4] type
    push esi                     ; [esp] list position: 8 before the next slot
    mov esi, @[@
    jne .open
    mov esi, @{@
.open:
    call __put_text
    cmp dword [esp+8], 0
    je .close
.item:
    mov esi, [esp]
    add esi, 8
    mov [esp], esi
    mov ebx, [esp+4]
    cmp dword [ebx], 4
    jne .value
    mov ebx, [ebx+8]
    call __show
    mov esi, @: @
    call __put_text
    mov esi, [esp]
    add esi, 8
    mov [esp], esi
    mov ebx, [esp+4]
.value:
    mov ebx, [ebx+4]
    call __show
    dec dword [esp+8]
    jz .close
    mov esi, @, @
    call __put_text
    jmp .item
.close:
    mov ebx, [esp+4]
    mov esi, @]@
    cmp dword [ebx], 4
    jne .closed
    mov esi, @}@
.closed:
    add esp, 12
    jmp __put_text
.result:
    push ebx
    push esi
    cmp dword [esi], 0
    mov esi, @tamam(@
    jne .named
    mov esi, @hata(@
.named:
    call __put_text
    pop esi
    pop ebx
    mov ebx, [ebx+4]
    cmp dword [esi], 0
    jne .payload
    mov ebx, type_text
.payload:
    add esi, 8
    call __show
    mov esi, @)@
    jmp __put_text
.record:
    push esi                     ; [esp+8] slot
    push dword [ebx+4]           ; [esp+4] fields left
    push dword [ebx+8]           ; [esp] field
    mov esi, [ebx+12]
.field:
    call __put_text
    cmp dword [esp+4], 0
    je .ended
    mov ebx, [esp]
    mov esi, [ebx]
    call __put_text
    mov ebx, [esp]
    mov ebx, [ebx+4]
    mov esi, [esp+8]
    call __show
    add dword [esp], 8
    add dword [esp+8], 8
    dec dword [esp+4]
    mov esi, no_text
    jmp .field
.ended:
    add esp, 12
    mov esi, @)@
    jmp __put_text

__show_text:                     ; esi = text, quoted and escaped like Python's repr
    mov ecx, [esi]
    add esi, 8
    lea eax, [esi+ecx]
    push eax                     ; [esp+4] end
    xor edx, edx                 ; 1: has ', 2: has "
    mov edi, esi
.scan:
    cmp edi, eax
    je .scanned
    mov cl, [edi]
    inc edi
    cmp cl, 39
    jne .not_single
    or edx, 1
.not_single:
    cmp cl, 34
    jne .scan
    or edx, 2
    jmp .scan
.scanned:
    mov eax, 39
    cmp edx, 1
    jne .quoted
    mov eax, 34
.quoted:
    push eax                     ; [esp] quote
    push esi
    call .byte
    pop esi
.next:
    cmp esi, [esp+4]
    je .end
    call __decode
    push esi
    push ecx
    cmp eax, [esp+8]
    je .escape
    cmp eax, 92
    je .escape
    mov dl, 'n'
    cmp eax, 10
    je .letter
    mov dl, 'r'
    cmp eax, 13
    je .letter
    mov dl, 't'
    cmp eax, 9
    je .letter
    cmp eax, 32
    jb .hex
    cmp eax, 127
    jb .plain
    je .hex
    mov edi, hidden_ranges
.range:                          ; characters repr does not show
    cmp eax, [edi+4]
    jbe .in_range
    add edi, 8
    jmp .range
.in_range:
    cmp eax, [edi]
    jae .hex
.plain:
    mov edx, 1
    call __put
    jmp .step
.escape:
    mov dl, al
.letter:
    mov byte [put_buffer], 92
    mov [put_buffer+1], dl
    mov ecx, 2
    jmp .buffer
.hex:
    mov ecx, 2
    mov dl, 'x'
    cmp eax, 0x100
    jb .digits
    mov ecx, 4
    mov dl, 'u'
    cmp eax, 0x10000
    jb .digits
    mov ecx, 8
    mov dl, 'U'
.digits:
    mov byte [put_buffer], 92
    mov [put_buffer+1], dl
    push ecx
.digit:
    mov edx, eax
    and edx, 15
    cmp edx, 10
    jb .decimal
    add edx, 'a'-'0'-10
.decimal:
    add edx, '0'
    mov [put_buffer+1+ecx], dl
    shr eax, 4
    dec ecx
    jnz .digit
    pop ecx
    add ecx, 2
.buffer:
    mov edx, ecx
    mov esi, put_buffer
    call __put
.step:
    pop ecx
    pop esi
    add esi, ecx
    jmp .next
.end:
    pop eax
    pop ecx
.byte:                           ; al = one ASCII character
    mov [put_buffer], al
    mov esi, put_buffer
    mov ecx, 1
    mov edx, 1
    jmp __put
"""

DECODE = r"""
__decode:                        ; esi = a character (UTF-8) -> eax = code point, ecx = bytes (keeps esi, ebx, edi)
    movzx eax, byte [esi]
    mov ecx, 1
    cmp eax, 0x80
    jb .done
    push ebx
    inc ecx
    mov ebx, 0x1F
    cmp eax, 0xE0
    jb .lead
    inc ecx
    mov ebx, 0x0F
    cmp eax, 0xF0
    jb .lead
    inc ecx
    mov ebx, 0x07
.lead:
    and eax, ebx
    mov ebx, 1
.next:
    movzx edx, byte [esi+ebx]
    and edx, 0x3F
    shl eax, 6
    or eax, edx
    inc ebx
    cmp ebx, ecx
    jb .next
    pop ebx
.done:
    ret
"""

TEXT_AT = r"""
__text_at:                       ; esi = text, eax = index inside it -> eax = the character there, as a text
    mov ecx, [esi]
    cmp ecx, [esi+4]
    lea esi, [esi+8]
    jne .walk
    movzx eax, byte [esi+eax]    ; one byte per character
.ascii:
    lea eax, [eax+eax*2]
    lea eax, [ascii_texts+eax*4]
    ret
.walk:
    test eax, eax
    jz .here
.skip:
    inc esi
    mov cl, [esi]
    and cl, 0xC0
    cmp cl, 0x80
    je .skip
    dec eax
    jnz .skip
.here:
    movzx eax, byte [esi]
    cmp eax, 0x80
    jb .ascii
    mov ecx, 2
    cmp eax, 0xE0
    jb .wide
    inc ecx
    cmp eax, 0xF0
    jb .wide
    inc ecx
.wide:
    push esi
    push ecx
    lea eax, [ecx+8]
    call __alloc
    pop ecx
    pop esi
    mov [eax], ecx
    mov dword [eax+4], 1
    lea edi, [eax+8]
    rep movsb
    ret
"""

TEXT_ENDS = r"""
__text_ends:                     ; esi = text, edi = ending -> eax = 1 when the text ends with it
    mov ecx, [edi]
    mov eax, [esi]
    sub eax, ecx
    jb .no
    lea esi, [esi+eax+8]
    add edi, 8
    cmp eax, eax                 ; an empty ending always fits
    repe cmpsb
    jne .no
    mov eax, 1
    ret
.no:
    xor eax, eax
    ret
"""

TEXT_LOWER = r"""
__text_lower:                    ; esi = text -> eax = new text in lower case, with the VM's Turkish rules
    push esi
    lea eax, [esi+8]
    mov [lower_from], eax
    add eax, [esi]
    mov [lower_to], eax
    xor edi, edi                 ; first pass: the bytes it takes
    call .pass
    mov ecx, [esp]
    push edi
    lea eax, [edi+8]
    call __alloc
    pop dword [eax]
    pop esi
    mov ecx, [esi+4]             ; every character becomes one character
    mov [eax+4], ecx
    push eax
    lea edi, [eax+8]
    call .pass
    pop eax
    ret
.pass:                           ; edi = 0-based count while measuring, or the place to write (above 1 MB or in the heap)
    mov [encode_at], edi
    mov esi, [lower_from]
.next:
    cmp esi, [lower_to]
    je .done
    call __decode
    push ecx
    call .map
    call __encode
    pop ecx
    add esi, ecx
    jmp .next
.done:
    ret
.map:                            ; eax = character at esi -> eax = its lower case (keeps esi, edi)
    cmp eax, 0x80
    jae .wide
    cmp eax, 'A'
    jb .same
    cmp eax, 'Z'
    ja .same
    cmp eax, 'I'
    je .dotless
    add eax, 32
.same:
    ret
.dotless:
    mov eax, 0x131
    ret
.wide:
    cmp eax, 0x3A3
    je .sigma
    mov ebx, lower_ranges
.range:                          ; [first][last][step - 1][difference], in order
    cmp eax, [ebx+4]
    jbe .candidate
    add ebx, 16
    jmp .range
.candidate:
    mov ecx, eax
    sub ecx, [ebx]
    jb .same
    test ecx, [ebx+8]
    jnz .same
    add eax, [ebx+12]
    ret
.sigma:                          ; at the end of a word: a cased letter before it, none after it
    push esi
.back:
    cmp esi, [lower_from]
    je .inner
.lead:
    dec esi
    mov al, [esi]
    and al, 0xC0
    cmp al, 0x80
    je .lead
    call .class
    cmp ebx, 2
    je .back
    cmp ebx, 1
    jne .inner
    mov esi, [esp]
    add esi, 2
.ahead:
    cmp esi, [lower_to]
    je .final
    call .class
    add esi, ecx
    cmp ebx, 2
    je .ahead
    cmp ebx, 1
    je .inner
.final:
    pop esi
    mov eax, 0x3C2
    ret
.inner:
    pop esi
    mov eax, 0x3C3
    ret
.class:                          ; esi = a character -> ebx = 0, 1 (cased) or 2 (skipped by the sigma rule), ecx = its bytes
    call __decode
    mov ebx, case_ranges
.class_range:
    cmp eax, [ebx+4]
    jbe .class_candidate
    add ebx, 12
    jmp .class_range
.class_candidate:
    cmp eax, [ebx]
    mov ebx, [ebx+8]
    jae .classed
    xor ebx, ebx
.classed:
    ret
"""

NUMBER = r"""
__parse_int:                     ; esi = text -> edx:eax = the whole number in it and ecx = 1; ecx = 0 and eax = why not
    cmp dword [esi+4], @MAX_CONVERT_TEXT@
    jbe .fits
    mov eax, @NUMBER_LONG@
    xor ecx, ecx
    ret
.fits:
    mov eax, [esi]
    add esi, 8
    add eax, esi
    push ebp
    push eax                     ; [esp+8] end
    push 0                       ; [esp+4] 1: negative, 2: more than 64 bits
    push 0                       ; [esp] 0: nothing yet, 1: a digit has to follow, 2: after a digit, 3: spaces at the end
    xor ebp, ebp                 ; ebp:edi = number
    xor edi, edi
.next:
    cmp esi, [esp+8]
    je .end
    call __decode
    add esi, ecx
    cmp eax, '_'
    je .underscore
    cmp eax, '+'
    je .sign
    cmp eax, '-'
    je .minus
    mov ebx, number_ranges
.range:
    cmp eax, [ebx+4]
    jbe .candidate
    add ebx, 12
    jmp .range
.candidate:
    sub eax, [ebx]
    jb .bad
    cmp dword [ebx+8], 0
    jne .space
    cmp dword [esp], 3
    je .bad
    mov dword [esp], 2
    push eax
    mov ebx, 10
    mov eax, edi
    mul ebx
    pop ecx
    add eax, ecx
    adc edx, 0
    mov edi, eax
    mov ecx, edx
    mov eax, ebp
    mul ebx
    add eax, ecx
    adc edx, 0
    mov ebp, eax
    test edx, edx
    jz .next
    or dword [esp+4], 2
    jmp .next
.space:
    mov edx, [esp]
    test edx, edx
    jz .next
    cmp edx, 1
    je .bad
    mov dword [esp], 3
    jmp .next
.underscore:
    cmp dword [esp], 2
    jne .bad
    mov dword [esp], 1
    jmp .next
.minus:
    or dword [esp+4], 1
.sign:
    cmp dword [esp], 0
    jne .bad
    mov dword [esp], 1
    jmp .next
.end:
    cmp dword [esp], 2
    jb .bad
    test dword [esp+4], 2
    jnz .range_bad
    mov eax, edi
    mov edx, ebp
    test dword [esp+4], 1
    jz .positive
    neg edx
    neg eax
    sbb edx, 0
    test edx, edx
    js .good
    mov ecx, edx
    or ecx, eax
    jz .good                     ; -0
    jmp .range_bad
.positive:
    test edx, edx
    js .range_bad
.good:
    mov ecx, 1
.out:
    add esp, 12
    pop ebp
    ret
.range_bad:
    mov eax, @NUMBER_RANGE@
    jmp .failed
.bad:
    mov eax, @NUMBER_BAD@
.failed:
    xor ecx, ecx
    xor edx, edx
    jmp .out
"""

ENCODE = """
__encode:                        ; eax = code point: written at edi, or only counted
    mov ecx, 1
    cmp eax, 0x80
    jb .counted
    inc ecx
    cmp eax, 0x800
    jb .counted
    inc ecx
    cmp eax, 0x10000
    jb .counted
    inc ecx
.counted:
    cmp dword [encode_at], 0
    je .advance
    cmp ecx, 1
    je .single
    push ecx
.tail:
    mov edx, eax
    and edx, 0x3F
    or edx, 0x80
    mov [edi+ecx-1], dl
    shr eax, 6
    dec ecx
    cmp ecx, 1
    ja .tail
    pop ecx
    mov edx, 0xF00
    shr edx, cl                  ; 2: C0, 3: E0, 4: F0 in the low byte
    or eax, edx
.single:
    mov [edi], al
.advance:
    add edi, ecx
    ret
"""

TEXT_UPPER = r"""
__text_upper:                    ; esi = text -> eax = new text in upper case, with the VM's Turkish rules (ß becomes SS)
    push esi
    lea eax, [esi+8]
    mov [upper_from], eax
    add eax, [esi]
    mov [upper_to], eax
    xor edi, edi                 ; first pass: the bytes and characters it takes
    call .pass
    cmp dword [upper_chars], @MAX_STRING_CHARS@
    ja .too_long
    push edi
    lea eax, [edi+8]
    call __alloc
    pop dword [eax]
    mov ecx, [upper_chars]
    mov [eax+4], ecx
    pop esi
    push eax
    lea edi, [eax+8]
    call .pass
    pop eax
    ret
.too_long:
    mov eax, @TEXT_CONVERT@
    jmp __trap
.pass:
    mov [encode_at], edi
    mov dword [upper_chars], 0
    mov esi, [upper_from]
.next:
    cmp esi, [upper_to]
    je .done
    call __decode
    add esi, ecx
    cmp eax, 0x80
    jae .wide
    cmp eax, 'a'
    jb .put_next
    cmp eax, 'z'
    ja .put_next
    sub eax, 32
    cmp eax, 'I'
    jne .put_next
    mov eax, 0x130
.put_next:
    call .put
    jmp .next
.put:
    inc dword [upper_chars]
    jmp __encode
.done:
    ret
.wide:
    mov ebx, upper_more
.more:                           ; [character][first][second][third or 0]: one character that becomes two or three
    cmp eax, [ebx]
    jb .single
    je .several
    add ebx, 16
    jmp .more
.several:
    push dword [ebx+12]
    push dword [ebx+8]
    mov eax, [ebx+4]
    call .put
    pop eax
    call .put
    pop eax
    test eax, eax
    jz .next
    jmp .put_next
.single:
    mov ebx, upper_ranges
.range:                          ; [first][last][step - 1][difference], in order
    cmp eax, [ebx+4]
    jbe .candidate
    add ebx, 16
    jmp .range
.candidate:
    mov ecx, eax
    sub ecx, [ebx]
    jb .put_next
    test ecx, [ebx+8]
    jnz .put_next
    add eax, [ebx+12]
    jmp .put_next
"""

TEXT_TRIM = r"""
__text_trim:                     ; esi = text -> eax = the text without the white space at both ends (itself when there is none)
    push esi
    mov edi, [esi]
    add esi, 8
    add edi, esi
    xor ebx, ebx                 ; characters taken off
.front:
    cmp esi, edi
    je .cut
    call __decode
    call .space
    jne .back
    add esi, ecx
    inc ebx
    jmp .front
.back:
    push esi
    mov esi, edi
.lead:
    dec esi
    mov al, [esi]
    and al, 0xC0
    cmp al, 0x80
    je .lead
    call __decode
    call .space
    mov edx, esi
    pop esi
    jne .cut
    mov edi, edx
    inc ebx
    jmp .back
.cut:
    pop eax
    test ebx, ebx
    jz .done
    mov edx, [eax+4]
    sub edx, ebx
    push edx
    jmp __copy_text
.space:                          ; ZF when eax is white space (keeps the other registers but edx)
    mov edx, space_ranges
.range:
    cmp eax, [edx+4]
    jbe .candidate
    add edx, 8
    jmp .range
.candidate:
    cmp eax, [edx]
    jb .done
    cmp eax, eax
.done:
    ret
"""

COPY_TEXT = r"""
__copy_text:                     ; esi = first byte, edi = after the last, [esp] = characters (taken off), then the return address -> eax = text
    sub edi, esi
    push esi
    push edi
    lea eax, [edi+8]
    call __alloc
    pop ecx
    pop esi
    mov [eax], ecx
    pop dword [eax+4]
    lea edi, [eax+8]
    rep movsb
    ret
"""

TEXT_FIND = r"""
__text_starts:                   ; esi = text, edi = beginning -> eax = 1 when the text begins with it
    mov ecx, [edi]
    cmp ecx, [esi]
    ja .no
    add esi, 8
    add edi, 8
    cmp ecx, ecx                 ; an empty beginning always fits
    repe cmpsb
    jne .no
    mov eax, 1
    ret
.no:
    xor eax, eax
    ret

__text_contains:                 ; esi = text, edi = part -> eax = 1 when the part is somewhere in the text
    mov edx, [edi]
    mov ebx, [esi]
    sub ebx, edx                 ; how many more places to try
    jb .no
    add esi, 8
    add edi, 8
.at:
    push esi
    push edi
    mov ecx, edx
    cmp ecx, ecx
    repe cmpsb
    pop edi
    pop esi
    je .yes
    inc esi
    sub ebx, 1
    jnc .at
.no:
    xor eax, eax
    ret
.yes:
    mov eax, 1
    ret
"""

TEXT_SLICE = r"""
__text_slice:                    ; esi = text, eax = first, ecx = end (neither negative) -> eax = the characters between them
    cmp ecx, [esi+4]
    jbe .inside
    mov ecx, [esi+4]
.inside:
    sub ecx, eax
    ja .some
    mov eax, @EMPTY@
    ret
.some:
    cmp ecx, [esi+4]
    jne .part
    mov eax, esi
    ret
.part:
    push ecx
    mov edi, [esi]
    cmp edi, [esi+4]
    lea esi, [esi+8]
    jne .walk
    add esi, eax                 ; one byte per character
    lea edi, [esi+ecx]
    jmp __copy_text
.walk:
    add edi, esi
    call .skip
    push esi
    mov eax, ecx
    call .skip
    mov edi, esi
    pop esi
    jmp __copy_text
.skip:                           ; esi = a character: eax characters on, at most to edi
    test eax, eax
    jz .there
.step:
    inc esi
    cmp esi, edi
    je .there
    mov dl, [esi]
    and dl, 0xC0
    cmp dl, 0x80
    je .step
    dec eax
    jnz .step
.there:
    ret
"""

LIST_SLICE = r"""
__list_slice:                    ; esi = list, eax = first, ecx = end (neither negative), ebx = type -> eax = new list
    cmp ecx, [esi]
    jbe .inside
    mov ecx, [esi]
.inside:
    sub ecx, eax
    ja .some
    xor ecx, ecx
.some:
    lea esi, [esi+eax*8+8]
    push ebx
    push ecx
    push esi
    lea eax, [ecx*8+8]
    call __new
    pop esi
    pop ecx
    pop ebx
    mov [eax], ecx
    lea edi, [eax+8]
    add ecx, ecx
    rep movsd
    jmp __retain_children
"""

_TABLES: dict = {}


def _table(name, make):
    if name not in _TABLES: _TABLES[name] = make()
    return _TABLES[name]


def _points(first):
    return (c for c in range(first, 0x110000) if not 0xD800 <= c <= 0xDFFF)


def _hidden_ranges():
    """Characters from U+0080 up that this Python's repr escapes: [first, last]."""
    runs: list = []
    for c in _points(0x80):
        if chr(c).isprintable(): continue
        if runs and runs[-1][1] == c - 1: runs[-1][1] = c
        else: runs.append([c, c])
    return runs + [[0x110000, 0xFFFFFFFF]]


def _lower_ranges(change=turkish_lower):
    """[first, last, step - 1, difference] for the characters from U+0080 up the VM's küçük_harf changes (step 1 or 2)."""
    runs: list = []
    for c in _points(0x80):
        low = change(chr(c))
        if low == chr(c): continue
        if len(low) != 1:
            if change is turkish_upper: continue                  # these are in _upper_more
            raise ValueError(f"U+{c:04X} küçük harfte tek karakter değil.")
        difference = ord(low) - c
        last = runs[-1] if runs else None
        if last and last[3] == difference and (c - last[1] == last[2] + 1 or last[0] == last[1] and c - last[1] == 2):
            last[2], last[1] = c - last[1] - 1, c
        else: runs.append([c, c, 0, difference])
    return [[a, b, s, d & 0xFFFFFFFF] for a, b, s, d in runs] + [[0x110000, 0xFFFFFFFF, 0xFFFFFFFF, 0]]


def _upper_more():
    """[character, first, second, third or 0] for the characters büyük_harf turns into two or three."""
    rows = [(c, *map(ord, turkish_upper(chr(c)))) for c in _points(0x80) if len(turkish_upper(chr(c))) > 1]
    if any(len(r) > 4 for r in rows): raise ValueError("Büyük harfte üçten çok karakter.")
    return [(*r, 0)[:4] for r in rows] + [(0xFFFFFFFF, 0, 0, 0)]


def _space_ranges():
    """[first, last] of the characters `kırp` takes off."""
    runs: list = []
    for c in _points(0):
        if not chr(c).isspace(): continue
        if runs and runs[-1][1] == c - 1: runs[-1][1] = c
        else: runs.append([c, c])
    return runs + [[0x110000, 0xFFFFFFFF]]


def _case_ranges():
    """[first, last, class] for the final-sigma rule, read from this Python: 1 cased, 2 skipped (case-ignorable)."""
    runs: list = []
    for c in _points(0):
        ch = chr(c)
        kind = 1 if (" " + ch + "Σ").lower()[-1] == "ς" else 2 if ("a" + ch + "Σ").lower()[-1] == "ς" else 0
        if not kind: continue
        if runs and runs[-1][1] == c - 1 and runs[-1][2] == kind: runs[-1][1] = c
        else: runs.append([c, c, kind])
    return runs + [[0x110000, 0xFFFFFFFF, 0]]


def _number_ranges():
    """[first, last, 1 for a space or 0 for the digits from 0 up] for what this Python's `int` reads in a text."""
    runs: list = []
    for c in _points(0):
        ch = chr(c)
        if ch in "+-_" or not (ch.isspace() or ch.isdecimal()): continue
        try: space = int("1" + ch) == 1
        except ValueError: continue
        if runs and runs[-1][1] == c - 1 and runs[-1][2] == space and (space or int(ch)): runs[-1][1] = c
        else: runs.append([c, c, int(space)])
    return runs + [[0x110000, 0xFFFFFFFF, 1]]


def _dd(name, rows):
    return [f"{name}:"] + ["    dd " + ", ".join(map(str, row)) for row in rows]


FLOORDIV = """
__fdiv64:                        ; a = edx:eax, b = ecx:ebx -> quotient rounded down, edx:eax (`//`)
    push edx
    push eax
    push ecx
    push ebx
    call __sdiv64                ; stops the program on zero and on overflow
    push edx
    push eax
    mov eax, [esp+16]
    mov edx, [esp+20]
    mov ebx, [esp+8]
    mov ecx, [esp+12]
    call __smod64
    or eax, edx                  ; 0: nothing remains
    mov ecx, [esp+20]
    xor ecx, [esp+12]            ; negative: the signs differ
    test eax, eax
    pop eax
    pop edx
    jz .done
    test ecx, ecx
    jns .done
    sub eax, 1
    sbb edx, 0
.done:
    add esp, 16
    ret
"""


def runtime(needs, strings, types, bare=False):
    """(text section lines, data section lines) for the parts in `needs`."""
    text, data = "", []
    decimals = "type_float" in types.labels.values()
    if "float" in needs or decimals:
        text, more = x86_float.runtime(strings, bare, decimals and "show" in needs,
                                       {"NUMBER_LONG": NUMBER_LONG, "NUMBER_RANGE": NUMBER_RANGE, "ZERO_DIV": ZERO_DIV})
        data += more
        needs = needs | {"number"}                            # it reads digits with the same table
    if "heap" in needs:
        text += HEAP
        data += ["align 4, db 0", "free_blocks: dd " + ", ".join(["0"] * 32)]
    if "show" in needs:
        text += SHOW if decimals else SHOW.replace("    js __show_float\n", "")
        data += ["align 4, db 0", "put_at: dd 0", "put_bytes: dd 0", "put_chars: dd 0", "put_buffer: dd 0, 0, 0", "no_text: dd 0, 0"]
        data += _dd("hidden_ranges", _table("hidden", _hidden_ranges))
    if needs & {"show", "text_lower", "text_upper", "text_trim", "number"}: text += DECODE
    if needs & {"text_lower", "text_upper"}:
        text += ENCODE
        data += ["align 4, db 0", "encode_at: dd 0"]
    if "text_upper" in needs:
        text += TEXT_UPPER.replace("@MAX_STRING_CHARS@", str(MAX_STRING_CHARS)).replace("@TEXT_CONVERT@", strings.label(TEXT_CONVERT))
        data += ["align 4, db 0", "upper_from: dd 0", "upper_to: dd 0", "upper_chars: dd 0"]
        data += _dd("upper_ranges", _table("upper", lambda: _lower_ranges(turkish_upper))) + _dd("upper_more", _table("upper_more", _upper_more))
    if "text_trim" in needs:
        text += TEXT_TRIM
        data += ["align 4, db 0"] + _dd("space_ranges", _table("space", _space_ranges))
    if needs & {"text_trim", "text_slice"}: text += COPY_TEXT
    if "text_find" in needs: text += TEXT_FIND
    if "text_slice" in needs: text += TEXT_SLICE.replace("@EMPTY@", strings.label(""))
    if "list_slice" in needs: text += LIST_SLICE
    if "number" in needs:
        text += NUMBER.replace("@MAX_CONVERT_TEXT@", str(MAX_CONVERT_TEXT))
        for name, message in (("LONG", NUMBER_LONG), ("BAD", NUMBER_BAD), ("RANGE", NUMBER_RANGE)):
            text = text.replace(f"@NUMBER_{name}@", strings.label(message))
        data += ["align 4, db 0"] + _dd("number_ranges", _table("number", _number_ranges))
    if "text_at" in needs:
        text += TEXT_AT
        data += ["align 4, db 0"] + _dd("ascii_texts", ([1, 1, c] for c in range(128)))
    if "text_ends" in needs: text += TEXT_ENDS
    if "floordiv" in needs: text += FLOORDIV
    if "text_lower" in needs:
        text += TEXT_LOWER
        data += ["align 4, db 0", "lower_from: dd 0", "lower_to: dd 0"]
        data += _dd("lower_ranges", _table("lower", _lower_ranges)) + _dd("case_ranges", _table("case", _case_ranges))
    text = text.replace("@TEXT_CONVERT@", strings.label(TEXT_CONVERT)) if "show" in needs else text
    if "show" in needs:
        for piece in ("[", "]", "{", "}", ": ", ", ", "tamam(", "hata(", ")"):
            text = text.replace(f"@{piece}@", strings.label(piece))
    if needs & {"heap", "show"}:
        types.label(_TEXT)                                    # the error text of a result
        data += types.lines
    return text.split("\n") if text else [], data
