# 0058 — Libraries for programs inside the OS

Status: accepted (0.117.0)

**Decision.** A line `kullan "ad"` makes the functions of the file `ad` available to the program (the path is resolved
like other file names, relative to the working directory). Libraries may use other libraries; at most 8 per run. Only
the `fn` definitions of a library are used: its other top-level lines never run. An error inside a library names the
file and its line: `hata (mat satir 7): sifira bolme`. A missing library is "dosya yok" on the `kullan` line. `kullan`
is still an ordinary variable name when it is not followed by a quoted name.

**How.** Before the run the interpreter copies each library into the run's memory and appends its lines to the line
table after the program's own lines; the run stops at the end of the program's lines. Function names are collected
from the whole table, so calls into the library resolve as usual. Built-in names win over library functions of the
same name (as for any function).

**Also fixed.** The every-256-lines ESC check read port 0x60 without looking at the "from the mouse" bit, so mouse bytes
could turn into fake key presses in long programs that use the mouse. They now go to the mouse ring.

**Verified** in v86 only (`LibraryTests`, `test_mouse_bytes_do_not_become_keys`).
