# Changelog

## 0.75.0 — Letter grade example
- `examples/uygulamalar/not_derecesi.can`: turns a score into a letter grade (A 90+, B 80+, C 70+, otherwise D). Tested and listed in the guide.
- Tests: 388 run, all passing. A mutant that moves a threshold fails.

## 0.74.0 — Starts and ends (`başlar`, `biter`)
- `başlar(metin, önek)` / `starts(text, prefix)` and `biter(metin, sonek)` / `ends(text, suffix)`. Case-sensitive; an empty part always matches. Decided in `docs/decisions/0018-text-starts-ends.md`.
- Two binary IR operations; bytecode runs them as the comparisons `starts` and `ends`. All four engines agree.
- Tests: 388 run, all passing. A mutant that swaps the two fails.

## 0.73.0 — E-mail shape check example
- `examples/uygulamalar/eposta_kontrol.can`: trims the input with `kırp` and checks for `@` with `içerir`. A rough shape check, not a validation. Tested and listed in the guide.
- Tests: 386 run, all passing. A mutant that checks for the wrong character fails.

## 0.72.0 — Trim built-in (`kırp`)
- `kırp(metin)` / `trim(text)`: removes whitespace (spaces, tabs, line breaks) at both ends of a text. Decided in `docs/decisions/0017-text-trim.md`.
- A unary IR operation `text_trim`, following the pattern of `text_upper`; all four engines agree.
- Tests: 386 run, all passing. A mutant that leaves the text unchanged fails.

## 0.71.0 — Text contains (`içerir`)
- `içerir(metin, parça)` / `contains(text, part)`: returns whether `parça` occurs in `metin`. Case-sensitive; an empty part is always found. Decided in `docs/decisions/0016-text-contains.md`.
- A binary IR operation `text_contains`; bytecode runs it as the comparison `contains`, so the VM needs no new instruction. All four engines agree.
- Tests: 384 run, all passing. A mutant that reverses the test fails.

## 0.70.0 — Letter count example; version 0.70.0
- `examples/uygulamalar/harf_say.can`: counts how often a letter occurs in a word, read with `istem`, using a for-each loop. Tested and listed in the guide.
- Version numbers in the code and metadata brought to 0.70.0.
- Tests: 381 run, all passing.

## 0.69.0 — Password length check example
- `examples/uygulamalar/sifre_kontrol.can`: says whether a password has at least 8 characters, read with `istem`. Tested and listed in the guide.

## 0.68.0 — Age example
- `examples/uygulamalar/yas_hesapla.can`: computes an age from a birth year and the current year, read with `istem`. Tested and listed in the guide.

## 0.67.0 — Bill splitter example; release records caught up
- `examples/uygulamalar/bolusum.can`: splits an amount among people. Reads the amount with `istem` as a decimal and the count as a whole number, prints the share. Tested and listed in the guide.
- Version strings, changelog, roadmap, build status and test results brought up to 0.67.0 in the repository.
- Windows SyntaxWarning: not reproduced in the current tree under cp1254 with warnings as errors; monitored.
- Tests: 381 run, all passing.

## 0.66.0 — Word reverser example
- `examples/uygulamalar/kelime_ters.can`: reverses a word read with `istem`, using a loop that counts down and text indexing. Tested and listed in the guide.
- Tests: 382 → 381. A wrong starting index fails the test.

## 0.65.0 — Turkish case rules
- `büyük_harf`/`upper` and `küçük_harf`/`lower` follow Turkish rules: `i` → `İ`, `ı` → `I`, `I` → `ı`, `İ` → `i`. Decided in `docs/decisions/0015-turkish-case.md`; it closes the limit recorded in 0014.
- One shared mapping for the interpreter and the IR, so the four engines agree.
- Behaviour change: `büyük_harf("i")` is now `İ` (it was `I`).
- Tests: 382 → 381. Removing the Turkish mapping fails the test.

## 0.64.0 — Upper and lower case for text
- `büyük_harf(metin)` / `upper(text)` and `küçük_harf(metin)` / `lower(text)`. Decided in `docs/decisions/0014-text-case.md`. No capability needed.
- Two IR operations (`text_upper`, `text_lower`) follow the pattern of the conversion operations; the evaluator, the VM and bytecode use them the same way.
- Known limit, recorded: Python's Unicode case mapping is used, so Turkish `i`/`ı` rules are not applied (`i` becomes `I`).
- Tests: 379 → 381. An operation that returns upper case for lower fails the test.

## 0.63.0 — Prime check example
- `examples/uygulamalar/asal_mi.can`: says whether a number is prime, using `%` and a loop that stops early with `kır`. Tested with the number 9 (a composite) and listed in the guide.
- Tests: 379 → 378. A loop bound changed to `<` fails the test.

## 0.62.0 — Sum-until-zero example
- `examples/uygulamalar/sayi_toplam.can`: reads numbers with `istem` until 0, then prints the total. Uses `kır` to leave the loop. Tested and listed in the guide.
- Tests: 379 → 378. Removing the stop check fails the test.

## 0.61.0 — Palindrome example
- `examples/uygulamalar/palindrom.can`: reads a word with `istem` and says whether it reads the same backwards. Tested and listed in the guide.
- Tests: 379 → 378. An inverted comparison fails the test.
- Open: a SyntaxWarning about an invalid escape sequence shows in some Windows runs; its source was not located. CI is green.

## 0.60.0 — Temperature converter example; Windows test fix carried forward
- `examples/uygulamalar/sicaklik_donustur.can`: converts Celsius to Fahrenheit, reading the value with `istem`. Tested and listed in the guide.
- Test files: child processes and expected files use UTF-8 explicitly (the Windows CI fix from commit b1f3ca6, now in the source tree).
- Tests: 379 → 378. A changed formula fails the test.

## 0.59.0 — Grade average example
- `examples/uygulamalar/not_ortalamasi.can`: asks how many grades, reads them with `istem`, prints the average as a decimal. Tested with its input and listed in the guide.
- Tests: 379 → 378. A wrong divisor in the average fails the test.

## 0.58.0 — Guessing game example
- `examples/uygulamalar/sayi_tahmin.can`: a guessing game that prompts for a guess (`istem`), answers "Daha büyük" or "Daha küçük", and stops with `kır` on the right number. Tested with its input and listed in the guide.
- Tests: 379 → 378. A flipped comparison in the game fails the test.

## 0.57.0 — Fibonacci app; example tests now check prompts
- `examples/uygulamalar/fibonacci_say.can`: asks how many Fibonacci numbers to print (`istem`), then prints them. Listed in the guide.
- The example-app test now records prompts and output in one stream, so a prompt that gets a line break fails the test.
- Tests: 379 → 378.

## 0.56.0 — Example apps, tested
- `examples/uygulamalar/`: four small programs that do real work: factorial (recursion), a calculator (`--allow console.read`), a word counter (`--allow console.read`), and a note file (`--allow filesystem.read,filesystem.write`). Each has its expected output; the test suite runs them with the input and grants they need, on the interpreter and, where they lower, on the VM.
- The guide (`docs/baslangic.md`) lists them.
- Tests: 378 → 378. A mutant that changes the factorial's recursive step fails the test.

## 0.55.0 — Debugging section in the guide, tested
- `docs/baslangic.md` has a debugging section with a type error and an undefined name. The error text in the guide is compared with the message CAN really raises, including the line and column.
- Tests: 377 → 377. A changed column number in the guide fails the test.

## 0.54.0 — Input in the guide, tested
- `docs/baslangic.md` has an input section: `satır_oku`, `tam_oku`, `ondalık_oku`, `istem`. Each example shows the typed input and the printed text.
- `tests/test_tutorial_input.py` runs those examples with the typed input and checks the printed text, including the prompt on the same line.
- The guide's code-block parser no longer runs from one block into the next.
- Tests: 376 → 376. A changed expected output in the guide fails the test.

## 0.53.0 — Prompts: `istem`
- `istem(metin)` / `prompt(text)`: writes the text without a line break, flushes, then reads one line and returns it as text. It needs `console.write` and `console.read`. Decision 0013 accepted.
- All four engines share one prompt sink, so tests can capture the prompt; the command line writes it to standard output.
- Tests: 372 → 375. A mutant that adds a line break after the prompt fails the tests, including a command-line test that checks the exact output.

## 0.52.0 — Reading a decimal; prompt text decided
- `ondalık_oku()` / `read_float()`: reads a line as a decimal number, with the same `console.read` capability. Text that is not a decimal, and values that are not finite (`inf`, `nan`, `1e999`), stop the program. Decided in `docs/decisions/0012-decimal-input.md`.
- Prompt text (`istem`) is only a proposal: `docs/decisions/0013-prompt-text.md` (status proposed). It needs output without a line break, which changes the console sink; not implemented.
- Tests: 367 → 371. A mutant that accepts non-finite decimals fails the tests.

## 0.51.0 — Reading a whole number
- `tam_oku()` / `read_int()`: reads a line and returns it as a whole number, using the same `console.read` capability as `satır_oku()`. Text that is not a number stops the program with the text it read. Decided in `docs/decisions/0011-integer-input.md`.
- Built from the existing parts: a console read, then the `tam_sayı` conversion.
- Prompt text and decimal input are still open.
- Tests: 364 → 366. A mutant that skips the conversion fails the tests.

## 0.50.0 — Tutorial that is tested
- `docs/baslangic.md`: a beginner's guide in Turkish. Every example that needs no extra permission runs in the test suite, and its printed output is compared with the text shown in the guide.
- The examples that need `--allow` (files, input) are shown but not run by the test; their own tests cover them.
- Input helpers (numbers, prompts) were planned for this step; they are deferred to a later decision record.
- Tests: 363 → 363. A changed expected output in the guide fails the test.

## 0.49.0 — Reading a line from the user
- `satır_oku()` / `read_line()` returns one line of input as text. It needs the new capability `console.read`, which the command line does not grant by default (pass `--allow console.read`). Decided in `docs/decisions/0010-console-input.md`.
- All four engines share one input source (`reader`), so tests can feed fixed lines. End of input is a runtime error.
- Tests: 358 → 361. A mutant that reads without the grant fails the denial test.

## 0.48.0 — A new line that starts with `(` is a syntax error
- A call continues only on the same line. A `(` at the start of a new line after a finished statement is no longer read as a call on the previous result; it is a syntax error that says so. Decided in `docs/decisions/0009-line-breaks-and-calls.md`.
- Calls with arguments spread over several lines are unchanged.
- Tests: 355 → 357. A mutant without the line rule fails the test.

## 0.47.0 — Calling the result of a call
- `ver()(3)` and `ver()(3)(4)`: a call can be followed by another call when the result is a function value. Decided in `docs/decisions/0008-calls-on-call-results.md`.
- Fixed: a named function used as a value had no body attached, so it could not be called after being returned (0005 gap). It now carries its body.
- Known limit: a new line that starts with `(` after a call is read as a call on that call (the grammar has no statement terminator).
- Tests: 351 → 354. A parser mutant that refuses the call-on-result is caught.

## 0.46.0 — Calling an anonymous function in place
- `(fn(x: tam): tam ... end)(3)`: an anonymous function can be called where it is written. Arguments are checked like any other call. Decision 0007 updated.
- The interpreter's call code is now one method (`invoke`), shared by named calls and in-place calls.
- Calls on other expressions (such as the result of a call) are not part of this step.
- Tests: 349 → 350. A mutant that skips the argument check for in-place calls fails the tests.

## 0.45.0 — Anonymous functions
- `fn(x: tam): tam ... end` is a function value, written where a value is expected. Decided in `docs/decisions/0007-anonymous-functions.md`.
- It is a closure (captures values by copy, cannot write captured variables) and must declare all its types. It runs on all three engines.
- The rule against writing a captured variable is now applied by lowering too, so the interpreter and the IR agree.
- Not yet: calling an anonymous function directly without a name; recursion.
- Tests: 342 → 348. A mutant that removes the write check from lowering fails the tests.

## 0.44.0 — Nested functions in the IR
- A nested function is lifted to a top-level IR function whose first parameters are the captured values. Where it is written, a `make_closure` instruction builds the closure value. Calls through the value add the captured values in front of the arguments.
- New runtime closure value in the IR evaluator, the VM (`MKCL`) and bytecode (`CALLV` accepts closures). The verifier checks captured operands against the lifted function's parameters and derives the closure's type.
- Nested functions no longer fall back to the interpreter under `auto`; they run on the VM.
- A nested function that calls itself is refused by both engines. Anonymous functions and capture by reference remain open (decision 0006).
- Tests: 340 → 341. A mutant that drops captured values in the IR evaluator fails the closure tests.

## 0.43.0 — Nested functions capture values (interpreter)
- A function written inside another function captures the values visible at that point, as copies. Decision 0006, the narrow case.
- Writing a captured variable inside the nested function is refused when it is defined. Each call gets a fresh copy of the captured values.
- Runs on the interpreter only. The lowered subset refuses nested functions, so `auto` falls back to the interpreter.
- Deliberate simplifications: captures every visible value (not only the used names); a nested function cannot call itself by name.
- Tests: 334 → 339. A mutant that captures a live scope fails the closure tests.

## 0.42.0 — Closures: decision record (not implemented)
- `docs/decisions/0006-closures.md` (proposed): closures capture the variables they use, by value, when the function value is created; the IR gets captured values as operands of a `make_closure` instruction. Capture by reference and anonymous function syntax are left open.
- A test checks that a proposed record has no indented example that the suite would run.
- No language behaviour changed in this release.
- Tests: 333 → 333.

## 0.41.0 — Functions as values
- A top-level function can be passed as an argument, stored in a `let`, returned, and called through its name. The type is written `işlev(T...): R`. Decided in `docs/decisions/0005-function-values.md`.
- Works on the interpreter, the VM and in bytecode files. The IR has a `call_value` opcode; `CANType` carries a signature for function types; the verifier checks that a function value names a real function with exactly its signature.
- Only fully typed functions can be values. Function values cannot be compared with `==`. No closures.
- Parser: `int`/`float`/`bool`/`text` are read as their Turkish names (`tam`, `ondalık`, `mantıksal`, `metin`), so both spellings give the same type.
- Tests: 324 → 332. A mutant that skips the signature check on declarations fails the tests.

## 0.40.0 — Decision: functions as values (no code yet)
- `docs/decisions/0005-function-values.md`: top-level functions can be passed, stored and called through a name; a function type is written `işlev(T...): R`; no closures. The example is fenced because it does not run yet.
- `tests/test_decisions_present.py` checks that every numbered decision record has a title and a status line.
- No language behaviour changed in this release.
- Tests: 322 → 323.

## 0.39.0 — Indexing text
- `metin[i]` returns the character at `i` (zero-based, whole number, inside the text; negative is an error). Decided in `docs/decisions/0004-text-indexing.md`.
- The lowered subset accepts it, using the existing `list_get` opcode; the result is text. For-each works on text as a consequence.
- Text indexing counts code points, so Turkish letters are one character in every engine.
- Text stays immutable: `s[0] = "x"` is refused.
- Tests: 318 → 322. A verifier mutant that refuses text indexing fails the tests.

## 0.38.0 — The decision records are tested
- Each decision record in `docs/decisions/` has a runnable example. `tests/test_decision_examples.py` checks that each example prints what its decision says, and that the VM agrees with the interpreter wherever the example lowers.
- A mutant that makes `devam` a no-op fails the decision tests.
- Tests: 315 → 317.

## 0.37.0 — break and continue in the lowered subset
- `kır` and `devam` now lower to IR edges (decision in `docs/decisions/0003-break-continue-in-ir.md`). Each break adds an edge to the loop exit, each continue an edge to the header. The exit and header phis take each variable's value on every incoming edge.
- Loops without break or continue lower exactly as before.
- Programs with `kır`/`devam` now run on the VM under `auto` and under `--engine vm`. Output matches the interpreter, including variable values after the loop.
- Tests: 312 → 314. A mutant that ignores break edges fails the tests.

## 0.36.0 — break and continue
- `kır`/`break` and `devam`/`continue` leave or advance the innermost while or for-each loop. Only inside a loop body; a function starts with no loop open. Decided in `docs/decisions/0002-break-continue.md`.
- They run on the interpreter. The lowered subset refuses them with a clear message, so `auto` falls back to the interpreter and `--engine vm` reports the limit.
- The for-each loop now advances its index at the start of each turn, so `devam` cannot skip the advance.
- Tests: 304 → 311. A mutant that makes `devam` a no-op fails the tests.

## 0.35.0 — for-each loops over lists
- `her x içinde liste ... son` and `for x in liste ... end`. Decided in `docs/decisions/0001-for-each.md`.
- The parser rewrites the loop into existing statements: the list is bound once, an index counts to `uzunluk(list)`, and the body starts with `let x = list[index]`. The interpreter, the checker, lowering and the VM need no changes.
- The list is read once at the start: changing the list's variable inside the loop does not change the iteration.
- New keywords: `for`, `her`, `in`, `içinde`. A loop variable that shadows an outer name is a shadowing error in the lowered subset.
- Acceptance program `for_dongusu` runs on all engines. A mutant that re-evaluates the list on every turn fails the for-each tests.
- Tests: 295 → 303.

## 0.34.0 — The typing doc is tested
- `tests/test_docs_examples.py` runs every code block in `docs/typing.md` through the interpreter, and checks that the function example also lowers. A doc that drifts from the language now fails the suite.
- Tests: 293 → 294.

## 0.33.0 — Test hygiene and Windows preparation
- The sandbox root is created on first use, not when an interpreter is built. Building a program no longer touches the disk, and the test suite no longer leaves `.can_sandbox*` folders in the working directory.
- The CLI never crashes on a character the console code page cannot show (a Windows pipe in cp1254). A test simulates this and fails without the fix.
- Checked, no change needed: CRLF source files lex correctly; the symbolic-link test skips where links need privileges.
- Tests: 291 → 292.

## 0.32.0 — CI plan and typing modes
- `.github/workflows/test.yml`: the suite on Ubuntu and Windows, Python 3.10 and 3.12, a deep fuzzing run, and the example programs. The file is valid YAML and its commands pass locally. It has not been run on GitHub from this environment, so treat the CI as unverified until it runs.
- `docs/typing.md`: declared, inferred and dynamic types, and which engine runs a program.
- Tests: 291 → 290.

## 0.31.0 — Deep fuzzing and a fallback acceptance program
- `CAN_FUZZ_FACTOR=N` multiplies the number of fuzzed inputs (same seeds, so failures reproduce). The default is 1.
- `geri_donus_yorumlayici`: a variable without a declared type changes type. The interpreter allows it, lowering does not. The acceptance test checks that `auto` falls back to the interpreter and prints the expected output.
- Tests: 290 → 290.

## 0.30.0 — More acceptance programs
- `ic_ice_fonksiyonlar`: untyped functions whose parameter and return types are inferred from call sites, run on the interpreter, the VM and as bytecode.
- `proje2`: a project whose imported module writes and reads a file in the sandbox. The test runs a copy in a temporary directory with grants, so the repository is not written to.
- Tests: 289 → 289.

## 0.29.0 — Seeded fuzzing of the untrusted inputs
- `tests/test_fuzz.py`: seeded (reproducible) mutation tests for the source parser, lowering and checker, the interpreter, the bytecode decoder and the project loader. Each input must succeed or raise a CAN error.
- The fuzzing found three real bugs, fixed in this release:
  - the bytecode decoder raised `TypeError` for a dictionary key that was a list or dictionary;
  - the project loader raised `TypeError` for a non-text `sandbox`;
  - a NUL character in a project or import path raised `ValueError` from the OS.
- The source front end, lowering and the interpreter held up.
- Tests: 284 → 288.

## 0.28.0 — Acceptance programs
- New `examples/acceptance/`: five whole programs with expected output: Fibonacci, bubble sort on `liste[tam]` (uses list element assignment), text joining on `liste[metin]`, sandboxed file I/O (grants in `dosya.grants`), a type error that must report line 4, and a project with an import.
- `tests/test_acceptance.py` runs each program on the interpreter, on `auto`, and as encoded-decoded-verified bytecode on the VM, and compares the output with the expected file. The error program must report its line. The project runs through the CLI.
- A mutant that flips `>` in the VM fails the acceptance test, so these programs catch semantic breaks in common code.
- Tests: 281 → 284.

## 0.27.0 — Front end split into `compiler/`
- `runtime.py` was 590 lines and mixed the front end with the interpreter. It is now split:
  - `can/compiler/lexer.py`: keywords, token patterns, `lex`
  - `can/compiler/ast.py`: `Expr`, `Stmt`
  - `can/compiler/parser.py`: `Parser`
  - `can/runtime.py`: the interpreter, environments and declared-type checks (313 lines)
- `runtime.py` still re-exports `Parser`, `lex`, `Token`, `Expr`, `Stmt`, so existing imports keep working. A structure test checks that the re-exports are the same objects.
- Internal imports (lowering, the engine, imports) now use the new modules directly.
- No behaviour change. A static undefined-name scan of the new modules found nothing.
- Tests: 279 → 281.

## 0.26.0 — Imports between project files
- New keyword `içe_aktar` / `import` with a file name: `içe_aktar "lib.can"`. Imports are expanded before the program runs, for both the interpreter and the VM.
- Only function definitions can be imported. Top-level code in an imported file is an error; importing never runs code.
- Paths are relative to the project root, must end in `.can`, and must stay inside the root. Cycles are errors. A file is imported once. A function name may be defined only once across the files.
- Without a project root (for example in a program run from a string), an import is refused.
- The interpreter gained `run_statements`, and lowering gained `lower_statements`, so both take parsed programs.
- Tests: 269 → 279.

## 0.25.0 — Project files (`.canproj`)
- New `can/project.py`: a JSON project file with `format` (`canproj-v1`), `name`, `version`, `entry`, optional `sandbox` and `permissions`. Unknown fields, wrong formats, unknown permissions and missing entry files are errors.
- `entry` and `sandbox` must be relative paths inside the project directory. Absolute paths and `..` are refused.
- `permissions` are requested capabilities only. Running a project warns about each requested capability that the command line did not grant. The manifest never grants anything.
- `can <proje.canproj> [--allow ...]` runs the entry file. `can compile <proje.canproj> -o out.canbc` compiles it.
- Not yet: several source files per project (there is no import system yet, so one entry file per project).
- Tests: 260 → 269. Removing the containment check fails the project tests.

## 0.24.0 — Bytecode from the command line
- `can compile <dosya.can> -o <dosya.canbc>`: lowers the program, compiles it and writes the binary bytecode. A program outside the lowered subset is refused and no file is written.
- `can <dosya.canbc> [--allow ...] [--sandbox ...]`: decodes and verifies the file, then runs it on the VM. Console output is granted by default, as for `.can` files.
- Tests: 256 → 260. The compiled file and the source produce the same output; a corrupted file exits with an error.

## 0.23.0 — Binary bytecode format
- New `can/bytecode_format.py`: `encode` and `decode` for compiled bytecode. The file starts with the magic `CANB` and a u16 version (1). Values are tagged binary (int64, float64, UTF-8 text, types, tuples, lists, dicts).
- `decode` treats its input as untrusted: magic, version, lengths, tags, UTF-8 and finite floats are checked, and trailing bytes are rejected.
- `verify` checks the bytecode itself: opcodes and operand counts, jump targets, slot indexes, function indexes, call arity, system call names and argument counts, and that every function ends in a jump or a return. `decode` always runs it.
- A decoded module runs on the VM and produces the same output as the compiled one.
- Not yet: a CLI command to write or run `.canbc` files; the format is library-only.
- Tests: 240 → 256. A decoder that skips the verifier fails the bytecode format tests.

## 0.22.0 — Dominance analysis in the IR verifier
- A value is visible where its definition dominates the use: the defining block dominates the using block, or the definition comes earlier in the same block. Before, visibility followed the order of blocks in the list, which rejected some valid uses that come through a back edge or from a block listed later.
- Blocks are checked in reverse postorder, so types are known before they are used.
- A phi's incoming value must dominate its incoming block.
- An unreachable block is an error.
- Lowering output already satisfied these rules; all 234 earlier tests still pass.
- Tests: 234 → 240. Removing the visibility check fails the dominance tests.

## 0.21.0 — One table for the built-in functions
- `rules.py` now holds the built-in functions: arity, argument kinds and result type, with aliases (`len`, `to_int`, `read_text`, ...). The AST checker and lowering both use it. Lowering only chooses the IR to emit.
- Removed the duplicated builtin tables from `typecheck.py` and `lower.py`, and the unused `fs_builtin` helper.
- A sweep test checks every built-in name, every arity 0–2 and every argument type from a pool of five: lowering accepts exactly what the table accepts, with the table's result type.
- Message texts are unchanged where tests depend on them.
- Tests: 231 → 234.

## 0.20.0 — One table for the operator rules
- New `can/rules.py`: the operator and unary type rules. The AST checker and lowering both call it. Before, the rules were written twice.
- A sweep test checks every operator against every pair of the four scalar types: lowering accepts exactly what the rules accept, with the rules' result type. A mutant that changes one rule fails the sweep.
- Builtin argument tables still live in the checker and in lowering; moving them into the table is the next step.
- Tests: 227 → 231.

## 0.19.0 — AST type checker before lowering
- New `can/typecheck.py`. It applies the lowering's type rules on the AST, before any IR is built. Errors come with positions and the prefix `tür uyuşmazlığı`.
- It reports only when the types involved are known. Unknown types are left for lowering, so an uninferable parameter still says `tür gerekli`.
- Its errors are `LowerError`s, so the engine still falls back to the interpreter for a program the checker rejects; the interpreter then reports the same line.
- Lowering keeps its own checks as a second line of defence.
- Message changes: some lowering messages now come from the checker (`... türler uyuşmuyor ...`, `... bu türde desteklenmiyor ...`). Affected tests were updated.
- Tests: 218 → 227. Disabling the checker fails the typecheck and lowering tests.

## 0.18.0 — Column numbers and expression positions
- Tokens carry a column. Every expression node and statement records its line and column.
- Errors are located at the innermost expression: `3. satır, 8. sütun: Tanımsız değişken: zorunlu`. Statement-only locations (`3. satır: ...`) still appear when the expression has no position.
- Applies to the interpreter and to lowering. Syntax errors keep their line.
- Message format change: located errors now have `, M. sütun` when a column is known. Tests that matched `N. satır:` exactly were updated to match the line prefix.
- Tests: 218 → 219. Ignoring columns fails the location test.
- Limit: positions are the start of an expression, not the exact operator; multi-line string tokens report their first line.

## 0.17.0 — Source line numbers in errors
- Statements now carry their source line. Runtime and lowering errors start with `N. satır:`. The innermost statement wins, so an error inside a function body reports the line in the body.
- Syntax errors already had lines; they are unchanged.
- Fallback errors are located too: a program that falls back to the interpreter reports the interpreter's line.
- Decision: the REPL stays on the interpreter. Its state persists between lines, and a line is not a whole program.
- Tests: 210 → 218. Removing the interpreter's line prefix fails 4 location tests.

## 0.16.0 — Type inference for untyped parameters and returns
- New `can/infer.py`. An untyped parameter gets the type its call sites agree on. Two different types at call sites are an error. A function that is never called gets no type (as before).
- An untyped function that returns a value gets that value's type. A function with no value returns is void.
- Bare `liste`/`list` parameters are inferred from call sites. `let x: list = ...` accepts any list value; the element type comes from the value.
- Lowering still checks every call, operator and condition, so a wrong inference can only make a program fall back to the interpreter.
- All five shipped examples now lower and run on the VM (`--engine vm`). Their output matches the interpreter.
- Tests: 200 → 210. Disabling the inference fails 7 tests.
- Changed expectations: a function returning a value without a declared return type now lowers (its type is inferred), instead of being rejected.

## 0.15.0 — Engine selection for `can <file>`
- New `can/engine.py`. `auto` (default): lower the file to CAN IR and run it on the VM when it is inside the lowered subset; otherwise run it on the interpreter. `interp` forces the interpreter, `vm` forces the VM (error outside the subset).
- Only `LowerError` (valid CAN outside the subset) falls back. Syntax and IR validation errors still surface.
- CLI: new `--engine` option. The REPL stays on the interpreter, because its state persists between lines.
- Printing (`console.write`) is granted by default in the CLI, because the VM path gates it and printing to one's own terminal is low risk. The library default stays strict (no grants).
- Examples: `can_features.can` and `filesystem_demo.can` run on the VM and match the interpreter. The other three use untyped parameters and stay on the interpreter.
- Known difference: resource budgets differ (interpreter step budget vs VM step budget). Results match for the programs tested; budget errors are not compared.
- Tests: 192 → 200.

## 0.14.0 — Conditions take bool only
- `eğer`, `iken`, `değil`, `ve`, `veya` now require bool operands in the interpreter, as in IR. There is no truthiness any more: `eğer 1`, `iken 0`, `değil 0`, `1 ve doğru` are type errors.
- The shipped examples already use bool conditions and are unchanged.
- Parity: the interpreter and IR now agree on the operator and condition rules for the subset they share.
- Tests: 189 → 192. Restoring truthiness in the interpreter fails the condition tests.
- Still open: the CLI runs the interpreter. Choosing the engine is the next decision.

## 0.13.0 — One set of operator type rules
- Decision: no implicit conversion between `tam` and `ondalık`. The interpreter now rejects mixed operands (`1 + 2.5`, `2.5 * 2`, `1 == 1.0`), like IR already did.
- The interpreter follows the IR rules: `/` only on ondalık (use `10.0 / 4.0`), `%` only on tam, `+` and ordering on tam/ondalık/metin, `-` and `*` on tam/ondalık, `==`/`!=` only between values of the same type. Lists cannot be added with `+` in either engine.
- Explicit conversions (`ondalık_sayı`, `tam_sayı`, `metin_yap`) are the way to mix types.
- Not changed yet: `ve`/`veya` in the interpreter still accept any value (truthiness); IR requires bool. This is the next parity gap.
- Tests: 186 → 189. Seven typing tests fail if the interpreter's operator rules are removed.

## 0.12.0 — Interpreter and IR agree
- Integers are 64-bit in the interpreter too. Before, the interpreter allowed up to 4096 bits (the Shield limit) while IR traps at 64. Both now trap at 64 bits.
- Functions no longer see top-level variables in the interpreter. Before, they could read them; IR never could. Functions now get only their parameters.
- New `tests/test_parity.py`: programs print the same in the interpreter, IR and VM; overflow and global access trap in every engine. Two mutants (64-bit check, global environment) are caught.
- Known gap (kept on purpose for now): the interpreter accepts mixed int/float arithmetic (`2.5 * 2`); IR rejects it at lowering. A language decision is needed: implicit promotion or an error.
- The CLI still runs the interpreter. Switching it to IR/VM is a later decision, now much smaller.
- Tests: 183 → 186.

## 0.11.0 — Top-level code in lowered programs
- A program's top-level statements (`let`, `yazdır`, `if`, `while`, calls, assignments) now lower into one entry function, `__can_toplevel__`. Run it with `IREvaluator(module, ...).call(TOPLEVEL, [])`.
- Matches the interpreter on the rules that matter: a function must be defined before the top-level code calls it (the interpreter fails otherwise); functions cannot read top-level variables. Both are lowering errors.
- `return` at top level is rejected at lowering.
- The name `__can_toplevel__` is reserved.
- Tests: 174 → 183. A mutant that removes the call-order check is caught.
- Still missing: the default engine is still the AST interpreter. Known difference: the interpreter lets functions read globals; lowered programs reject that.

## 0.10.0 — List element assignment (value semantics)
- Syntax: `xs[i] = v`. Both the interpreter and lowered programs use value semantics: the variable gets a new list, and other variables that held the old list keep it. Verified with an aliasing test (`let b = a; b[0] = 9` leaves `a` unchanged).
- IR opcode `list_set` is copy-on-write: it returns a new list and never changes its input. The verifier checks container kind, index type and element type. The evaluator and the VM bounds-check the index.
- Interpreter: index assignment checks bounds (negative and too large) and, when the variable has a declared type, the element type.
- Known difference: undeclared lists in the interpreter are dynamic, so `xs[0] = "a"` is allowed there. Lowering rejects it.
- Tests: 168 → 174 (+ one test file, test_list_mutation). A mutant that updates the list in place is caught by the aliasing test.
- Still missing: top-level code in lowered programs. The default engine is still the AST interpreter.

## 0.9.0 — Filesystem builtins in lowered programs
- Lowered: `dosya_oku`/`read_text`, `dosya_yaz`/`write_text`, `dizin_listele`/`list_directory` (0 or 1 argument). They lower to the system calls `fs.read`, `fs.write`, `fs.list`.
- System calls now carry a result type and an argument arity table (`SyscallSpec`). The verifier checks both.
- New `ir/host.py`: one place where system calls touch the outside world. It checks the grant first, then uses the same `SandboxFileSystem` adapter as the interpreter, so path, symlink, size and UTF-8 rules are identical. The evaluator and the VM both use it.
- Evaluator and VM take `sandbox=` (the root directory). File calls without a root trap.
- Bug fix: reading a missing file raised a raw `FileNotFoundError` (the adapter called `resolve(strict=True)` before its own check). It now raises the adapter's "bulunamadı" error in every engine.
- `IRRuntimeError` moved to `ir/core.py` so host and evaluator share it.
- Tests: 156 → 168. A host-check mutant is caught.
- Still missing: list mutation, top-level code in lowered programs. The default engine is still the AST interpreter.

## 0.8.0 — Conversion builtins in lowered programs
- Lowered: `metin_yap`/`to_string` (any scalar or list to text), `tam_sayı`/`to_int` (text, bool, int, float to int), `ondalık_sayı`/`to_float` (text, bool, int, float to float).
- New IR opcodes `to_text`, `to_int`, `to_float`. The evaluator and the VM share one `convert` function that mirrors the interpreter's builtins. Numeric text is bounded to 128 characters; non-finite results and 64-bit overflow trap.
- `tür`/`type_of` folds to a constant at lowering time, because the type is static. The argument is still evaluated, so calls inside it still run.
- Builtins win over user functions with the same name, as in the interpreter (unchanged rule).
- Tests: 149 → 156. A mutant that drops the numeric text length bound is caught.
- Still missing: list mutation, `dosya_*` builtins (need the filesystem capabilities in the IR), top-level code in lowered programs. The default engine is still the AST interpreter.

## 0.7.0 — List types in signatures and declarations
- Type syntax `liste[tam]`, `liste[ondalık]`, `liste[mantıksal]`, `liste[metin]` (English `list[int]`, `list[text]` also work) for parameters, return types and `let` declarations. Nested lists are not supported.
- Lowered functions can take and return lists. The IR checks element types at call sites and at run time (evaluator and VM).
- Interpreter: list-typed parameters, return values and declarations check every element. Bare `liste` still means "any list" in the interpreter; the lowering needs `liste[...]`.
- Tests: 138 → 149. A mutant that skips the list-argument element check is caught.
- Still missing: list mutation, builtins other than `uzunluk`/`len`, top-level code in lowered programs. The default engine is still the AST interpreter.

## 0.6.0 — Lists and length in lowered programs
- New IR type: `ARRAY` with a scalar element type (`CANType.element`). Serialized as an optional `element` field.
- New IR opcodes: `list_make` (list literal), `list_get` (indexing, bounds-checked at run time), `len` (length of a list or text). The verifier checks element types, index types and container kinds.
- Lowering: list literals, `xs[i]`, `uzunluk(x)` and `len(x)` (builtins win over user functions, as in the interpreter). Lists print through `console.print`.
- Interpreter: negative list indexes are now rejected. Before, Python wraparound made `xs[-1]` return the last element. IR and VM reject negative indexes too.
- Limits: list parameters and return values are not supported (no type syntax for them yet). Empty list literals are rejected (no element type to infer). Lists are not mutable from the lowered subset.
- Tests: 124 → 138. A VM mutant without the bounds check is caught.
- Still missing from the lowered subset: list parameters and returns, builtins other than `uzunluk`/`len`, top-level code. The default engine is still the AST interpreter.

## 0.5.0 — Text in lowered programs
- Text (`metin`/`text`) lowers: string literals, `+` concatenation, `==`, `!=`, and ordering (`<`, `<=`, `>`, `>=`). Text parameters and return values are supported.
- Printing text lowers to `console.print`. Output matches the interpreter.
- The verifier allows `add` on text only. Other arithmetic on text is rejected. Text values in calls are checked by the evaluator and the VM.
- Concatenation is bounded (1,000,000 characters) in the evaluator and the VM.
- Tests: 115 → 124. Two earlier rejection tests were updated: text is now supported, and lists are the new unsupported example.
- Still missing from the lowered subset: lists, builtins (`uzunluk`, `metin_yap`, ...), top-level code. The default engine is still the AST interpreter.

## 0.4.0 — System calls and printing from lowered programs
- New IR opcode `syscall`. Each system call names the capability it needs (`can/ir/syscalls.py`). The verifier requires the module to declare that capability.
- `console.write` capability added to CAN Shield. The runtime needs a separate grant to run a call. A declaration alone never authorizes anything.
- `yazdır`/`print` of int, float or bool now lowers to `console.print`. Lowered modules declare `console.write` automatically.
- `ve`/`veya` whose right side calls a function now short-circuit with control flow, like the interpreter. Expressions without calls stay eager.
- IR evaluator and VM accept `granted` and `output` arguments. Without a grant, a print traps.
- Tests: 107 → 115. A mutant with short-circuit disabled fails the and/or tests.
- Known gap: the default engine is still the AST interpreter. Lowered programs can now print, but only the subset above lowers.

## 0.3.0 — Bytecode and stack VM for lowered CAN
- New `can/bytecode.py`: compiles verified CAN IR to stack bytecode and runs it in a VM. Same overflow, division and budget rules as the IR evaluator (shared code).
- Phi nodes become moves on edges. Moves are staged on the operand stack, so phis that swap values stay correct. Conditional branches whose targets need phi moves use edge stubs.
- `disassemble()` prints the bytecode for debugging.
- Tests: the VM matches the IR evaluator and the interpreter on all 10 lowering programs, and on a swap-phi program. The swap test was checked against a mutant with naive sequential moves: the mutant fails, the real VM passes.
- Limits: the VM runs only the lowered subset. The interpreter is still the default engine. There is no binary bytecode format yet.
- Tests: 99 → 107.

## 0.2.0 — AST → CAN IR lowering with type checking
- New `can/lower.py`: lowers typed `fn` definitions to CAN IR. It type-checks while lowering. There is no separate AST type-checker pass yet.
- Typed function signatures: `fn name(a: tam, b: float): bool`. Parameter types are required for IR. The interpreter now also checks parameter and return types at call time.
- Lowering covers let/assign, if/else, while, return, calls, + - * / % comparisons, and/or/not, with variables in SSA form. Branch joins and loop headers use `phi`.
- CAN IR 1 gained `phi` and a `TypeOperand`. The verifier checks phi placement, that incoming blocks equal the predecessors exactly, and the incoming types. Phi incoming values are checked against the whole function, so loop back edges pass.
- New `can/ir/eval.py`: a reference evaluator for IR. It traps on 64-bit overflow, division by zero, and step or depth budgets.
- Tests check that IR results match the tree interpreter for 10 programs (loops, nested loops, recursion, floats, bools, negative modulo, void calls).
- Bug fix (since 0.3): `if` without `else` was a syntax error ("'son' bekleniyordu"). The parser consumed `end` twice.
- Version bumped to 0.2.0. The project was renamed to CAN in 0.1.0.
- Tests: 72 → 99.

## 0.1.0 — CAN (renamed from OMNIX 0.4.0)
- Renamed OMNIX → CAN: package `can`, CLI `can`, extension `.can`, manifest `can.permissions.json` (format `can-capabilities-v1`), sandbox `.can_sandbox`, Studio, docs, tests, examples.
- Kept: bilingual interpreter, typed variables, lists, functions, if/while, CAN Shield limits, capability-gated filesystem API, Studio permission dialog.
- CAN IR 1 model, verifier and JSON serializer with schema checks.
- `can migrate <old> <new>`: non-destructive OMNIX → CAN project copy.
- Runtime: capability errors report the permission message (previously wrapped as a "conversion error").
- Manifest loader accepts the legacy `omnix-capabilities-v1` id only for migration. It still grants nothing.
- Removed `load`/`store` from the IR opcode set until a pointer type model exists.

## 0.4.0 — OMNIX (historical)
- Capability-gated, sandbox-rooted UTF-8 text-file API. Added `filesystem.list`, bounded file I/O, path and symlink checks, explicit CLI grants, Studio permission dialog.

## 0.3.0 — OMNIX Shield foundation (historical)
- Default-deny capability model, manifest validation, resource limits, security architecture document.
