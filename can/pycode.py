"""Verified CAN IR -> Python functions (2.18.17, decision 0142): the fast path of the VM.

The bytecode loop in `bytecode.py` reads every PUSH, LOAD and CMP one by one; here one IR function becomes one Python
function with the same results, the same traps and the same step count, which runs about ten times as fast. A function is
translated when it is first called.

- Control flow: programs come from `if`, loops, `kır`, `devam` and `döndür`, so the block graph turns back into `if` and
  `while True` (dominators give the join of an `if`). A function whose graph does not fit (`Unstructured`), or that Python
  refuses to compile, stays with the bytecode loop; both kinds call each other freely.
- Steps: the budget counts bytecode instructions. The counts per IR instruction come from the bytecode compiler, are summed
  along a path and checked at every loop turn, call, system call and return. The total is exact; when a trap and the end of
  the budget fall between two checks, the trap wins.
- No text of the program becomes code: names are slot numbers, values are written with `repr`.
"""
from __future__ import annotations

import math

from .ir.core import (BIT_OPS, BlockRef, CANType, IRRuntimeError, Literal, TypeKind, VarRef)
from .ir.eval import (INT_MAX, INT_MIN, MAX_COLLECTION_ITEMS, MAX_DEPTH, MAX_STRING_CHARS, Closure, _arith, _check_value,
                      _list_grow, _list_set, _slice, bit_op, convert, int_cast, make_err, make_map, make_ok, make_record, map_get,
                      map_remove, map_set, record_get, record_set, result_error, result_is_ok, result_value, try_convert)
from .ir.syscalls import SYSCALLS

_INT, _BOOL, _TEXT, _FLOAT = (CANType(TypeKind.INT, bits=64, signed=True), CANType(TypeKind.BOOL), CANType(TypeKind.STRING),
                              CANType(TypeKind.FLOAT))
_CMP = {"eq": "==", "ne": "!=", "lt": "<", "le": "<=", "gt": ">", "ge": ">="}
_SIGN = {"add": "+", "sub": "-", "mul": "*", "div": "/", "mod": "%", "floordiv": "//"}
_LONG_TEXT = {"console.read", "fs.read", "net.get", "net.post"}      # results that may be longer than a CAN text can grow
_MAX_INDENT, _MAX_LOOPS, _SMALL = 60, 15, 12
PURE, TRAP = 0, 1
# Written with a check in front, or (`and`, `or`) with a side Python may skip: a trap in an operand has to happen before that.
_OPERANDS_FIRST = {"and", "or", "div", "mod", "floordiv", "list_append", "list_make", "call", "call_value", "syscall"}


class Unstructured(Exception):
    """This function stays with the bytecode loop."""


def _raiser(message):
    def stop(*_): raise IRRuntimeError(message)
    return stop


def _bad_index(index): raise IRRuntimeError(f"Liste indeksi sınır dışı: {index}")


_NAMES = {"arith": _arith, "bit_op": bit_op, "convert": convert, "int_cast": int_cast, "make_err": make_err, "make_map": make_map,
          "make_ok": make_ok, "make_record": make_record, "map_get": map_get, "map_remove": map_remove, "map_set": map_set,
          "record_get": record_get, "record_set": record_set, "result_error": result_error, "result_is_ok": result_is_ok,
          "result_value": result_value, "try_convert": try_convert, "list_grow": _list_grow, "cut": _slice, "list_set": _list_set,
          "Closure": Closure, "bad_index": _bad_index, "check_value": _check_value,
          "over": _raiser("Tam sayı taşması (64 bit)."), "zero": _raiser("Sıfıra bölme."),
          "endless": _raiser("Sonlu olmayan ondalık sonuç."), "budget": _raiser("İşlem bütçesi aşıldı."),
          "too_deep": _raiser("Çağrı derinliği sınırı aşıldı."), "too_long": _raiser("Metin birleştirme sınırı aşıldı."),
          "full": _raiser("Liste eleman sayısı sınırı aşıldı.")}


class Program:
    """The Python functions of one compiled module: `functions[k](vm, depth, *arguments)`."""

    def __init__(self, module, index, costs):
        self.module, self.index, self.costs = module, index, costs
        self.source_lines: dict = {}                                # function number -> the CAN line behind each Python line
        self.names = dict(_NAMES)
        self.names["call_value"] = self.call_value
        self.long_text = any(i.opcode == "syscall" and i.operands[0].name in _LONG_TEXT
                             for f in module.functions for b in f.blocks for i in b.instructions)
        for k in range(len(module.functions)): self.names[f"f{k}"] = self.first_call(k)

    def first_call(self, k):
        def translate(*args):
            self.names[f"f{k}"] = self.function(k)
            return self.names[f"f{k}"](*args)
        return translate

    def function(self, k):
        try:
            function = _Function(self, k)
            source, self.source_lines[k] = function.source(), function.at
            exec(compile(source, f"<can f{k}>", "exec"), self.names)
            return self.names[f"f{k}"]
        except (Unstructured, SyntaxError, RecursionError, MemoryError):
            return lambda vm, depth, *args: vm._run(k, list(args), depth)

    def call(self, vm, k, args, depth):
        if depth: return self.names[f"f{k}"](vm, depth, *args)
        try: return self.names[f"f{k}"](vm, depth, *args)
        except IRRuntimeError as exc:
            exc.where = self.where(exc.__traceback__)
            raise

    def where(self, trace):
        """(line in the main file, name of the library function that stopped or None) for a trap; None when it is not known."""
        line = library = None
        while trace is not None:
            name = trace.tb_frame.f_code.co_filename
            if name.startswith("<can f"):
                k = int(name[6:-1]); fn, at = self.module.functions[k], self.source_lines.get(k, ())
                if getattr(fn, "origin", None): library = fn.name
                elif 0 < trace.tb_lineno <= len(at) and at[trace.tb_lineno - 1]: line, library = at[trace.tb_lineno - 1], None
            trace = trace.tb_next
        return (line, library) if line else None

    def call_value(self, vm, depth, name, args):
        if isinstance(name, Closure): name, args = name.name, list(name.captured) + args
        if not isinstance(name, str) or name not in self.index: raise IRRuntimeError(f"Tanımsız işlev değeri: {name!r}")
        fn = self.module.functions[self.index[name]]
        if len(args) != len(fn.parameters): raise IRRuntimeError(f"{fn.name}: {len(fn.parameters)} argüman bekleniyor.")
        return self.names[f"f{self.index[name]}"](vm, depth, *args)


class _Function:
    def __init__(self, program, k):
        self.program, self.k, self.fn = program, k, program.module.functions[k]
        self.costs = program.costs[self.fn.name]
        self.blocks = {b.name: b for b in self.fn.blocks}
        self.lines: list[str] = []
        self.at, self.line = [], 0                                  # the CAN line of every written line
        self.slot = {name: i for i, (name, _) in enumerate(self.fn.parameters)}
        self.types = dict(self.fn.parameters)
        for b in self.fn.blocks:
            for ins in b.instructions:
                if ins.result is not None: self.slot[ins.result] = len(self.slot)
        self.graph()
        for name in self.order:                                   # reverse postorder: every operand is typed before its use, phis carry theirs
            for ins in self.blocks[name].instructions:
                if ins.opcode == "phi": self.types[ins.result] = ins.operands[0].type
        for name in self.order:
            for ins in self.blocks[name].instructions:
                if ins.result is not None and ins.opcode != "phi": self.types[ins.result] = self.result_type(ins)
        self.uses: dict = {}
        for name in self.order:
            for ins in self.blocks[name].instructions:
                if ins.opcode == "phi":
                    pairs = ins.operands[1:]
                    for i in range(0, len(pairs), 2):
                        if isinstance(pairs[i], VarRef): self.uses.setdefault(pairs[i].name, []).append(pairs[i + 1].name)
                else:
                    for o in ins.operands:
                        if isinstance(o, VarRef): self.uses.setdefault(o.name, []).append(name)

        self.builders = self.private_builders()

    def private_builders(self):
        """Only a fresh, unshared accumulator in a straight-line loop can grow in place.

        The entry value and the append result must each feed exactly one phi.
        The loop cannot read or retain the old list anywhere else. Once the
        loop exits the list is an ordinary immutable CAN value again.
        """
        private = set()
        entry = self.order[0]
        if len(self.next[entry]) != 1 or self.before[entry]:
            return private
        head = self.next[entry][0]
        if len(self.next[head]) != 2 or len(self.before[head]) != 2:
            return private
        fresh = {i.result for i in self.blocks[entry].instructions
                 if i.opcode in ("list_fill", "list_make") and self.uses.get(i.result) == [entry]}
        for body in self.next[head]:
            if self.before[body] != [head] or self.next[body] != [head]:
                continue
            ops = self.blocks[body].instructions
            if ops[-1].opcode != "branch":
                continue
            pushes = {i.result: i.operands[0] for i in ops if i.opcode == "list_append"
                      and self.uses.get(i.result) == [body]}
            for phi in self.blocks[head].instructions:
                if phi.opcode != "phi":
                    break
                args = phi.operands[1:]
                incoming = {b.name: v.name for v, b in zip(args[::2], args[1::2]) if isinstance(v, VarRef)}
                if incoming.get(entry) not in fresh:
                    continue
                result = incoming.get(body)
                source = pushes.get(result)
                if not isinstance(source, VarRef) or source.name != phi.result:
                    continue
                uses = self.uses[phi.result]
                if head not in uses and uses.count(body) == 1:
                    private.add(result)
        return private

    # -- the block graph
    def graph(self):
        entry = self.fn.blocks[0].name
        self.next = {}
        for b in self.fn.blocks:
            last = b.instructions[-1]
            self.next[b.name] = list(dict.fromkeys(o.name for o in last.operands if isinstance(o, BlockRef)))
        seen, post, stack = {entry}, [], [(entry, iter(self.next[entry]))]
        while stack:
            name, rest = stack[-1]
            child = next((c for c in rest if c not in seen), None)
            if child is None: post.append(name); stack.pop()
            else: seen.add(child); stack.append((child, iter(self.next[child])))
        self.order = post[::-1]
        rank = {n: i for i, n in enumerate(self.order)}
        self.before = {n: [] for n in self.order}
        for n in self.order:
            for c in self.next[n]: self.before[c].append(n)
        parent = {entry: entry}
        changed = True
        while changed:
            changed = False
            for n in self.order[1:]:
                best = None
                for p in self.before[n]:
                    if p not in parent: continue
                    if best is None: best = p; continue
                    a = p
                    while a != best:
                        while rank[a] > rank[best]: a = parent[a]
                        while rank[best] > rank[a]: best = parent[best]
                if parent.get(n) != best: parent[n], changed = best, True
        self.parent, self.rank, self.entry = parent, rank, entry
        self.loops = {}                                            # header -> blocks that can come back to it
        for n in self.order:
            for c in self.next[n]:
                if rank[c] <= rank[n]:
                    if not self.dominates(c, n): raise Unstructured
                    body, todo = self.loops.setdefault(c, {c}), [n]
                    while todo:
                        x = todo.pop()
                        if x not in body: body.add(x); todo += self.before[x]
        self.joins = {n: [] for n in self.order}
        for n in self.order[1:]:
            if sum(1 for p in self.before[n] if rank[p] < rank[n]) > 1: self.joins[parent[n]].append(n)

    def dominates(self, a, b):
        while self.rank[b] > self.rank[a]: b = self.parent[b]
        return a == b

    def small(self, name):
        """Cheap to repeat at every jump to it instead of making it a join."""
        code = self.blocks[name].instructions
        return name not in self.loops and code[-1].opcode in ("branch", "return") and len(code) <= _SMALL

    def after_loop(self, header):
        body = self.loops[header]
        own = [n for n in self.next[header] if n not in body]
        if own: return own[0]
        targets = {c for n in body for c in self.next[n] if c not in body}
        if len(targets) == 1: return targets.pop()
        return next((n for n in self.order if n not in body and len(self.before[n]) > 1 and self.dominates(header, n)), None)

    # -- types, only as far as the code differs by them
    def type_of(self, o):
        if isinstance(o, Literal): return o.type
        if isinstance(o, VarRef):
            if o.name in self.types: return self.types[o.name]
            if o.name in self.program.module.constants: return self.program.module.constants[o.name].type
        return None

    def kind(self, o):
        t = self.type_of(o)
        return t.kind if t is not None else None

    def result_type(self, ins):
        op, o = ins.opcode, ins.operands
        if op in ("const", "slice", "map_make", "record_make", "int_cast", "result_ok", "result_err") or op in BIT_OPS: return o[0].type
        if op in _SIGN or op in ("list_append", "list_set", "map_set", "map_remove", "record_set"): return self.type_of(o[0])
        if op in ("len", "to_int"): return _INT
        if op in ("to_text", "text_upper", "text_lower", "text_trim", "result_error"): return _TEXT
        if op == "to_float": return _FLOAT
        if op == "call": return self.program.module.functions[self.program.index[o[0].name]].return_type
        if op == "syscall": return SYSCALLS[o[0].name].result
        if op == "list_make": return CANType(TypeKind.ARRAY, element=self.type_of(o[0]))
        if op == "list_fill": return CANType(TypeKind.ARRAY, element=self.type_of(o[1]))
        if op in ("list_get", "map_get", "result_value"):
            t = self.type_of(o[0])
            return _TEXT if t is not None and t.kind is TypeKind.STRING else t.element if t is not None else None
        if op == "record_get":
            t = self.type_of(o[0])
            return dict(t.fields).get(o[1].value) if t is not None else None
        if op in _CMP or op in ("and", "or", "not", "text_contains", "text_starts", "text_ends", "map_has", "result_is_ok"): return _BOOL
        return None

    # -- writing
    def e(self, ind, text): self.lines.append(" " * ind + text); self.at.append(self.line)

    def source(self):
        params = "".join(f", v{i}" for i in range(len(self.fn.parameters)))
        self.e(0, f"def f{self.k}(vm, d{params}):")
        self.e(1, f"if d > {MAX_DEPTH}: too_deep()")
        if self.program.long_text:
            for i, (_, t) in enumerate(self.fn.parameters):
                if t.kind is TypeKind.STRING:
                    self.e(1, f"if len(v{i}) > {MAX_STRING_CHARS}: check_value(v{i}, {self.constant(t)}, {self.fn.name + '/' + self.fn.parameters[i][0]!r})")
        self.e(1, "s = vm.steps; M = vm.max_steps")
        self.enter(self.entry, None, (), 1, 0)
        return "\n".join(self.lines) + "\n"

    def constant(self, value):
        """A name for a value that has no literal form (types, system calls)."""
        name = f"c{id(value)}"
        self.program.names[name] = value
        return name

    def literal(self, value):
        if value is True or value is False: return repr(value)
        if type(value) is int: return repr(value) if value >= 0 else f"({value})"
        if type(value) is float and math.isfinite(value): return f"({value!r})"
        if type(value) is str: return repr(value)
        raise Unstructured

    def flush(self, ind, count, check=True, save=False):
        if count: self.e(ind, f"s += {count}")
        if check: self.e(ind, "if s > M: budget()")
        if save: self.e(ind, "vm.steps = s")

    # Each of these writes code and says whether control can never run past its end.
    def enter(self, name, follow, loops, ind, count):
        """`name` in a place where it is reached by falling through or for the first time."""
        if ind > _MAX_INDENT: raise Unstructured
        if name not in self.loops: return self.block(name, follow, loops, ind, count)
        if len(loops) >= _MAX_LOOPS: raise Unstructured
        self.flush(ind, count, False)
        after = self.after_loop(name)
        self.e(ind, "while True:")
        self.block(name, None, loops + ((name, after),), ind + 1, 0)
        if after is None: return True
        if self.dominates(name, after) and after != follow and not any(after in pair for pair in loops):      # every way in comes from this loop
            return self.enter(after, follow, loops, ind, 0)
        return self.go(after, follow, loops, ind, 0)

    def go(self, name, follow, loops, ind, count):
        """Continue at `name`; its phis are set."""
        if loops and name == loops[-1][0]:
            self.flush(ind, count); self.e(ind, "continue")
            return True
        if loops and name == loops[-1][1]:
            self.flush(ind, count, False); self.e(ind, "break")
            return True
        if name == follow:
            self.flush(ind, count, False)
            return False
        if any(name in pair for pair in loops): raise Unstructured
        if sum(1 for p in self.before[name] if self.rank[p] < self.rank[name]) > 1 and not self.small(name): raise Unstructured
        return self.enter(name, follow, loops, ind, count)

    def edge(self, source, target, pending, follow, loops, ind, count):
        moves = []
        for ins in self.blocks[target].instructions:
            if ins.opcode != "phi": break
            pairs = ins.operands[1:]
            value = next(pairs[i] for i in range(0, len(pairs), 2) if pairs[i + 1].name == source)
            moves.append((f"v{self.slot[ins.result]}", self.value(value, pending)))
            count += 2
        moves = [m for m in moves if m[0] != m[1]]
        if moves: self.e(ind, f"{', '.join(m[0] for m in moves)} = {', '.join(m[1] for m in moves)}")
        return self.go(target, follow, loops, ind, count + 1)

    def block(self, name, follow, loops, ind, count):
        code = self.blocks[name].instructions
        pending: dict = {}                                         # values with one use in this block, written where they are used
        for k, ins in enumerate(code[:-1]):
            self.line = getattr(ins, "line", 0) or self.line
            if ins.opcode != "phi": count = self.instruction(name, k, ins, code[k + 1], pending, ind, count + self.costs[name][k])
        last = code[-1]
        self.line = getattr(last, "line", 0) or self.line
        if last.opcode == "branch": return self.edge(name, last.operands[0].name, pending, follow, loops, ind, count)
        if last.opcode == "return":
            value = self.value(last.operands[0], pending) if last.operands else "None"
            self.flush(ind, count + (2 if last.operands else 1), save=True); self.e(ind, f"return {value}")
            return True
        joins = [j for j in self.joins[name] if not (loops and j == loops[-1][1])]
        if len(joins) > 1: joins = [j for j in joins if not self.small(j)]
        if len(joins) > 1: raise Unstructured
        inner = joins[0] if joins else follow
        condition, on_true, on_false = last.operands[0], last.operands[1].name, last.operands[2].name
        self.e(ind, f"if {self.value(condition, pending)}:")
        ended = self.branch(name, on_true, pending, inner, loops, ind + 1, count + 2)
        if ended: ended = self.edge(name, on_false, dict(pending), inner, loops, ind, count + 2)
        else:
            self.e(ind, "else:")
            ended = self.branch(name, on_false, pending, inner, loops, ind + 1, count + 2)
            ended = False
        return self.enter(joins[0], follow, loops, ind, 0) if joins else ended

    def branch(self, source, target, pending, follow, loops, ind, count):
        at = len(self.lines)
        ended = self.edge(source, target, dict(pending), follow, loops, ind, count)
        if len(self.lines) == at: self.e(ind, "pass")
        return ended

    def value(self, o, pending):
        if isinstance(o, Literal): return self.literal(o.value)
        if isinstance(o, VarRef):
            if o.name in pending: return pending.pop(o.name)[0]
            if o.name in self.slot: return f"v{self.slot[o.name]}"
            if o.name in self.program.module.constants: return self.literal(self.program.module.constants[o.name].value)
        raise Unstructured

    def atom(self, o, pending, ind):
        """Like `value`, for a place that writes the operand more than once."""
        if isinstance(o, VarRef) and o.name in pending: self.e(ind, f"v{self.slot[o.name]} = {pending.pop(o.name)[0]}")
        return self.value(o, pending)

    def instruction(self, block, k, ins, following, pending, ind, count):
        """Writes one instruction and returns the steps not yet added. `count` already holds its own."""
        op, o = ins.opcode, ins.operands
        target = f"v{self.slot[ins.result]}" if ins.result is not None else None
        one = target is not None and self.uses.get(ins.result, []) == [block]
        soon = one and (following.opcode == "conditional_branch" or following.opcode not in ("branch", "return", "phi")) and \
            any(isinstance(x, VarRef) and x.name == ins.result for x in following.operands)
        traps = any(isinstance(x, VarRef) and x.name in pending and pending[x.name][1] for x in o)
        value, atom = (lambda x: self.value(x, pending)), (lambda x: self.atom(x, pending, ind))
        if traps and op in _OPERANDS_FIRST:
            for x in o: atom(x) if isinstance(x, VarRef) else None
            traps = False

        def expression(text, trap=PURE):
            trap = trap or traps
            if one and (soon or not trap): pending[ins.result] = (f"({text})", trap)
            else: self.e(ind, f"{target} = {text}")

        if op == "const": expression(self.literal(o[0].value))
        elif op in _SIGN: self.arithmetic(ins, target, value, atom, ind, expression)
        elif op in _CMP: expression(f"{value(o[0])} {_CMP[op]} {value(o[1])}")
        elif op == "text_contains": a = value(o[0]); expression(f"{value(o[1])} in {a}")
        elif op == "text_starts": expression(f"{value(o[0])}.startswith({value(o[1])})")
        elif op == "text_ends": expression(f"{value(o[0])}.endswith({value(o[1])})")
        elif op in ("and", "or"): expression(f"{value(o[0])} {op} {value(o[1])}")
        elif op == "not": expression(f"not {value(o[0])}")
        elif op == "len": expression(f"len({value(o[0])})")
        elif op == "list_get":
            a, i = atom(o[0]), atom(o[1])
            expression(f"{a}[{i}] if -1 < {i} < len({a}) else bad_index({i})", TRAP)
        elif op == "map_has": a = value(o[0]); expression(f"{value(o[1])} in {a}")
        elif op == "to_text" and self.kind(o[0]) in (TypeKind.INT, TypeKind.BOOL): expression(f"str({value(o[0])})")
        elif op in ("bit_and", "bit_or", "bit_xor"): expression(f"{value(o[1])} {'&|^'[('bit_and', 'bit_or', 'bit_xor').index(op)]} {value(o[2])}")
        elif op == "list_append":
            a = atom(o[0])
            self.e(ind, f"if len({a}) >= {MAX_COLLECTION_ITEMS}: full()")
            if ins.result in self.builders:
                self.e(ind, f"{a}.append({value(o[1])})")
                self.e(ind, f"{target} = {a}")
            else:
                self.e(ind, f"{target} = {a} + [{value(o[1])}]")
        elif op == "list_make":
            if len(o) > MAX_COLLECTION_ITEMS: self.e(ind, "full()")
            self.e(ind, f"{target} = [{', '.join(map(value, o))}]")
        elif op == "syscall":
            args = ", ".join(map(value, o[1:]))
            self.flush(ind, count - (1 if target else 0))
            self.e(ind, f"{target + ' = ' if target else ''}vm.host.invoke({self.constant(SYSCALLS[o[0].name])}, [{args}])")
            return 1 if target else 0
        elif op in ("call", "call_value"):
            args = [value(x) for x in (o[1:] if op == "call" else o)]
            self.flush(ind, count - (1 if target else 0), save=True)
            made = f"f{self.program.index[o[0].name]}(vm, d + 1{''.join(', ' + a for a in args)})" if op == "call" else \
                f"call_value(vm, d + 1, {args[0]}, [{', '.join(args[1:])}])"
            self.e(ind, f"{target + ' = ' if target else ''}{made}"); self.e(ind, "s = vm.steps")
            return 1 if target else 0
        else:
            self.e(ind, f"{target} = {self.helper(op, o, value)}")
        return count

    def helper(self, op, o, value):
        args = lambda first=0: ", ".join(value(x) for x in o[first:])
        if op in ("map_get", "map_set", "map_remove", "list_set", "result_is_ok", "result_value", "result_error"): return f"{op}({args()})"
        if op == "slice": return f"cut({args(1)})"
        if op == "list_fill": return f"list_grow('list_fill', {args()})"
        if op == "map_keys": return f"list({args()})"
        if op == "map_values": return f"list({args()}.values())"
        if op == "map_make": return f"make_map([{args(1)}])"
        if op in ("result_ok", "result_err"): return f"{'make_ok' if op == 'result_ok' else 'make_err'}({value(o[1])})"
        if op in ("try_int", "try_float"): return f"try_convert({op!r}, {args()})"
        if op in ("to_text", "to_int", "to_float", "text_upper", "text_lower", "text_trim"): return f"convert({op!r}, {args()})"
        if op == "int_cast": return f"int_cast({value(o[1])}, {self.constant(o[0].type)})"
        if op in BIT_OPS: return f"bit_op({op!r}, {self.constant(o[0].type)}, {args(1)})"
        if op == "record_make": return f"make_record({self.constant(o[0].type)}, [{args(1)}])"
        if op == "record_get": return f"record_get({value(o[0])}, {o[1].value!r})"
        if op == "record_set": return f"record_set({value(o[0])}, {o[1].value!r}, {value(o[2])})"
        if op == "make_closure": return f"Closure({value(o[0])}, ({''.join(value(x) + ', ' for x in o[1:])}))"
        raise Unstructured

    def arithmetic(self, ins, target, value, atom, ind, expression):
        op, (a, b) = ins.opcode, ins.operands
        kind = self.kind(a)
        if kind is TypeKind.STRING:
            self.e(ind, f"{target} = {value(a)} + {value(b)}"); self.e(ind, f"if len({target}) > {MAX_STRING_CHARS}: too_long()")
        elif kind is TypeKind.INT and op in ("add", "sub", "mul"):
            step = next((x.value for x in (a, b)[::-1] if isinstance(x, Literal)), None) if op == "add" else \
                -b.value if op == "sub" and isinstance(b, Literal) else None
            self.e(ind, f"{target} = {value(a)} {_SIGN[op]} {value(b)}")
            if step is None: self.e(ind, f"if not {INT_MIN} <= {target} <= {INT_MAX}: over()")
            elif step > 0: self.e(ind, f"if {target} > {INT_MAX}: over()")
            elif step < 0: self.e(ind, f"if {target} < {INT_MIN}: over()")
        elif kind is TypeKind.INT and op in ("mod", "floordiv"):
            if isinstance(b, Literal) and b.value not in (0, -1): return expression(f"{value(a)} {_SIGN[op]} {value(b)}")
            a, b = value(a), atom(b)
            self.e(ind, f"if {b} == 0: zero()"); self.e(ind, f"{target} = {a} {_SIGN[op]} {b}")
            if op == "floordiv": self.e(ind, f"if {target} > {INT_MAX}: over()")
        elif kind is TypeKind.FLOAT and op not in ("mod", "floordiv"):
            a, b = value(a), atom(b) if op == "div" else value(b)
            if op == "div": self.e(ind, f"if {b} == 0: zero()")
            self.e(ind, f"{target} = {a} {_SIGN[op]} {b}"); self.e(ind, f"if {target} - {target}: endless()")
        else:
            self.e(ind, f"{target} = arith({op!r}, {value(a)}, {value(b)})")
