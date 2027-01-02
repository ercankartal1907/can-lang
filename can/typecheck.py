"""AST type checker (0.19.0). Runs before lowering and reports positions.

It applies the same type rules as lowering, on the AST, without building IR.
It only reports an error when the types involved are known. Unknown types
(for example an operand whose type could not be inferred) are passed on to
lowering, which reports them. Errors are LowerError subclasses, so the engine
still falls back to the interpreter when a program is outside the subset.

Messages start with "tür uyuşmazlığı" when the error is a typing error found here.
"""
from __future__ import annotations

from .errors import located
from .ir.core import CANType, TypeKind
from .lower import BOOL, FLOAT, INT, TEXT, VOID, LowerError, _RECORDS, _field_of, _resolve
from .compiler.ast import SLICE
from .rules import BUILTINS, RESULT_FUNCS, RuleError, binary_type, builtin_type, result_type, unary_type

_SCALAR = (INT, FLOAT, BOOL, TEXT)
_PRINTABLE = (TypeKind.INT, TypeKind.FLOAT, TypeKind.BOOL, TypeKind.STRING, TypeKind.ARRAY, TypeKind.STRUCT,
              TypeKind.RESULT, TypeKind.MAP)
_NUMERIC = (INT, FLOAT)
def _error(message, node):
    return LowerError(located(f"tür uyuşmazlığı: {message}", node.line, node.col))


class _Checker:
    def __init__(self, signatures):
        self.sigs = signatures  # name -> (tuple of param types, return type)

    # ---- expressions: return the type, or None when it is not known ----

    def expr(self, e, env):
        k = e.kind
        if k == "literal":
            v = e.value
            if isinstance(v, bool): return BOOL
            if isinstance(v, int): return INT
            if isinstance(v, float): return FLOAT
            if isinstance(v, str): return TEXT
            return None
        if k == "variable":
            return env.get(e.value)
        if k == "unary":
            try:
                return unary_type(e.value, self.expr(e.left, env))
            except RuleError as ex:
                raise _error(str(ex), e)
        if k == "binary":
            return self.binary(e, env)
        if k == "map":
            ts = [self.expr(x, env) for x in e.args]
            if not ts or any(t is None for t in ts):
                return None
            keys, values = ts[0::2], ts[1::2]
            if any(t != keys[0] for t in keys) or any(t != values[0] for t in values):
                raise _error("sözlük anahtarlarının ve değerlerinin türleri aynı olmalı.", e)
            if keys[0].kind not in (TypeKind.INT, TypeKind.STRING):
                raise _error("sözlük anahtarı yalnızca tam sayı veya metin olabilir.", e)
            return CANType(TypeKind.MAP, element=values[0], key=keys[0])
        if k == "list":
            items = [self.expr(x, env) for x in e.args]
            known = [t for t in items if t is not None]
            if known and len(known) == len(items):
                if any(t != known[0] for t in known):
                    raise _error("liste elemanlarının türleri aynı olmalı.", e)
                if known[0] in _SCALAR:
                    return CANType(TypeKind.ARRAY, element=known[0])
            return None
        if k == "index":
            container = self.expr(e.left, env)
            index = self.expr(e.right, env)
            if container is not None and container.kind is TypeKind.MAP:
                if index is not None and index != container.key:
                    raise _error("anahtar türü sözlüğün anahtar türüyle uyuşmuyor.", e)
                return container.element
            if container is not None and container.kind not in (TypeKind.ARRAY, TypeKind.STRING):
                raise _error("indeksleme yalnızca liste ve metin üzerinde.", e)
            if index is not None and index != INT:
                raise _error("indeks tam sayı olmalı.", e)
            if container is None:
                return None
            return container.element if container.kind is TypeKind.ARRAY else TEXT
        if k == "call":
            return self.call(e, env)
        if k == "field":
            container = self.expr(e.left, env)
            if container is None:
                return None
            try:
                return _field_of(container, e.value)
            except LowerError as ex:
                raise _error(str(ex), e)
        return None

    def binary(self, e, env):
        a, b = self.expr(e.left, env), self.expr(e.right, env)
        try:
            return binary_type(e.value, a, b)
        except RuleError as ex:
            raise _error(str(ex), e)

    def call(self, e, env):
        args = [self.expr(x, env) for x in e.args]
        name = e.value
        if name in RESULT_FUNCS:
            try:
                return result_type(RESULT_FUNCS[name], args)
            except RuleError as ex:
                raise _error(str(ex), e)
        if name in BUILTINS or name == SLICE:  # builtins win over user functions, as in the interpreter
            try:
                return builtin_type(name, args)
            except RuleError as ex:
                raise _error(str(ex), e)
        if name in _RECORDS:
            fields = _RECORDS[name].fields
            if len(args) != len(fields):
                raise _error(f"{name}: {len(fields)} alan bekleniyor.", e)
            for (fname, ftype), t in zip(fields, args):
                if t is not None and t != ftype:
                    raise _error(f"{name}.{fname}: alan türü {ftype.kind.value}, verilen {t.kind.value}.", e)
            return _RECORDS[name]
        if name not in self.sigs:
            return None
        sig = self.sigs[name]
        params, ret = sig.params, sig.ret
        if len(args) != len(params):
            raise _error(f"{name}: {len(params)} argüman bekleniyor.", e)
        for index, (t, expected) in enumerate(zip(args, params)):
            if t is not None and expected is not None and t != expected:
                raise _error(f"{name}: argüman türü {t.kind.value}, beklenen {expected.kind.value} (argüman {index + 1}).", e)
        return ret

    # ---- statements ----

    def stmt(self, s, env, ret):
        k = s.kind
        if k == "let":
            t = self.expr(s.expr, env)
            if s.declared_type is not None:
                if s.declared_type.lower() in ("liste", "list"):
                    if t is not None and t.kind is not TypeKind.ARRAY:
                        raise _error(f"{s.name}: liste bekleniyor, {t.kind.value} verildi.", s)
                    env[s.name] = t
                else:
                    declared = _resolve(s.declared_type, s.name)
                    if t is not None and t != declared:
                        raise _error(f"{s.name}: {declared.kind.value} bekleniyor, {t.kind.value} verildi.", s)
                    env[s.name] = declared
            else:
                env[s.name] = t
        elif k == "assign":
            t = self.expr(s.expr, env)
            expected = env.get(s.name)
            if t is not None and expected is not None and t != expected:
                raise _error(f"{s.name}: atanan değer türü {t.kind.value}, değişken {expected.kind.value}.", s)
            if expected is None and t is not None:
                env[s.name] = t
        elif k == "index_assign":
            container = env.get(s.name)
            index = self.expr(s.index, env)
            value = self.expr(s.expr, env)
            if container is not None and container.kind is TypeKind.MAP:
                if index is not None and index != container.key:
                    raise _error("anahtar türü sözlüğün anahtar türüyle uyuşmuyor.", s)
                if value is not None and value != container.element:
                    raise _error("atanan değer sözlüğün değer türüyle uyuşmuyor.", s)
            elif container is not None:
                if container.kind is not TypeKind.ARRAY:
                    raise _error("indeks ataması yalnızca liste üzerinde.", s)
                if index is not None and index != INT:
                    raise _error("liste indeksi tam sayı olmalı.", s)
                if value is not None and value != container.element:
                    raise _error("atanan değer liste elemanı türüyle uyuşmuyor.", s)
        elif k == "field_assign":
            record = env.get(s.name)
            value = self.expr(s.expr, env)
            if record is not None:
                try:
                    ftype = record
                    for field in s.index:
                        ftype = _field_of(ftype, field)
                except LowerError as ex:
                    raise _error(str(ex), s)
                if value is not None and value != ftype:
                    raise _error(f"{s.name}.{'.'.join(s.index)}: atanan değer türü {value.kind.value}, "
                                 f"alan {ftype.kind.value}.", s)
        elif k in ("if", "while"):
            cond = self.expr(s.expr, env)
            if cond is not None and cond != BOOL:
                raise _error("koşul bool olmalı.", s)
            self.block(s.body, dict(env), ret)
            if k == "if":
                self.block(s.otherwise, dict(env), ret)
        elif k == "return":
            if ret is None:
                return  # top-level code: lowering rejects return
            t = self.expr(s.expr, env) if s.expr is not None else None
            if ret is VOID:
                if s.expr is not None:
                    raise _error("dönüş türü yok; değer döndürülemez.", s)
            elif t is not None and t != ret:
                raise _error(f"dönüş değeri {t.kind.value}, beklenen {ret.kind.value}.", s)
        elif k == "print":
            t = self.expr(s.expr, env)
            if t is not None and t.kind not in _PRINTABLE:
                raise _error("yazdır bu türü yazdıramaz.", s)
        elif k == "expr":
            self.expr(s.expr, env)

    def block(self, stmts, env, ret):
        for s in stmts:
            if s.kind == "fn":
                continue  # checked as its own function
            self.stmt(s, env, ret)


def typecheck(stmts, signatures) -> None:
    """Check every function and the top-level code. Raises LowerError with a position."""
    checker = _Checker(signatures)
    for s in stmts:
        if s.kind == "fn":
            sig = signatures[s.name]
            env = {name: t for name, t in zip(s.params, sig.params)}
            checker.block(s.body, env, sig.ret)
    checker.block([s for s in stmts if s.kind != "fn"], {}, None)
