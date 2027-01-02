# 0019: records (user-defined types)

Status: accepted (0.77.0).

## Decision
A record groups named, typed fields. It is declared once, at the top level of a file, as `kayıt Nokta`, one `ad: tür` line per field, then `son` (English: `record ... end`). The name becomes a type. It is used like any other type name: `let p: Nokta`, `fn uzak(a: Nokta): tam`.

- **Make** one by calling the name with every field, in declaration order: `Nokta(1, 2)`. A wrong count or a wrong field type is an error.
- **Read** a field with a dot: `p.x`. Dots chain through nested records: `çizgi.baş.x`.
- **Change** a field with `p.x = 5`. Records have value semantics, like lists: the variable gets a new record; other variables holding the old one keep it. `ç.baş.x = 5` works the same way, through the chain.
- **Compare** two records of the same type with `==` and `!=`. They are equal when every field is equal. There is no ordering (`<`).
- **Print** one with `yazdır`, or turn it into text with `metin_yap`: `Nokta(x: 1, y: 2)`. Text fields show with quotes.
- `tür(p)` is the record's name.

The example makes a point, copies it, changes the copy, compares, and prints a nested change:

    kayıt Nokta
        x: tam
        y: tam
    son
    kayıt Çizgi
        baş: Nokta
        ad: metin
    son
    fonksiyon uzaklık(a: Nokta): tam
        döndür a.x * a.x + a.y * a.y
    son
    değişken p = Nokta(3, 4)
    değişken q = p
    q.x = 6
    yazdır(p)
    yazdır(q)
    yazdır(p == q)
    yazdır(uzaklık(p))
    değişken ç = Çizgi(p, "a")
    ç.baş.y = 9
    yazdır(ç.baş.y)
    yazdır(p.y)
    yazdır(tür(ç))
    yazdır(ç)

## Field types
`tam`, `ondalık`, `mantıksal`, `metin`, `liste[T]` of those, and a record declared **earlier** in the file. So a record cannot contain itself, and two records cannot contain each other.

## Rules
- A record name cannot be a type name, a built-in name, a keyword, or the name of a function. Field names in one record must be different from each other. A record needs at least one field.
- Records are hoisted: a record may be used above its declaration in the file, as functions may.
- A record may only be declared at the top level of the file. A record in an imported file is an error (imports carry function definitions only).

## How
- CAN IR: the type `struct` carries the name and the ordered fields, so two records are the same type when name and fields match. Three operations: `record_make` (type, then every field value), `record_get` (record, field name), `record_set` (record, field name, value; the result is a new record). `record_set` never changes its input.
- Bytecode: `MKREC`, `RGET`, `RSET`. Binary bytecode encodes the fields of a struct type after the signature; other types are unchanged, so existing files still load.
- The interpreter, the IR evaluator and the VM share one value class (`Record`) and one text form.

## Not decided here
- Lists of records, and records inside lists (`liste[Nokta]`): done in 0.80.0, see decision 0022.
- Records in imported files.
- Methods, default field values, named arguments in the constructor, and records that refer to themselves.
