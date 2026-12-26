# 0045 — Full-screen editor and calculator

Status: accepted (0.104.0)

**Decision.** Two apps in the shell. `edit AD` opens a full-screen text editor (`kernel/editor.can`): arrow keys, Home/End, PgUp/PgDn, Delete, Backspace, Enter, Tab (two spaces); the bottom line shows the name, `*` when changed, line:column and size. ESC saves and leaves, F5 saves and runs the file with the in-OS interpreter (same as `calistir`), F10 leaves without saving. `hesap IFADE` evaluates an expression with the interpreter's expression parser; `hesap x = IFADE` stores a variable that later calculations can use; `hesap` alone is an interactive loop that ends on an empty line. `duzenle` (line by line) stays as it was.

**How.** The keyboard driver gets `klavye_tus_oku`, which returns ASCII or codes above 256 for arrows, Home/End, PgUp/PgDn, Delete, F5 and F10 (the 0xE0 prefix is ignored, so the numeric keypad keys act the same). The text lives in one buffer at 0x8C0000 (at most 32768 bytes; state at 0x8BF000); every key redraws the screen. Lines longer than 80 columns scroll sideways only while the cursor is in them.

**Limits.** No search, copy/paste, undo or Ctrl keys; the whole screen is redrawn on each key (fine at this size). Calculator values are 32-bit when stored in a variable, like interpreter variables; running a program with `calistir` clears the calculator's variables.

**Verified** in v86 only (`tests/test_apps.py`: typing, moving, saving, F5 run, F10 discard, the screen and status line after scrolling, a directory refused, calculator results and errors); a mutant in Home is caught. Not tried on QEMU or real hardware.
