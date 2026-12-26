# 0032 — WASM equality and text of containers

Status: accepted (0.90.0)

## Why
Since 0.86.0 lists, records, maps and results live in WASM, but `==` and `!=` on a list, record or map and `metin_yap` of any container were refused. Those two are what most programs do next with a container: compare it to an expected one, or put it into a message. The printer already reads containers out of linear memory on the host with a type table (0028), so the same table can serve both.

## What
- `==` and `!=` on lists, records and maps call a host function `eq_deep(a, b, type)`. It walks both values in linear memory with the type table and answers like Python's `==`: numbers by value (`0.0 == -0.0`, two different floats differ), text by bytes, lists element by element, records field by field, results by tag and payload, maps as sets of entries (same size, every key of one found in the other with an equal value, order ignored). The answer is an `i32`; `!=` negates it in the module. Comparing with `<`, `<=`, `>`, `>=` is a type error in the language already.
- `metin_yap` of a list, record, map or result calls `fmt_value(ptr, type)`, which formats the dumped tree the way Python's `str()` does: inside a container text is shown with Python's `repr` (single quotes, double quotes when the text has a single quote and no double quote, backslash escapes, `\x`, `\u`, `\U` for unprintable characters), floats like `repr(float)`, `tamam(...)`/`hata(...)` for results. The text enters memory through the same `take` path as 0031 and is a normal counted block. A result over 1,000,000 characters stops with `Metin dönüşümü sınırı aşıldı.`.
- Both host functions only read memory; they take no reference and free nothing, so the reference-count rules of 0029 are unchanged.

## Known limits
- Python's `repr` of a text decides "printable" with the Unicode database of the Python that runs the VM; the harness uses the database of node. A character one of them has assigned and the other has not could print differently. The test sweep checks Latin, Turkish, control characters and a no-break space.
- Python compares identical objects as equal before comparing contents, so a list holding `nan` equals itself there. CAN has no `nan` (`Sonlu olmayan ondalık sonuç.`), so this cannot be observed.
- Map equality is quadratic in the map size (maps stop at 10,000 entries).

## Still refused with `NativeError`
Closures, empty lists, and system calls other than printing. Empty lists need an IR change (the IR has no type for an empty `list_make`), which touches the verifier, the evaluator, the bytecode and its format; closures and system calls need a bigger change to the calling convention. They are left for a release of their own.

## Example
Comparing containers and putting them in a message.

    kayıt Nokta
      x: tam
      y: tam
    son
    değişken a = Nokta(1, 2)
    yazdır(a == Nokta(1, 2))
    yazdır([1, 2, 3] != [1, 2])
    değişken d: sözlük[metin, tam] = {"a": 1, "b": 2}
    değişken e: sözlük[metin, tam] = {"b": 2, "a": 1}
    yazdır(d == e)
    yazdır("nokta: " + metin_yap(a))
    yazdır(metin_yap(["it's", "ok"]))
