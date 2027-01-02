"""CAN runtime: bilingual interpreter with CAN Shield limits."""
from dataclasses import dataclass, field
from typing import Any, List, Optional
import math
import re
from .errors import CANError, located
from .security import SecurityPolicy, SecurityContext, SecurityError
from .filesystem import SandboxFileSystem

from .compiler.lexer import KEYWORDS, TOKEN_RE, Token, lex  # noqa: F401 (re-exported)
from .compiler.ast import SLICE, Expr, Stmt  # noqa: F401 (re-exported)
from .compiler.parser import Parser  # noqa: F401 (re-exported)
from .ir.core import BIT_OPS, FIXED_INTS, IRRuntimeError, CANType, Record, Result, TypeKind
from .ir.eval import (_MAP_OPS, bit_op, int_cast, make_err, make_map, map_get, map_set, make_ok, result_error, result_is_ok, result_value, try_convert)
from .records import collect_records
from .rules import BUILTINS as _ALL_BUILTINS, HARDWARE_FUNCS, RESULT_FUNCS, WHOLE_DIVISION, split_top_level

HARDWARE_FUNCS_ALL = {n for n, b in _ALL_BUILTINS.items() if b.canonical in HARDWARE_FUNCS}

@dataclass(frozen=True)
class FunctionValue:
    """A function used as a value (0.41.0, decision 0005), or a nested function that
    captured values (0.43.0, decision 0006). Captured values are part of the value, not of its
    identity: two values are equal when they have the same name and signature."""
    name: str
    signature: str
    stmt: object = field(default=None, compare=False, hash=False)
    captured: object = field(default=None, compare=False, hash=False)

    def __str__(self):
        return f"<işlev {self.name}>"


def visible_values(env):
    """Every value visible from env, inner names shadowing outer ones."""
    chain, current = [], env
    while current is not None:
        chain.append(current)
        current = current.parent
    merged = {}
    for scope in reversed(chain):
        merged.update(scope.values)
    return merged


def _names(statements, kinds):
    """Names assigned (kinds 'assign') or declared (kinds 'let'), inside nested blocks too."""
    found = set()
    for s in statements:
        if s.kind in kinds:
            found.add(s.name)
        if s.kind == "fn":
            continue  # a nested function has its own scope
        for block in (s.body, s.otherwise):
            if block:
                found |= _names(block, kinds)
    return found


def signature_of(stmt):
    """The declared signature of a function, or None when a type is missing."""
    if stmt.return_type is None or any(t is None for t in stmt.param_types):
        return None
    return f"işlev({','.join(stmt.param_types)}):{stmt.return_type}"


def _stdout_prompt(text):
    from .ir.host import stdout_prompt
    stdout_prompt(text)


def _stdin_line():
    from .ir.host import stdin_line
    return stdin_line()


class LoopBreak(Exception):
    """kır: leaves the innermost while loop."""


class LoopContinue(Exception):
    """devam: next turn of the innermost while loop."""


class ReturnSignal(Exception):
    def __init__(self, value): self.value = value

BIT_NAMES = {"bit_ve": "bit_and", "bit_and": "bit_and", "bit_veya": "bit_or", "bit_or": "bit_or",
             "bit_özel": "bit_xor", "bit_xor": "bit_xor", "bit_değil": "bit_not", "bit_not": "bit_not",
             "sola_kaydır": "bit_shl", "shift_left": "bit_shl", "sağa_kaydır": "bit_shr", "shift_right": "bit_shr"}


MAP_NAMES = {"anahtar_var": "map_has", "has_key": "map_has", "anahtarlar": "map_keys", "map_keys": "map_keys",
             "değerler": "map_values", "map_values": "map_values", "anahtar_sil": "map_remove",
             "remove_key": "map_remove"}


def _same_kind(a, b):
    return type(a) is type(b) or (isinstance(a, (list, dict, Record)) and type(a) is type(b))


class FixedInt(int):
    """A fixed-width integer value (0.79.0, decision 0021). The interpreter has no static types, so the
    width travels with the value; the IR engines know it from the type and use plain ints."""
    CTYPE = None
    TYPE = ""

    @classmethod
    def of(cls, value):
        return cls(int_cast(int(value), cls.CTYPE))


FIXED_CLASSES = {_n: type(_n.upper(), (FixedInt,), {"CTYPE": CANType(TypeKind.INT, "", _b, _s), "TYPE": _n})
                 for _n, (_b, _s) in FIXED_INTS.items()}


def _is_instance(value, expected):
    if expected is int and isinstance(value, FixedInt):
        return False
    return isinstance(value, expected) and not (expected is int and isinstance(value, bool))


def known_declared(declared, records=None):
    """True if the declared type name is a scalar alias, liste[scalar], a function type or a record."""
    if records and declared in records:
        return True
    if declared.startswith("işlev("):
        return True
    if declared.startswith("sonuç[") and declared.endswith("]"):
        base = Environment.TYPE_ALIASES.get(declared[declared.index("[") + 1:-1])
        return base is not None and base is not list
    if declared.startswith(("sözlük[", "map[")) and declared.endswith("]"):
        parts = split_top_level(declared[declared.index("[") + 1:-1])
        if len(parts) != 2 or parts[0] not in ("tam", "metin", "int", "text", "string", "integer", "str"):
            return False
        return (parts[1] not in ("liste", "list") and not parts[1].startswith(("sonuç[", "result[", "işlev("))
                and known_declared(parts[1], records))
    if declared.startswith(("liste[", "list[")) and declared.endswith("]"):
        element = declared[declared.index("[") + 1:-1]
        if element in ("liste", "list"):
            return False
        if element.startswith(("liste[", "list[", "sözlük[", "map[")) or (records and element in records):
            return known_declared(element, records)
        base = Environment.TYPE_ALIASES.get(element)
        return base is not None and base is not list
    return declared in Environment.TYPE_ALIASES


def check_declared(value, declared, records=None):
    """Return True when value fits the declared type. Raises on unknown type names."""
    if not known_declared(declared, records):
        raise CANError(f"Bilinmeyen veri tipi: {declared}")
    if records and declared in records:
        return isinstance(value, Record) and value.name == declared
    if declared.startswith("işlev("):
        return isinstance(value, FunctionValue) and value.signature == declared
    if declared.startswith("sonuç["):
        element = Environment.TYPE_ALIASES[declared[declared.index("[") + 1:-1]]
        return isinstance(value, Result) and (not value.ok or _is_instance(value.value, element))
    if declared.startswith(("sözlük[", "map[")):
        key, element = split_top_level(declared[declared.index("[") + 1:-1])
        return isinstance(value, dict) and all(check_declared(k, key, records) and check_declared(v, element, records)
                                                for k, v in value.items())
    if declared.startswith(("liste[", "list[")):
        element = declared[declared.index("[") + 1:-1]
        return isinstance(value, list) and all(check_declared(item, element, records) for item in value)
    return _is_instance(value, Environment.TYPE_ALIASES[declared])


class Environment:
    TYPE_ALIASES = {
        "int": int, "tam": int, "integer": int,
        "float": float, "ondalık": float, "decimal": float,
        "str": str, "string": str, "text": str, "metin": str,
        "bool": bool, "boolean": bool, "mantıksal": bool,
        "list": list, "liste": list,
        **FIXED_CLASSES,
    }
    records = None  # the declared records; set on the outermost scope of each run (0.77.0)

    def __init__(self, parent=None):
        self.values = {}
        self.types = {}
        self.parent = parent

    def _records(self):
        scope = self
        while scope.records is None and scope.parent is not None:
            scope = scope.parent
        return scope.records

    def define(self, name, value, declared_type=None):
        if declared_type:
            if not check_declared(value, declared_type, self._records()):
                raise CANError(f"{name}: {declared_type} tipinde değer bekleniyor, {Interpreter.type_name(value)} verildi.")
            self.types[name] = declared_type
        self.values[name] = value
    def get(self, name):
        if name in self.values: return self.values[name]
        if self.parent: return self.parent.get(name)
        raise CANError(f"Tanımsız değişken: {name}")
    def assign(self, name, value):
        if name in self.values:
            declared = self.types.get(name)
            if declared and not check_declared(value, declared, self._records()):
                raise CANError(f"{name}: atanan değer değişkenin türüyle uyuşmuyor.")
            self.values[name] = value; return
        if self.parent: self.parent.assign(name, value); return
        raise CANError(f"Tanımsız değişkene atama: {name}")

class _ImportedConstants(Environment):
    """Shared read-only outer scope, separate from mutable top-level variables."""

    def assign(self, name, value):
        if name in self.values:
            raise CANError(f"İçe aktarılan sabit değiştirilemez: {name}")
        super().assign(name, value)


class Interpreter:
    def __init__(self, output=print, max_steps=100000, policy=None, filesystem_root=".can_sandbox", max_file_bytes=None,
                 reader=None, prompt_sink=None):
        self.reader = reader or _stdin_line
        self.prompt_sink = prompt_sink or _stdout_prompt
        self.output = output
        self.policy = policy or SecurityPolicy(max_steps=max_steps)
        self.filesystem = SandboxFileSystem(self.policy, filesystem_root, max_file_bytes=max_file_bytes)
        self.security = SecurityContext(self.policy)
        self.globals = Environment()
        self.imported_constants = _ImportedConstants()
        self.records = {}
        self.globals.records = self.records
        self.functions = {}
        self.steps = 0
        self.max_steps = self.policy.max_steps

    def prompt(self, text):
        self.policy.require("console.write")
        self.policy.require("console.read")
        self.prompt_sink(text)
        return self.read_line()

    def read_float(self):
        line = self.read_line()
        try:
            value = float(line)
        except ValueError:
            raise CANError(f"ondalık_oku: '{line}' bir ondalık sayı değil.")
        if not math.isfinite(value):
            raise CANError(f"ondalık_oku: '{line}' sonlu bir ondalık sayı değil.")
        return value

    def text_starts(self, text, part):
        if not isinstance(text, str) or not isinstance(part, str):
            raise CANError("başlar: argümanlar metin olmalı.")
        return text.startswith(part)

    def text_ends(self, text, part):
        if not isinstance(text, str) or not isinstance(part, str):
            raise CANError("biter: argümanlar metin olmalı.")
        return text.endswith(part)

    def text_trim(self, value):
        if not isinstance(value, str):
            raise CANError("kırp: argüman metin olmalı.")
        return value.strip()

    def text_contains(self, haystack, needle):
        if not isinstance(haystack, str) or not isinstance(needle, str):
            raise CANError("içerir: argümanlar metin olmalı.")
        return needle in haystack

    def text_upper(self, value):
        from .ir.eval import turkish_upper
        if not isinstance(value, str):
            raise CANError("büyük_harf: argüman metin olmalı.")
        return turkish_upper(value)

    def text_lower(self, value):
        from .ir.eval import turkish_lower
        if not isinstance(value, str):
            raise CANError("küçük_harf: argüman metin olmalı.")
        return turkish_lower(value)

    def read_int(self):
        line = self.read_line()
        try:
            return int(line)
        except ValueError:
            raise CANError(f"tam_oku: '{line}' bir tam sayı değil.")

    def read_line(self):
        self.policy.require("console.read")  # the program may only read input when granted
        return self.reader()

    def run(self, source):
        program = Parser(lex(source, self.policy), self.policy.max_parse_depth).parse()
        self.run_statements(program)

    def run_statements(self, program):
        self.steps = 0
        self.security = SecurityContext(self.policy)
        self.records.update(collect_records(program))  # records are hoisted, as functions may be used above their definition
        # Host filesystem access is exposed only through the capability-gated
        # SandboxFileSystem adapter; process and network APIs remain unavailable.
        self.execute(program, self.globals)
        return self.globals.values

    def tick(self):
        try:
            self.security.tick()
        except SecurityError as ex:
            raise CANError(str(ex)) from ex
        self.steps = self.security.steps

    def make_closure_value(self, s, env):
        """A closure: the values visible where the function is written, copied (0006)."""
        captured = visible_values(env)
        written = (_names(s.body, {"assign", "index_assign", "field_assign"})
                   - set(s.params) - _names(s.body, {"let"}))
        for name in sorted(written):
            if name in captured:
                raise CANError(f"{s.name}: kapanış dışarıdaki değişkeni değiştiremez: {name}")
        return FunctionValue(s.name, signature_of(s) or "", stmt=s, captured=captured)

    def define_closure(self, s, env):
        env.define(s.name, self.make_closure_value(s, env))

    def function_value(self, name):
        sig = signature_of(self.functions[name])
        if sig is None:
            raise CANError(f"{name}: değer olarak kullanılmak için tüm parametre ve dönüş tipleri bildirilmeli.")
        return FunctionValue(name, sig, stmt=self.functions[name])

    def validate_value(self, value):
        if isinstance(value, FunctionValue):
            return value
        if isinstance(value, Record):
            for item in value.values:
                self.validate_value(item)
            return value
        if isinstance(value, Result):
            self.validate_value(value.value)
            return value
        if isinstance(value, dict):
            if len(value) > self.policy.max_collection_items:
                raise CANError("Sözlük eleman sayısı güvenlik sınırını aştı.")
            for key, item in value.items():
                if isinstance(key, bool) or not isinstance(key, (int, str)):
                    raise CANError("Sözlük anahtarı yalnızca tam sayı veya metin olabilir.")
                self.validate_value(key)
                if isinstance(item, Result):
                    raise CANError("Sözlükte sonuç desteklenmiyor (karar 0020).")
                self.validate_value(item)
            return value
        if isinstance(value, list):
            if len(value) > self.policy.max_collection_items:
                raise CANError("Liste eleman sayısı güvenlik sınırını aştı.")
            for item in value:
                if isinstance(item, Result):
                    raise CANError("Listede sonuç desteklenmiyor (karar 0020).")
                self.validate_value(item)
            return value
        try:
            self.security.validate_value(value)
        except SecurityError as ex:
            raise CANError(str(ex)) from ex
        # Language rule: `tam` is a 64-bit signed integer, same as CAN IR.
        if isinstance(value, int) and not isinstance(value, bool) and not (-(1 << 63) <= value < (1 << 63)):
            raise CANError("Tam sayı 64 bit sınırının dışında.")
        return value

    def safe_format(self, value):
        """Bound output expansion before Python formats nested lists."""
        limit = self.policy.max_output_chars
        def estimate(item, remaining):
            if isinstance(item, str): size = len(item) + 2
            elif isinstance(item, list):
                size = 2 + max(0, len(item) - 1) * 2
                if size > remaining: return size
                for child in item:
                    size += estimate(child, remaining - size)
                    if size > remaining: return size
            else: size = len(str(item))
            return size
        if estimate(value, limit) > limit:
            raise CANError("Ekran çıktısı güvenlik sınırını aştı.")
        return str(value)

    def execute(self, statements, env):
        for s in statements:
            try:
                self._execute_one(s, env)
            except CANError as ex:
                message = located(str(ex), s.line, s.col)
                if message != str(ex):
                    raise CANError(message) from ex
                raise

    def _execute_one(self, s, env):
        self.tick()
        if s.kind == "let":
            env.define(s.name, self.validate_value(self.evaluate(s.expr, env)), s.declared_type)
            if env is self.globals and getattr(s, "origin", None):
                self.imported_constants.values[s.name] = env.values[s.name]
        elif s.kind == "assign": env.assign(s.name, self.validate_value(self.evaluate(s.expr, env)))
        elif s.kind == "print": self.output(self.safe_format(self.evaluate(s.expr, env)))
        elif s.kind == "if":
            branch = s.body if self.condition(self.evaluate(s.expr, env), "eğer") else s.otherwise
            self.execute(branch, Environment(env))
        elif s.kind == "while":
            while self.condition(self.evaluate(s.expr, env), "iken"):
                try:
                    self.execute(s.body, Environment(env))
                except LoopBreak:
                    break
                except LoopContinue:
                    pass
                self.tick()
        elif s.kind == "break":
            raise LoopBreak()
        elif s.kind == "continue":
            raise LoopContinue()
        elif s.kind == "fn":
            for t in list(s.param_types) + [s.return_type]:
                if t is not None and not known_declared(t, self.records):
                    raise CANError(f"Bilinmeyen veri tipi: {t}")
            if env is self.globals:
                self.functions[s.name] = s
            else:
                self.define_closure(s, env)
        elif s.kind == "return": raise ReturnSignal(self.evaluate(s.expr, env))
        elif s.kind == "index_assign":
            current = env.get(s.name)
            if isinstance(current, dict):
                key = self.evaluate(s.index, env)
                self.check_key(current, key)
                value = self.validate_value(self.evaluate(s.expr, env))
                if current and not _same_kind(next(iter(current.values())), value):
                    raise CANError("Sözlüğe farklı türde değer atanamaz.")
                try:
                    env.assign(s.name, self.validate_value(map_set(current, key, value)))
                except IRRuntimeError as ex:
                    raise CANError(str(ex)) from ex
                return
            if not isinstance(current, list): raise CANError(f"{s.name}: liste değil.")
            index = self.evaluate(s.index, env)
            if isinstance(index, bool) or not isinstance(index, int): raise CANError("Liste indeksi tam sayı olmalı.")
            value = self.validate_value(self.evaluate(s.expr, env))
            if index < 0: raise CANError("Negatif liste indeksi reddedildi.")
            if index >= len(current): raise CANError(f"Liste indeksi sınır dışı: {index}")
            updated = list(current); updated[index] = value
            env.assign(s.name, updated)
        elif s.kind == "record":
            pass  # declared before the run starts (see run_statements)
        elif s.kind == "field_assign":
            current = env.get(s.name)
            if not isinstance(current, Record): raise CANError(f"{s.name}: kayıt değil.")
            value = self.validate_value(self.evaluate(s.expr, env))
            env.assign(s.name, self.set_field(current, list(s.index), value))
        elif s.kind == "import":
            raise CANError("İçe aktarma için proje kökü gerekli (dosyayı `can` ile veya bir proje ile çalıştırın).")
        elif s.kind == "expr": self.evaluate(s.expr, env)

    def evaluate(self, e, env):
        try:
            return self._evaluate(e, env)
        except CANError as ex:
            message = located(str(ex), e.line, e.col)
            if message != str(ex):
                raise CANError(message) from ex
            raise

    def _evaluate(self, e, env):
        if e.kind == "literal": return self.validate_value(e.value)
        if e.kind == "apply":
            callee = self.evaluate(e.left, env)
            if not isinstance(callee, FunctionValue) or callee.stmt is None:
                raise CANError(f"Bu değer çağrılamaz: {self.type_name(callee)}")
            args = [self.evaluate(x, env) for x in e.args]
            return self.invoke(callee.name, callee.stmt, callee.captured, args)
        if e.kind == "lambda":
            if signature_of(e.value) is None:
                raise CANError("İsimsiz fonksiyon değer olduğu için tüm parametre ve dönüş tiplerini bildirmeli.")
            return self.make_closure_value(e.value, env)
        if e.kind == "variable":
            try:
                return env.get(e.value)
            except CANError:
                if e.value in self.functions:
                    return self.function_value(e.value)
                raise
        if e.kind == "list":
            if len(e.args) > self.policy.max_collection_items:
                raise CANError("Liste eleman sayısı güvenlik sınırını aştı.")
            return self.validate_value([self.evaluate(x, env) for x in e.args])
        if e.kind == "map":
            flat = [self.evaluate(x, env) for x in e.args]
            keys = flat[0::2]
            if keys and len({type(k) is str for k in keys}) > 1:
                raise CANError("Sözlük anahtarlarının türleri aynı olmalı.")
            if len({type(v) for v in flat[1::2]}) > 1:
                raise CANError("Sözlük değerlerinin türleri aynı olmalı.")
            try:
                return self.validate_value(make_map(flat))
            except IRRuntimeError as ex:
                raise CANError(str(ex)) from ex
        if e.kind == "field":
            target = self.evaluate(e.left, env)
            if not isinstance(target, Record):
                raise CANError(f"Alan erişimi yalnızca kayıt üzerinde; {self.type_name(target)} verildi.")
            if e.value not in target.fields:
                raise CANError(f"{target.name} kaydında '{e.value}' alanı yok.")
            return target.values[target.fields.index(e.value)]
        if e.kind == "index":
            target = self.evaluate(e.left, env)
            index = self.evaluate(e.right, env)
            if isinstance(target, dict):
                self.check_key(target, index)
                try:
                    return self.validate_value(map_get(target, index))
                except IRRuntimeError as ex:
                    raise CANError(str(ex)) from ex
            try:
                if not isinstance(index, int) or isinstance(index, FixedInt): raise CANError("Liste indeksi tam sayı olmalı.")
                if index < 0: raise CANError("Negatif liste indeksi reddedildi.")
                return self.validate_value(target[index])
            except (IndexError, TypeError) as ex:
                raise CANError(f"Geçersiz liste erişimi: {ex}")
        if e.kind == "unary":
            v = self.evaluate(e.left, env)
            if e.value != "not" and (isinstance(v, bool) or not isinstance(v, (int, float))):
                raise CANError(f"Eksi işareti yalnızca tam ve ondalık sayılarda; {self.type_name(v)} verildi.")
            if e.value != "not" and isinstance(v, FixedInt):
                if not v.CTYPE.signed:
                    raise CANError(f"Eksi işareti işaretsiz {v.TYPE} üzerinde kullanılamaz.")
                return self.validate_value(type(v).of(-v))
            return self.validate_value((not self.condition(v, "değil")) if e.value == "not" else -v)
        if e.kind == "binary":
            a = self.evaluate(e.left, env)
            if e.value == "AND" and not self.condition(a, "ve"): return False
            if e.value == "OR" and self.condition(a, "veya"): return True
            b = self.evaluate(e.right, env)
            # Reject oversized concatenation/repetition before allocating it.
            limit_text = self.policy.max_string_chars
            limit_items = self.policy.max_collection_items
            if e.value == "+" and isinstance(a, str) and isinstance(b, str) and len(a) + len(b) > limit_text:
                raise CANError("Metin birleştirme güvenlik sınırını aşar.")
            if e.value == "+" and isinstance(a, list) and isinstance(b, list) and len(a) + len(b) > limit_items:
                raise CANError("Liste birleştirme güvenlik sınırını aşar.")
            if e.value == "*":
                if isinstance(a, str) and isinstance(b, int) and len(a) * max(0, b) > limit_text:
                    raise CANError("Metin tekrarı güvenlik sınırını aşar.")
                if isinstance(b, str) and isinstance(a, int) and len(b) * max(0, a) > limit_text:
                    raise CANError("Metin tekrarı güvenlik sınırını aşar.")
                if isinstance(a, list) and isinstance(b, int) and len(a) * max(0, b) > limit_items:
                    raise CANError("Liste tekrarı güvenlik sınırını aşar.")
                if isinstance(b, list) and isinstance(a, int) and len(b) * max(0, a) > limit_items:
                    raise CANError("Liste tekrarı güvenlik sınırını aşar.")
            self._check_operator(e.value, a, b)
            ops = {
                "+": lambda: a+b, "-": lambda: a-b, "*": lambda: a*b,
                "/": lambda: a/b, "//": lambda: a//b, "%": lambda: a%b, "==": lambda: a==b,
                "!=": lambda: a!=b, "<": lambda: a<b, ">": lambda: a>b,
                "<=": lambda: a<=b, ">=": lambda: a>=b,
                "AND": lambda: self.condition(a, "ve") and self.condition(b, "ve"),
                "OR": lambda: self.condition(a, "veya") or self.condition(b, "veya"),
            }
            try:
                result = ops[e.value]()
                if isinstance(a, FixedInt) and e.value in ("+", "-", "*", "%"):
                    result = type(a).of(result)  # traps when the result does not fit
                return self.validate_value(result)
            except ZeroDivisionError: raise CANError("Sıfıra bölme hatası.")
            except TypeError as ex: raise CANError(f"Tür uyumsuzluğu: {ex}")
            except SecurityError as ex: raise CANError(str(ex)) from ex
        if e.kind == "call":
            args = [self.evaluate(x, env) for x in e.args]
            builtins = {
                "uzunluk": len, "len": len,
                "metin_yap": str, "to_string": str,
                "büyük_harf": self.text_upper, "upper": self.text_upper,
                "küçük_harf": self.text_lower, "lower": self.text_lower,
                "içerir": self.text_contains, "contains": self.text_contains,
                "kırp": self.text_trim, "trim": self.text_trim,
                "başlar": self.text_starts, "starts": self.text_starts,
                "biter": self.text_ends, "ends": self.text_ends,
                "tam_sayı": int, "to_int": int,
                "ondalık_sayı": float, "to_float": float,
                "tür": self.type_name, "type_of": self.type_name,
                "dosya_var": self.filesystem.file_exists, "file_exists": self.filesystem.file_exists,
                "dosya_oku": self.filesystem.read_text, "read_text": self.filesystem.read_text,
                "dosya_yaz": self.filesystem.write_text, "write_text": self.filesystem.write_text,
                "dizin_listele": self.filesystem.list_directory, "list_directory": self.filesystem.list_directory,
                "satır_oku": self.read_line, "read_line": self.read_line,
                "tam_oku": self.read_int, "read_int": self.read_int,
                "ondalık_oku": self.read_float, "read_float": self.read_float,
                "istem": self.prompt, "prompt": self.prompt,
                **{_n: (lambda v, _n=_n: self.fixed_cast(_n, v)) for _n in FIXED_CLASSES},
                **{_n: (lambda *a, _n=_n: self.bit_call(_n, a)) for _n in BIT_NAMES},
                **{_n: (lambda *a, _n=_n: self.map_call(_n, a)) for _n in MAP_NAMES},
            }
            if e.value in ("web_al", "http_get", "web_gonder", "http_post", "simdi", "now"):
                return self.validate_value(self.net_time_call(e.value, args))
            if e.value == SLICE:
                return self.validate_value(self.slice_call(*args))
            if e.value in ("liste_yap", "make_list", "liste_ekle", "append"):
                return self.validate_value(self.list_call(e.value, args))
            if e.value in ("kod_metin", "text_from_code"):
                if len(args) != 1 or type(args[0]) is not int:
                    raise CANError("kod_metin: tek bir tam sayı bekleniyor.")
                code = args[0]
                if not 0 <= code <= 0x10ffff or 0xd800 <= code <= 0xdfff:
                    raise CANError(f"Geçersiz karakter kodu: {code}")
                return self.validate_value(chr(code))
            if e.value in HARDWARE_FUNCS_ALL:
                raise CANError(f"{e.value}: donanım işlevleri yalnızca derlenen motorlarda çalışır (vm, native); --engine vm kullanın.")
            if e.value in builtins:
                expected_args = 2 if e.value in ("dosya_yaz", "write_text", "içerir", "contains", "başlar", "starts", "biter", "ends") or e.value in BIT_NAMES and BIT_OPS[BIT_NAMES[e.value]] == 2 or e.value in ("anahtar_var", "has_key", "anahtar_sil", "remove_key") else (0 if e.value in ("dizin_listele", "list_directory", "satır_oku", "read_line", "tam_oku", "read_int", "ondalık_oku", "read_float") and len(args) == 0 else 1)
                if len(args) != expected_args: raise CANError(f"{e.value}: {expected_args} parametre bekleniyor.")
                try:
                    if e.value in ("dizin_listele", "list_directory") and not args:
                        return self.validate_value(builtins[e.value]("."))
                    if e.value in ("metin_yap", "to_string"):
                        return self.validate_value(self.safe_format(args[0]))
                    if e.value in ("tam_sayı", "to_int", "ondalık_sayı", "to_float") and isinstance(args[0], str) and len(args[0]) > 128:
                        raise CANError("Sayısal dönüşüm girdisi güvenlik sınırını aştı.")
                    return self.validate_value(builtins[e.value](*args))
                except CANError:
                    raise
                except SecurityError as ex: raise CANError(str(ex)) from ex
                except Exception as ex: raise CANError(f"{e.value} dönüştürme hatası: {ex}")
            if e.value in RESULT_FUNCS:
                return self.validate_value(self.result_call(RESULT_FUNCS[e.value], args))
            if e.value in self.records:
                return self.make_record(e.value, args)
            callee = None
            try: callee = env.get(e.value)
            except CANError: pass
            captured = None
            if isinstance(callee, FunctionValue) and callee.stmt is not None:
                name, fn, captured = callee.name, callee.stmt, callee.captured
            else:
                name = callee.name if isinstance(callee, FunctionValue) else e.value
                if name not in self.functions: raise CANError(f"Tanımsız fonksiyon: {name}")
                fn = self.functions[name]
            return self.invoke(name, fn, captured, args)
        raise CANError("Bilinmeyen ifade türü.")

    @staticmethod
    def check_key(table, key):
        if isinstance(key, bool) or not isinstance(key, (int, str)):
            raise CANError("Sözlük anahtarı yalnızca tam sayı veya metin olabilir.")
        if table and (type(key) is str) != (type(next(iter(table))) is str):
            raise CANError("Anahtar türü sözlüğün anahtar türüyle uyuşmuyor.")

    def net_time_call(self, name, args):
        """web_al(adres) and simdi() (decision 0109)."""
        if name in ("simdi", "now"):
            if args:
                raise CANError("simdi: argüman almaz.")
            import time
            return int(time.time())
        post = name in ("web_gonder", "http_post")
        if post and (len(args) != 2 or not all(isinstance(a, str) for a in args)):
            raise CANError("web_gonder: adres ve gövde metin olmalı.")
        if not post and (len(args) != 1 or not isinstance(args[0], str)):
            raise CANError("web_al: adres metin olmalı.")
        try:
            self.policy.require("network.connect")
            from .netclient import NetError, http_get, http_post
            return http_post(args[0], args[1]) if post else http_get(args[0])
        except SecurityError as exc:
            raise CANError(str(exc)) from exc
        except NetError as exc:
            raise CANError(f"{name}: {exc}") from exc

    def list_call(self, name, args):
        """liste_yap(n, değer) and liste_ekle(liste, değer) (decision 0105)."""
        if len(args) != 2:
            raise CANError(f"{name}: 2 argüman bekleniyor.")
        first, second = args
        if name in ("liste_yap", "make_list"):
            if isinstance(first, bool) or not isinstance(first, int):
                raise CANError("liste_yap: eleman sayısı tam sayı olmalı.")
            if first < 0:
                raise CANError("liste_yap: eleman sayısı eksi olamaz.")
            if first > self.policy_limit_items():
                raise CANError("Liste eleman sayısı sınırı aşıldı.")
            return [second] * first
        if not isinstance(first, list):
            raise CANError(f"liste_ekle: ilk argüman liste olmalı; {self.type_name(first)} verildi.")
        if first and not _same_kind(first[0], second):
            raise CANError("liste_ekle: eklenen değerin türü listenin eleman türüyle aynı olmalı.")
        if len(first) >= self.policy_limit_items():
            raise CANError("Liste eleman sayısı sınırı aşıldı.")
        return first + [second]

    def slice_call(self, value, start, stop):
        """m[a:b] (decision 0143): bounds past the end are cut, negative bounds are refused."""
        if not isinstance(value, (str, list)):
            raise CANError(f"dilimleme (m[a:b]) yalnızca liste ve metin üzerinde; {self.type_name(value)} verildi.")
        if self.type_name(start) != "int" or self.type_name(stop) != "int":
            raise CANError("dilim sınırları tam sayı olmalı.")
        if start < 0 or stop < 0:
            raise CANError(f"Liste indeksi sınır dışı: {start if start < 0 else stop}")
        return value[start:stop]

    def policy_limit_items(self):
        return self.policy.max_collection_items

    def map_call(self, name, args):
        """anahtar_var, anahtarlar, değerler, anahtar_sil (decision 0023)."""
        table = args[0]
        if not isinstance(table, dict):
            raise CANError(f"{name}: ilk argüman sözlük olmalı; {self.type_name(table)} verildi.")
        if len(args) == 2:
            self.check_key(table, args[1])
        return _MAP_OPS[MAP_NAMES[name]](*args)

    def fixed_cast(self, name, value):
        if isinstance(value, bool) or not isinstance(value, int):
            raise CANError(f"{name}: argüman tam sayı olmalı; {self.type_name(value)} verildi.")
        return FIXED_CLASSES[name].of(value)

    def bit_call(self, name, args):
        """bit_ve, bit_veya, bit_özel, bit_değil, sola_kaydır, sağa_kaydır (decision 0021)."""
        op = BIT_NAMES[name]
        a = args[0]
        if isinstance(a, bool) or not isinstance(a, int):
            raise CANError(f"{name}: tam sayı türü bekleniyor; {self.type_name(a)} verildi.")
        ctype = a.CTYPE if isinstance(a, FixedInt) else CANType(TypeKind.INT, "", 64, True)
        if BIT_OPS[op] == 2:
            b = args[1]
            if op in ("bit_shl", "bit_shr"):
                if type(b) is not int:
                    raise CANError(f"{name}: kaydırma miktarı tam (64 bit) olmalı.")
            elif type(b) is not type(a):
                raise CANError(f"{name}: iki argümanın türü aynı olmalı.")
        result = bit_op(op, ctype, int(a), *(int(x) for x in args[1:]))
        return type(a)(result) if isinstance(a, FixedInt) else result

    def result_call(self, canonical, args):
        """tamam, hata, başarılı, değer, hata_metni, tam_dene, ondalık_dene (0.78.0, decision 0020)."""
        if len(args) != 1:
            raise CANError(f"{canonical}: 1 argüman bekleniyor.")
        value = args[0]
        if canonical == "tamam":
            if isinstance(value, (bool, int, float, str)):
                return make_ok(value)
            raise CANError("tamam: değer tam, ondalık, mantıksal ya da metin olmalı.")
        if canonical == "hata":
            return make_err(value)
        if canonical == "başarılı": return result_is_ok(value)
        if canonical == "değer": return result_value(value)
        if canonical == "hata_metni": return result_error(value)
        return try_convert("try_int" if canonical == "tam_dene" else "try_float", value)

    def make_record(self, name, args):
        """`Nokta(1, 2)`: every field, in declaration order, each of the declared type."""
        declared = self.records[name]
        if len(args) != len(declared):
            raise CANError(f"{name}: {len(declared)} alan bekleniyor.")
        for (field, ftype), value in zip(declared, args):
            if not check_declared(value, ftype, self.records):
                raise CANError(f"{name}.{field}: {ftype} tipinde değer bekleniyor, {self.type_name(value)} verildi.")
        return self.validate_value(Record(name, tuple(f for f, _ in declared), tuple(args)))

    def set_field(self, record, path, value):
        """A copy of `record` whose field at `path` (a list of names) holds `value`."""
        field = path[0]
        if field not in record.fields:
            raise CANError(f"{record.name} kaydında '{field}' alanı yok.")
        index = record.fields.index(field)
        if len(path) > 1:
            inner = record.values[index]
            if not isinstance(inner, Record):
                raise CANError(f"{record.name}.{field}: kayıt değil.")
            value = self.set_field(inner, path[1:], value)
        ftype = self.records[record.name][index][1]
        if not check_declared(value, ftype, self.records):
            raise CANError(f"{record.name}.{field}: {ftype} tipinde değer bekleniyor, {self.type_name(value)} verildi.")
        return Record(record.name, record.fields, record.values[:index] + (value,) + record.values[index + 1:])

    def invoke(self, name, fn, captured, args):
        """Run a user function with its arguments (shared by named and in-place calls)."""
        if len(args) != len(fn.params): raise CANError(f"{name}: {len(fn.params)} parametre bekleniyor.")
        parent = Environment(self.imported_constants)  # each call gets its own copy of the captured values
        parent.records = self.records
        if captured: parent.values.update(captured)
        local = Environment(parent)  # parameters shadow imported constants
        for p, v, t in zip(fn.params, args, fn.param_types): local.define(p, self.validate_value(v), t)
        try:
            self.security.enter_call()
        except SecurityError as ex:
            raise CANError(str(ex)) from ex
        try:
            try: self.execute(fn.body, local)
            except ReturnSignal as ret: return self._check_return(fn, self.validate_value(ret.value))
            return self._check_return(fn, None)
        finally:
            self.security.leave_call()

    def _check_return(self, fn, value):
        if fn.return_type is None: return value
        if value is None or not check_declared(value, fn.return_type, self.records):
            raise CANError(f"{fn.name}: dönüş değeri {fn.return_type} tipinde olmalı, {self.type_name(value)} verildi.")
        return value

    def _check_operator(self, op, a, b):
        if op in ("==", "!=") and (self.type_name(a) == "işlev" or self.type_name(b) == "işlev"):
            raise CANError("işlev değerleri karşılaştırılamaz.")
        """Same type rules as CAN IR: no implicit int/float mixing, `/` only for ondalık,
        `%` only for tam, `+` and ordering for tam/ondalık/metin, `-` and `*` for tam/ondalık."""
        if op in ("AND", "OR"):
            return
        ta, tb = self.type_name(a), self.type_name(b)
        if op in ("==", "!="):
            if ta != tb: raise CANError(f"'{op}': türler uyuşmuyor ({ta}, {tb}).")
            return
        if ta != tb:
            raise CANError(f"'{op}': türler uyuşmuyor ({ta}, {tb}); açık dönüşüm kullanın (ondalık_sayı, tam_sayı).")
        if ta in FIXED_CLASSES:
            if op in ("+", "-", "*", "%", "<", ">", "<=", ">="): return
            raise CANError(f"'{op}': {ta} türünde desteklenmiyor; önce tam_sayı(...) ile genişletin.")
        if op == "+" and ta in ("int", "float", "text"): return
        if op in ("<", ">", "<=", ">=") and ta in ("int", "float", "text"): return
        if op in ("-", "*") and ta in ("int", "float"): return
        if op == "/" and ta == "float": return
        if op in ("%", "//") and ta == "int": return
        if op == "/" and ta == "int": raise CANError(WHOLE_DIVISION)
        raise CANError(f"'{op}': {ta} türünde desteklenmiyor.")

    @staticmethod
    def type_name(value):
        if value is None: return "null"
        if isinstance(value, bool): return "bool"
        if isinstance(value, FixedInt): return value.TYPE
        if isinstance(value, int): return "int"
        if isinstance(value, float): return "float"
        if isinstance(value, str): return "text"
        if isinstance(value, list): return "list"
        if isinstance(value, dict): return "map"
        if isinstance(value, FunctionValue): return "işlev"
        if isinstance(value, Record): return value.name
        if isinstance(value, Result): return "result"
        return type(value).__name__

    def condition(self, value, where):
        """Conditions take bool only, like CAN IR. No truthiness."""
        if not isinstance(value, bool):
            raise CANError(f"{where}: mantıksal (bool) değer bekleniyor, {self.type_name(value)} verildi.")
        return value
