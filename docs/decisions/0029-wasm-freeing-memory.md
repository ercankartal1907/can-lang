# 0029 — WASM: freeing memory with reference counts

Status: accepted (0.87.0)

## Why
Since 0.84.0 (decision 0026) the WASM back end never frees. Every copy-on-write `l[i] = v`, every `r.x = v`, every text concatenation takes new memory, so a loop that changes a list stops with "Bellek sınırı aşıldı." at 256 MiB where the VM keeps going. Maps and results come next, and both copy even more. Freeing has to come first.

Two ways were weighed:
- Per-call arenas: a call frees everything it made when it returns, and copies its result out. Simple, but a long loop inside one function still never frees, which is the exact case 0026 names.
- Reference counts: each heap value counts its owners and is freed when the last one goes. CAN values are immutable trees: nothing points back up, so there are no cycles and counting frees everything. The loop case is fixed.

Reference counts were chosen. Arenas may come back later as a speed-up for calls; they are not needed for correctness.

## What
- Every heap value (text, list, record) has an 8-byte header just before its pointer: the reference count (i32) and the block's size class (i32). The value's own layout from 0026, 0027 and 0028 is unchanged, so printing on the host is unchanged.
- Blocks are powers of two from 16 bytes up, header included. A freed block goes on the free list of its size class and is reused before the heap grows. Memory is still capped at 256 MiB of blocks; live data past that still stops the program with "Bellek sınırı aşıldı.".
- Text literals stay in the data segment below the heap. They have no header and are never counted or freed.
- Ownership in the compiled code: every pointer-typed SSA value owns one reference.
  - A new value (`list_make`, `record_make`, a copy from `list_set`/`record_set`, a concatenation, a call result) starts with one.
  - Reading a pointer out of a list or record (`list_get`, `record_get`) adds one.
  - Putting a value into a list or record adds one for the container. A copy-on-write copy adds one to every pointer it copied and gives back the one it overwrote.
  - A called function adds one to each pointer argument it uses; the caller keeps its own. A returned value passes its reference to the caller.
  - A phi takes over the incoming reference when the incoming value is not needed afterwards, and adds one when it is.
  - A value gives back its reference right after its last use. The compiler finds that with liveness analysis over the function's blocks, so a value that is live on one branch only is given back on the other branch's edge.
- Giving back the last reference frees the block and gives back the references it held, so a whole tree goes at once.
- A count that is already zero when it is used stops the program with "İç bellek hatası: serbest bırakılmış değer kullanıldı." This guards the compiler, not user programs: no CAN program should reach it.
- Not in this step: moving a reference into a container on its last use instead of adding one and giving one back (an optimization), arenas, maps and results in WASM.

Example: the loop below makes 1,000 new texts. In 0.86.0 WASM kept them all; now only the two in the list are alive at the end.

    değişken l: liste[metin] = ["a", "b"]
    değişken i: tam = 0
    while i < 1000
      l[i % 2] = l[1 - i % 2] + "x"
      i = i + 1
    son
    yazdır(uzunluk(l[0]))
    yazdır(uzunluk(l[1]))

## How
- `can/native/wasm.py`: `alloc` uses the size-class free lists, then the bump pointer; new internal functions `retain`, `release` and `free`; one `drop_T` and one `retain_children_T` per heap type, made on demand. The function compiler runs `analyse` (liveness, then where each value dies) before emitting code. The module exports `live` (blocks held) and `heap_top` (highest heap address reached).
- `run_wasm(..., stats={})` fills `live` and `heap_top` after a normal end. `live` must be 0: everything the program made was given back.
- Tests: `tests/test_wasm_memory.py` runs each program on the VM and on WASM, compares the output, and checks `live == 0`. It covers the 0026 copy loop (now runs, heap stays under 64 KiB), memory reuse, live data past the limit, shared values, nested lists, functions, branches, literals, records in loops, and random programs over text, lists and records. The 0026 limit test in `tests/test_wasm.py` now checks that the loop runs. Acceptance program `wasm_bellek`.
