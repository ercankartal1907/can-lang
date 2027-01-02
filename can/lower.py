"""AST -> CAN IR lowering with type checking (CAN 0.101.0).

Almost the whole language lowers: typed functions, closures and function values, records, lists (also of
records and lists), maps, results, text and its functions, fixed-width integers, input and file calls as
system calls, modules, and top-level code (as `__can_toplevel__`). What does not lower raises LowerError,
and `--engine auto` then runs the program on the interpreter. See ROADMAP.md and BUILD_STATUS.md for the
cases that still fall back (an untyped variable that changes type, a `hata(...)` whose `sonuç[T]` cannot be
taken from its context).

Semantics notes:
- Variables become SSA values. Branch joins and loop headers use `phi`.
- Expressions without calls are evaluated eagerly. and/or whose right side calls a
  function (which may print) short-circuit with control flow, like the interpreter.
- Integer division `/` on ints is rejected here. The interpreter returns a float
  for that case, so the two would disagree.
- A name declared inside a nested block may not shadow an outer name.
"""
from __future__ import annotations

from dataclasses import dataclass

from .errors import CANError, located
from .ir.core import (
    FIXED_INTS, TERMINATORS, BlockRef, CANBasicBlock, CANFunction, CANInstruction, CANModule,
    CANType, FuncRef, Literal, SysRef, TypeKind, TypeOperand, VarRef, int_type_name, is_fixed,
)
from .ir.slices import default
from .ir.syscalls import SYSCALLS
from .ir.validate import validate_module
from .compiler.ast import SLICE, Stmt
from .compiler.lexer import lex
from .compiler.parser import Parser
from .rules import BIT_FUNCS, BUILTINS, HARDWARE_FUNCS, LIST_FUNCS, MAP_FUNCS, RESULT_FUNCS, RuleError, binary_type, builtin_type, result_type, unary_type


class LowerError(CANError):
    """The program is valid CAN but outside the IR subset, or ill-typed."""


INT = CANType(TypeKind.INT, "", 64, True)
FLOAT = CANType(TypeKind.FLOAT, "", 64, True)
TEXT = CANType(TypeKind.STRING)
_TYPE_NAMES_OUT = {TypeKind.INT: "int", TypeKind.FLOAT: "float", TypeKind.BOOL: "bool",
                   TypeKind.STRING: "text", TypeKind.ARRAY: "list", TypeKind.RESULT: "result",
                   TypeKind.MAP: "map"}
BOOL = CANType(TypeKind.BOOL)
VOID = CANType(TypeKind.VOID)
_FIXED = {_n: CANType(TypeKind.INT, "", _b, _s) for _n, (_b, _s) in FIXED_INTS.items()}
_ELEMENT_TYPES = (INT, FLOAT, BOOL, TEXT) + tuple(_FIXED.values())

_TYPE_NAMES = {
    "int": INT, "tam": INT, "integer": INT,
    "float": FLOAT, "ondalık": FLOAT, "decimal": FLOAT,
    "bool": BOOL, "boolean": BOOL, "mantıksal": BOOL,
    "text": TEXT, "metin": TEXT, "string": TEXT,
    **_FIXED,
}
_ARITH_OPS = {"+": "add", "-": "sub", "*": "mul"}
_CMP_OPS = {"<": "lt", "<=": "le", ">": "gt", ">=": "ge"}
_EQ_OPS = {"==": "eq", "!=": "ne"}


_RECORDS: dict = {}  # name -> struct type, filled while a program is lowered (0.77.0, decision 0019)


def _record_types(stmts) -> dict:
    """The struct type of every record declared at the top level. Field types may name earlier records."""
    from .records import collect_records
    try:
        declared = collect_records(stmts)
    except CANError as ex:
        raise LowerError(str(ex)) from ex
    for name, fields in declared.items():
        _RECORDS[name] = CANType(TypeKind.STRUCT, name=name,
                                 fields=tuple((f, _resolve(t, f"{name}.{f}")) for f, t in fields))
    return dict(_RECORDS)


def _resolve(name: str, where: str) -> CANType:
    if name in _RECORDS:
        return _RECORDS[name]
    if name.startswith("işlev("):
        from .rules import parse_function_type
        params, ret = parse_function_type(name)
        return CANType(TypeKind.FUNCTION, signature=(tuple(_resolve(p, where) for p in params),
                                                      _resolve(ret, where)))
    if name.startswith("sonuç[") and name.endswith("]"):
        element = _TYPE_NAMES.get(name[len("sonuç["):-1].lower())
        if element is None or element not in _ELEMENT_TYPES:
            raise LowerError(f"{where}: IR bu sonuç değeri türünü desteklemiyor: {name}")
        return CANType(TypeKind.RESULT, element=element)
    if name.startswith("sözlük[") and name.endswith("]"):
        from .rules import split_top_level
        parts = split_top_level(name[len("sözlük["):-1])
        if len(parts) != 2:
            raise LowerError(f"{where}: sözlük türü sözlük[anahtar, değer] biçiminde olmalı: {name}")
        key, value = _resolve(parts[0], where), _resolve(parts[1], where)
        if key.kind not in (TypeKind.INT, TypeKind.STRING):
            raise LowerError(f"{where}: sözlük anahtarı yalnızca tam sayı veya metin olabilir: {parts[0]}")
        if value.kind not in (TypeKind.INT, TypeKind.FLOAT, TypeKind.BOOL, TypeKind.STRING, TypeKind.ARRAY,
                              TypeKind.STRUCT, TypeKind.MAP):
            raise LowerError(f"{where}: IR bu sözlük değeri türünü desteklemiyor: {parts[1]}")
        return CANType(TypeKind.MAP, element=value, key=key)
    if "[" in name:
        base, _, rest = name.partition("[")
        if base.lower() not in ("liste", "list") or not rest.endswith("]"):
            raise LowerError(f"{where}: IR bu türü desteklemiyor: {name}")
        inner = rest[:-1]
        if inner.lower() in ("liste", "list"):
            raise LowerError(f"{where}: liste elemanının türü yazılmalı: {name}")
        element = _resolve(inner, where)
        if element.kind not in (TypeKind.INT, TypeKind.FLOAT, TypeKind.BOOL, TypeKind.STRING,
                                TypeKind.ARRAY, TypeKind.STRUCT, TypeKind.MAP):
            raise LowerError(f"{where}: IR bu liste elemanı türünü desteklemiyor: {inner}")
        return CANType(TypeKind.ARRAY, element=element)
    ctype = _TYPE_NAMES.get(name.lower())
    if ctype is None:
        raise LowerError(f"{where}: IR bu türü desteklemiyor: {name}")
    return ctype


def _field_of(rtype, field: str) -> CANType:
    """The type of a record's field, or a LowerError."""
    if rtype is None or rtype.kind is not TypeKind.STRUCT:
        raise LowerError("alan erişimi yalnızca kayıt üzerinde.")
    for name, ftype in rtype.fields:
        if name == field:
            return ftype
    raise LowerError(f"{rtype.name} kaydında '{field}' alanı yok.")


@dataclass(frozen=True)
class _Signature:
    params: tuple
    ret: CANType
    declared: bool = False  # every parameter and the result are written, so it can be a value


TOPLEVEL = "__can_toplevel__"  # name of the function that holds top-level code


def lower_source(source: str, module_name: str = "main") -> CANModule:
    """Parse, type-check and lower a CAN program. Returns a verified CANModule."""
    return lower_statements(Parser(lex(source)).parse(), module_name)


def lower_statements(stmts: list, module_name: str = "main") -> CANModule:
    """Parse, type-check and lower a CAN program. Returns a verified CANModule.

    Top-level statements become the function TOPLEVEL (no parameters, no result).
    Run it with IREvaluator(module, ...).call(TOPLEVEL, []).
    """
    saved = dict(_RECORDS)
    _RECORDS.clear()
    try:
        _record_types(stmts)
        return _lower_statements(stmts, module_name)
    finally:
        _RECORDS.clear()
        _RECORDS.update(saved)


def _lower_statements(stmts: list, module_name: str) -> CANModule:
    used_caps: set[str] = set()
    from .infer import infer_signatures  # local import: infer.py uses this module's types
    inferred = infer_signatures(stmts)
    signatures: dict[str, _Signature] = {TOPLEVEL: _Signature((), VOID)}
    for stmt in stmts:
        if stmt.kind != "fn":
            continue
        if stmt.name == TOPLEVEL:
            raise LowerError(f"Ayrılmış ad: {TOPLEVEL}")
        if stmt.name in signatures:
            raise LowerError(f"Yinelenen fonksiyon: {stmt.name}")
        inferred_params, inferred_ret = inferred[stmt.name]
        params = []
        for index, (pname, ptype) in enumerate(zip(stmt.params, stmt.param_types)):
            if ptype is None or ptype.lower() in ("liste", "list"):
                if inferred_params[index] is None:
                    raise LowerError(f"{stmt.name}: '{pname}' parametresi için tür gerekli "
                                     f"(çağrılardan çıkarılamadı).")
                params.append(inferred_params[index])
            else:
                params.append(_resolve(ptype, f"{stmt.name}/{pname}"))
        if stmt.return_type is not None:
            ret = _resolve(stmt.return_type, f"{stmt.name} dönüş")
        else:
            if inferred_ret is None:
                raise LowerError(f"{stmt.name}: dönüş türü çıkarılamadı; bir dönüş türü bildirin.")
            ret = inferred_ret
        declared = (stmt.return_type is not None and all(t is not None and t.lower() not in ("liste", "list")
                                                         for t in stmt.param_types))
        signatures[stmt.name] = _Signature(tuple(params), ret, declared)

    from .typecheck import typecheck  # AST type check first: errors come with positions
    typecheck(stmts, signatures)
    lifted: list = []
    constants = _constants(stmts)
    functions = [_FunctionLowerer(stmt, signatures, used_caps, lifted=lifted, constants=constants).lower()
                 for stmt in stmts if stmt.kind == "fn"]
    toplevel = Stmt("fn", name=TOPLEVEL, params=[], param_types=[], body=stmts, return_type=None)
    functions.append(_FunctionLowerer(toplevel, signatures, used_caps, visible=set(), lifted=lifted).lower())
    functions.extend(lifted)
    module = CANModule(module_name, functions=functions, capabilities=frozenset(used_caps))
    validate_module(module)
    return module


def _constants(stmts: list) -> dict:
    """Top-level `let` names bound once to a literal and never assigned: functions may read them (decision 0035).

    The value is inlined at every use, so there is no global state in the IR."""
    from .runtime import _names
    top = [s for s in stmts if s.kind != "fn"]
    written = _names(top, {"assign", "index_assign", "field_assign"})
    counts: dict = {}
    def count(block):
        for t in block:
            if t.kind == "let": counts[t.name] = counts.get(t.name, 0) + 1
            if t.kind != "fn":
                for sub in (t.body, t.otherwise):
                    if sub: count(sub)
    count(top)
    found = {}
    for s in top:
        if s.kind != "let" or s.name in written or counts[s.name] != 1:
            continue
        e = s.expr
        if e.kind == "unary" and e.left.kind == "literal" and isinstance(e.left.value, (int, float)) \
                and not isinstance(e.left.value, bool):
            ok = True
        else:
            ok = e.kind == "literal"
        if ok and s.declared_type is None:
            found[s.name] = e
    return found


def _may_stop(e) -> bool:
    """Can evaluating `e` call something or stop the program? Then the right side of ve/veya gets its own block (decision 0143)."""
    if e.kind == "binary":
        return e.value in ("+", "-", "*", "/", "//", "%") or _may_stop(e.left) or _may_stop(e.right)
    if e.kind in ("unary", "field"):
        return e.kind == "unary" and e.value == "-" and e.left.kind != "literal" or _may_stop(e.left)
    return e.kind not in ("literal", "variable")


class _FunctionLowerer:
    def __init__(self, stmt, signatures, used_caps, visible=None, lifted=None, constants=None):
        self.constants = constants or {}
        # visible: for top-level code, the function names defined so far (None = all)
        self.visible = visible
        self.used_caps = used_caps
        self.lifted = lifted if lifted is not None else []  # nested functions, lifted to top level
        self.fn_stmt = stmt
        self.name = stmt.name
        self.sigs = signatures
        self.sig = signatures[stmt.name]
        self.blocks: list[CANBasicBlock] = []
        self.loops: list[dict] = []  # innermost loop last: exit, header, names, breaks, continues
        self.current: CANBasicBlock | None = None
        self.counter = 0
        self.depth = 0
        # name -> (operand, type). Operands here are always VarRef.
        self.env: dict[str, tuple] = {}

    # ---- plumbing -------------------------------------------------------

    def fresh(self, base: str) -> str:
        self.counter += 1
        return f"{base}.{self.counter}"

    def switch(self, block: CANBasicBlock) -> None:
        self.blocks.append(block)
        self.current = block

    def emit(self, opcode, operands=(), result=None) -> None:
        if self.current is None:
            raise LowerError(f"{self.name}: ulaşılamayan kod.")
        self.current.instructions.append(CANInstruction(opcode, list(operands), result))
        self.current.instructions[-1].line = self.line            # for run-time errors only; not part of the IR
        if opcode in TERMINATORS:
            self.current = None

    def materialize(self, operand, ctype):
        if isinstance(operand, VarRef):
            return operand
        name = self.fresh("c")
        self.emit("const", [operand], name)
        return VarRef(name)

    def temp(self, opcode, operands, ctype) -> tuple:
        name = self.fresh("t")
        self.emit(opcode, operands, name)
        return VarRef(name), ctype

    # ---- entry point ----------------------------------------------------

    def lower(self) -> CANFunction:
        fn = CANFunction(self.name, [], self.sig.ret, [])
        fn.origin = getattr(self.fn_stmt, "origin", None)
        for pname, ptype in zip(self.fn_stmt.params, self.sig.params):
            fn.parameters.append((pname, ptype))
            self.env[pname] = (VarRef(pname), ptype)
        self.switch(CANBasicBlock("entry"))
        self.body(self.fn_stmt.body)
        if self.current is not None:
            if self.sig.ret.kind is TypeKind.VOID:
                self.emit("return", [])
            else:
                raise LowerError(f"{self.name}: tüm yollar bir değer döndürmeli.")
        fn.blocks = self.blocks
        return fn

    # ---- statements -----------------------------------------------------

    def body(self, stmts) -> None:
        for stmt in stmts:
            self.stmt(stmt)

    def nested(self, stmts) -> None:
        self.depth += 1
        try:
            self.body(stmts)
        finally:
            self.depth -= 1

    line = 0

    def stmt(self, s) -> None:
        self.line = s.line or self.line
        try:
            self._stmt(s)
        except LowerError as ex:
            message = located(str(ex), s.line, s.col)
            if message != str(ex):
                raise LowerError(message) from ex
            raise

    def _stmt(self, s) -> None:
        if s.kind == "let":
            self.let(s)
        elif s.kind == "assign":
            self.assign(s)
        elif s.kind == "index_assign":
            self.index_assign(s)
        elif s.kind == "field_assign":
            self.field_assign(s)
        elif s.kind == "record":
            pass  # declared before lowering starts (see _record_types)
        elif s.kind == "if":
            self.if_stmt(s)
        elif s.kind == "while":
            self.while_stmt(s)
        elif s.kind == "return":
            self.return_stmt(s)
        elif s.kind == "expr":
            if s.expr.kind != "call":
                raise LowerError("IR: ifade olarak yalnızca fonksiyon çağrısı kullanılabilir.")
            self.call(s.expr, allow_void=True)
        elif s.kind == "print":
            self.print_stmt(s)
        elif s.kind == "break":
            self.break_stmt()
        elif s.kind == "continue":
            self.continue_stmt()
        elif s.kind == "fn":
            if self.visible is not None and self.depth == 0:
                self.visible.add(s.name)  # top-level definition takes effect here
                return
            self.define_nested(s)
        else:
            raise LowerError(f"IR'da desteklenmeyen ifade: {s.kind}")

    def print_stmt(self, s) -> None:
        value, ctype = self.expr(s.expr)
        if ctype.kind not in (TypeKind.INT, TypeKind.FLOAT, TypeKind.BOOL, TypeKind.STRING, TypeKind.ARRAY,
                              TypeKind.STRUCT, TypeKind.RESULT, TypeKind.MAP):
            raise LowerError("yazdır yalnızca tam sayı, ondalık, mantıksal, metin, liste ve kayıt değerleri yazdırır.")
        self.used_caps.add("console.write")
        self.emit("syscall", [SysRef("console.print"), value])

    def let(self, s) -> None:
        if self.depth > 0 and s.name in self.env:
            raise LowerError(f"{s.name}: iç blokta dış değişkeni gölgelemek desteklenmiyor.")
        bare_list = s.declared_type is not None and s.declared_type.lower() in ("liste", "list")
        declared = _resolve(s.declared_type, s.name) if s.declared_type is not None and not bare_list else None
        value, ctype = self.expr_as(s.expr, declared)
        if bare_list:
            if ctype.kind is not TypeKind.ARRAY:
                raise LowerError(f"{s.name}: liste bekleniyor, {ctype.kind.value} verildi.")
        elif s.declared_type is not None:
            if declared != ctype:
                raise LowerError(f"{s.name}: {s.declared_type} bekleniyor, {ctype.kind.value} verildi.")
        self.env[s.name] = (self.materialize(value, ctype), ctype)

    def assign(self, s) -> None:
        if s.name not in self.env:
            raise LowerError(f"Tanımsız değişkene atama: {s.name}")
        _, expected = self.env[s.name]
        value, ctype = self.expr_as(s.expr, expected)
        if ctype != expected:
            raise LowerError(f"{s.name}: atanan değer türü {ctype.kind.value}, değişken {expected.kind.value}.")
        self.env[s.name] = (self.materialize(value, ctype), ctype)

    def index_assign(self, s) -> None:
        if s.name not in self.env:
            raise LowerError(f"Tanımsız değişkene atama: {s.name}")
        container, ctype = self.env[s.name]
        if ctype.kind is TypeKind.MAP:
            index, itype = self.expr(s.index)
            value, vtype = self.expr_as(s.expr, ctype.element)
            if itype != ctype.key:
                raise LowerError("anahtar türü sözlüğün anahtar türüyle uyuşmuyor.")
            if vtype != ctype.element:
                raise LowerError("atanan değer sözlüğün değer türüyle uyuşmuyor.")
            result = self.fresh("m")
            self.emit("map_set", [container, index, value], result)
            self.env[s.name] = (VarRef(result), ctype)
            return
        if ctype.kind is not TypeKind.ARRAY:
            raise LowerError("indeks ataması yalnızca liste üzerinde.")
        index, itype = self.expr(s.index)
        if itype != INT:
            raise LowerError("liste indeksi tam sayı olmalı.")
        value, vtype = self.expr_as(s.expr, ctype.element)
        if vtype != ctype.element:
            raise LowerError("atanan değer liste elemanı türüyle uyuşmuyor.")
        result = self.fresh("l")
        self.emit("list_set", [container, index, value], result)
        self.env[s.name] = (VarRef(result), ctype)

    def field_assign(self, s) -> None:
        if s.name not in self.env:
            raise LowerError(f"Tanımsız değişkene atama: {s.name}")
        record, rtype = self.env[s.name]
        value, vtype = self.expr(s.expr)
        self.env[s.name] = (self.set_path(record, rtype, list(s.index), value, vtype), rtype)

    def set_path(self, record, rtype, path, value, vtype):
        """`record` with the field at `path` replaced: one record_set per level, innermost first."""
        ftype = _field_of(rtype, path[0])
        if len(path) > 1:
            inner = self.temp("record_get", [record, Literal(TEXT, path[0])], ftype)[0]
            value = self.set_path(inner, ftype, path[1:], value, vtype)
        elif vtype != ftype:
            raise LowerError(f"{rtype.name}.{path[0]}: atanan değer türü {vtype.kind.value}, alan {ftype.kind.value}.")
        result = self.fresh("r")
        self.emit("record_set", [record, Literal(TEXT, path[0]), value], result)
        return VarRef(result)

    def return_stmt(self, s) -> None:
        if self.sig.ret.kind is TypeKind.VOID:
            raise LowerError(f"{self.name}: dönüş türü yok; değer döndürülemez.")
        value, ctype = self.expr_as(s.expr, self.sig.ret)
        if ctype != self.sig.ret:
            raise LowerError(f"{self.name}: dönüş değeri {ctype.kind.value}, beklenen {self.sig.ret.kind.value}.")
        self.emit("return", [value])

    def if_stmt(self, s) -> None:
        cond, ctype = self.expr(s.expr)
        if ctype != BOOL:
            raise LowerError("if koşulu bool olmalı.")
        outer = dict(self.env)
        then_block = CANBasicBlock(self.fresh("then"))
        else_block = CANBasicBlock(self.fresh("else"))
        join = CANBasicBlock(self.fresh("join"))
        self.emit("conditional_branch", [cond, BlockRef(then_block.name), BlockRef(else_block.name)])

        ends = []  # (end block, env restricted to outer names)
        for block, stmts in ((then_block, s.body), (else_block, s.otherwise)):
            self.env = dict(outer)
            self.switch(block)
            self.nested(stmts)
            if self.current is not None:
                ends.append((self.current, {k: self.env[k] for k in outer}))
        self.env = dict(outer)

        if not ends:
            self.current = None  # both branches return; code after is dead
            return

        for end, _ in ends:
            self.current = end
            self.emit("branch", [BlockRef(join.name)])
        self.switch(join)

        merged = {}
        for name, (_, ctype) in outer.items():
            values = [env[name][0] for _, env in ends]
            if all(v == values[0] for v in values):
                merged[name] = (values[0], ctype)
                continue
            result = self.fresh(name)
            operands = [TypeOperand(ctype)]
            for (end, env) in ends:
                operands += [env[name][0], BlockRef(end.name)]
            join.instructions.append(CANInstruction("phi", operands, result))
            merged[name] = (VarRef(result), ctype)
        self.env = merged

    def while_stmt(self, s) -> None:
        pre = self.current
        if pre is None:
            raise LowerError(f"{self.name}: ulaşılamayan kod.")
        header = CANBasicBlock(self.fresh("head"))
        body = CANBasicBlock(self.fresh("body"))
        exit_block = CANBasicBlock(self.fresh("exit"))
        self.emit("branch", [BlockRef(header.name)])

        self.switch(header)
        phis = {}
        for name, (value, ctype) in list(self.env.items()):
            result = self.fresh(name)
            phi = CANInstruction("phi", [TypeOperand(ctype), value, BlockRef(pre.name)], result)
            header.instructions.append(phi)
            phis[name] = phi
            self.env[name] = (VarRef(result), ctype)
        header_env = dict(self.env)
        names = list(header_env)

        cond, ctype = self.expr(s.expr)
        if ctype != BOOL:
            raise LowerError("while koşulu bool olmalı.")
        cond_block = self.current  # the condition may end in a block of its own
        self.emit("conditional_branch", [cond, BlockRef(body.name), BlockRef(exit_block.name)])

        loop = {"exit": exit_block.name, "header": header.name, "names": names,
                "breaks": [], "continues": []}
        self.loops.append(loop)
        self.switch(body)
        self.nested(s.body)
        self.loops.pop()

        # every edge that returns to the header: the end of the body, and each continue
        back_edges = list(loop["continues"])
        if self.current is not None:
            back_edges.append((self.current, {k: self.env[k] for k in names}))
            self.emit("branch", [BlockRef(header.name)])
        for name, phi in phis.items():
            for block, env in back_edges:
                phi.operands += [env[name][0], BlockRef(block.name)]

        # the exit: the condition's false edge, and each break
        exit_edges = [(cond_block, header_env)] + loop["breaks"]
        self.switch(exit_block)
        merged = {}
        for name, (_, ctype) in header_env.items():
            values = [env[name][0] for _, env in exit_edges]
            if all(v == values[0] for v in values):
                merged[name] = (values[0], ctype)
                continue
            result = self.fresh(name)
            operands = [TypeOperand(ctype)]
            for block, env in exit_edges:
                operands += [env[name][0], BlockRef(block.name)]
            exit_block.instructions.append(CANInstruction("phi", operands, result))
            merged[name] = (VarRef(result), ctype)
        self.env = merged

    def define_nested(self, s) -> None:
        """A named function written inside another one: its value is bound to its name."""
        if s.name in self.env:
            raise LowerError(f"{s.name}: iç fonksiyon dış bir adı gölgeliyor.")
        self.env[s.name] = self.make_nested(s)

    def make_nested(self, s):
        """A function written inside another one (0.44.0, decision 0006). It is lifted to a
        top-level function whose first parameters are the captured values. Where it is written,
        a closure value is made from those values. Returns the value and its type."""
        if s.return_type is None or any(t is None for t in s.param_types):
            raise LowerError(f"{s.name}: iç fonksiyonun tüm tipleri bildirilmeli.")
        from .runtime import _names  # the same rule the interpreter applies (0006)
        written = _names(s.body, {"assign", "index_assign", "field_assign"}) - set(s.params) - _names(s.body, {"let"})
        for name in sorted(written):
            if name in self.env:
                raise LowerError(f"{s.name}: kapanış dışarıdaki değişkeni değiştiremez: {name}")
        if self.current is None:
            raise LowerError(f"{self.name}: ulaşılamayan kod.")
        params = tuple(_resolve(t, f"{s.name}/{p}") for p, t in zip(s.params, s.param_types))
        ret = _resolve(s.return_type, f"{s.name} dönüş")
        lifted_name = f"{self.name}.{s.name}"
        s.origin = getattr(self.fn_stmt, "origin", None)
        if lifted_name in self.sigs:
            raise LowerError(f"{s.name}: iç fonksiyon yinelenmiş.")
        captured = [(name, value, ctype) for name, (value, ctype) in self.env.items()]
        self.sigs[lifted_name] = _Signature(tuple(c for _, _, c in captured) + params, ret, True)
        body = Stmt("fn", name=lifted_name, params=[n for n, _, _ in captured] + list(s.params),
                    param_types=[None] * (len(captured) + len(s.params)), return_type=None, body=s.body)
        self.lifted.append(_FunctionLowerer(body, self.sigs, self.used_caps, lifted=self.lifted).lower())
        result = self.fresh(s.name)
        operands = [Literal(TEXT, lifted_name)] + [value for _, value, _ in captured]
        self.current.instructions.append(
            CANInstruction("make_closure", operands, result, {"captures": len(captured)}))
        return VarRef(result), CANType(TypeKind.FUNCTION, signature=(params, ret))

    def break_stmt(self) -> None:
        loop = self.loops[-1]
        loop["breaks"].append((self.current, {k: self.env[k] for k in loop["names"]}))
        self.emit("branch", [BlockRef(loop["exit"])])

    def continue_stmt(self) -> None:
        loop = self.loops[-1]
        loop["continues"].append((self.current, {k: self.env[k] for k in loop["names"]}))
        self.emit("branch", [BlockRef(loop["header"])])

    # ---- expressions ----------------------------------------------------

    def expr(self, e):
        try:
            return self._expr(e)
        except LowerError as ex:
            message = located(str(ex), e.line, e.col)
            if message != str(ex):
                raise LowerError(message) from ex
            raise

    def expr_as(self, e, expected):
        """Like expr, but `hata(...)` takes its result type from `expected` (decision 0020)."""
        if e.kind == "call" and RESULT_FUNCS.get(e.value) == "hata":
            try:
                return self.result_call(e, expected)
            except LowerError as ex:
                message = located(str(ex), e.line, e.col)
                if message != str(ex):
                    raise LowerError(message) from ex
                raise
        if e.kind == "map" and not e.args:
            if expected is None or expected.kind is not TypeKind.MAP:
                raise LowerError("boş sözlük için tür gerekli (return, bildirilmiş let, atama ya da argüman bağlamında).")
            return self.temp("map_make", [TypeOperand(expected)], expected)
        if e.kind == "list" and expected is not None and expected.kind is TypeKind.ARRAY:
            if not e.args:                                                         # [] of a known type (decision 0143)
                empty = default(expected, lambda opcode, operands: self.temp(opcode, operands, None)[0])
                if empty is not None: return empty, expected
            return self.list_literal(e, expected.element)
        return self.expr(e)

    def map_literal(self, e):
        if not e.args:
            raise LowerError("boş sözlük için tür gerekli (return, bildirilmiş let, atama ya da argüman bağlamında).")
        flat, key_type, value_type = [], None, None
        for index in range(0, len(e.args), 2):
            key, kt = self.expr(e.args[index])
            value, vt = self.expr(e.args[index + 1])
            if kt.kind not in (TypeKind.INT, TypeKind.STRING):
                raise LowerError("sözlük anahtarı yalnızca tam sayı veya metin olabilir.")
            if vt.kind not in (TypeKind.INT, TypeKind.FLOAT, TypeKind.BOOL, TypeKind.STRING, TypeKind.ARRAY,
                               TypeKind.STRUCT, TypeKind.MAP):
                raise LowerError("sözlük değeri yalnızca tam sayı, ondalık, mantıksal, metin, liste, kayıt veya sözlük olabilir.")
            if key_type is None:
                key_type, value_type = kt, vt
            elif kt != key_type or vt != value_type:
                raise LowerError("sözlük anahtarlarının ve değerlerinin türleri aynı olmalı.")
            flat += [key, value]
        mtype = CANType(TypeKind.MAP, element=value_type, key=key_type)
        return self.temp("map_make", [TypeOperand(mtype)] + flat, mtype)

    def result_call(self, e, expected=None):
        name = RESULT_FUNCS[e.value]
        args = [self.expr(x) for x in e.args]
        try:
            rtype = result_type(name, [t for _, t in args])
        except RuleError as ex:
            raise LowerError(str(ex))
        value = args[0][0]
        if name == "tamam":
            return self.temp("result_ok", [TypeOperand(rtype), value], rtype)
        if name == "hata":
            if expected is None or expected.kind is not TypeKind.RESULT:
                raise LowerError("hata(...) için beklenen tür sonuç[T] olmalı "
                                 "(return, bildirilmiş let, atama ya da argüman bağlamında).")
            return self.temp("result_err", [TypeOperand(expected), value], expected)
        opcode = {"başarılı": "result_is_ok", "değer": "result_value", "hata_metni": "result_error",
                  "tam_dene": "try_int", "ondalık_dene": "try_float"}[name]
        return self.temp(opcode, [value], rtype)

    def _expr(self, e):
        if e.kind == "literal":
            return self.literal(e.value)
        if e.kind == "variable":
            if e.value not in self.env and e.value in self.sigs and (self.visible is None or e.value in self.visible):
                sig = self.sigs[e.value]
                if not sig.declared:
                    raise LowerError(f"{e.value}: değer olarak kullanılmak için tüm tipler bildirilmeli.")
                ftype = CANType(TypeKind.FUNCTION, signature=(sig.params, sig.ret))
                return Literal(ftype, e.value), ftype
            if e.value not in self.env and e.value in self.constants and self.name != TOPLEVEL:
                return self._expr(self.constants[e.value])
            if e.value not in self.env:
                raise LowerError(f"Tanımsız değişken: {e.value} (IR yalnızca yerel değişkenleri görür).")
            return self.env[e.value]
        if e.kind == "unary":
            return self.unary(e)
        if e.kind == "binary":
            return self.binary(e)
        if e.kind == "call":
            return self.call(e, allow_void=False)
        if e.kind == "lambda":
            return self.make_nested(e.value)
        if e.kind == "apply":
            value, ftype = self.expr(e.left)
            return self.apply_value(value, ftype, e.args, allow_void=False, label="işlev")
        if e.kind == "list":
            return self.list_literal(e)
        if e.kind == "map":
            return self.map_literal(e)
        if e.kind == "index":
            return self.index_expr(e)
        if e.kind == "field":
            container, ctype = self.expr(e.left)
            return self.temp("record_get", [container, Literal(TEXT, e.value)], _field_of(ctype, e.value))
        raise LowerError(f"IR'da desteklenmeyen ifade: {e.kind}")

    def list_literal(self, e, expected=None):
        if not e.args:
            raise LowerError("boş liste literali için tür bilgisi gerekli (IR'da desteklenmiyor).")
        values, element = [], None
        for item in e.args:
            value, ctype = self.expr_as(item, expected)
            if ctype not in _ELEMENT_TYPES and ctype.kind not in (TypeKind.ARRAY, TypeKind.STRUCT, TypeKind.MAP):
                raise LowerError("liste elemanları yalnızca tam sayı, ondalık, mantıksal, metin, liste veya kayıt olabilir.")
            if element is None:
                element = ctype
            elif ctype != element:
                raise LowerError("liste elemanlarının türleri aynı olmalı.")
            values.append(value)
        result = self.fresh("l")
        self.emit("list_make", values, result)
        return VarRef(result), CANType(TypeKind.ARRAY, element=element)

    def index_expr(self, e):
        container, ctype = self.expr(e.left)
        index, itype = self.expr(e.right)
        if ctype.kind is TypeKind.MAP:
            if itype != ctype.key:
                raise LowerError("anahtar türü sözlüğün anahtar türüyle uyuşmuyor.")
            return self.temp("map_get", [container, index], ctype.element)
        if ctype.kind not in (TypeKind.ARRAY, TypeKind.STRING):
            raise LowerError("indeksleme yalnızca liste ve metin üzerinde.")
        if itype != INT:
            raise LowerError("indeks tam sayı olmalı.")
        result = ctype.element if ctype.kind is TypeKind.ARRAY else TEXT
        return self.temp("list_get", [container, index], result)

    def literal(self, value):
        if isinstance(value, bool):
            return Literal(BOOL, value), BOOL
        if isinstance(value, int):
            return Literal(INT, value), INT
        if isinstance(value, float):
            return Literal(FLOAT, value), FLOAT
        if isinstance(value, str):
            return Literal(TEXT, value), TEXT
        raise LowerError("IR yalnızca tam sayı, ondalık, mantıksal ve metin sabitlerini destekler.")

    def narrow(self, pair):
        """After arithmetic on a fixed-width integer: trap when the result does not fit (decision 0021)."""
        value, ctype = pair
        if is_fixed(ctype):
            return self.temp("int_cast", [TypeOperand(ctype), value], ctype)
        return pair

    def unary(self, e):
        value, ctype = self.expr(e.left)
        try:
            expected = unary_type(e.value, ctype)
        except RuleError as ex:
            raise LowerError(str(ex))
        if e.value == "not":
            if ctype != BOOL:
                raise LowerError("'değil' yalnızca bool üzerinde.")
            return self.temp("not", [value], BOOL)
        if e.value == "-":
            if ctype.kind not in (TypeKind.INT, TypeKind.FLOAT):
                raise LowerError("Eksi işareti yalnızca sayılar üzerinde.")
            zero = Literal(ctype, 0 if ctype.kind is TypeKind.INT else 0.0)
            return self.narrow(self.temp("sub", [zero, value], ctype))
        raise LowerError(f"Desteklenmeyen tekli operatör: {e.value}")

    def short_circuit(self, e):
        left, lt = self.expr(e.left)
        if lt != BOOL:
            raise LowerError("ve/veya yalnızca bool üzerinde.")
        left = self.materialize(left, BOOL)
        pre = self.current
        rhs = CANBasicBlock(self.fresh("rhs"))
        join = CANBasicBlock(self.fresh("sc_join"))
        if e.value == "AND":
            self.emit("conditional_branch", [left, BlockRef(rhs.name), BlockRef(join.name)])
        else:
            self.emit("conditional_branch", [left, BlockRef(join.name), BlockRef(rhs.name)])
        self.switch(rhs)
        right, rt = self.expr(e.right)
        if rt != BOOL:
            raise LowerError("ve/veya yalnızca bool üzerinde.")
        right = self.materialize(right, BOOL)
        rhs_end = self.current
        self.emit("branch", [BlockRef(join.name)])
        self.switch(join)
        result = self.fresh("sc")
        join.instructions.append(CANInstruction(
            "phi",
            [TypeOperand(BOOL), left, BlockRef(pre.name), right, BlockRef(rhs_end.name)],
            result))
        return VarRef(result), BOOL

    def binary(self, e):
        op = e.value
        if op in ("AND", "OR") and _may_stop(e.right):
            return self.short_circuit(e)
        left, lt = self.expr(e.left)
        right, rt = self.expr(e.right)
        try:
            binary_type(op, lt, rt)  # the shared rules decide; emission below must agree
        except RuleError as ex:
            raise LowerError(str(ex))
        if op in ("AND", "OR"):
            if lt != BOOL or rt != BOOL:
                raise LowerError("ve/veya yalnızca bool üzerinde.")
            return self.temp("and" if op == "AND" else "or", [left, right], BOOL)
        if op == "+" and lt == TEXT and rt == TEXT:
            return self.temp("add", [left, right], TEXT)
        if op in _ARITH_OPS:
            if lt != rt or lt.kind not in (TypeKind.INT, TypeKind.FLOAT):
                raise LowerError(f"'{op}': operand türleri aynı sayısal tür olmalı (metin için yalnızca +).")
            return self.narrow(self.temp(_ARITH_OPS[op], [left, right], lt))
        if op == "/":
            if lt != FLOAT or rt != FLOAT:
                raise LowerError("'/' IR'da yalnızca ondalık sayılarda; tam sayılar için 'float' kullanın.")
            return self.temp("div", [left, right], FLOAT)
        if op in ("%", "//"):
            if lt != rt or lt.kind is not TypeKind.INT:
                raise LowerError(f"'{op}' yalnızca tam sayılarda.")
            return self.temp("mod" if op == "%" else "floordiv", [left, right], lt)
        if op in _EQ_OPS:
            if lt != rt:
                raise LowerError("Karşılaştırılan türler uyuşmuyor.")
            return self.temp(_EQ_OPS[op], [left, right], BOOL)
        if op in _CMP_OPS:
            if lt != rt or (lt.kind not in (TypeKind.INT, TypeKind.FLOAT) and lt != TEXT):
                raise LowerError("Sıralama yalnızca aynı sayısal veya metin türünde.")
            return self.temp(_CMP_OPS[op], [left, right], BOOL)
        raise LowerError(f"Desteklenmeyen operatör: {op}")

    def hardware_call(self, canonical, values, allow_void):
        """Raw memory, I/O ports and byte-level text helpers (decision 0034): one system call each."""
        spec = SYSCALLS[HARDWARE_FUNCS[canonical]]
        if spec.capability is not None:
            self.used_caps.add(spec.capability)
        if spec.result is None:
            if not allow_void:
                raise LowerError(f"{canonical} değer döndürmüyor; ifadede kullanılamaz.")
            self.emit("syscall", [SysRef(spec.name)] + values)
            return None, VOID
        name = self.fresh("sys")
        self.emit("syscall", [SysRef(spec.name)] + values, name)
        return VarRef(name), spec.result

    def builtin_emit(self, canonical, args, result):
        values = [v for v, _ in args]
        if canonical == "tür":  # the type is static, so the name folds to a constant
            kind = args[0][1]
            shown = (kind.name if kind.kind is TypeKind.STRUCT else
                     int_type_name(kind) if is_fixed(kind) else _TYPE_NAMES_OUT[kind.kind])
            return Literal(TEXT, shown), TEXT
        if canonical == SLICE:
            return self.temp("slice", [TypeOperand(result)] + values, result)
        if canonical in LIST_FUNCS:
            return self.temp(LIST_FUNCS[canonical], values, result)
        if canonical in MAP_FUNCS:
            return self.temp(MAP_FUNCS[canonical], values, result)
        if canonical in FIXED_INTS:
            return self.temp("int_cast", [TypeOperand(result), values[0]], result)
        if canonical in BIT_FUNCS:
            return self.temp(BIT_FUNCS[canonical], [TypeOperand(args[0][1])] + values, args[0][1])
        if canonical == "uzunluk":
            return self.temp("len", values, INT)
        if canonical == "istem":  # prompt (console.write), then one line (console.read)
            self.used_caps.update({"console.write", "console.read"})
            self.emit("syscall", [SysRef("console.prompt"), values[0]])
            line = self.fresh("sys")
            self.emit("syscall", [SysRef("console.read")], line)
            return VarRef(line), TEXT
        if canonical in ("tam_oku", "ondalık_oku"):  # read a line (console.read), then convert it
            self.used_caps.add("console.read")
            line = self.fresh("sys")
            self.emit("syscall", [SysRef("console.read")], line)
            if canonical == "tam_oku":
                return self.temp("to_int", [VarRef(line)], INT)
            return self.temp("to_float", [VarRef(line)], FLOAT)
        if canonical == "kırp":
            return self.temp("text_trim", values, TEXT)
        if canonical in ("başlar", "biter"):
            return self.temp("text_starts" if canonical == "başlar" else "text_ends", values, BOOL)
        if canonical == "içerir":
            return self.temp("text_contains", values, BOOL)
        if canonical in ("büyük_harf", "küçük_harf"):
            return self.temp("text_upper" if canonical == "büyük_harf" else "text_lower", values, TEXT)
        if canonical in ("metin_yap", "tam_sayı", "ondalık_sayı"):
            opcode = {"metin_yap": "to_text", "tam_sayı": "to_int", "ondalık_sayı": "to_float"}[canonical]
            return self.temp(opcode, values, result)
        syscall = {"dosya_var": "fs.exists", "dosya_oku": "fs.read", "dosya_yaz": "fs.write", "dizin_listele": "fs.list", "web_al": "net.get", "web_gonder": "net.post", "simdi": "time.now",
                   "satır_oku": "console.read"}[canonical]
        spec = SYSCALLS[syscall]
        if spec.capability is not None:
            self.used_caps.add(spec.capability)
        name = self.fresh("sys")
        self.emit("syscall", [SysRef(spec.name)] + values, name)
        return VarRef(name), spec.result

    def record_make(self, e):
        rtype = _RECORDS[e.value]
        if len(e.args) != len(rtype.fields):
            raise LowerError(f"{e.value}: {len(rtype.fields)} alan bekleniyor.")
        operands = [TypeOperand(rtype)]
        for arg, (fname, ftype) in zip(e.args, rtype.fields):
            value, ctype = self.expr_as(arg, ftype)
            if ctype != ftype:
                raise LowerError(f"{e.value}.{fname}: alan türü {ftype.kind.value}, verilen {ctype.kind.value}.")
            operands.append(value)
        return self.temp("record_make", operands, rtype)

    def call_value(self, e, allow_void: bool):
        value, ftype = self.env[e.value]
        return self.apply_value(value, ftype, e.args, allow_void, label=e.value)

    def apply_value(self, value, ftype, arg_exprs, allow_void: bool, label: str):
        if ftype.kind is not TypeKind.FUNCTION:
            raise LowerError(f"{label}: bu değer çağrılamaz.")
        params, ret = ftype.signature
        if len(arg_exprs) != len(params):
            raise LowerError(f"{label}: işlev {len(params)} argüman bekliyor.")
        operands = [value]
        for arg, expected in zip(arg_exprs, params):
            operand, ctype = self.expr_as(arg, expected)
            if ctype != expected:
                raise LowerError(f"{label}: argüman türü {ctype.kind.value}, beklenen {expected.kind.value}.")
            operands.append(operand)
        if ret.kind is TypeKind.VOID:
            if not allow_void:
                raise LowerError(f"{label} değer döndürmüyor; ifadede kullanılamaz.")
            self.emit("call_value", operands)
            return None, VOID
        name = self.fresh("r")
        self.emit("call_value", operands, name)
        return VarRef(name), ret

    def call(self, e, allow_void: bool):
        if e.value in RESULT_FUNCS:
            return self.result_call(e)
        if e.value in BUILTINS or e.value == SLICE:  # builtins win over user functions, as in the interpreter
            args = [self.expr(x) for x in e.args]
            try:
                result = builtin_type(e.value, [t for _, t in args])
            except RuleError as ex:
                raise LowerError(str(ex))
            canonical = SLICE if e.value == SLICE else BUILTINS[e.value].canonical
            if canonical in HARDWARE_FUNCS:
                return self.hardware_call(canonical, [v for v, _ in args], allow_void)
            return self.builtin_emit(canonical, args, result)
        if e.value in _RECORDS:
            return self.record_make(e)
        if e.value in self.env and self.env[e.value][1].kind is TypeKind.FUNCTION:
            return self.call_value(e, allow_void)
        if e.value not in self.sigs:
            raise LowerError(f"Tanımsız fonksiyon veya IR'da desteklenmeyen yerleşik: {e.value}")
        if self.visible is not None and e.value not in self.visible:
            raise LowerError(f"{e.value}: fonksiyon çağrıdan önce tanımlanmalı.")
        sig = self.sigs[e.value]
        if len(e.args) != len(sig.params):
            raise LowerError(f"{e.value}: {len(sig.params)} argüman bekleniyor.")
        operands = [FuncRef(e.value)]
        for arg, expected in zip(e.args, sig.params):
            value, ctype = self.expr_as(arg, expected)
            if ctype != expected:
                raise LowerError(f"{e.value}: argüman türü {ctype.kind.value}, beklenen {expected.kind.value}.")
            operands.append(value)
        if sig.ret.kind is TypeKind.VOID:
            if not allow_void:
                raise LowerError(f"{e.value} değer döndürmüyor; ifadede kullanılamaz.")
            self.emit("call", operands)
            return None, VOID
        name = self.fresh("r")
        self.emit("call", operands, name)
        return VarRef(name), sig.ret
