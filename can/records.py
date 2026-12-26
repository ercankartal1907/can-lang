"""Record declarations (0.77.0, decision 0019). Shared by the interpreter and lowering,
so both refuse the same declarations with the same messages."""
from __future__ import annotations

from .compiler.lexer import KEYWORDS
from .errors import CANError, located
from .rules import BUILTINS, RESULT_FUNCS, split_top_level

SCALAR_TYPES = ("tam", "ondalık", "mantıksal", "metin", "u8", "u16", "u32", "i8", "i16", "i32")
_TYPE_WORDS = frozenset({"int", "integer", "float", "decimal", "bool", "boolean", "text", "string", "str",
                         "list", "liste", "işlev", "function", "sonuç", "result", "tam", "ondalık", "mantıksal", "metin",
                         "u8", "u16", "u32", "i8", "i16", "i32", "sözlük", "map"})


def collect_records(stmts) -> dict:
    """The records declared at the top level of `stmts`, in order: name -> [(field, type name)].
    Raises CANError, with a position, for a declaration decision 0019 does not allow."""
    functions = {s.name for s in stmts if s.kind == "fn"}
    records: dict = {}
    for s in stmts:
        if s.kind != "record":
            continue

        def fail(message, s=s):
            raise CANError(located(message, s.line, s.col))

        lowered = s.name.lower()
        if s.name in records:
            fail(f"{s.name}: kayıt iki kez tanımlı.")
        if lowered in KEYWORDS or lowered in _TYPE_WORDS or s.name in BUILTINS or s.name in RESULT_FUNCS:
            fail(f"{s.name}: bu ad bir anahtar sözcük, tür ya da yerleşik işlev; kayıt adı olamaz.")
        if s.name in functions:
            fail(f"{s.name}: aynı adlı bir fonksiyon var.")
        if not s.params:
            fail(f"{s.name}: kaydın en az bir alanı olmalı.")
        if len(set(s.params)) != len(s.params):
            fail(f"{s.name}: alan adları birbirinden farklı olmalı.")
        for field, ftype in zip(s.params, s.param_types):
            if not _field_type_ok(ftype, records):
                fail(f"{s.name}.{field}: alan türü desteklenmiyor: {ftype} "
                     f"(tam, ondalık, mantıksal, metin, liste[...] ya da daha önce tanımlı bir kayıt).")
        records[s.name] = list(zip(s.params, s.param_types))
    return records


def _field_type_ok(ftype, records) -> bool:
    if ftype in SCALAR_TYPES or ftype in records:
        return True
    if ftype.startswith(("liste[", "list[")) and ftype.endswith("]"):
        return _field_type_ok(ftype[ftype.index("[") + 1:-1], records)
    if ftype.startswith(("sözlük[", "map[")) and ftype.endswith("]"):
        parts = split_top_level(ftype[ftype.index("[") + 1:-1])
        return len(parts) == 2 and parts[0] in ("tam", "metin") and _field_type_ok(parts[1], records)
    return False
