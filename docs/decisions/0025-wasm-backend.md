# 0025 — WebAssembly back end

Status: accepted (0.83.0)

## Why
Every engine so far (interpreter, IR evaluator, VM) runs inside Python. An OS and an AI runtime cannot stand on that. The first native step is a back end that turns verified CAN IR into a real binary format. WebAssembly was chosen because it needs no external toolchain (the encoder is about 400 lines of Python), the binary is specified exactly, and node can run it here to check the result against the VM.

## What
- `--engine wasm` (and `run_program(engine="wasm")`) lowers the program to IR, compiles it to a `.wasm` module and runs it under node.
- Supported: `tam` (i64), `ondalık` (f64), `mantıksal` (i32), fixed-width integers (kept as i64 with range checks), constants, arithmetic, comparisons, `ve`/`veya`/`değil`, bit functions, `int_cast`, `tam_sayı`/`ondalık_sayı` on numbers, `if`, loops, function calls (also recursive) and `yazdır`.
- Not supported yet: text, lists, records, maps, results, closures and every syscall except `console.print`. These stop with `NativeError` before anything runs.
- Traps carry the VM's messages: overflow (64 bit and fixed width), division by zero, non-finite floats, shift count, float to int range. Output printed before a trap is still delivered. A missing `console.write` grant gives the same denial message, at the first print.
- Floats come back from node as raw bits and are formatted by Python, so `yazdır` output equals the VM's character for character.

## How
- Every SSA value is a wasm local; the integer divide and modulo follow the IR's rules (truncating `/`, floor `%`).
- Control flow is one loop with nested blocks and a `br_table` on a program-counter local. Phi nodes become parallel copies on each edge.
- Deliberate differences from the VM: no step limit (an endless loop runs until the 30 s process timeout) and the call depth limit is node's stack, reported with the same message.
- Tests (`tests/test_wasm.py`) compare the wasm run with the VM run, output and error message, on fixed programs, trap cases, hand-built IR for integer division, and random programs (`CAN_FUZZ_FACTOR`).

## Next
Memory model and calling convention (linear memory for text and lists), then the other value types.
