"""Empty lists of a known type, and `slice` for the back ends that have no such operation (2.18.18, decision 0143).

`slice(type, container, start, stop)` is one operation in the evaluator and the VM. WebAssembly and x86 get a helper function per
container type instead: `expand_slices` rewrites each `slice` as a call of a loop that copies one element at a time."""
from __future__ import annotations

from .core import (BlockRef, CANBasicBlock, CANFunction, CANInstruction, CANModule, CANType, FuncRef, Literal, TypeKind, TypeOperand,
                   VarRef)

_INT, _TEXT = CANType(TypeKind.INT, "", 64, True), CANType(TypeKind.STRING)
_PLAIN = {TypeKind.INT: 0, TypeKind.FLOAT: 0.0, TypeKind.BOOL: False, TypeKind.STRING: ""}


def default(ctype, emit):
    """An operand holding some value of `ctype`. `emit(opcode, operands)` adds an instruction and returns its result."""
    if ctype.kind in _PLAIN: return Literal(ctype, _PLAIN[ctype.kind])
    if ctype.kind is TypeKind.ARRAY: return emit("list_fill", [Literal(_INT, 0), default(ctype.element, emit)])
    if ctype.kind is TypeKind.MAP: return emit("map_make", [TypeOperand(ctype)])
    if ctype.kind is TypeKind.STRUCT: return emit("record_make", [TypeOperand(ctype)] + [default(t, emit) for _, t in ctype.fields])
    return None                                                   # a result or a function has no neutral value


def _helper(name, ctype):
    count = [0]
    blocks = {n: CANBasicBlock(n) for n in ("entry", "bad_start", "check_stop", "bad_stop", "sized", "short", "ready", "head", "body", "exit")}

    def add(block, opcode, *operands):
        count[0] += 1
        blocks[block].instructions.append(CANInstruction(opcode, list(operands), f"t{count[0]}"))
        return VarRef(f"t{count[0]}")

    def end(block, opcode, *operands): blocks[block].instructions.append(CANInstruction(opcode, list(operands)))
    s, a, b, zero, B = VarRef("s"), VarRef("a"), VarRef("b"), Literal(_INT, 0), BlockRef
    empty = Literal(_TEXT, "") if ctype.kind is TypeKind.STRING else default(ctype, lambda op, o: add("entry", op, *o))
    if isinstance(empty, Literal): empty = add("entry", "const", empty)
    end("entry", "conditional_branch", add("entry", "lt", a, zero), B("bad_start"), B("check_stop"))
    add("bad_start", "list_get", s, a); end("bad_start", "branch", B("check_stop"))          # a negative index: the usual index trap
    end("check_stop", "conditional_branch", add("check_stop", "lt", b, zero), B("bad_stop"), B("sized"))
    add("bad_stop", "list_get", s, b); end("bad_stop", "branch", B("sized"))
    size = add("sized", "len", s)
    end("sized", "conditional_branch", add("sized", "lt", b, size), B("short"), B("ready"))
    end("short", "branch", B("ready"))
    stop = add("ready", "phi", TypeOperand(_INT), size, B("sized"), b, B("short")); end("ready", "branch", B("head"))
    i, r = VarRef("i"), VarRef("r")
    more = add("head", "lt", i, stop); end("head", "conditional_branch", more, B("body"), B("exit"))
    item = add("body", "list_get", s, i)
    grown = add("body", "add" if ctype.kind is TypeKind.STRING else "list_append", r, item)
    after = add("body", "add", i, Literal(_INT, 1)); end("body", "branch", B("head"))
    end("exit", "return", r)
    blocks["head"].instructions[:0] = [CANInstruction("phi", [TypeOperand(_INT), a, B("ready"), after, B("body")], "i"),
                                       CANInstruction("phi", [TypeOperand(ctype), empty, B("ready"), grown, B("body")], "r")]
    return CANFunction(name, [("s", ctype), ("a", _INT), ("b", _INT)], ctype, list(blocks.values()))


def expand_slices(module: CANModule) -> CANModule:
    """`module` without `slice`; the same object when it has none."""
    if not any(i.opcode == "slice" for f in module.functions for b in f.blocks for i in b.instructions): return module
    helpers, functions = {}, []
    for f in module.functions:
        blocks = []
        for b in f.blocks:
            code = []
            for i in b.instructions:
                if i.opcode == "slice":
                    ctype = i.operands[0].type
                    if ctype not in helpers: helpers[ctype] = _helper(f"__dilim_{len(helpers)}__", ctype)
                    i = CANInstruction("call", [FuncRef(helpers[ctype].name)] + list(i.operands[1:]), i.result, dict(i.metadata))
                code.append(i)
            blocks.append(CANBasicBlock(b.name, code))
        functions.append(CANFunction(f.name, f.parameters, f.return_type, blocks, f.metadata))
    return CANModule(module.name, module.ir_version, functions + list(helpers.values()), module.constants, module.capabilities, module.metadata)
