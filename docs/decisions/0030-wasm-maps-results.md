# 0030 — WASM maps and results

Status: accepted (0.88.0)

## Why
Maps (decision 0023) and results (decision 0020) are the last two value kinds, besides closures, that the WASM back end refuses. Programs that count words, look a record up by id, or return `sonuç[T]` from a function that can fail were stuck on the VM. Both fit the memory model of 0026 and the reference counts of 0029 with no new idea.

## What
- A **map** is an i32 pointer to `[count i32][4 bytes padding]` followed by 16-byte entries, in insertion order: an 8-byte key slot, then an 8-byte value slot. Slots are as in lists (i64, f64, or an i32 for a bool or a pointer). Keys are `tam`, a fixed-width integer or `metin`. Values may be any list element kind: numbers, bool, text, lists, records, maps. It has the usual 8-byte header of 0029.
- Lookup is a linear scan (`find`, an internal function made once for integer keys and once for text keys; text compares by UTF-8 bytes, like `==` on text). Maps stop at 10,000 entries, so a scan is bounded; a hash table was not chosen because every `d[k] = v` already copies the map (value semantics), which is the same O(n).
- `map_make` stores entries in order and checks each new key against the ones before it, so a repeated key stops the program like the VM: `Sözlük değerinde yinelenen anahtar: 'a'`. `map_get` of a missing key stops with `Sözlükte anahtar yok: 'b'` (a text key is shown with Python's repr, an integer as a number). `map_set` copies the map and replaces the value in place if the key is there (the key keeps its place), else adds the entry last; the 10,001st entry stops with `Sözlük eleman sayısı sınırı aşıldı.`. `map_remove` makes a new map without the entry, or returns the same map (one more reference) when the key is absent. `map_keys` and `map_values` make a list in insertion order. `map_has` and `uzunluk` work as in the VM.
- A **result** is an i32 pointer to `[tag i32 (1 = ok)][4 bytes padding][payload slot]`, 16 bytes with the header of 0029 on top. The payload is the value (`tam`, `ondalık`, `mantıksal` or `metin`) when ok, the error text otherwise. `değer` on a failed result stops with `değer: sonuç başarısız: <error text>`; `hata_metni` on an ok result stops with the VM's message. Two results of one type compare with `==` and `!=` (same tag and same payload).
- `tam_dene` and `ondalık_dene` parse **on the host** (the node harness), with the rules of Python's `int()` and `float()` that the VM uses: surrounding whitespace is dropped, one optional sign, single underscores between digits, any Unicode decimal digit, at most 128 characters; an integer must fit in 64 bits and a float must be finite (so `inf`, `nan` and `1e400` fail). The harness writes the number at address 0 (left unused since 0.85.0) and the compiled code builds the result; a failure uses the same two error texts as the VM.
- Reference counts: a map holds one reference to each text key and each pointer value; a result holds one to its text. Dropping the last reference to a map or result gives them back, and a tree goes at once. `map_get`, `değer` and `hata_metni` hand out a borrowed pointer and add a reference, as `list_get` does. A copy-on-write copy of a map adds a reference to every pointer it copied and gives back the value it overwrote.
- Printing walks the value on the host with the type table: `{'a': 1, 'b': 2}` (keys and values in their repr form) and `tamam(5)`, `tamam('x')`, `hata('neden')`, equal to the VM's text.
- Still refused with `NativeError`: equality of maps (like lists and records, it needs a deep value comparison), closures, text functions, `to_text`, empty lists, system calls other than printing. A new trap import `trap_text` carries a text from memory to the host so a trap message can show a map key or an error text.

Example: counting words in a map and keeping a failure in a result. On `--engine wasm` the same program prints the same lines, and every block it made has been freed at the end.

    fonksiyon say(kelimeler: liste[metin]): sözlük[metin, tam]
        değişken sayım: sözlük[metin, tam] = {}
        for k in kelimeler
            eğer anahtar_var(sayım, k)
                sayım[k] = sayım[k] + 1
            değilse
                sayım[k] = 1
            son
        son
        döndür sayım
    son
    fonksiyon yaş(yazı: metin): sonuç[tam]
        değişken r = tam_dene(yazı)
        eğer değil başarılı(r)
            döndür hata("sayı değil: " + yazı)
        son
        döndür r
    son
    değişken s = say(["a", "b", "a"])
    yazdır(s)
    yazdır(anahtarlar(s))
    yazdır(yaş("30"))
    yazdır(yaş("otuz"))

## How
- `can/native/wasm.py`: `MAP` and `RESULT` types in `_valtype`, `_describe`, drop and retain-children helpers; compiler methods `map_make`, `map_get`, `map_set`, `map_remove`, `result_make`, `result_value`, `result_error`, `try_parse`, `result_equal`; three internal functions after the 0029 ones (`find` for integer keys, `find` for text keys, `column` for keys and values). Imports now declare results (`parse_num` returns i32) and gained `trap_text`.
- Fixed here as well: a parser bug found while writing the random tests. An `eğer` without `değilse`, closed by its own `son` inside the first branch of an outer `eğer ... değilse`, took the outer `değilse` and the program stopped with "blok kapatılmalı". The parser now remembers whether a block stopped in front of its own `değilse`. Test: `tests/test_nested_else.py`.
- Tests: `tests/test_wasm_maps_results.py` runs each program on the VM and on WASM, compares output and error text, and checks `live == 0` (all built-ins, every key and value kind, nested maps, records with map fields, maps of records, copy semantics, long loops, branches and phis, calls, traps, the entry limit, Python parsing rules for Unicode digits and spaces, random programs). Acceptance programs `wasm_sozluk` and `wasm_sonuc`.
