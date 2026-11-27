# 0003: lowering break and continue

Status: accepted (0.37.0)

## Decision
A `while` loop (and a for-each, which becomes a `while`) lowers `kır` and `devam` into IR edges:

- `kır` ends the current block with a branch to the loop's exit block. The exit block gets one incoming edge per break, plus the edge from the loop condition.
- `devam` ends the current block with a branch back to the loop header. The header gets one more incoming edge per continue, like the edge at the end of the body.
- Every variable visible at the loop entry is a phi at the exit block and at the header. Each phi takes the value that variable has on each incoming edge. If all incoming values are the same name, no phi is needed.

## Why this works
- The verifier already checks that phi incoming blocks are exactly the predecessors, and that each incoming value's definition dominates its incoming block. Both hold for the new edges, because the value of each variable at a break or continue is defined before the jump.
- The exit block was only ever reached from the loop condition. Adding edges changes nothing for loops without break.

## Limits kept
- Code after `kır` or `devam` in the same block is refused (unreachable code), as before.
- `kır`/`devam` inside a function body is refused by the parser, as before.

## Consequences
- The interpreter and the VM must agree. Tests check both on the same programs, including the value of a variable after the loop.

## Example
A variable changed before a `kır` keeps its value after the loop:

    let toplam = 0
    let i = 0
    while doğru
        i = i + 1
        if i > 4
            kır
        end
        toplam = toplam + i
    end
    yazdır(toplam)
    yazdır(i)
