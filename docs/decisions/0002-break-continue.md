# 0002: break and continue

Status: accepted (0.36.0)

## Decision
`kır` / `break` leaves the innermost loop. `devam` / `continue` starts the next turn of the innermost loop. Both are allowed only inside a loop body; a function body starts with no loop open, so a `kır` inside a function that sits in a loop is an error.

They run on the interpreter. The lowered subset (CAN IR) refuses them with a clear message, and `auto` falls back to the interpreter, as it does for other programs outside the subset.

## Why not lower them now
In SSA form, leaving a loop early means every variable the loop changed must reach the loop exit through a phi. The exit block has one predecessor today, the loop header, so this is a real change to loop lowering: each `kır` becomes an extra edge into the exit, with its own phi values. That design is separate work and is not part of this release.

## Consequences
- `for` loops: the index is advanced at the start of each turn (before the body), so `devam` cannot skip the advance and loop forever.
- A program with `kır` or `devam` gives the same output on `auto` as on `interp`; `--engine vm` reports that the program is outside the subset.

## Example
Prints the odd numbers up to 7, then stops:

    let i = 0
    while doğru
        i = i + 1
        if i % 2 == 0
            devam
        end
        if i > 7
            kır
        end
        yazdır(i)
    end
