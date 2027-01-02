# 0049 — Stopping a program with ESC, command history

Status: accepted (0.108.0)

**Decision.** ESC stops a program started with `calistir` (or F5 in the editor): the interpreter looks at the keyboard every 256 lines, and `tus()` / `tus_bekle()` also stop on ESC; the program ends with `hata (satir N): ESC ile durduruldu`. Other keys pressed while a program runs are kept in a 256-byte type-ahead queue, so neither the program's `tus()` nor the shell after it loses them. ESC does not stop a program while it waits in `oku()`: finish the line with Enter first.

Every line read from the keyboard (shell commands, `duzenle` lines, `hesap`, `oku()`) goes into a 16-line history; the up and down arrows bring earlier lines back while typing.

**How.** The keyboard driver gets a type-ahead ring at 0x8B7000 that `klavye_tara` reads first. History lines are kept at 0x8B8000 (16 x 256 bytes, a ring).

**Verified** in v86 only (`tests/test_apps.py`, class `ShellTests`). Not tried on QEMU or real hardware.
