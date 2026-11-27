# 0001: a for-each loop over lists

Status: accepted (0.35.0)

## Context
Loops over lists are written as index loops with a counter. That is the most common loop in CAN programs and the easiest to get wrong.

## Decision
Add `her x içinde liste ... son` (English: `for x in liste ... end`). The loop variable is new in each iteration.

## Why this design
- **No new IR and no new runtime rule.** The parser rewrites the loop into existing statements: the list is bound once to a hidden name, an index counts from 0 to `uzunluk(list)`, and the body starts with `let x = list[index]`. The interpreter, the checker, lowering and the VM see ordinary code.
- **Hidden names cannot clash.** They have the form `__liste<n>` and `__indeks<n>`, with `n` counted per parse.
- **Same scoping rules as `let`.** A loop variable that has the same name as a variable outside the loop is a shadowing error in the lowered subset, as any other `let` inside a block would be.

## Not decided here
- `break` and `continue`. The language has neither yet.
- Loops over text, or over anything other than lists.
- A `for` over a list that is changed inside the loop: the loop reads the list it was given at the start (the list is bound once), so changes made through the list's own variable do not change the iteration.

## Consequences
- The loop adds no new error messages.
- Error lines and columns for the rewritten statements point at the `for` keyword.

## Example
Prints each element of a list, and the total:

    let xs = [3, 1, 2]
    let toplam = 0
    for x içinde xs
        yazdır(x)
        toplam = toplam + x
    end
    yazdır(toplam)
