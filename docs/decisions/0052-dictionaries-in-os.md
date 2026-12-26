# 0052 — Dictionaries in the in-OS language

Status: accepted (0.111.0)

**Decision.** A fourth kind of value: the dictionary. `d = {"ad": "can", "yas": 3}` or `{}` / `sozluk()`, `d[k]` (a missing key is an error: "sozlukte boyle bir anahtar yok"), `d[k] = v` adds or replaces, nested assignment such as `d[k][i] = v` works through dictionaries and arrays, `for k in d` visits the keys in insertion order, `uzunluk(d)`. Keys are numbers or text. New built-ins: `anahtarlar(d)`, `degerler(d)`, `sil(d, k)` (1 if it was there), and `icerir(x, y)`, which works on a dictionary (key), a text (substring) and an array (element). Printing shows `{"ad": "can", "yas": 3}`. Dictionaries, like arrays, are shared when assigned and compared by identity.

**How.** The same header as an array (count, capacity, data) with 16-byte entries (key type, key, value type, value); lookup is a linear scan, growth doubles the capacity. Assignment to `a[i]...[k]` keeps the last container and key and writes through it.

**Limits.** Linear lookup (fine for hundreds of keys, slow for many thousands). Nothing is freed during a run.

**Verified** in v86 only (`tests/test_os_language.py`, class `DictTests`). Not tried on QEMU or real hardware.
