# 0028 — WASM records, and lists of any storable value

Status: accepted (0.86.0)

## Why
Records are the way CAN programs hold structured data. They fit the memory model of 0026 with no new idea, and once every value is one slot the list rules widen for free.

## What
- A record is an i32 pointer to one 8-byte slot per field, in declaration order, no header. A slot holds an i64, an f64 or an i32 (bool or a pointer), as for list elements.
- `record_get` loads a slot; `record_set` copies the record and overwrites one slot (value semantics, as in the VM).
- Fields and list elements may now be text, records, lists and nested lists, as well as numbers.
- Printing walks the value on the host with a type table (one entry per printed type, built at compile time) and the Python side formats it like the VM: text shown with quotes inside containers, floats by their repr.
- Still refused: equality of lists and records, empty lists, text functions, maps, results, closures. Memory is still never freed (next: 0.87.0).

## How
- The type table travels to the host as JSON next to the module; `print_list` became a general value printer taking a type id.
- Tests: differential tests on records with every field kind, nested records, records in functions and lists, copy-on-write, lists of text and nested lists; acceptance program `wasm_kayit`.
