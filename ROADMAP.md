# CAN Roadmap

## 0.1.0 — done
- OMNIX → CAN rename, CAN IR 1 model/verifier/serializer, `can migrate`

## 0.2.0 — done (partial vs. the original plan)
- Done: AST → CAN IR lowering with type checking (inside lowering, not a separate pass), phi-based SSA for if/while, IR evaluator, IR-vs-interpreter equivalence tests, typed fn signatures, `if` without `else` fixed
- Moved to 0.3.0: a separate AST type-checker pass, dominance analysis in the verifier, bytecode format and bytecode interpreter, `.canproj` parsing, IR migration rules for v2

## 0.3.0 — done
- Done: bytecode compiler and stack VM for lowered programs, staged phi moves, IR/VM/interpreter equivalence tests

## 0.4.0 — done
- Done: `syscall` opcode with capability declarations, `console.write` grant, printing from lowered programs, short-circuit and/or when the right side has effects

## 0.5.0 — done
- Done: text in lowered programs (literals, concatenation, comparisons, print, text parameters and returns)

## 0.6.0 — done
- Done: lists (literals, indexing with bounds checks, length), `uzunluk`/`len` for lists and text, printing lists

## 0.7.0 — done
- Done: `liste[T]` type syntax, lists as parameters and return values in lowered programs, element checks at every boundary

## 0.8.0 — done
- Done: `metin_yap`, `tam_sayı`, `ondalık_sayı`, `tür` (and their English names) in lowered programs

## 0.9.0 — done
- Done: `dosya_oku`, `dosya_yaz`, `dizin_listele` as capability-gated system calls in lowered programs, with one host layer shared by all engines

## 0.10.0 — done
- Done: list element assignment with value semantics (copy-on-write in IR, shared behaviour in the interpreter)

## 0.11.0 — done
- Done: top-level code in lowered programs (entry function, call-order and global-access rules)

## 0.12.0 — done
- Done: interpreter and IR agree on 64-bit integers and on function scope (parity tests)

## 0.13.0 — done
- Done: one set of operator type rules; mixed int/float is a type error in both engines

## 0.14.0 — done
- Done: conditions and logical operators take bool only, in both engines

## 0.15.0 — done
- Done: `can <file>` uses the VM when the program lowers, otherwise the interpreter; `--engine` to choose

## 0.16.0 — done
- Done: type inference for untyped parameters and returns from call sites; all examples lower

## 0.17.0 — done
- Done: source line numbers in runtime and lowering errors. The REPL stays on the interpreter (decision).

## 0.18.0 — done
- Done: column numbers; expression-level positions in runtime and lowering errors

## 0.19.0 — done
- Done: AST type checker before lowering, with positions

## 0.20.0 — done
- Done: operator and unary rules in one table, used by the checker and lowering; sweep test

## 0.21.0 — done
- Done: built-in function table shared by the checker and lowering; sweep test

## 0.22.0 — done
- Done: dominance analysis in the IR verifier

## 0.23.0 — done
- Done: binary bytecode format with a version header; decoder runs a bytecode verifier

## 0.24.0 — done
- Done: `can compile` and running `.canbc` files from the CLI

## 0.25.0 — done
- Done: `.canproj` project files with relative paths, requested permissions and a single entry file

## 0.26.0 — done
- Done: imports between project files (function definitions only, inside the project root)

## 0.27.0 — done
- Done: front end split into `compiler/` (lexer, AST, parser); runtime.py keeps the interpreter

## 0.28.0 — done
- Done: acceptance programs with expected output, run on every engine path

## 0.29.0 — done
- Done: seeded fuzzing of the source parser, lowering, interpreter, bytecode decoder and project loader; three bugs fixed

## 0.30.0 — done
- Done: acceptance programs for inferred nested functions and for file I/O through imports in a project

## 0.31.0 — done
- Done: deep fuzzing switch (`CAN_FUZZ_FACTOR`); fallback acceptance program

## 0.32.0 — done
- Done: CI workflow for Linux and Windows (unverified on GitHub); typing modes documented in docs/typing.md

## 0.33.0 — done
- Done: sandbox created lazily (no artifacts); console never crashes on the locale code page; Windows checks by hand

## 0.34.0 — done
- Done: `docs/typing.md` examples are run by the test suite

## 0.35.0 — done
- Done: for-each loops over lists, with a written decision (docs/decisions/0001-for-each.md)

## 0.36.0 — done
- Done: break and continue in the interpreter, with a written decision (docs/decisions/0002-break-continue.md); lowering refuses them

## 0.37.0 — done
- Done: break and continue lowered to IR edges, with a written decision (docs/decisions/0003)

## 0.38.0 — done
- Done: examples in the decision records run and are checked against what the decisions say

## 0.39.0 — done
- Done: text indexing in the interpreter and the lowered subset, with a decision record (0004)

## 0.40.0 — done
- Done: decision record for functions as values (0005); record format test

## 0.41.0 — done
- Done: functions as values, as decided in 0005, on all three engines

## 0.42.0 — done
- Done: closures decision record (0006, proposed)

## 0.43.0 — done
- Done: nested functions capture values (interpreter only), narrow case of 0006

## 0.44.0 — done
- Done: nested functions lifted into the IR; closures on all three engines

## 0.45.0 — done
- Done: anonymous functions (decision 0007), on all three engines

## 0.46.0 — done
- Done: calling an anonymous function in place; the call code is one shared method

## 0.47.0 — done
- Done: calls on call results (decision 0008); a fix for named function values

## 0.48.0 — done
- Done: a new line starting with `(` is a syntax error, not a call (decision 0009)

## 0.49.0 — done
- Done: `satır_oku` (read a line), capability `console.read`, decision 0010

## 0.50.0 — done
- Done: beginner's guide (docs/baslangic.md) with examples that run in the test suite

## 0.51.0 — done
- Done: `tam_oku` (read a whole number), decision 0011

## 0.52.0 — done
- Done: `ondalık_oku` (decision 0012); prompt text proposed (0013)

## 0.53.0 — done
- Done: `istem` (prompt text, decision 0013 accepted)

## 0.54.0 — done
- Done: input section of the guide, with examples run by the test suite

## 0.55.0 — done
- Done: debugging section in the guide, with the real error messages checked by the test suite

## 0.56.0 — done
- Done: four example apps in `examples/uygulamalar/`, run by the test suite, listed in the guide

## 0.57.0 — done
- Done: Fibonacci example app; example test checks prompts and output in order

## 0.58.0 — done
- Done: guessing game example app (sayi_tahmin.can), tested

## 0.59.0 — done
- Done: grade average example app, tested

## 0.60.0 — done
- Done: temperature converter example app; Windows test encoding fix carried into the source tree

## 0.61.0 — done
- Done: palindrome example app; SyntaxWarning recorded as open (source not located)

## 0.62.0 — done
- Done: sum-until-zero example app (loop with kır)

## 0.63.0 — done
- Done: prime check example app

## 0.64.0 — done
- Done: upper and lower case built-ins (decision 0014), with the Turkish-case limit recorded

## 0.65.0 — done
- Done: Turkish case rules for büyük_harf/küçük_harf (decision 0015), closing the 0014 limit

## 0.66.0 — done
- Done: word reverser example app

## 0.67.0 — done
- Done: bill splitter example; release records brought up to date; SyntaxWarning not reproduced (monitored)

## 0.68.0 — done
- Done: age example app (yas_hesapla), tested and listed in the guide

## 0.69.0 — done
- Done: password length check example (sifre_kontrol), tested and listed in the guide

## 0.70.0 — done
- Done: letter count example (harf_say); version numbers at 0.70.0

## 0.71.0 — done
- Done: `içerir` (text contains), decision 0016

## 0.72.0 — done
- Done: `kırp` (trim), decision 0017

## 0.73.0 — done
- Done: e-mail shape check example (uses kırp and içerir)

## 0.74.0 — done
- Done: `başlar` and `biter`, decision 0018

## 0.75.0 — done
- Done: letter grade example (not_derecesi)

## 0.76.0 — done
- Done: multiplication table example (carpim_tablosu)

## 0.77.0 — done
- Done: records (`kayıt`), decision 0019. Declaration, constructor, `.` field read, `p.x = v` with value semantics, equality, printing; IR `struct` type with `record_make/get/set`; bytecode `MKREC/RGET/RSET`. Lists of records and records in imports are not decided yet.
- Done: unary minus on a non-number is an error in the interpreter (crash found by deep fuzzing)

## Toward a systems and AI language (planned order, each step starts with a decision record)
- 0.78.0 — done (see below)
- 0.79.0 — done (see below)
- 0.80.0 — done (see below)
- 0.81.0 — done (see below)
- 0.82.0 — done (see below)
- 0.83.0 — done (see below)
- 0.84.0 — done (see below)
- 0.85.0 — done (see below)
- 0.86.0 — done (see below)
- 0.87.0 — done (see below)
- 0.88.0 — done (see below)
- later — memory model and ABI, HAL for devices, concurrency, network capability, then a tensor type and numeric kernels for AI work

## 0.78.0 — done
- Done: result values `sonuç[T]` (decision 0020): `tamam`, `hata`, `başarılı`, `değer`, `hata_metni`, `tam_dene`, `ondalık_dene`; IR `result` type and seven operations; bytecode `MKOK/MKERR/ISOK/RVAL/RERR/TRY`. Result versions of file and input calls come later.

## 0.79.0 — done
- Done: fixed-width integers `u8 u16 u32 i8 i16 i32` (decision 0021), bytes as `liste[u8]`, checked `u8(x)` conversion, bit functions; IR `int_cast` and six bit operations; bytecode `ICAST/BIT`. Wrapping arithmetic, `u64`, bit operators and byte literals are not decided.

## 0.80.0 — done
- Done: lists of records and nested lists (decision 0022); record fields of those types; IR array elements may be array or struct. Nested assignment (`l[i][j] = v`) is not decided.

## 0.81.0 — done
- Done: maps `sözlük[K, V]` (decision 0023): literal `{k: v}`, `d[k]`, `d[k] = v`, `anahtar_var`, `anahtarlar`, `değerler`, `anahtar_sil`; IR `map` type and seven operations; bytecode `MKMAP/MGET/MSET/MHAS/MKEYS/MVALS/MDEL`. `for k in d`, float/bool/record keys and nested assignment are not decided.

## 0.82.0 — done
- Done: records and constants in imported files, private `_` names (decision 0024). Qualified names and selective imports are not decided.

## 0.83.0 — done
- Done: WebAssembly back end (decision 0025): `--engine wasm` compiles the numeric subset of CAN IR (tam, ondalık, mantıksal, fixed-width ints, control flow, calls, `yazdır`) to a hand-encoded `.wasm` run under node; same output and trap messages as the VM, checked by differential tests. Text, lists, records, maps, results and other syscalls are refused.

## 0.84.0 — done
- Done: linear memory model (decision 0026): lists of scalars as pointers, bump allocator capped at 256 MiB, copy-on-write `list_set`, index traps with the index, host-side list printing. Equality, empty lists and nested lists are refused.

## 0.85.0 — done
- Done: text in WASM (decision 0027): UTF-8 in linear memory, literals in a data segment, concatenation, `uzunluk`, comparisons, printing. Text functions and text in lists are refused.

## 0.86.0 — done
- Done: records in WASM (decision 0028), lists of text/records/nested lists, general value printer with a type table. Equality of lists/records still refused.

## 0.87.0 — done
- Done: freeing memory in WASM (decision 0029): reference counts in an 8-byte header, power-of-two size classes with free lists, ownership per SSA value with liveness analysis, a tree freed at once. The 0026 copy loop now runs; live data past 256 MiB still stops. Arenas and moving into containers on last use are not decided.

## 0.88.0 — done
- Done: maps and results in WASM (decision 0030): insertion-ordered map with 16-byte entries and linear lookup, result as tag plus payload, host-side parsing for `tam_dene`/`ondalık_dene`, reference counts for both. Fixed a parser bug with a nested `eğer` before an outer `değilse`.

## 0.89.0 — done
- Done: text functions in WASM (decision 0031): search, `kırp` and `metin[i]` inside the module; case change, number formatting and text parsing on the node host (case tables from the compiling Python); `metin_yap` of numbers, bool and text. Fixed the 64 KiB literal limit and two compiler bugs on text. `metin_yap` of lists, records, maps and results is still refused.

## 0.90.0 — done
- Done: equality of lists, records, maps and results, and `metin_yap` of containers in WASM (decision 0032), through two host functions that read the print type table. Closures, empty lists and non-print system calls in WASM are not done (they need IR or calling-convention changes).

## 0.91.0 — done
- Done: native x86 (32-bit) back end (decision 0033): integers, booleans, fixed-width integers, text, functions, loops; `--engine native` runs a hosted Linux program, checked against the VM.

## 0.92.0 — done
- Done: raw memory and I/O ports behind `hardware.memory` / `hardware.port`, byte-level text helpers, a simulated machine for the VM, hex and binary literals (decision 0034). Ports on real hardware come with 0.93.0.

## 0.93.0 — done
- Done: freestanding `bare` platform, boot sector, v86 harness, `can build` / `can emulate`, 64-bit shifts, literal constants for functions, first kernel in CAN (serial + VGA drivers, memory test) booted in v86 (decision 0035). Not tried on QEMU or real hardware.

## 0.94.0 — done
- Done: polling keyboard driver and console with line input (decision 0036), booted in v86 with typed input.

## 0.95.0 — done
- Done: shell with ten commands (decision 0037).

## 0.96.0 — done
- Done: kernel allocator and shell commands (decision 0038).

## 0.97.0 — done
- Done: RAM file system and shell commands (decision 0039). The plan for the first OS is complete: boot, drivers, keyboard, shell, allocator, file system.

## 0.98.0 — done
- Done: ATA disk driver and persistent file system (decision 0040), checked across two v86 boots.

## 0.123.0 — done
2048 example `ornek/2048` (decision 0064).

## 0.122.0 — done
Minesweeper example `ornek/mayin` (decision 0063). Next: more tools for writing programs inside the OS.

## 0.121.0 — done
Memory game example `ornek/hafiza` (decision 0062). Next: more tools for writing programs inside the OS.

## 0.120.0 — done
Tic-tac-toe example `ornek/xo` (decision 0061). Next: more tools for writing programs inside the OS.

## 0.119.0 — done
Language guide command `dil` (decision 0060). Next: more tools for writing programs inside the OS.

## 0.118.0 — done
Brick game example `ornek/tugla` (decision 0059). Next: more apps and tools for writing programs inside the OS.

## 0.117.0 — done
Libraries with `kullan` (decision 0058). Next: more apps and games.

## 0.116.0 — done
Standard library for the in-OS language (decision 0057). Next: libraries shared between programs; more apps.

## 0.115.0 — done
File manager `dosyalar` (decision 0056). Next: more apps; rename in the manager.

## 0.114.0 — done
PC speaker for programs (decision 0055). Next: more apps.

## 0.113.0 — done
Mouse and back buffer for programs (decision 0054). Next: sound (PC speaker); more apps.

## 0.112.0 — done
Graphics from programs inside the OS (decision 0053). Next: a back buffer for flicker-free animation; mouse for programs.

## 0.111.0 — done
Dictionaries in the in-OS language (decision 0052). Next: the desktop running in-OS programs; a text-mode window manager.

## 0.110.0 — done
Disk loaded at boot, `baslat` start-up program (decision 0051). Next: dictionaries in the in-OS language, the desktop running in-OS programs.

## 0.109.0 — done
File tools and the real-time clock (decision 0050). Next: running in-OS programs from the graphical desktop.

## 0.108.0 — done
ESC stops a program, command history (decision 0049). Next: running in-OS programs from the graphical desktop, rename/copy commands.

## 0.107.0 — done
Screen/keys/sleep built-ins and example apps including a snake game (decision 0048). Next: stopping a running program with a key, launching programs from the desktop.

## 0.106.0 — done
for loops, break/continue, files from programs (decision 0047). Next: more apps written in the in-OS language, a snake game, programs started from the desktop.

## 0.105.0 — done
Functions, arrays and text in the in-OS language (decision 0046). Next: `for` loops, files from programs, more apps.

## 0.104.0 — done
Full-screen editor and calculator (decision 0045). Next: functions, arrays and text values in the in-OS language.

## 0.103.0 — done
Directories (decision 0044). Next: editor, calculator, more apps.

## 0.102.0 — done
Program editing and running inside the OS (decision 0043). Next: directories, editor/calculator apps.

## 0.101.0 — done
Interrupts, timer, preemptive multitasking (decision 0042). Next: 0.102.0 write and run CAN programs inside the OS.

## 0.100.0 — done
- Done: graphics mode, mouse, desktop with draggable windows (decision 0041).

## 0.101.0 — next
- Interrupts and a timer, then multitasking (a scheduler with several tasks), loading separate CAN programs from the file system, directories, an editor and a calculator.

## After 0.98.0 — candidates
- Interrupts and a timer; loading and running programs; a power-loss safe save (two slots); native support for lists/records/maps so kernel code can use them; a real QEMU or hardware boot check; a 64-bit kernel.
- Keep the Windows CI green on every push

## 1.0.0 — done (CAN OS)
- CAN OS 1.0: shell, allocator, RAM file system with disk save/load, full-screen editor, file manager, in-OS language (functions, arrays, dictionaries, graphics, mouse, sound, libraries), 13 example programs, `sinama` self-test, Turkish guide (`docs/CAN_OS_KILAVUZ.md`).
- After 1.0: boot check on real hardware, a protected-memory multitasking model, TCP/UDP/DHCP (ping works since 1.6.0), a 64-bit kernel, a real file system on disk instead of save/load.
