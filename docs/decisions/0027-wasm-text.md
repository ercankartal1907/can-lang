# 0027 — WASM text

Status: accepted (0.85.0)

## Why
Text is the next value after number lists, and it uses the memory model of 0026 unchanged.

## What
- A `metin` value is an i32 pointer to `[byte length: u32][character length: u32][UTF-8 bytes]`, padded to 8. Text is immutable.
- Literals are written once into a data segment at address 8; the heap starts after them. Equal literals share one copy.
- Supported: literals, `+` (concatenation, new copy), `uzunluk` (characters, as in the VM), `== != < <= > >=`, `yazdır`, text in parameters, results, variables and phi values.
- Order comparison is by UTF-8 bytes, which equals code point order, the VM's order.
- Concatenation stops with "Metin birleştirme sınırı aşıldı." above 1,000,000 characters, like the VM. Memory is still never freed, so a loop of many concatenations can reach the 256 MiB cap first.
- Printing goes through a host import that sends the bytes as hex, so newlines and any Unicode survive.
- Still refused: text inside lists, case and trim functions, `to_text`, `text_contains`/`starts`/`ends`, substring, input and files.

## How
- Two internal helpers placed after `alloc`: `compare(a, b) -> -1|0|1` (never reads past the shorter text) and `concat(a, b)`.
- Tests: differential tests on Unicode, prefixes, empty text, loops, limit; random text pairs under `CAN_FUZZ_FACTOR`; a test that a shorter text is never read past its end (mutant found this); acceptance program `wasm_metin`.
