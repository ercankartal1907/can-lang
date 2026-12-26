# 0047 — for loops and files in the in-OS language

Status: accepted (0.106.0)

**Decision.** The in-OS language (decisions 0043, 0046) gets `for AD in IFADE` ... `end` (IFADE is an array, a text — one character at a time — or a number n for 0 .. n-1; `icinde` is accepted for `in`), `break`/`kir` and `continue`/`devam` for `while` and `for`, and built-ins: `dosya_oku(ad)`, `dosya_yaz(ad, metin)`, `dosya_ekle(ad, metin)`, `dosya_var(ad)` on the RAM file system (paths as in the shell, relative to the current directory; `kaydet` puts them on disk), `bol(s, ",")`, `bul(s, alt)`, `aralik(a, b)` / `range`, `rastgele(n)` / `random` (seeded from the timer chip).

**How.** Block stack entries grow to 16 bytes: kind, line, the iterated value (type in the top two bits) and the position. The `end` of a `for` moves to the next element and jumps back, or pops and falls through. `break`/`continue` look for the innermost loop above the current function's base and jump with `y_eslesen`.

**Limits.** The iterated value is taken once when the loop starts (elements added to an array inside the loop are not visited). A number range is at most 2^30. `aralik` makes a real array (at most 100,000 elements).

**Verified** in v86 only (`tests/test_os_language.py`, class `LoopsAndFilesTests`). Not tried on QEMU or real hardware.
