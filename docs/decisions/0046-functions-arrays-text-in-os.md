# 0046 — Functions, arrays and text in the in-OS language

Status: accepted (0.105.0)

**Decision.** The interpreter in `kernel/yorumlayici.can` (decision 0043) gets three kinds of value and functions:

- **Values:** whole numbers, text (`"..."`) and arrays (`[1, 2, 3]`, `dizi(n)`, `dizi(n, v)`). `+` joins text (a number on either side is turned into text), `==`/`!=` compare text by content and arrays by identity, `a[i]` and `s[i]` index (text gives a one-character text), `a[i] = v` and `m[i][j] = v` assign. Arrays are shared, not copied, when assigned.
- **Functions:** `fn ad(p, q)` (or `islev`) ... `return ifade` (or `don`) ... `end`. They can be called before their definition, recursively, and as a statement. Parameters and assignments inside a function are local; reading a name the function does not have falls back to the globals (so a function cannot change a global number, but can change a global array's elements).
- **Logic:** `and`/`or` (`ve`/`veya`) short-circuit (the side not needed is parsed without running calls or reporting errors), `not`/`degil`.
- **Built-ins:** `uzunluk`/`len`, `dizi`, `ekle(a, v)`, `metin`/`str`, `sayi`/`int`, `kod`/`ord`, `karakter`/`chr`, `parca(s, bas, uz)`, `oku()`/`input()` (a line from the keyboard).

**How.** Each expression function returns the value and writes its type to a fixed address. A variable record keeps the type in its length word. Text and arrays live in an area from 16 MB to 24 MB that starts empty on each run (nothing is freed during a run; the error is "bellek doldu"). A call saves the parser state on the native stack and runs the body with its own frame of variable records. Call depth is limited to 100.

**Native change.** A call into the interpreter is about ten native calls deep, which hit the native call-depth limit (256). On the `bare` platform the kernel stack now starts at 0x800000 (2 MB, 0x600000–0x800000) and the limit is 3000; the boot sector still uses 0x90000 until it jumps to the kernel. Other platforms keep 256.

**Limits.** Names are at most 8 characters, 1024 variable records, 64 functions, 1024 lines. Values in variables are 32-bit. No records/maps, no `for`, no escapes in text literals. Needs at least 24 MB of RAM (QEMU's default is 128 MB).

**Verified** in v86 only (`tests/test_os_language.py`); mutants in the short-circuit and in element assignment are caught. Not tried on QEMU or real hardware.
