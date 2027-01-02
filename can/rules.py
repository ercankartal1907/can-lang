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

from .compiler.ast import SLICE
from .ir.core import BIT_OPS, FIXED_INTS, CANType, TypeKind, is_fixed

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
    if t is not None and t not in NUMERIC and not (t.kind is TypeKind.INT and t.signed):
        raise RuleError("eksi işareti yalnızca işaretli tam ve ondalık sayılarda.")
    return t


WHOLE_DIVISION = "'/' ondalık sayılar içindir. Tam bölme için '//' yazın (7 // 2 = 3), ondalık sonuç için ondalık_sayı(7) / 2.0."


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
    if is_fixed(a):  # fixed-width integers: no `/` (decision 0021)
        if op in ("+", "-", "*", "%"):
            return a
        if op in COMPARISONS:
            return BOOL
        raise RuleError(f"'{op}' sabit genişlikli tam sayıda desteklenmiyor; önce tam_sayı(...) ile genişletin.")
    if op == "+" and a in ORDERED:
        return a
    if op in ("-", "*") and a in NUMERIC:
        return a
    if op == "/" and a == FLOAT:
        return FLOAT
    if op in ("%", "//") and a == INT:
        return INT
    if op == "/" and a == INT:
        raise RuleError(WHOLE_DIVISION)
    if op in COMPARISONS and a in ORDERED:
        return BOOL
    raise RuleError(f"'{op}' bu türde desteklenmiyor ({a.kind.value}).")


# ---- built-in functions (0.21.0) -------------------------------------------------
# One table for the checker and lowering. Lowering only decides which IR to emit.

TEXT_LIST = CANType(TypeKind.ARRAY, element=TEXT)
_SCALAR = frozenset({TypeKind.INT, TypeKind.FLOAT, TypeKind.BOOL, TypeKind.STRING})
_PRINTABLE = _SCALAR | {TypeKind.ARRAY, TypeKind.STRUCT, TypeKind.RESULT, TypeKind.MAP}
_LENGTHABLE = frozenset({TypeKind.ARRAY, TypeKind.STRING, TypeKind.MAP})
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
    Builtin("dosya_var", frozenset({1}), (_TEXT_ONLY,), BOOL, "dosya_var: argüman metin olmalı."),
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
    Builtin("bit_ve", frozenset({2}), (None, None), INT), Builtin("bit_veya", frozenset({2}), (None, None), INT),
    Builtin("bit_özel", frozenset({2}), (None, None), INT), Builtin("bit_değil", frozenset({1}), (None,), INT),
    Builtin("sola_kaydır", frozenset({2}), (None, None), INT), Builtin("sağa_kaydır", frozenset({2}), (None, None), INT),
    Builtin("anahtar_var", frozenset({2}), (None, None), BOOL), Builtin("anahtarlar", frozenset({1}), (None,), INT),
    Builtin("değerler", frozenset({1}), (None,), INT), Builtin("anahtar_sil", frozenset({2}), (None, None), INT),
] + [Builtin(_n, frozenset({1}), (frozenset({TypeKind.INT}),), CANType(TypeKind.INT, "", _b, _s),
             f"{_n}: argüman tam sayı olmalı.") for _n, (_b, _s) in FIXED_INTS.items()]
# 0.92.0, decision 0034: raw memory, I/O ports and byte-level text helpers. canonical name -> system call
_INT_ARG = frozenset({TypeKind.INT})
VOID_TYPE = CANType(TypeKind.VOID)
HARDWARE_FUNCS = {**{f"bellek_oku{w}": f"mem.read{w}" for w in (8, 16, 32)},
                  **{f"bellek_yaz{w}": f"mem.write{w}" for w in (8, 16, 32)},
                  **{f"port_oku{w}": f"port.read{w}" for w in (8, 16, 32)},
                  **{f"port_yaz{w}": f"port.write{w}" for w in (8, 16, 32)},
                  "kesme_ac": "cpu.sti", "kesme_kapat": "cpu.cli", "bekle": "cpu.hlt", "gorev_gec": "task.switch",
                  "islev_adresi": "fn.addr", "bellek_metin": "mem.text", "bayt_al": "text.byte", "bayt_say": "text.bytes", "kod_metin": "text.chr"}
_DEFINITIONS += (
    [Builtin(f"bellek_oku{w}", frozenset({1}), (_INT_ARG,), INT, f"bellek_oku{w}: adres tam sayı olmalı.") for w in (8, 16, 32)]
    + [Builtin(f"bellek_yaz{w}", frozenset({2}), (_INT_ARG, _INT_ARG), VOID_TYPE, f"bellek_yaz{w}: adres ve değer tam sayı olmalı.") for w in (8, 16, 32)]
    + [Builtin(f"port_oku{w}", frozenset({1}), (_INT_ARG,), INT, f"port_oku{w}: port tam sayı olmalı.") for w in (8, 16, 32)]
    + [Builtin(f"port_yaz{w}", frozenset({2}), (_INT_ARG, _INT_ARG), VOID_TYPE, f"port_yaz{w}: port ve değer tam sayı olmalı.") for w in (8, 16, 32)]
    + [Builtin("kesme_ac", frozenset({0}), (), VOID_TYPE, "kesme_ac: argüman almaz."),
       Builtin("kesme_kapat", frozenset({0}), (), VOID_TYPE, "kesme_kapat: argüman almaz."),
       Builtin("bekle", frozenset({0}), (), VOID_TYPE, "bekle: argüman almaz."),
       Builtin("gorev_gec", frozenset({2}), (_INT_ARG, _INT_ARG), VOID_TYPE, "gorev_gec: eski yığın göstergesinin adresi ve yeni yığın göstergesi tam sayı olmalı."),
       Builtin("islev_adresi", frozenset({1}), (_TEXT_ONLY,), INT, "islev_adresi: işlev adı metin olmalı.")]
    + [Builtin("bellek_metin", frozenset({2}), (_INT_ARG, _INT_ARG), TEXT, "bellek_metin: adres ve bayt sayısı tam sayı olmalı."),
       Builtin("bayt_al", frozenset({2}), (_TEXT_ONLY, _INT_ARG), INT, "bayt_al: metin ve tam sayı indeks bekleniyor."),
       Builtin("bayt_say", frozenset({1}), (_TEXT_ONLY,), INT, "bayt_say: argüman metin olmalı."),
       Builtin("kod_metin", frozenset({1}), (_INT_ARG,), TEXT, "kod_metin: kod tam sayı olmalı.")])
# 2.8.0, decision 0105: growing lists. liste_yap(n, değer) makes a list of n copies; liste_ekle(liste, değer) returns the list with one
# more element at the end (lists have value semantics, so the original is unchanged).
LIST_FUNCS = {"liste_yap": "list_fill", "liste_ekle": "list_append"}
_DEFINITIONS += [Builtin("liste_yap", frozenset({2}), (None, None), TEXT_LIST), Builtin("liste_ekle", frozenset({2}), (None, None), TEXT_LIST)]
# 2.8.5, decision 0109: web_al(adres) fetches text over the network (network.connect); simdi() is the clock (Unix seconds).
_DEFINITIONS += [Builtin("web_al", frozenset({1}), (_TEXT_ONLY,), TEXT, "web_al: adres metin olmalı."),
                 Builtin("simdi", frozenset({0}), (), INT, "simdi: argüman almaz.")]
# 2.19.0, decision 0127: web_gonder(adres, govde) POSTs text (JSON) and returns the reply text (network.connect).
_DEFINITIONS += [Builtin("web_gonder", frozenset({2}), (_TEXT_ONLY, _TEXT_ONLY), TEXT, "web_gonder: adres ve gövde metin olmalı.")]
MAP_FUNCS = {"anahtar_var": "map_has", "anahtarlar": "map_keys", "değerler": "map_values",
             "anahtar_sil": "map_remove"}
BIT_FUNCS = {"bit_ve": "bit_and", "bit_veya": "bit_or", "bit_özel": "bit_xor", "bit_değil": "bit_not",
             "sola_kaydır": "bit_shl", "sağa_kaydır": "bit_shr"}
_ALIASES = {"http_post": "web_gonder", "http_get": "web_al", "now": "simdi", "make_list": "liste_yap", "append": "liste_ekle", "starts": "başlar", "ends": "biter", "trim": "kırp", "contains": "içerir", "upper": "büyük_harf", "lower": "küçük_harf", "len": "uzunluk", "to_string": "metin_yap", "to_int": "tam_sayı",
            "to_float": "ondalık_sayı", "type_of": "tür", "read_text": "dosya_oku", "file_exists": "dosya_var",
            "write_text": "dosya_yaz", "list_directory": "dizin_listele", "read_line": "satır_oku",
            "read_int": "tam_oku", "read_float": "ondalık_oku", "prompt": "istem",
            "bit_and": "bit_ve", "bit_or": "bit_veya", "bit_xor": "bit_özel", "bit_not": "bit_değil",
            "shift_left": "sola_kaydır", "shift_right": "sağa_kaydır",
            **{f"mem_read{w}": f"bellek_oku{w}" for w in (8, 16, 32)}, **{f"mem_write{w}": f"bellek_yaz{w}" for w in (8, 16, 32)},
            **{f"port_read{w}": f"port_oku{w}" for w in (8, 16, 32)}, **{f"port_write{w}": f"port_yaz{w}" for w in (8, 16, 32)},
            "memory_text": "bellek_metin", "byte_at": "bayt_al", "byte_count": "bayt_say", "text_from_code": "kod_metin",
            "has_key": "anahtar_var", "map_keys": "anahtarlar", "map_values": "değerler", "remove_key": "anahtar_sil"}

BUILTINS: dict[str, Builtin] = {b.canonical: b for b in _DEFINITIONS}
for _alias, _canonical in _ALIASES.items():
    BUILTINS[_alias] = BUILTINS[_canonical]


# ---- result functions (0.78.0, decision 0020) -------------------------------------
RESULT_FUNCS = {"tamam": "tamam", "ok": "tamam", "hata": "hata", "err": "hata",
                "başarılı": "başarılı", "is_ok": "başarılı", "değer": "değer", "value": "değer",
                "hata_metni": "hata_metni", "error_text": "hata_metni",
                "tam_dene": "tam_dene", "try_int": "tam_dene",
                "ondalık_dene": "ondalık_dene", "try_float": "ondalık_dene"}


def result_type(canonical: str, arg_types: list):
    """The result type of a result-function call; None when it depends on something not known
    (`hata` takes its type from the context). Raises RuleError for a wrong argument."""
    if len(arg_types) != 1:
        raise RuleError(f"{canonical}: 1 argüman bekleniyor.")
    t = arg_types[0]
    if canonical == "tamam":
        if t is None:
            return None
        if t.kind not in _SCALAR:
            raise RuleError("tamam: değer tam, ondalık, mantıksal ya da metin olmalı.")
        return CANType(TypeKind.RESULT, element=t)
    if canonical in ("hata", "tam_dene", "ondalık_dene"):
        if t is not None and t != TEXT:
            raise RuleError(f"{canonical}: argüman metin olmalı.")
        if canonical == "hata":
            return None
        return CANType(TypeKind.RESULT, element=INT if canonical == "tam_dene" else FLOAT)
    if t is not None and t.kind is not TypeKind.RESULT:
        raise RuleError(f"{canonical}: argüman bir sonuç[T] olmalı.")
    if canonical == "başarılı":
        return BOOL
    if canonical == "hata_metni":
        return TEXT
    return None if t is None else t.element  # değer


def builtin_type(name: str, arg_types: list):
    """The result type of a built-in call, or RuleError. Unknown argument types pass."""
    if name == SLICE:                              # m[a:b] (2.18.18, decision 0143): not in BUILTINS, nobody can write it as a call
        if arg_types[0] is not None and arg_types[0].kind not in (TypeKind.ARRAY, TypeKind.STRING):
            raise RuleError("dilimleme (m[a:b]) yalnızca liste ve metin üzerinde.")
        if any(t is not None and t != INT for t in arg_types[1:]):
            raise RuleError("dilim sınırları tam sayı olmalı.")
        return arg_types[0]
    b = BUILTINS[name]
    if b.canonical in MAP_FUNCS:
        if len(arg_types) not in b.arities:
            raise RuleError(f"{name}: {min(b.arities)} argüman bekleniyor.")
        table = arg_types[0]
        if table is None:
            return None
        if table.kind is not TypeKind.MAP:
            raise RuleError(f"{name}: ilk argüman sözlük olmalı.")
        if len(arg_types) == 2 and arg_types[1] is not None and arg_types[1] != table.key:
            raise RuleError(f"{name}: anahtar türü sözlüğün anahtar türüyle uyuşmuyor.")
        return {"anahtar_var": BOOL, "anahtar_sil": table, "anahtarlar": CANType(TypeKind.ARRAY, element=table.key),
                "değerler": CANType(TypeKind.ARRAY, element=table.element)}[b.canonical]
    if b.canonical in LIST_FUNCS:
        if len(arg_types) != 2:
            raise RuleError(f"{name}: 2 argüman bekleniyor.")
        first, second = arg_types
        if b.canonical == "liste_yap":
            if first is not None and first != INT:
                raise RuleError("liste_yap: eleman sayısı tam sayı olmalı.")
            if second is None:
                return None
            if second.kind not in _SCALAR:
                raise RuleError("liste_yap: bu türden liste yapılamaz.")
            return CANType(TypeKind.ARRAY, element=second)
        if first is None:
            return None
        if first.kind is not TypeKind.ARRAY:
            raise RuleError("liste_ekle: ilk argüman liste olmalı.")
        if second is not None and second != first.element:
            raise RuleError("liste_ekle: eklenen değerin türü listenin eleman türüyle aynı olmalı.")
        return first
    if b.canonical in BIT_FUNCS:
        if len(arg_types) not in b.arities:
            raise RuleError(f"{name}: {min(b.arities)} argüman bekleniyor.")
        first = arg_types[0]
        if first is not None and first.kind is not TypeKind.INT:
            raise RuleError(f"{name}: tam sayı türü bekleniyor.")
        if len(arg_types) == 2 and arg_types[1] is not None:
            shift = b.canonical in ("sola_kaydır", "sağa_kaydır")
            if arg_types[1] != (INT if shift else first) and not (first is None and not shift):
                raise RuleError(f"{name}: " + ("kaydırma miktarı tam (64 bit) olmalı." if shift
                                              else "iki argümanın türü aynı olmalı."))
        return first
    if len(arg_types) not in b.arities:
        text = "0 veya 1" if b.arities == frozenset({0, 1}) else str(min(b.arities))
        raise RuleError(f"{name}: {text} argüman bekleniyor.")
    for kinds, t in zip(b.arg_kinds, arg_types):
        if kinds is None or t is None:
            continue
        if t.kind not in kinds:
            raise RuleError(b.message or f"{name}: argüman türü desteklenmiyor.")
    return b.result
