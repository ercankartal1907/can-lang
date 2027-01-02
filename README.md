# CAN 0.75.0

**One language, every platform.** CAN is an experimental bilingual (Turkish/English) programming language. It began as the OMNIX 0.4 prototype, renamed to CAN. 0.2.0 added lowering from source to a typed intermediate representation (CAN IR), with type checking, and a reference evaluator for that IR. 0.3.0 added a bytecode compiler and a stack VM for lowered programs. 0.4.0 added printing from lowered programs through a capability-checked system call. 0.5.0 added text. 0.6.0 added lists and `uzunluk`/`len`. 0.7.0 added list types in signatures: `liste[tam]`. 0.8.0 added the conversion builtins. 0.9.0 added the filesystem builtins to lowered programs, as capability-gated system calls. 0.10.0 added list element assignment (`xs[i] = v`) with value semantics. 0.11.0 lowers top-level code. 0.12.0 made the interpreter and IR agree on 64-bit integers and function scope. 0.13.0 made them agree on operator types: no implicit int/float conversion. 0.14.0 made conditions and `ve`/`veya`/`değil` take bool only. 0.15.0 lets `can <file>` run on the VM when the program lowers. 0.16.0 infers untyped parameter and return types from call sites. 0.17.0 reports error lines. 0.18.0 adds columns. 0.19.0 added an AST type checker that runs before lowering. 0.20.0 keeps the operator rules in one table. 0.21.0 does the same for the built-in functions. 0.22.0 added dominance analysis to the IR verifier. 0.23.0 added a binary bytecode format whose decoder verifies the bytecode. 0.24.0 added `can compile` and running `.canbc` files. 0.25.0 added `.canproj` project files. 0.26.0 added imports between the files of a project. 0.27.0 split the front end into `compiler/`. 0.28.0 added acceptance programs run on every engine path. 0.29.0 added seeded fuzzing of every input surface. 0.30.0 added acceptance programs for inference and project file I/O. 0.31.0 added a deep fuzzing switch and a fallback acceptance program. 0.32.0 added a CI workflow and `docs/typing.md`. 0.33.0 made the sandbox lazy and hardened the console for Windows pipes. 0.34.0 ran the examples in `docs/typing.md` in the test suite. 0.35.0 added for-each loops over lists (`her x içinde liste ... son`). 0.36.0 added `kır`/`devam` (break/continue) on the interpreter. 0.37.0 lowers them to IR, so they run on the VM too. 0.38.0 tests the examples in the decision records. 0.39.0 added indexing text (`metin[i]`). 0.40.0 decided how functions become values (decision record 0005). 0.41.0 implements it: `işlev(T): R` types, functions passed, stored and returned.

## Status
- Working: bilingual interpreter, typed variables and function signatures, lists, capability-gated file API, CAN Shield limits, CLI, Tkinter IDE (CAN Studio), CAN IR verifier, JSON serializer, IR evaluator, `can migrate`.
- Lowering: typed functions with arithmetic, comparisons, text, lists (`liste[T]` in signatures), if/else, while, calls, print and returns compile to verified CAN IR. Top-level code lowers into `__can_toplevel__`; functions must be defined before they are called, and cannot read top-level variables.
- Not built yet: bytecode, native backends (Windows/Linux), ABI, HAL, network API, CAN OS. See `ROADMAP.md`.
- The interpreter still runs the AST directly. IR is verified and evaluated, and lowered programs can run on the bytecode VM, but neither is the default path yet.

## Language
- Keywords in Turkish and English: `değişken/let`, `yazdır/print` (also `yaz`), `eğer/if`, `değilse/else`, `iken/while`, `fonksiyon/fn`, `döndür/return`, `son/end`, `doğru/true`, `yanlış/false`, `ve/and`, `veya/or`, `değil/not`, `boş/null`
- Types: `tam/int`, `ondalık/float`, `metin/text`, `mantıksal/bool`, `liste/list`
- Typed functions: `fn topla(a: tam, b: tam): tam` with `döndür a + b`
- For-each over lists: `her x içinde xs ... son` (or `for x in xs ... end`).
- Lists with zero-based indexing, `if/else` (with or without `else`), `while`, functions, `return`
- Built-ins: `uzunluk/len`, `metin_yap/to_string`, `tam_sayı/to_int`, `ondalık_sayı/to_float`, `tür/type_of` (all of them lower; `dosya_*` need the `filesystem.*` grants)

## Bytecode (0.3.0)
```python
from can.lower import lower_source
from can.bytecode import compile_module, VM, disassemble

cm = compile_module(lower_source(src))
print(VM(cm).call("fib", [20]))   # 6765
print(disassemble(cm))
```

## List element assignment
```
let xs = [0, 0, 0]
xs[1] = 5      # xs is a new list; other variables holding the old one keep it
```

## List types
```
fn toplam(xs: liste[tam]): tam
    ...
end
```
Element types: `tam`, `ondalık`, `mantıksal`, `metin` (or `int`, `float`, `bool`, `text`). Nested lists are not supported.

## Types
Parameter and return types are optional. Without them, CAN infers the type from the call sites (and from returned values). If the call sites disagree, that is a type error. A function that is never called has no inferred type.

## Lowering to CAN IR
```python
from can.lower import lower_source
from can.ir import IREvaluator, dumps

module = lower_source(open("fib.can", encoding="utf-8").read())
print(IREvaluator(module).call("fib", [10]))   # 55
print(dumps(module))                            # verified JSON IR
```
Type rules at lowering time: parameters and return types are required for IR. `/` is for floats only. Variables declared inside an `if` or `while` cannot shadow outer ones. Expressions are evaluated eagerly, so `ve`/`veya` do not short-circuit. This is safe because IR functions have no side effects.

## CAN Shield 0.75.0
- Default-deny capabilities: `filesystem.read`, `filesystem.write`, `filesystem.list`, `network.connect`, `process.spawn`, `device.*`
- Printing needs `console.write`. Lowered modules declare it. A run needs a separate grant.
- `can.permissions.json` declares requests only. It never grants anything. Grants come from `--allow` or the Studio **İzinler** button.
- File built-ins are sandbox-rooted, UTF-8 only, size-limited, and reject `..`, absolute/drive paths, symlinks and hard links.
- Resource budgets on source size, tokens, parse depth, steps, call depth, integer/string/list size, output size.

## CAN IR 1
- Module, function, basic block, instruction, typed operands (`VarRef`, `FuncRef`, `BlockRef`, `Literal`, `TypeOperand`), constants, capability declarations.
- Instructions: `const`, `phi`, arithmetic, comparisons, `and`/`or`/`not`, `call`, `branch`, `conditional_branch`, `return`.
- Verifier (`can.ir.validate_module`): terminators, operand types and counts, SSA, phi placement and predecessors, undefined values, constant division by zero, integer overflow of literals, call arity and types, branch targets, known capabilities.
- Serializer (`can.ir.dumps` / `loads`): versioned JSON (`"format": "can-ir"`), rejects NaN/Infinity and bool-as-integer, runs the verifier on load.
- Migration registry hook for future IR versions. Only version 1 exists.

## Migration from OMNIX
```bash
python -m can migrate path/to/OMNIX_0.4 path/to/CAN_project
```
Copies a project into a new directory and never changes the source. Renames `*.omnix` to `*.can`, `omnix.permissions.json` to `can.permissions.json` (format converted), `.omnix_sandbox` to `.can_sandbox`. Program text is copied byte for byte. The tool warns about files that still mention OMNIX.

## Run
```bash
python -m can examples/merhaba_tr.can           # auto: VM if the program lowers, else interpreter
python -m can examples/can_features.can --engine vm
python -m can examples/hello_en.can
python -m can examples/can_features.can
python -m can examples/security_demo.can
python -m can examples/filesystem_demo.can --sandbox ./.can_sandbox --allow filesystem.write,filesystem.read,filesystem.list
python -m can compile examples/can_features.can -o features.canbc
python -m can features.canbc      # run verified bytecode
python -m can demo.canproj        # run a project (its entry file, sandboxed)
python -m can              # interactive mode
python -m can.studio       # CAN Studio (Tkinter)
```
Requirements: Python 3.10+. Tkinter for CAN Studio.

## Tests
```bash
python -m unittest discover -s tests -v
```

## Important limitation
CAN 0.75.0 is a Python-hosted prototype. It is not a kernel sandbox, antivirus, native compiler or bootable OS. Path checks reduce common escapes but do not remove every host-level race. Do not run untrusted code on the assumption that it is isolated from the host. See `SECURITY_ARCHITECTURE.md`.

## CAN OS

CAN dilini içinde getiren Ubuntu tabanlı Linux dağıtımı: [os/](os/)
