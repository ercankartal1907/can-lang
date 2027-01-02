"""CAN bytecode (0.3.0): a stack VM compiled from verified CAN IR.

Compilation assumes the module already passed validate_module.

- Every SSA value gets a local slot. Parameters take slots 0..n-1.
- A `phi` becomes moves on each incoming edge. The moves are staged on the
  operand stack (push all sources, then store in reverse), so phis that swap
  values are correct.
- A conditional branch whose targets need phi moves goes through edge stubs, so
  each edge can carry its own moves.
- Arithmetic, overflow and division rules are shared with the IR evaluator
  (can.ir.eval), so the two engines cannot drift apart silently.

This VM runs only the lowered subset. The interpreter is still the default engine.
There is no binary bytecode format yet; compile_module produces in-memory tuples.
"""
from __future__ import annotations

import operator
from dataclasses import dataclass, field

from .errors import CANError
from .ir.core import (
    BIT_OPS, TERMINATORS, BlockRef, CANFunction, CANModule, FuncRef, Literal, TypeOperand, VarRef,
)
from .ir.core import IRRuntimeError
from .ir.eval import (_list_grow, Closure, MAX_COLLECTION_ITEMS, MAX_DEPTH, MAX_STEPS, _arith, _check_value, _index, _list_set, _slice,
                      _MAP_OPS, bit_op, convert, int_cast, make_err, make_map, make_ok, make_record, record_get, record_set, result_error, result_is_ok,
                      result_value, try_convert)
from .ir.host import Host
from .ir.syscalls import SYSCALLS
from .ir.validate import validate_module
from .pycode import Program


class BytecodeError(CANError):
    """Raised when bytecode is compiled from something it cannot represent."""


_CMP = {"contains": lambda a, b: b in a, "starts": lambda a, b: a.startswith(b), "ends": lambda a, b: a.endswith(b), "eq": operator.eq, "ne": operator.ne, "lt": operator.lt,
        "le": operator.le, "gt": operator.gt, "ge": operator.ge}
_ARITH_OPS = frozenset({"add", "sub", "mul", "div", "mod", "floordiv"})


@dataclass
class CompiledFunction:
    name: str
    params: list  # list of (name, CANType)
    nslots: int
    code: list = field(default_factory=list)
    returns_value: bool = False


@dataclass
class CompiledModule:
    functions: list
    index: dict
    constants: dict
    program: object = field(default=None, compare=False, repr=False)   # the fast path (`pycode.py`); only for verified IR


def compile_module(module: CANModule) -> CompiledModule:
    validate_module(module)
    index = {fn.name: i for i, fn in enumerate(module.functions)}
    constants = {name: lit.value for name, lit in module.constants.items()}
    compilers = [_Compiler(fn, module, index, constants) for fn in module.functions]
    compiled = [c.compile() for c in compilers]
    return CompiledModule(compiled, index, constants, Program(module, index, {c.fn.name: c.costs for c in compilers}))


class _Compiler:
    def __init__(self, fn: CANFunction, module: CANModule, index: dict, constants: dict):
        self.fn = fn
        self.module = module
        self.index = index
        self.constants = constants
        self.slots: dict[str, int] = {}
        self.code: list = []
        self.labels: dict[str, int] = {}
        self.blocks = {b.name: b for b in fn.blocks}
        self.costs: dict[str, list] = {}                         # block -> bytecode instructions per IR instruction

    def compile(self) -> CompiledFunction:
        for pname, _ in self.fn.parameters:
            self.slots[pname] = len(self.slots)
        for block in self.fn.blocks:
            for ins in block.instructions:
                if ins.result is not None:
                    self.slots[ins.result] = len(self.slots)

        for block in self.fn.blocks:
            self.labels[block.name] = len(self.code)
            costs = self.costs[block.name] = []
            for ins in block.instructions:
                costs.append(-len(self.code))
                if costs[1:]: costs[-2] += len(self.code)
                if ins.opcode == "phi":
                    continue
                if ins.opcode in TERMINATORS:
                    self.terminator(block.name, ins)
                else:
                    self.instruction(ins)

        self.patch()
        return CompiledFunction(
            name=self.fn.name,
            params=list(self.fn.parameters),
            nslots=len(self.slots),
            code=self.code,
            returns_value=self.fn.return_type.kind.value != "void",
        )

    # ---- emission -------------------------------------------------------

    def push(self, operand) -> None:
        if isinstance(operand, Literal):
            self.code.append(("PUSH", operand.value))
        elif isinstance(operand, VarRef):
            if operand.name in self.slots:
                self.code.append(("LOAD", self.slots[operand.name]))
            elif operand.name in self.constants:
                self.code.append(("PUSH", self.constants[operand.name]))
            else:
                raise BytecodeError(f"Çözülemeyen değer: {operand.name}")
        else:
            raise BytecodeError(f"Değer olarak kullanılamayan operand: {operand!r}")

    def store(self, name: str) -> None:
        self.code.append(("STORE", self.slots[name]))

    def instruction(self, ins) -> None:
        op, ops = ins.opcode, ins.operands
        if op == "const":
            self.code.append(("PUSH", ops[0].value))
        elif op in _ARITH_OPS:
            self.push(ops[0]); self.push(ops[1])
            self.code.append(("ARITH", op))
        elif op in ("text_contains", "text_starts", "text_ends"):
            self.push(ops[0]); self.push(ops[1])
            self.code.append(("CMP", {"text_contains": "contains", "text_starts": "starts", "text_ends": "ends"}[op]))
        elif op in _CMP:
            self.push(ops[0]); self.push(ops[1])
            self.code.append(("CMP", op))
        elif op in ("and", "or"):
            self.push(ops[0]); self.push(ops[1])
            self.code.append(("AND" if op == "and" else "OR",))
        elif op == "not":
            self.push(ops[0])
            self.code.append(("NOT",))
        elif op in ("result_ok", "result_err"):
            self.push(ops[1])
            self.code.append(("MKOK",) if op == "result_ok" else ("MKERR",))
        elif op in ("result_is_ok", "result_value", "result_error"):
            self.push(ops[0])
            self.code.append(({"result_is_ok": "ISOK", "result_value": "RVAL", "result_error": "RERR"}[op],))
        elif op in ("try_int", "try_float"):
            self.push(ops[0])
            self.code.append(("TRY", op))
        elif op == "map_make":
            for value in ops[1:]:
                self.push(value)
            self.code.append(("MKMAP", ops[0].type, len(ops) - 1))
        elif op in _MAP_CODES:
            for value in ops:
                self.push(value)
            self.code.append((_MAP_CODES[op],))
        elif op == "int_cast":
            self.push(ops[1])
            self.code.append(("ICAST", ops[0].type))
        elif op in BIT_OPS:
            for value in ops[1:]:
                self.push(value)
            self.code.append(("BIT", op, ops[0].type))
        elif op == "record_make":
            for value in ops[1:]:
                self.push(value)
            self.code.append(("MKREC", ops[0].type, len(ops) - 1))
        elif op == "record_get":
            self.push(ops[0])
            self.code.append(("RGET", ops[1].value))
        elif op == "record_set":
            self.push(ops[0]); self.push(ops[2])
            self.code.append(("RSET", ops[1].value))
        elif op == "list_make":
            for value in ops:
                self.push(value)
            self.code.append(("LIST", len(ops)))
        elif op in ("list_fill", "list_append"):
            self.push(ops[0]); self.push(ops[1])
            self.code.append(("LGROW", op))
        elif op == "slice":
            for value in ops[1:]:
                self.push(value)
            self.code.append(("SLICE",))
        elif op == "list_get":
            self.push(ops[0]); self.push(ops[1])
            self.code.append(("GET",))
        elif op == "list_set":
            for value in ops:
                self.push(value)
            self.code.append(("LSET",))
        elif op == "len":
            self.push(ops[0])
            self.code.append(("LEN",))
        elif op in ("to_text", "to_int", "to_float", "text_upper", "text_lower", "text_trim"):
            self.push(ops[0])
            self.code.append(("CONV", op))
        elif op == "syscall":
            for arg in ops[1:]:
                self.push(arg)
            self.code.append(("SYS", ops[0].name, len(ops) - 1))
        elif op == "call":
            for arg in ops[1:]:
                self.push(arg)
            self.code.append(("CALL", self.index[ops[0].name], len(ops) - 1))
        elif op == "make_closure":
            for operand in ops:
                self.push(operand)
            self.code.append(("MKCL", len(ops) - 1))
        elif op == "call_value":
            self.push(ops[0])  # the function's name, as a value
            for arg in ops[1:]:
                self.push(arg)
            self.code.append(("CALLV", len(ops) - 1))
        else:
            raise BytecodeError(f"Derlenemeyen opcode: {op}")
        if ins.result is not None:
            self.store(ins.result)

    def edge(self, source: str, target: str) -> None:
        """Emit the phi moves for the edge source -> target."""
        phis = [i for i in self.blocks[target].instructions if i.opcode == "phi"]
        if not phis:
            return
        for phi in phis:
            pairs = phi.operands[1:]
            chosen = next(pairs[i] for i in range(0, len(pairs), 2) if pairs[i + 1].name == source)
            self.push(chosen)
        for phi in reversed(phis):
            self.store(phi.result)

    def terminator(self, block_name: str, ins) -> None:
        if ins.opcode == "branch":
            target = ins.operands[0].name
            self.edge(block_name, target)
            self.code.append(("JMP", target))
        elif ins.opcode == "conditional_branch":
            cond = ins.operands[0]
            on_true, on_false = ins.operands[1].name, ins.operands[2].name
            stub = f"{block_name}.edge_true"
            self.push(cond)
            self.code.append(("JMPIF", stub))
            self.edge(block_name, on_false)
            self.code.append(("JMP", on_false))
            self.labels[stub] = len(self.code)
            self.edge(block_name, on_true)
            self.code.append(("JMP", on_true))
        else:  # return
            if ins.operands:
                self.push(ins.operands[0])
                self.code.append(("RET", True))
            else:
                self.code.append(("RET", False))

    def patch(self) -> None:
        for i, ins in enumerate(self.code):
            if ins[0] == "JMP":
                self.code[i] = ("JMP", self.labels[ins[1]])
            elif ins[0] == "JMPIF":
                self.code[i] = ("JMPIF", self.labels[ins[1]])


_MAP_CODES = {"map_get": "MGET", "map_set": "MSET", "map_has": "MHAS", "map_keys": "MKEYS",
              "map_values": "MVALS", "map_remove": "MDEL"}
_MAP_VM = {"MGET": (_MAP_OPS["map_get"], 2), "MSET": (_MAP_OPS["map_set"], 3), "MHAS": (_MAP_OPS["map_has"], 2),
           "MKEYS": (_MAP_OPS["map_keys"], 1), "MVALS": (_MAP_OPS["map_values"], 1),
           "MDEL": (_MAP_OPS["map_remove"], 2)}


class VM:
    """Runs CompiledModule functions. Same budgets and traps as the IR evaluator."""

    def __init__(self, compiled: CompiledModule, granted=frozenset(), output=None, sandbox=None, reader=None,
                 prompt_sink=None, machine=None, max_steps=None, fast=True):
        self.max_steps = MAX_STEPS if max_steps is None else max_steps  # tests of kernel code need more than the default
        self.compiled = compiled
        self.program = compiled.program if fast else None        # None: every function runs in the bytecode loop
        self.steps = 0
        self.host = Host(granted, output, sandbox, reader, prompt_sink, machine)
        self.granted = self.host.granted
        self.printed = self.host.printed

    def call(self, name: str, args: list):
        if name not in self.compiled.index:
            raise IRRuntimeError(f"Tanımsız fonksiyon: {name}")
        self.steps = 0
        k, args = self.compiled.index[name], list(args)
        if self.program is None: return self._run(k, args, 0)
        self._check_arguments(self.compiled.functions[k], args)
        return self.program.call(self, k, args, 0)

    def _check_arguments(self, fn, args):
        if len(args) != len(fn.params):
            raise IRRuntimeError(f"{fn.name}: {len(fn.params)} argüman bekleniyor.")
        for (pname, ptype), value in zip(fn.params, args):
            _check_value(value, ptype, f"{fn.name}/{pname}")

    def _call(self, k, args, depth):
        return self._run(k, args, depth) if self.program is None else self.program.call(self, k, args, depth)

    def _run(self, fidx: int, args: list, depth: int):
        if depth > MAX_DEPTH:
            raise IRRuntimeError("Çağrı derinliği sınırı aşıldı.")
        fn = self.compiled.functions[fidx]
        self._check_arguments(fn, args)
        slots = [None] * fn.nslots
        slots[:len(args)] = args
        stack: list = []
        code = fn.code
        pc = 0
        while True:
            self.steps += 1
            if self.steps > self.max_steps:
                raise IRRuntimeError("İşlem bütçesi aşıldı.")
            ins = code[pc]
            pc += 1
            op = ins[0]
            if op == "PUSH":
                stack.append(ins[1])
            elif op == "LOAD":
                stack.append(slots[ins[1]])
            elif op == "STORE":
                slots[ins[1]] = stack.pop()
            elif op == "ARITH":
                b = stack.pop(); a = stack.pop()
                stack.append(_arith(ins[1], a, b))
            elif op == "CMP":
                b = stack.pop(); a = stack.pop()
                stack.append(_CMP[ins[1]](a, b))
            elif op == "NOT":
                stack.append(not stack.pop())
            elif op == "AND":
                b = stack.pop(); a = stack.pop()
                stack.append(a and b)
            elif op == "OR":
                b = stack.pop(); a = stack.pop()
                stack.append(a or b)
            elif op == "CALL":
                fidx_callee, nargs = ins[1], ins[2]
                call_args = stack[len(stack) - nargs:] if nargs else []
                if nargs:
                    del stack[len(stack) - nargs:]
                result = self._call(fidx_callee, call_args, depth + 1)
                if self.compiled.functions[fidx_callee].returns_value:
                    stack.append(result)
            elif op == "MKOK":
                stack.append(make_ok(stack.pop()))
            elif op == "MKERR":
                stack.append(make_err(stack.pop()))
            elif op == "ISOK":
                stack.append(result_is_ok(stack.pop()))
            elif op == "RVAL":
                stack.append(result_value(stack.pop()))
            elif op == "RERR":
                stack.append(result_error(stack.pop()))
            elif op == "TRY":
                stack.append(try_convert(ins[1], stack.pop()))
            elif op == "MKMAP":
                n = ins[2]
                flat = stack[len(stack) - n:] if n else []
                if n:
                    del stack[len(stack) - n:]
                stack.append(make_map(flat))
            elif op in _MAP_VM:
                fn, arity = _MAP_VM[op]
                args = stack[len(stack) - arity:]
                del stack[len(stack) - arity:]
                stack.append(fn(*args))
            elif op == "ICAST":
                stack.append(int_cast(stack.pop(), ins[1]))
            elif op == "BIT":
                if BIT_OPS[ins[1]] == 2:
                    right = stack.pop(); left = stack.pop()
                    stack.append(bit_op(ins[1], ins[2], left, right))
                else:
                    stack.append(bit_op(ins[1], ins[2], stack.pop()))
            elif op == "MKREC":
                n = ins[2]
                values = stack[len(stack) - n:] if n else []
                if n:
                    del stack[len(stack) - n:]
                stack.append(make_record(ins[1], values))
            elif op == "RGET":
                stack.append(record_get(stack.pop(), ins[1]))
            elif op == "RSET":
                value = stack.pop(); record = stack.pop()
                stack.append(record_set(record, ins[1], value))
            elif op == "LIST":
                n = ins[1]
                if n > MAX_COLLECTION_ITEMS:
                    raise IRRuntimeError("Liste eleman sayısı sınırı aşıldı.")
                items = stack[-n:]
                del stack[-n:]
                stack.append(list(items))
            elif op == "LGROW":
                second = stack.pop(); first = stack.pop()
                stack.append(_list_grow(ins[1], first, second))
            elif op == "SLICE":
                stop = stack.pop(); start = stack.pop(); container = stack.pop()
                stack.append(_slice(container, start, stop))
            elif op == "GET":
                index = stack.pop(); container = stack.pop()
                stack.append(_index(container, index))
            elif op == "LSET":
                value = stack.pop(); index = stack.pop(); container = stack.pop()
                stack.append(_list_set(container, index, value))
            elif op == "LEN":
                stack.append(len(stack.pop()))
            elif op == "CONV":
                stack.append(convert(ins[1], stack.pop()))
            elif op == "SYS":
                spec = SYSCALLS[ins[1]]
                nargs = ins[2]
                args = stack[len(stack) - nargs:] if nargs else []
                if nargs:
                    del stack[len(stack) - nargs:]
                result = self.host.invoke(spec, args)
                if spec.result is not None:
                    stack.append(result)
            elif op == "MKCL":
                nargs = ins[1]
                captured = tuple(stack[len(stack) - nargs:]) if nargs else ()
                if nargs:
                    del stack[len(stack) - nargs:]
                target = stack.pop()
                stack.append(Closure(target, captured))
            elif op == "CALLV":
                nargs = ins[1]
                base = len(stack) - nargs - 1
                name = stack[base]
                call_args = stack[base + 1:]
                del stack[base:]
                if isinstance(name, Closure):
                    call_args = list(name.captured) + call_args
                    name = name.name
                if not isinstance(name, str) or name not in self.compiled.index:
                    raise IRRuntimeError(f"Tanımsız işlev değeri: {name!r}")
                callee = self.compiled.index[name]
                result = self._call(callee, call_args, depth + 1)
                if self.compiled.functions[callee].returns_value:
                    stack.append(result)
            elif op == "JMP":
                pc = ins[1]
            elif op == "JMPIF":
                if stack.pop():
                    pc = ins[1]
            elif op == "RET":
                return stack.pop() if ins[1] else None
            else:
                raise IRRuntimeError(f"Bilinmeyen bytecode: {op}")


def disassemble(compiled: CompiledModule) -> str:
    lines = []
    for fn in compiled.functions:
        params = ", ".join(name for name, _ in fn.params)
        lines.append(f"fn {fn.name}({params}) slots={fn.nslots}")
        for i, ins in enumerate(fn.code):
            lines.append(f"  {i:4d}  {' '.join(str(x) for x in ins)}")
    return "\n".join(lines)
