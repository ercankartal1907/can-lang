"""Type inference for untyped function parameters and return values (0.16.0).

Rules:
- A parameter without a type is typed only when every call site passes the same type.
  Two different types are an error. A function that is never called gets no type.
- A function without a return type that returns values gets the type of those
  values, when they agree. A function that returns nothing is void.
- A bare `liste`/`list` parameter is typed from the call sites, like any other.

The inference only reads the program. Lowering still checks every call and every
operator, so an inference mistake can only make lowering reject the program
(and the engine then falls back to the interpreter); it cannot change a result.
"""
from __future__ import annotations

from .compiler.ast import SLICE
from .ir.core import CANType, TypeKind
from .lower import BOOL, FLOAT, INT, TEXT, VOID, LowerError, _RECORDS, _resolve
from .rules import LIST_FUNCS, RESULT_FUNCS, RuleError, builtin_type, result_type

_MAX_PASSES = 10
_BARE_LIST = ("liste", "list")
_ARRAY_TEXT = CANType(TypeKind.ARRAY, element=TEXT)
_BUILTIN_RESULTS = {
    "uzunluk": INT, "len": INT,
    "metin_yap": TEXT, "to_string": TEXT,
    "büyük_harf": TEXT, "upper": TEXT, "küçük_harf": TEXT, "lower": TEXT,
    "kırp": TEXT, "trim": TEXT,
    "tam_sayı": INT, "to_int": INT,
    "ondalık_sayı": FLOAT, "to_float": FLOAT,
    "tür": TEXT, "type_of": TEXT,
    "dosya_oku": TEXT, "read_text": TEXT, "web_al": TEXT, "http_get": TEXT, "web_gonder": TEXT, "http_post": TEXT, "simdi": INT, "now": INT,
    "dosya_var": BOOL, "file_exists": BOOL,
    "dosya_yaz": BOOL, "write_text": BOOL,
    "dizin_listele": _ARRAY_TEXT, "list_directory": _ARRAY_TEXT,
    "satır_oku": TEXT, "read_line": TEXT,
    "tam_oku": INT, "read_int": INT,
    "ondalık_oku": FLOAT, "read_float": FLOAT,
    "istem": TEXT, "prompt": TEXT,
    "bellek_metin": TEXT, "memory_text": TEXT, "kod_metin": TEXT, "text_from_code": TEXT,
    "bayt_al": INT, "byte_at": INT, "bayt_say": INT, "byte_count": INT,
    **{f"{p}_{r}{w}": INT for p in ("bellek", "port") for r in ("oku",) for w in (8, 16, 32)},
    **{f"{p}_{r}{w}": INT for p in ("mem", "port") for r in ("read",) for w in (8, 16, 32)},
}


def _declared(name, where):
    """A declared type name -> CANType; None when the name asks for inference."""
    if name is None or name.lower() in _BARE_LIST:
        return None
    return _resolve(name, where)


def _literal_type(value):
    if isinstance(value, bool):
        return BOOL
    if isinstance(value, int):
        return INT
    if isinstance(value, float):
        return FLOAT
    if isinstance(value, str):
        return TEXT
    return None


class _Pass:
    """One walk over the program. Collects observations; does not decide anything."""

    def __init__(self, inference):
        self.inf = inference
        self.param_obs: dict[str, list[set]] = {}
        self.return_obs: dict[str, set] = {}
        self.current = None  # function name being walked, or None for top-level code

    def expr(self, e, env):
        k = e.kind
        if k == "literal":
            return _literal_type(e.value)
        if k == "variable":
            return env.get(e.value)
        if k == "unary":
            t = self.expr(e.left, env)
            return BOOL if e.value == "not" else t
        if k == "binary":
            left, right = self.expr(e.left, env), self.expr(e.right, env)
            if e.value in ("AND", "OR", "==", "!=", "<", ">", "<=", ">="):
                return BOOL
            if left is None or left != right:
                return None
            return left
        if k == "map":
            ts = [self.expr(x, env) for x in e.args]
            if not ts or any(t is None for t in ts) or any(t != ts[0] for t in ts[0::2]) \
                    or any(t != ts[1] for t in ts[1::2]) or ts[0].kind not in (TypeKind.INT, TypeKind.STRING):
                return None
            return CANType(TypeKind.MAP, element=ts[1], key=ts[0])
        if k == "list":
            items = [self.expr(x, env) for x in e.args]
            if not items or any(t is None for t in items) or any(t != items[0] for t in items):
                return None
            return CANType(TypeKind.ARRAY, element=items[0])
        if k == "index":
            container = self.expr(e.left, env)
            self.expr(e.right, env)
            return container.element if container is not None and container.kind in (TypeKind.ARRAY, TypeKind.MAP) else None
        if k == "call":
            return self.call(e, env)
        if k == "field":
            container = self.expr(e.left, env)
            if container is not None and container.kind is TypeKind.STRUCT:
                return dict(container.fields).get(e.value)
            return None
        return None

    def call(self, e, env):
        arg_types = [self.expr(x, env) for x in e.args]
        if e.value in RESULT_FUNCS:
            try:
                return result_type(RESULT_FUNCS[e.value], arg_types)
            except RuleError:
                return None  # lowering reports it
        if e.value in _RECORDS:
            return _RECORDS[e.value]
        if e.value in LIST_FUNCS or e.value == SLICE:
            try:
                return builtin_type(e.value, arg_types)
            except RuleError:
                return None  # lowering reports it
        if e.value in _BUILTIN_RESULTS:
            return _BUILTIN_RESULTS[e.value]
        if e.value not in self.inf.fns:
            return None
        params = self.inf.params[e.value]
        observations = self.param_obs.setdefault(e.value, [set() for _ in params])
        for index, t in enumerate(arg_types):
            if index < len(params) and params[index] is None and t is not None:
                observations[index].add(t)
        return self.inf.ret[e.value]

    def walk(self, stmts, env):
        for s in stmts:
            self.stmt(s, env)

    def stmt(self, s, env):
        k = s.kind
        if k == "let":
            t = self.expr(s.expr, env)
            declared = _declared(s.declared_type, s.name) if s.declared_type else None
            env[s.name] = declared if declared is not None else t
        elif k == "assign":
            t = self.expr(s.expr, env)
            if t is not None:
                env[s.name] = t
        elif k == "index_assign":
            self.expr(s.index, env)
            self.expr(s.expr, env)
        elif k == "field_assign":
            self.expr(s.expr, env)
        elif k == "if":
            self.expr(s.expr, env)
            self.walk(s.body, dict(env))
            self.walk(s.otherwise, dict(env))
        elif k == "while":
            self.expr(s.expr, env)
            self.walk(s.body, dict(env))
        elif k == "return":
            t = self.expr(s.expr, env) if s.expr is not None else None
            if self.current is not None and t is not None:
                self.return_obs.setdefault(self.current, set()).add(t)
        elif k in ("expr", "print"):
            self.expr(s.expr, env)
        # nested fn definitions are walked on their own

    def run(self, stmts):
        for s in stmts:
            if s.kind == "fn":
                self.current = s.name
                env = {}
                for (pname, t) in zip(s.params, self.inf.params[s.name]):
                    env[pname] = t
                self.walk(s.body, env)
            elif s.kind != "fn":
                self.current = None
        # top-level statements (anything that is not a function definition)
        self.current = None
        self.walk([s for s in stmts if s.kind != "fn"], {})


class _Inference:
    def __init__(self, stmts):
        self.fns = {s.name: s for s in stmts if s.kind == "fn"}
        self.params: dict[str, list] = {}
        self.ret: dict[str, CANType | None] = {}
        self.returns_value: dict[str, bool] = {}
        for name, s in self.fns.items():
            self.params[name] = [
                _declared(t, f"{name}/{p}") for p, t in zip(s.params, s.param_types)
            ]
            if s.return_type is not None:
                self.ret[name] = _declared(s.return_type, f"{name} dönüş")
            else:
                self.ret[name] = None
            self.returns_value[name] = _has_value_return(s.body)

    def snapshot(self):
        return (repr(self.params), repr(self.ret))

    def pass_and_commit(self, stmts):
        p = _Pass(self)
        p.run(stmts)
        for name, observations in p.param_obs.items():
            for index, seen in enumerate(observations):
                if self.params[name][index] is None and seen:
                    if len(seen) > 1:
                        raise LowerError(
                            f"{name}: '{self.fns[name].params[index]}' parametresi çağrılarda "
                            f"farklı türlerle kullanılıyor."
                        )
                    self.params[name][index] = next(iter(seen))
        for name, seen in p.return_obs.items():
            if self.ret.get(name) is None and seen:
                if len(seen) > 1:
                    raise LowerError(f"{name}: dönüş değeri farklı türlerde.")
                self.ret[name] = next(iter(seen))

    def result(self):
        out = {}
        for name, s in self.fns.items():
            ret = self.ret[name]
            if ret is None and not self.returns_value[name] and s.return_type is None:
                ret = VOID
            out[name] = (self.params[name], ret)
        return out


def _has_value_return(stmts) -> bool:
    for s in stmts:
        if s.kind == "return" and s.expr is not None:
            return True
        for block in (getattr(s, "body", None), getattr(s, "otherwise", None)):
            if block and _has_value_return(block):
                return True
    return False


def infer_signatures(stmts) -> dict:
    """name -> (parameter types or None, return type or None). None = not inferred."""
    inference = _Inference(stmts)
    for _ in range(_MAX_PASSES):
        before = inference.snapshot()
        inference.pass_and_commit(stmts)
        if inference.snapshot() == before:
            break
    return inference.result()
