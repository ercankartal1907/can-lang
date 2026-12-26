# 0022 — Lists of records and nested lists

Status: accepted (0.80.0)

## Why
Real data is a list of things: points, packets, table rows. Until now a list held only numbers, booleans or text, and a list inside a list was a syntax error.

## What
- A list element may be a record (`liste[Nokta]`) or another list (`liste[liste[tam]]`, any depth, `liste[liste[Nokta]]`).
- A record field may be such a list (`köşe: liste[Nokta]`), if the record is declared earlier.
- All elements of one list have the same type. The inner list type must be written out: `liste[liste]` is refused.
- Lists stay values: `b = a` copies, `l[i] = v` makes a new list (`v` must have the element type), `==` compares element by element.
- A list still cannot hold results (`sonuç[T]`) or functions. `l[i][j] = v` and `l[i].x = v` are not available; build the inner value, then assign `l[i] = ...`.
- Printing nests: `[Nokta(x: 1, y: 2)]`, `[[1, 2], [3]]`.

The example:

    kayıt Nokta
        x: tam
        y: tam
    son
    değişken ps: liste[Nokta] = [Nokta(1, 2), Nokta(3, 4)]
    değişken m: liste[liste[tam]] = [[1, 2], [3]]
    ps[0] = Nokta(9, 9)
    m[1] = [7, 8]
    yazdır(ps)
    yazdır(m)
    yazdır(m[1][0] + ps[1].y)

## How
- CAN IR: an `array` type's element may be `array` or `struct` (was: scalars only). Existing operations are unchanged; the verifier checks element types as before.
- The interpreter checks declared list types element by element, recursively. A record prints the same way inside a list as alone.
- No new bytecode.

## Not decided here
- Nested assignment (`l[i][j] = v`, `l[i].x = v`), empty list literals without a declared type, lists of results or functions, maps (next).
