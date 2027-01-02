# 0031 — WASM text functions

Status: accepted (0.89.0)

## Why
Since 0.85.0 (decision 0027) text exists in WASM, but every function that works on it was refused: `içerir`, `başlar`, `biter`, `kırp`, `büyük_harf`, `küçük_harf`, `metin_yap`, `tam_sayı` and `ondalık_sayı` on a text, and the character index `metin[i]` (which also drives `for c in metin`). Almost every real program that handles text uses one of them, so they stayed on the VM. One of them did worse than refuse: `metin[i]` stopped the compiler with a Python `AttributeError` instead of a `NativeError`. The text, list and reference-count machinery of 0026 to 0030 already has what these functions need, so no new value kind is added.

## What
Everything below prints the same lines and stops with the same error texts as the VM. A text made by one of these functions is a new heap text with one reference, like a concatenation (0029).

**Inside the compiled module** (no host call, exact by construction):
- `içerir`, `başlar`, `biter`: a byte search over the UTF-8 bytes. UTF-8 is self-synchronising, so a byte match is a character match. An empty second text is always found; a second text longer than the first never is. Case-sensitive, as in 0016 and 0018.
- `kırp`: removes the code points Python's `str.strip()` removes (`str.isspace`): U+0009 to U+000D, U+001C to U+0020, U+0085, U+00A0, U+1680, U+2000 to U+200A, U+2028, U+2029, U+202F, U+205F, U+3000. The text is decoded from both ends; the result is a new text.
- `metin[i]` and `for c in metin`: the character number `i` as a new one-character text. The index counts characters (decision 0004) and is checked against the character count in the header; a bad index stops with `Liste indeksi sınır dışı: <i>` like the VM. For an all-ASCII text (byte length equals character count) the byte offset is `i`; for other text the module walks `i` characters, so a loop over a long non-ASCII text is O(n²). Accepted: texts are capped at 1,000,000 characters and a loop over one is rare.
- `metin_yap` of a text (the same pointer with one more reference) and of a `mantıksal` (the literals `True` and `False`, which is what the VM prints).

**Through the host** (the node harness), because the answer depends on tables or formatting rules that are not worth copying into hand-written WebAssembly:
- `büyük_harf` and `küçük_harf` with the Turkish rules of 0015. The per-character mappings come from the **compiler's own Python** (`str.upper`/`str.lower` through the same `turkish_upper`/`turkish_lower` the VM uses), collected once per process into a table of about 1,500 entries and handed to the harness, so the result does not depend on the Unicode version of node. Python's only context rule, the final sigma, is applied by the harness with the same definition (a cased letter before, none after, case-ignorable characters skipped); there `\p{Cased}` and `\p{Case_Ignorable}` come from node's tables. A result over 1,000,000 characters stops with `Metin dönüşümü sınırı aşıldı.` as in the VM.
- `metin_yap` of a `tam`, a fixed-width integer or an `ondalık`: the host writes the digits; a float is formatted like Python's `repr` (shortest digits that read back the same; fixed notation from 1e-4 up to but not including 1e16, otherwise `1e+20`, `1.5e-07`; `-0.0`).
- `tam_sayı` and `ondalık_sayı` of a text: the parser of 0030 (`tam_dene`, `ondalık_dene`) is reused. `parse_num` now answers three ways, 0 (not a number), 1 (a number) and 2 (a number that does not fit 64 bits, or a float that is not finite, which includes `inf` and `nan`), so the failure messages can differ as they do in the VM: `Tam sayıya dönüştürülemedi.`, `Tam sayı taşması (64 bit).`, `Ondalık sayıya dönüştürülemedi.`, `Sonlu olmayan ondalık sonuç.`. A text over 128 characters stops with `Sayısal dönüşüm girdisi sınırı aşıldı.` before parsing. `tam_dene` and `ondalık_dene` treat 2 as a failure, as before.

**How a host text gets into memory.** The host cannot write into memory it has not been given. A host function that makes a text keeps the bytes and returns their length; the module allocates a text of that size (a normal counted heap block) and calls `take(address)`, which copies the bytes in and returns the character count. So nothing about reference counts is special for these texts.

**Still refused with `NativeError`:** `metin_yap` of a list, record, map or result (it needs Python's `repr` of strings, which is not copied into the harness), equality of lists, records and maps, closures, empty lists, system calls other than printing.

## Also fixed here
- The linear memory was always declared with one 64 KiB page, so a program whose text literals together exceeded 64 KiB failed at start-up with "data segment is out of bounds". The module now declares as many pages as the literals and the free-list table need. Found by a 5,000-element list literal in the case-mapping sweep.
- `metin[i]` in a WASM program no longer ends in a Python `AttributeError`.

## Not decided here
- A hash-free way to make indexing O(1) for non-ASCII text (a character offset table), `ters_çevir`-style functions the language does not have yet, and Turkish-aware `metin_yap` of containers.

## Example
Cleaning, searching and converting text. On `--engine wasm` the same program prints the same lines, and every block it made has been freed at the end.

    değişken ad = "  ayşe "
    yazdır("[" + büyük_harf(kırp(ad)) + "]")
    yazdır(içerir("çalışma", "lış"))
    yazdır(metin_yap(0.1 + 0.2))
    yazdır(tam_sayı(" 42 ") + 1)
    yazdır("çay"[1])

## How
- `can/native/wasm.py`: eight internal helpers after the 0030 ones (`search`, `substr`, `width`, `decode`, `is_space`, `trim`, `char_at`, `host_text`; the per-type drop helpers now start after them); three new imports (`fmt_num`, `case_text`, `take`); compiler methods `text_get`, `to_text`, `parse_text`; `to_int`/`to_float` now look at the operand's type first (a text pointer was read as a bool before); `list_get` on a text does not add the borrowed-read reference, because the one-character text is new. The harness gained `pyFloat`, `changeCase`, the staging buffer and the three-way `parse_num`. `run_wasm` writes the case table to a third temp file only for programs that use `büyük_harf` or `küçük_harf`.
- Tests: `tests/test_wasm_text_functions.py` runs each program on the VM and on WASM, compares output and error text, and checks `live == 0`. It covers all three search functions (examples, Unicode, 750 random pairs), `kırp` on every white-space code point and on a sweep of the others, case mapping of every code point below U+20000 against Python (the whole range when `CAN_FUZZ_FACTOR` is 10 or more), the final sigma in 26 contexts, expansions such as `ß` and `ŉ`, the length limit, integers and about 900 random doubles against `repr`, indexing with Unicode and its errors, 28 integer and 32 float strings through `tam_sayı`, `ondalık_sayı`, `tam_dene` and `ondalık_dene` including the 128-character edge, loops that must stay under 64 KiB of heap, texts inside records, maps and results, and random expression trees. Acceptance program `wasm_metin_islevleri`.
