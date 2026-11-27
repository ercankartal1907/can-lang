# CAN 0.63.0 build status

**Version:** 0.63.0
**Base:** OMNIX 0.4.0 source (`OMNIX_0_4_2_.zip`), renamed to CAN in 0.1.0
**Status:** prototype. Not a native compiler, not an OS.

## Verified in this build (Linux, Python 3.12.3)
- `python -m unittest discover -s tests -v`: 378/378 passed, 0 skipped. Details in `TEST_RESULTS.md`.
- `python -m compileall`: passed.
- Examples under `python -m can`: four programs exit 0. `filesystem_demo.can` exits 0 with its three grants.
- `can migrate` on the original OMNIX 0.4 tree: 21 files copied, 6 renamed, manifest converted, source untouched.
- IR evaluation matches the tree interpreter for 10 programs (loops, nested loops, recursion, floats, bools, negative modulo, void calls), and after a serialize/load round trip.
- Lowered programs print through the `console.print` syscall. Output matches the interpreter with the grant, and traps without it.
- Bytecode VM matches the IR evaluator and the interpreter on the same 10 programs, and on a parallel phi swap.

## Not verified
- Windows: not run in this environment. A CI workflow (`.github/workflows/test.yml`) is in the repository but has not run yet.
- CAN Studio (Tkinter): not started, so the GUI is not exercised.
- Symlink and hard-link tests are skipped on hosts that disallow them (none skipped here).
- Filesystem checks rely on the sandbox adapter. Its race-condition limits (see SECURITY_ARCHITECTURE.md) apply to lowered programs too.

## Known issues
- Only the lowered subset can print or run on the VM. Text and lists lower (0.5.0, 0.6.0). List parameters and returns lower too (0.7.0), with `liste[T]` syntax. Conversion builtins (`metin_yap`, `tam_sayı`, `ondalık_sayı`, `tür`) lower too (0.8.0). Filesystem builtins lower too (0.9.0), as capability-gated system calls. List element assignment lowers too (0.10.0). Top-level code lowers too (0.11.0), into `__can_toplevel__`.
- `can <file>` runs on the VM when the program lowers (0.15.0), otherwise on the interpreter. All shipped examples lower (0.16.0, via type inference). The REPL uses the interpreter. The interpreter and IR agree on 64-bit integers and function scope (0.12.0). Mixed int/float arithmetic is a type error in both engines (0.13.0). The IR evaluator and the bytecode VM agree with it only on the lowered subset.
- Binary bytecode format (0.23.0) with CLI commands `can compile` and `can <file>.canbc` (0.24.0). Decoding runs a verifier.
- IR verifier uses dominance analysis (0.22.0).
- AST nodes have no line numbers, so lowering errors name the function and variable but not the source line.
- Filesystem checks are not free of host-level race conditions (see `SECURITY_ARCHITECTURE.md`).
- The test suite creates `.can_sandbox/` in the working directory, because some tests build an `Interpreter()` with the default sandbox root.
- Program text containing the word "OMNIX" is left as written on purpose during migration.
