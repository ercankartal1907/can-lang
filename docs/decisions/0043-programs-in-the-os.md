# 0043 — Writing and running programs inside the OS (0.102.0)

Status: accepted (0.102.0)

**Decision.** The OS gets two shell commands. `duzenle AD` reads lines (prompt `> `) until a single `.` and stores them in the RAM file `AD`. `calistir AD` runs that file with an interpreter written in CAN (`kernel/yorumlayici.can`) that runs on the kernel. `kaydet`/`yukle` keep programs on disk like any file.

**Language the interpreter understands** (a small subset of CAN with the same keywords): `name = expr`, `yaz item, item, ...` (strings in quotes or expressions), `harf expr` (one character), `while expr` / `if expr` / `degilse` (or `else`) / `end` (or `son`), `# comment`. Expressions: integers, variables (up to 8 characters, 128 of them), `+ - * / %`, unary minus, parentheses, `== != < > <= >=` (give 1 or 0). Division and remainder truncate toward zero like C. Errors stop the program and name the line. A run is limited to 3,000,000 steps.

**Why not compile native code inside the OS.** The compiler is Python; porting it is far beyond one step. An interpreter in CAN is small enough to test and gives real programs now. It is slow and has no functions, arrays or strings variables yet; those are candidates for later steps. Running separately compiled binaries is also not done.

**Verified** in v86 only (`tests/test_programs.py`); a mutation in the division loop is caught. Not tried on QEMU or real hardware.
