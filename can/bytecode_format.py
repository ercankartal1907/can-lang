"""Binary bytecode format for CAN (0.23.0).

Layout (little-endian):
  magic   4 bytes  b"CANB"
  version u16      1
  body    tagged values (see _TAG_*)

Decoding is untrusted-input safe: the magic, the version, every length, every
tag and every instruction are checked. After decoding, verify() checks the
bytecode itself: opcodes and their arity, jump targets, slot indexes, function
indexes and call arity, system call names and argument counts, and that every
function ends in a jump or a return. A file that passes is safe to run on the VM;
the VM still checks types and budgets at run time.
"""
from __future__ import annotations

import struct

from .bytecode import CompiledFunction, CompiledModule
from .errors import CANError
from .ir.core import BIT_OPS, CANType, TypeKind
from .ir.syscalls import SYSCALLS

MAGIC = b"CANB"
VERSION = 1

_TAG_NONE, _TAG_FALSE, _TAG_TRUE, _TAG_INT, _TAG_FLOAT, _TAG_STR, _TAG_TYPE, _TAG_TUPLE, _TAG_DICT, _TAG_LIST = range(10)

_OPCODES = {  # opcode -> number of operands after the name
    "PUSH": 1, "LOAD": 1, "STORE": 1, "ARITH": 1, "CMP": 1, "NOT": 0, "AND": 0, "OR": 0,
    "CALL": 2, "JMP": 1, "JMPIF": 1, "RET": 1, "LIST": 1, "LGROW": 1, "GET": 0, "SLICE": 0, "LEN": 0, "LSET": 0,
    "CONV": 1, "SYS": 2, "CALLV": 1, "MKCL": 1, "MKREC": 2, "RGET": 1, "RSET": 1,
    "MKOK": 0, "MKERR": 0, "ISOK": 0, "RVAL": 0, "RERR": 0, "TRY": 1,
    "ICAST": 1, "BIT": 2, "MKMAP": 2, "MGET": 0, "MSET": 0, "MHAS": 0, "MKEYS": 0, "MVALS": 0, "MDEL": 0,
}
_ARITH_OPS = {"add", "sub", "mul", "div", "mod", "floordiv"}
_CMP_OPS = {"eq", "ne", "lt", "le", "gt", "ge", "contains", "starts", "ends"}
_CONV_OPS = {"to_text", "to_int", "to_float", "text_upper", "text_lower", "text_trim"}
_MAX_TOTAL = 16 * 1024 * 1024


class BytecodeFormatError(CANError):
    """The bytes are not a valid CAN bytecode file, or the bytecode is unsafe."""


# ---- encoding -------------------------------------------------------------

def _encode_type(out: bytearray, ctype: CANType | None) -> None:
    if ctype is None:
        out.append(_TAG_NONE)
        return
    out.append(_TAG_TYPE)
    _encode_value(out, ctype.kind.value)
    _encode_value(out, ctype.name)
    _encode_value(out, ctype.bits)
    _encode_value(out, ctype.signed)
    _encode_type(out, ctype.element)
    _encode_value(out, ctype.signature)
    if ctype.kind is TypeKind.STRUCT:  # only record types carry fields, so other types encode as before
        _encode_value(out, tuple((n, t) for n, t in ctype.fields))
    if ctype.kind is TypeKind.MAP:  # only map types carry a key type
        _encode_type(out, ctype.key)


def _encode_value(out: bytearray, value) -> None:
    if value is None:
        out.append(_TAG_NONE)
    elif value is True:
        out.append(_TAG_TRUE)
    elif value is False:
        out.append(_TAG_FALSE)
    elif isinstance(value, int):
        out.append(_TAG_INT)
        out += struct.pack("<q", value)
    elif isinstance(value, float):
        out.append(_TAG_FLOAT)
        out += struct.pack("<d", value)
    elif isinstance(value, str):
        data = value.encode("utf-8")
        out.append(_TAG_STR)
        out += struct.pack("<I", len(data)) + data
    elif isinstance(value, CANType):
        _encode_type(out, value)
    elif isinstance(value, tuple):
        out.append(_TAG_TUPLE)
        out += struct.pack("<I", len(value))
        for item in value:
            _encode_value(out, item)
    elif isinstance(value, list):
        out.append(_TAG_LIST)
        out += struct.pack("<I", len(value))
        for item in value:
            _encode_value(out, item)
    elif isinstance(value, dict):
        out.append(_TAG_DICT)
        out += struct.pack("<I", len(value))
        for key, item in value.items():
            _encode_value(out, key)
            _encode_value(out, item)
    else:
        raise BytecodeFormatError(f"Biçimde yazılamayan değer: {type(value).__name__}")


def encode(compiled: CompiledModule) -> bytes:
    out = bytearray(MAGIC)
    out += struct.pack("<H", VERSION)
    _encode_value(out, [
        {"name": fn.name, "params": [(n, t) for n, t in fn.params], "nslots": fn.nslots,
         "code": fn.code, "returns_value": fn.returns_value}
        for fn in compiled.functions
    ])
    _encode_value(out, compiled.index)
    _encode_value(out, compiled.constants)
    if len(out) > _MAX_TOTAL:
        raise BytecodeFormatError("Bytecode boyutu sınırı aşıyor.")
    return bytes(out)


# ---- decoding -------------------------------------------------------------

class _Reader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def take(self, count: int) -> bytes:
        if count < 0 or self.pos + count > len(self.data):
            raise BytecodeFormatError("Bytecode dosyası beklenenden kısa.")
        chunk = self.data[self.pos:self.pos + count]
        self.pos += count
        return chunk

    def byte(self) -> int:
        return self.take(1)[0]

    def unpack(self, fmt: str):
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))[0]


def _decode_value(r: _Reader, depth: int = 0):
    if depth > 64:
        raise BytecodeFormatError("Bytecode iç içe yapı sınırı aşıyor.")
    tag = r.byte()
    if tag == _TAG_NONE:
        return None
    if tag == _TAG_TRUE:
        return True
    if tag == _TAG_FALSE:
        return False
    if tag == _TAG_INT:
        return r.unpack("<q")
    if tag == _TAG_FLOAT:
        value = r.unpack("<d")
        if value != value or value in (float("inf"), float("-inf")):
            raise BytecodeFormatError("Sonlu olmayan ondalık sabit.")
        return value
    if tag == _TAG_STR:
        length = r.unpack("<I")
        try:
            return r.take(length).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise BytecodeFormatError("Bytecode metni geçerli UTF-8 değil.") from exc
    if tag == _TAG_TYPE:
        kind_text = _decode_value(r, depth + 1)
        name = _decode_value(r, depth + 1)
        bits = _decode_value(r, depth + 1)
        signed = _decode_value(r, depth + 1)
        element = _decode_type_or_none(r, depth + 1)
        signature = _decode_value(r, depth + 1)
        if signature is not None:
            if not (isinstance(signature, tuple) and len(signature) == 2 and isinstance(signature[0], tuple)):
                raise BytecodeFormatError("İşlev türünün imzası bozuk.")
            signature = (signature[0], signature[1])
        try:
            kind = TypeKind(kind_text)
        except ValueError as exc:
            raise BytecodeFormatError(f"Bilinmeyen tür: {kind_text!r}") from exc
        fields = ()
        if kind is TypeKind.STRUCT:
            raw = _decode_value(r, depth + 1)
            if not (isinstance(raw, tuple) and all(isinstance(f, tuple) and len(f) == 2 and isinstance(f[0], str)
                                                   and isinstance(f[1], CANType) for f in raw)):
                raise BytecodeFormatError("Kayıt türünün alan listesi bozuk.")
            fields = raw
        key = None
        if kind is TypeKind.MAP:
            key = _decode_type_or_none(r, depth + 1)
            if not isinstance(key, CANType):
                raise BytecodeFormatError("Sözlük türünün anahtar türü bozuk.")
        return CANType(kind=kind, name=name, bits=bits, signed=signed, element=element, signature=signature,
                       fields=fields, key=key)
    if tag in (_TAG_TUPLE, _TAG_LIST):
        count = r.unpack("<I")
        items = [_decode_value(r, depth + 1) for _ in range(count)]
        return tuple(items) if tag == _TAG_TUPLE else items
    if tag == _TAG_DICT:
        count = r.unpack("<I")
        result = {}
        for _ in range(count):
            key = _decode_value(r, depth + 1)
            if isinstance(key, (list, dict)):
                raise BytecodeFormatError("Sözlük anahtarı karma yapılamaz (liste ya da sözlük).")
            result[key] = _decode_value(r, depth + 1)
        return result
    raise BytecodeFormatError(f"Bilinmeyen etiket: {tag}")


def _decode_type_or_none(r: _Reader, depth: int):
    # a type field is either a type tag or _TAG_NONE; peek at the tag without consuming it
    if r.pos < len(r.data) and r.data[r.pos] == _TAG_NONE:
        r.pos += 1
        return None
    return _decode_value(r, depth)


def decode(data: bytes) -> CompiledModule:
    if not isinstance(data, (bytes, bytearray)):
        raise BytecodeFormatError("Bytecode bayt dizisi olmalı.")
    r = _Reader(bytes(data))
    if r.take(4) != MAGIC:
        raise BytecodeFormatError("Dosya bir CAN bytecode dosyası değil (sihir baytı yok).")
    version = r.unpack("<H")
    if version != VERSION:
        raise BytecodeFormatError(f"Desteklenmeyen bytecode sürümü: {version} (beklenen {VERSION}).")
    functions_raw = _decode_value(r)
    index = _decode_value(r)
    constants = _decode_value(r)
    if r.pos != len(r.data):
        raise BytecodeFormatError("Bytecode sonunda fazla veri var.")
    if not isinstance(functions_raw, list) or not isinstance(index, dict) or not isinstance(constants, dict):
        raise BytecodeFormatError("Bytecode yapısı beklenen biçimde değil.")
    functions = []
    for item in functions_raw:
        if not isinstance(item, dict):
            raise BytecodeFormatError("Fonksiyon kaydı bozuk.")
        try:
            params = [(n, t) for n, t in item["params"]]
            fn = CompiledFunction(name=item["name"], params=params, nslots=item["nslots"],
                                  code=[tuple(i) if isinstance(i, tuple) else i for i in item["code"]],
                                  returns_value=item["returns_value"])
        except (KeyError, TypeError, ValueError) as exc:
            raise BytecodeFormatError(f"Fonksiyon kaydı eksik ya da bozuk: {exc}") from exc
        functions.append(fn)
    compiled = CompiledModule(functions=functions, index=index, constants=constants)
    verify(compiled)
    return compiled


# ---- verification (the bytecode itself) ------------------------------------

def verify(compiled: CompiledModule) -> None:
    fns = compiled.functions
    if {fn.name: i for i, fn in enumerate(fns)} != compiled.index:
        raise BytecodeFormatError("Fonksiyon indeks tablosu tutarsız.")
    for fn in fns:
        if not isinstance(fn.nslots, int) or fn.nslots < len(fn.params):
            raise BytecodeFormatError(f"{fn.name}: yuva sayısı parametrelerden az.")
        if not fn.code:
            raise BytecodeFormatError(f"{fn.name}: boş kod.")
        last = fn.code[-1]
        if not isinstance(last, tuple) or last[0] not in ("JMP", "RET"):
            raise BytecodeFormatError(f"{fn.name}: fonksiyon bir atlama ya da dönüşle bitmiyor.")
        for pc, ins in enumerate(fn.code):
            _verify_instruction(fn, pc, ins, fns, len(fn.code))


def _verify_instruction(fn, pc, ins, fns, length):
    where = f"{fn.name}@{pc}"
    if not isinstance(ins, tuple) or not ins or not isinstance(ins[0], str):
        raise BytecodeFormatError(f"{where}: geçersiz komut.")
    op, args = ins[0], ins[1:]
    if op not in _OPCODES:
        raise BytecodeFormatError(f"{where}: bilinmeyen opcode: {op}")
    if op == "SYS":
        if len(args) != 2 or args[0] not in SYSCALLS:
            raise BytecodeFormatError(f"{where}: bilinmeyen sistem çağrısı.")
        spec = SYSCALLS[args[0]]
        if args[1] not in spec.arities:
            raise BytecodeFormatError(f"{where}: {spec.name} için argüman sayısı yanlış.")
        return
    if len(args) != _OPCODES[op]:
        raise BytecodeFormatError(f"{where}: {op} {_OPCODES[op]} işlenen bekliyor.")
    if op in ("LOAD", "STORE"):
        slot = args[0]
        if not isinstance(slot, int) or not 0 <= slot < fn.nslots:
            raise BytecodeFormatError(f"{where}: yuva indeksi aralık dışında.")
    elif op in ("JMP", "JMPIF"):
        target = args[0]
        if not isinstance(target, int) or not 0 <= target < length:
            raise BytecodeFormatError(f"{where}: atlama hedefi aralık dışında.")
    elif op == "CALL":
        callee, nargs = args
        if not isinstance(callee, int) or not 0 <= callee < len(fns):
            raise BytecodeFormatError(f"{where}: çağrılan fonksiyon indeksi geçersiz.")
        if nargs != len(fns[callee].params):
            raise BytecodeFormatError(f"{where}: çağrı argüman sayısı fonksiyonla uyuşmuyor.")
    elif op == "ARITH" and args[0] not in _ARITH_OPS:
        raise BytecodeFormatError(f"{where}: bilinmeyen aritmetik işlem.")
    elif op == "CMP" and args[0] not in _CMP_OPS:
        raise BytecodeFormatError(f"{where}: bilinmeyen karşılaştırma.")
    elif op == "CONV" and args[0] not in _CONV_OPS:
        raise BytecodeFormatError(f"{where}: bilinmeyen dönüşüm.")
    elif op == "TRY" and args[0] not in ("try_int", "try_float"):
        raise BytecodeFormatError(f"{where}: bilinmeyen deneme dönüşümü.")
    elif op == "ICAST" and not (isinstance(args[0], CANType) and args[0].kind is TypeKind.INT
                                and 1 <= args[0].bits <= 64):
        raise BytecodeFormatError(f"{where}: tam sayı dönüşüm türü bozuk.")
    elif op == "BIT" and not (args[0] in BIT_OPS and isinstance(args[1], CANType)
                              and args[1].kind is TypeKind.INT and 1 <= args[1].bits <= 64):
        raise BytecodeFormatError(f"{where}: bit işlemi bozuk.")
    elif op == "MKMAP":
        mtype, count = args
        if not (isinstance(mtype, CANType) and mtype.kind is TypeKind.MAP and mtype.key is not None
                and mtype.element is not None and isinstance(count, int) and count >= 0 and count % 2 == 0):
            raise BytecodeFormatError(f"{where}: sözlük oluşturma komutu bozuk.")
    elif op == "MKREC":
        rtype, count = args
        if not (isinstance(rtype, CANType) and rtype.kind is TypeKind.STRUCT and rtype.fields
                and isinstance(count, int) and count == len(rtype.fields)):
            raise BytecodeFormatError(f"{where}: kayıt oluşturma komutu bozuk.")
    elif op in ("RGET", "RSET") and not (isinstance(args[0], str) and args[0]):
        raise BytecodeFormatError(f"{where}: kayıt alan adı metin olmalı.")
    elif op == "LGROW" and args[0] not in ("list_fill", "list_append"):
        raise BytecodeFormatError(f"{where}: liste büyütme komutu bozuk.")
    elif op == "LIST" and (not isinstance(args[0], int) or args[0] < 1):
        raise BytecodeFormatError(f"{where}: liste eleman sayısı geçersiz.")
    elif op == "RET" and not isinstance(args[0], bool):
        raise BytecodeFormatError(f"{where}: RET bayrağı bool olmalı.")
