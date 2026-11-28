"""CAN runtime: bilingual interpreter with CAN Shield limits."""
from dataclasses import dataclass, field
from typing import Any, List, Optional
import math
import re
from .errors import CANError, located
from .security import SecurityPolicy, SecurityContext, SecurityError
from .filesystem import SandboxFileSystem

from .compiler.lexer import KEYWORDS, TOKEN_RE, Token, lex  # noqa: F401 (re-exported)
from .compiler.ast import Expr, Stmt  # noqa: F401 (re-exported)
from .compiler.parser import Parser  # noqa: F401 (re-exported)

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

def _is_instance(value, expected):
    return isinstance(value, expected) and not (expected is int and isinstance(value, bool))


def known_declared(declared):
    """True if the declared type name is a scalar alias, liste[scalar] or a function type."""
    if declared.startswith("işlev("):
        return True
    if declared.startswith(("liste[", "list[")) and declared.endswith("]"):
        element = declared[declared.index("[") + 1:-1]
        base = Environment.TYPE_ALIASES.get(element)
        return base is not None and base is not list
    return declared in Environment.TYPE_ALIASES


def check_declared(value, declared):
    """Return True when value fits the declared type. Raises on unknown type names."""
    if not known_declared(declared):
        raise CANError(f"Bilinmeyen veri tipi: {declared}")
    if declared.startswith("işlev("):
        return isinstance(value, FunctionValue) and value.signature == declared
    if declared.startswith(("liste[", "list[")):
        element = Environment.TYPE_ALIASES[declared[declared.index("[") + 1:-1]]
        return isinstance(value, list) and all(_is_instance(item, element) for item in value)
    return _is_instance(value, Environment.TYPE_ALIASES[declared])


class Environment:
    TYPE_ALIASES = {
        "int": int, "tam": int, "integer": int,
        "float": float, "ondalık": float, "decimal": float,
        "str": str, "string": str, "text": str, "metin": str,
        "bool": bool, "boolean": bool, "mantıksal": bool,
        "list": list, "liste": list,
    }
    def __init__(self, parent=None):
        self.values = {}
        self.types = {}
        self.parent = parent
    def define(self, name, value, declared_type=None):
        if declared_type:
            if not check_declared(value, declared_type):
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
            if declared and not check_declared(value, declared):
                raise CANError(f"{name}: atanan değer değişkenin türüyle uyuşmuyor.")
            self.values[name] = value; return
        if self.parent: self.parent.assign(name, value); return
        raise CANError(f"Tanımsız değişkene atama: {name}")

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
        written = (_names(s.body, {"assign", "index_assign"})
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
        if s.kind == "let": env.define(s.name, self.validate_value(self.evaluate(s.expr, env)), s.declared_type)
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
                if t is not None and not known_declared(t):
                    raise CANError(f"Bilinmeyen veri tipi: {t}")
            if env is self.globals:
                self.functions[s.name] = s
            else:
                self.define_closure(s, env)
        elif s.kind == "return": raise ReturnSignal(self.evaluate(s.expr, env))
        elif s.kind == "index_assign":
            current = env.get(s.name)
            if not isinstance(current, list): raise CANError(f"{s.name}: liste değil.")
            index = self.evaluate(s.index, env)
            if isinstance(index, bool) or not isinstance(index, int): raise CANError("Liste indeksi tam sayı olmalı.")
            value = self.validate_value(self.evaluate(s.expr, env))
            if index < 0: raise CANError("Negatif liste indeksi reddedildi.")
            if index >= len(current): raise CANError(f"Liste indeksi sınır dışı: {index}")
            updated = list(current); updated[index] = value
            env.assign(s.name, updated)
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
        if e.kind == "index":
            target = self.evaluate(e.left, env)
            index = self.evaluate(e.right, env)
            try:
                if not isinstance(index, int): raise CANError("Liste indeksi tam sayı olmalı.")
                if index < 0: raise CANError("Negatif liste indeksi reddedildi.")
                return self.validate_value(target[index])
            except (IndexError, TypeError) as ex:
                raise CANError(f"Geçersiz liste erişimi: {ex}")
        if e.kind == "unary":
            v = self.evaluate(e.left, env)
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
                "/": lambda: a/b, "%": lambda: a%b, "==": lambda: a==b,
                "!=": lambda: a!=b, "<": lambda: a<b, ">": lambda: a>b,
                "<=": lambda: a<=b, ">=": lambda: a>=b,
                "AND": lambda: self.condition(a, "ve") and self.condition(b, "ve"),
                "OR": lambda: self.condition(a, "veya") or self.condition(b, "veya"),
            }
            try: return self.validate_value(ops[e.value]())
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
                "dosya_oku": self.filesystem.read_text, "read_text": self.filesystem.read_text,
                "dosya_yaz": self.filesystem.write_text, "write_text": self.filesystem.write_text,
                "dizin_listele": self.filesystem.list_directory, "list_directory": self.filesystem.list_directory,
                "satır_oku": self.read_line, "read_line": self.read_line,
                "tam_oku": self.read_int, "read_int": self.read_int,
                "ondalık_oku": self.read_float, "read_float": self.read_float,
                "istem": self.prompt, "prompt": self.prompt,
            }
            if e.value in builtins:
                expected_args = 2 if e.value in ("dosya_yaz", "write_text", "içerir", "contains", "başlar", "starts", "biter", "ends") else (0 if e.value in ("dizin_listele", "list_directory", "satır_oku", "read_line", "tam_oku", "read_int", "ondalık_oku", "read_float") and len(args) == 0 else 1)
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

    def invoke(self, name, fn, captured, args):
        """Run a user function with its arguments (shared by named and in-place calls)."""
        if len(args) != len(fn.params): raise CANError(f"{name}: {len(fn.params)} parametre bekleniyor.")
        parent = Environment(None)  # each call gets its own copy of the captured values
        if captured: parent.values.update(captured)
        local = Environment(parent)  # top-level functions have an empty parent: parameters only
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
        if value is None or not check_declared(value, fn.return_type):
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
        if op == "+" and ta in ("int", "float", "text"): return
        if op in ("<", ">", "<=", ">=") and ta in ("int", "float", "text"): return
        if op in ("-", "*") and ta in ("int", "float"): return
        if op == "/" and ta == "float": return
        if op == "%" and ta == "int": return
        raise CANError(f"'{op}': {ta} türünde desteklenmiyor.")

    @staticmethod
    def type_name(value):
        if value is None: return "null"
        if isinstance(value, bool): return "bool"
        if isinstance(value, int): return "int"
        if isinstance(value, float): return "float"
        if isinstance(value, str): return "text"
        if isinstance(value, list): return "list"
        if isinstance(value, FunctionValue): return "işlev"
        return type(value).__name__

    def condition(self, value, where):
        """Conditions take bool only, like CAN IR. No truthiness."""
        if not isinstance(value, bool):
            raise CANError(f"{where}: mantıksal (bool) değer bekleniyor, {self.type_name(value)} verildi.")
        return value
