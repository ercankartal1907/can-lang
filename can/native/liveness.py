"""Where each reference-counted value dies: liveness analysis shared by the WASM and x86 back ends.

A function compiler mixes this in and gives `function`, `block_index` and `ctype` (value name -> type), plus
`counted(ctype)` (is a value of this type counted?) and `refused` (its error class). Out of `wasm.py` in 2.18.16
(decision 0140); the rules are those of decision 0029: every counted SSA value owns one reference."""
from __future__ import annotations

from ..ir.core import BlockRef, VarRef


class Liveness:
    def is_ptr_var(self, name):
        return name in self.ctype and self.counted(self.ctype[name])

    def ptr_uses(self, ins):
        if ins.opcode == "phi": return set()
        return {o.name for o in ins.operands if isinstance(o, VarRef) and self.is_ptr_var(o.name)}

    def analyse(self):
        """Liveness of pointer values, then where each one dies. Every pointer SSA value owns one reference."""
        fn = self.function
        blocks = fn.blocks
        succ = {b.name: [] for b in blocks}
        for b in blocks:
            term = b.instructions[-1] if b.instructions else None
            if term is not None and term.opcode in ("branch", "conditional_branch"):
                succ[b.name] = [o.name for o in term.operands if isinstance(o, BlockRef)]
        if any(blocks[0].name in s for s in succ.values()):
            raise self.refused("Derleyici giriş bloğuna dönen dalı desteklemiyor.")
        phi_defs = {b.name: {i.result for i in b.instructions if i.opcode == "phi" and self.is_ptr_var(i.result)}
                    for b in blocks}
        params = {n for n, t in fn.parameters if self.counted(t)}
        self.phi_uses = {}
        for b in blocks:
            for s in succ[b.name]:
                uses = set()
                for phi in (i for i in self.function.blocks[self.block_index[s]].instructions if i.opcode == "phi"):
                    inc = phi.operands[1:]
                    for k in range(0, len(inc), 2):
                        if inc[k + 1].name == b.name and isinstance(inc[k], VarRef) and self.is_ptr_var(inc[k].name):
                            uses.add(inc[k].name)
                self.phi_uses[(b.name, s)] = uses
        gen, kill = {}, {}
        for b in blocks:
            g, k = set(), set(phi_defs[b.name]) | (params if b is blocks[0] else set())
            for ins in b.instructions:
                g |= self.ptr_uses(ins) - k
                if ins.result is not None and self.is_ptr_var(ins.result): k.add(ins.result)
            gen[b.name], kill[b.name] = g, k
        live_in = {b.name: set() for b in blocks}
        live_out = {b.name: set() for b in blocks}
        changed = True
        while changed:
            changed = False
            for b in reversed(blocks):
                out = set()
                for s in succ[b.name]: out |= live_in[s] | self.phi_uses[(b.name, s)]
                inn = gen[b.name] | (out - kill[b.name])
                if out != live_out[b.name] or inn != live_in[b.name]:
                    live_out[b.name], live_in[b.name], changed = out, inn, True
        self.live_in, self.live_out = live_in, live_out
        self.deaths, self.top_deaths = {}, {}
        for b in blocks:
            live = set(live_out[b.name])
            for k in range(len(b.instructions) - 1, -1, -1):
                ins = b.instructions[k]
                if ins.opcode == "phi": continue
                uses = self.ptr_uses(ins)
                defs = {ins.result} if ins.result is not None and self.is_ptr_var(ins.result) else set()
                if ins.opcode not in ("branch", "conditional_branch", "return"):
                    self.deaths[(b.name, k)] = sorted((uses | defs) - live)
                live = (live - defs) | uses
            self.top_deaths[b.name] = sorted(phi_defs[b.name] - live)
            if b is blocks[0]:
                self.used_params = [n for n, _ in fn.parameters if n in live]
        self.static = {ins.result for b in blocks for ins in b.instructions
                       if ins.opcode == "const" and ins.result is not None and self.is_ptr_var(ins.result)}
