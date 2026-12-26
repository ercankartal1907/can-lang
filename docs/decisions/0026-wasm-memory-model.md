# 0026 — WASM memory model: linear memory and number lists

Status: accepted (0.84.0)

## Why
The 0.83.0 back end holds only scalars. Text, lists and records need memory. This step fixes the memory model on the simplest value that needs it, a list of scalars, so later types reuse it.

## What
- A list of `tam`, `ondalık`, `mantıksal` or a fixed-width integer is a 32-bit pointer into one exported linear memory (`mem`).
- Layout: 4-byte length, 4 bytes padding, then one 8-byte slot per element (i64, f64, or an i32 for bool). Every list is immutable once built.
- Lists keep value semantics: `l[i] = v` allocates a copy (the IR's `list_set` is copy-on-write), so a caller's list never changes.
- Allocation is a bump allocator, `alloc(size)`, an internal function placed after the user functions. Nothing is freed in 0.84.0. Memory grows on demand up to 256 MiB, then the program stops with "Bellek sınırı aşıldı." A loop that copies a list many times can hit this where the VM would not; freeing (or a region/arena per call) is the next memory step.
- Out-of-range index traps with the VM's message including the index ("Liste indeksi sınır dışı: N"), through a second trap import that carries the value.
- Printing a list goes through a host import that reads the memory; floats travel as raw bits, so the text equals the VM's.
- Still refused: list equality, empty lists (no element type in the IR), lists of lists/records/text, text, records, maps, results.

## How
- Calling convention: scalars by value (i64, f64, i32), lists as the i32 pointer; results the same. No hidden arguments.
- Tests: `tests/test_wasm.py` compares with the VM on lists of every scalar kind, functions that take and return lists, copy-on-write, index traps; acceptance program `wasm_liste`.
