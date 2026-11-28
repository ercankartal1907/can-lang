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

## 0.68.0 — next
- New example app or language step (decision record first if the language changes)
- Keep the Windows CI green on every push; check the Actions result after each release

## 0.68.0 — planned
- Modules and package manifests (`.canmod`)
- Memory operations in IR (needs a pointer type model)
- Native backend prototype (LLVM evaluated; CAN IR and ABI must not depend on LLVM)
- Windows and Linux executables from a small test program
- Cross-platform CI

## Later
- CAN ABI and HAL (Windows and Linux platform APIs first)
- CAN Network API (TCP/UDP/HTTP/TLS), off by default
- CAN Studio: debugger, breakpoints, project management, Git, plugins
- CAN OS: bootloader, kernel, scheduler, memory manager, driver framework, security broker, GUI (QEMU bring-up first)
