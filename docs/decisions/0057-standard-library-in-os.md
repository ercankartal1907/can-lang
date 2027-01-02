# 0057 — A small standard library for the in-OS language

Status: accepted (0.116.0)

**Decision.** New built-ins for programs run inside the OS:
- arrays: `sirala(d)` (sorted copy; numbers or texts, not mixed), `ters(d)`, `birlestir(d, ayrac)`;
- text: `buyuk(s)`, `kucuk(s)` (ASCII), `kirp(s)`, `baslar(s, on)`, `biter(s, son)`, `degistir(s, eski, yeni)`, and
  `ters(s)`;
- numbers: `mutlak(n)`, `karekok(n)` (integer square root), `us(a, b)`, `en_kucuk(...)` / `en_buyuk(...)` (several
  values or one array);
- files: `dosya_listesi()` (names in the working directory, directories end in "/"), `dosya_sil(ad)` (1 if removed).
English aliases: `sort`, `join`, `replace`, `abs`, `sqrt`, `pow`, `min`, `max`.

**How.** `y_yerlesik6` in `kernel/yorumlayici.can`, reached when no earlier built-in group matches. Sorting is a stable
insertion sort on a copy; `degistir` builds its result in a 64 KB scratch area at 0x8F0000.

**Limits.** Insertion sort is slow beyond a few thousand elements. Case functions know ASCII only. `us` stops after 64
multiplications and does not detect overflow.

**Verified** in v86 only (`tests/test_os_language.py`, `StdlibTests`).
