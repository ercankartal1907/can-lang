"""The operator type rules, in one place (0.20.0).

Both the AST type checker (typecheck.py) and lowering (lower.py) call these
functions. Before 0.20.0 the rules were written out twice and could drift apart.

A rule returns the result type. It raises RuleError when both operand types are
known and the combination is not allowed. When an operand type is unknown (None),
arithmetic returns None (the result type is unknown) and comparisons still return
BOOL, because their result type does not depend on the operands.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .ir.core import CANType, TypeKind

INT = CANType(TypeKind.INT, "", 64, True)
FLOAT = CANType(TypeKind.FLOAT, "", 64, True)
BOOL = CANType(TypeKind.BOOL)
TEXT = CANType(TypeKind.STRING)

NUMERIC = (INT, FLOAT)
ORDERED = (INT, FLOAT, TEXT)
COMPARISONS = ("<", ">", "<=", ">=")


class RuleError(Exception):
    """A typing rule was broken. The message is the user-facing text."""


def split_top_level(text: str) -> list:
    """Split at commas that are not inside parentheses or brackets."""
    parts, depth, current = [], 0, ""
    for ch in text:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(current.strip())
            current = ""
        else:
            current += ch
    if current.strip():
        parts.append(current.strip())
    return parts


def parse_function_type(name: str):
    """'işlev(a,b):c' -> (['a', 'b'], 'c'). Nested function types are allowed."""
    _, _, rest = name.partition("(")
    depth, close = 0, None
    for index, ch in enumerate(rest):
        if ch == "(":
            depth += 1
        elif ch == ")":
            if depth == 0:
                close = index
                break
            depth -= 1
    if close is None or not rest[close + 1:].startswith(":"):
        raise RuleError(f"geçersiz işlev türü: {name}")
    return split_top_level(rest[:close]), rest[close + 2:]


def unary_type(op: str, t):
    if op == "not":
        if t is not None and t != BOOL:
            raise RuleError("'değil' yalnızca bool üzerinde.")
        return BOOL
    if t is not None and t not in NUMERIC:
        raise RuleError("eksi işareti yalnızca tam ve ondalık sayılarda.")
    return t


def binary_type(op: str, a, b):
    if op in ("AND", "OR"):
        if (a is not None and a != BOOL) or (b is not None and b != BOOL):
            raise RuleError("ve/veya yalnızca bool üzerinde.")
        return BOOL
    if op in ("==", "!="):
        if (a is not None and a.kind is TypeKind.FUNCTION) or (b is not None and b.kind is TypeKind.FUNCTION):
            raise RuleError("işlev değerleri karşılaştırılamaz.")
        if a is not None and b is not None and a != b:
            raise RuleError(f"'{op}' için türler aynı olmalı ({a.kind.value}, {b.kind.value}).")
        return BOOL
    if a is None or b is None:
        return BOOL if op in COMPARISONS else None
    if a != b:
        raise RuleError(f"'{op}': türler uyuşmuyor ({a.kind.value}, {b.kind.value}); açık dönüşüm kullanın.")
    if op == "+" and a in ORDERED:
        return a
    if op in ("-", "*") and a in NUMERIC:
        return a
    if op == "/" and a == FLOAT:
        return FLOAT
    if op == "%" and a == INT:
        return INT
    if op in COMPARISONS and a in ORDERED:
        return BOOL
    raise RuleError(f"'{op}' bu türde desteklenmiyor ({a.kind.value}).")


# ---- built-in functions (0.21.0) -------------------------------------------------
# One table for the checker and lowering. Lowering only decides which IR to emit.

TEXT_LIST = CANType(TypeKind.ARRAY, element=TEXT)
_SCALAR = frozenset({TypeKind.INT, TypeKind.FLOAT, TypeKind.BOOL, TypeKind.STRING})
_PRINTABLE = _SCALAR | {TypeKind.ARRAY}
_LENGTHABLE = frozenset({TypeKind.ARRAY, TypeKind.STRING})
_TEXT_ONLY = frozenset({TypeKind.STRING})


@dataclass(frozen=True)
class Builtin:
    canonical: str
    arities: frozenset
    arg_kinds: tuple          # per position: accepted TypeKinds, or None for any type
    result: CANType
    message: Optional[str] = None


_DEFINITIONS = [
    Builtin("uzunluk", frozenset({1}), (_LENGTHABLE,), INT,
            "uzunluk yalnızca liste ve metin üzerinde."),
    Builtin("büyük_harf", frozenset({1}), (_TEXT_ONLY,), TEXT, "büyük_harf: argüman metin olmalı."),
    Builtin("küçük_harf", frozenset({1}), (_TEXT_ONLY,), TEXT, "küçük_harf: argüman metin olmalı."),
    Builtin("içerir", frozenset({2}), (_TEXT_ONLY, _TEXT_ONLY), BOOL, "içerir: argümanlar metin olmalı."),
    Builtin("kırp", frozenset({1}), (_TEXT_ONLY,), TEXT, "kırp: argüman metin olmalı."),
    Builtin("başlar", frozenset({2}), (_TEXT_ONLY, _TEXT_ONLY), BOOL, "başlar: argümanlar metin olmalı."),
    Builtin("biter", frozenset({2}), (_TEXT_ONLY, _TEXT_ONLY), BOOL, "biter: argümanlar metin olmalı."),
    Builtin("metin_yap", frozenset({1}), (_PRINTABLE,), TEXT,
            "metin_yap: bu türden metne dönüştürülemez."),
    Builtin("tam_sayı", frozenset({1}), (_SCALAR,), INT,
            "tam_sayı: bu türden dönüştürülemez."),
    Builtin("ondalık_sayı", frozenset({1}), (_SCALAR,), FLOAT,
            "ondalık_sayı: bu türden dönüştürülemez."),
    Builtin("tür", frozenset({1}), (None,), TEXT),
    Builtin("dosya_oku", frozenset({1}), (_TEXT_ONLY,), TEXT,
            "dosya_oku: argüman metin olmalı."),
    Builtin("dosya_yaz", frozenset({2}), (_TEXT_ONLY, _TEXT_ONLY), BOOL,
            "dosya_yaz: argümanlar metin olmalı."),
    Builtin("dizin_listele", frozenset({0, 1}), (_TEXT_ONLY,), TEXT_LIST,
            "dizin_listele: argüman metin olmalı."),
    Builtin("satır_oku", frozenset({0}), (), TEXT),
    Builtin("tam_oku", frozenset({0}), (), INT),
    Builtin("ondalık_oku", frozenset({0}), (), FLOAT),
    Builtin("istem", frozenset({1}), (_TEXT_ONLY,), TEXT, "istem: argüman metin olmalı."),
]
_ALIASES = {"starts": "başlar", "ends": "biter", "trim": "kırp", "contains": "içerir", "upper": "büyük_harf", "lower": "küçük_harf", "len": "uzunluk", "to_string": "metin_yap", "to_int": "tam_sayı",
            "to_float": "ondalık_sayı", "type_of": "tür", "read_text": "dosya_oku",
            "write_text": "dosya_yaz", "list_directory": "dizin_listele", "read_line": "satır_oku",
            "read_int": "tam_oku", "read_float": "ondalık_oku", "prompt": "istem"}

BUILTINS: dict[str, Builtin] = {b.canonical: b for b in _DEFINITIONS}
for _alias, _canonical in _ALIASES.items():
    BUILTINS[_alias] = BUILTINS[_canonical]


def builtin_type(name: str, arg_types: list):
    """The result type of a built-in call, or RuleError. Unknown argument types pass."""
    b = BUILTINS[name]
    if len(arg_types) not in b.arities:
        text = "0 veya 1" if b.arities == frozenset({0, 1}) else str(min(b.arities))
        raise RuleError(f"{name}: {text} argüman bekleniyor.")
    for kinds, t in zip(b.arg_kinds, arg_types):
        if kinds is None or t is None:
            continue
        if t.kind not in kinds:
            raise RuleError(b.message or f"{name}: argüman türü desteklenmiyor.")
    return b.result
