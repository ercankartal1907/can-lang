# 0004: indexing text

Status: accepted (0.39.0)

## Decision
`metin[i]` returns the character at position `i` as a text value. The index is zero-based, must be a whole number, and must be inside the text. A negative index is an error. The rules are the same as for lists.

The for-each loop works on text as well, because it is built on `uzunluk` and indexing: `her c içinde metin ... son`.

## Why
- The interpreter already indexed text, so this makes the lowered subset agree with it instead of adding a feature.
- In CAN IR the existing `list_get` opcode takes a list or a text. A text yields a text. No new opcode is needed.
- Text indexing counts Unicode code points, so Turkish letters count as one character each in every engine.

## Not decided here
- Slices (`metin[1..3]`), and changing a character in place. Text values are immutable.

## Example
Counts the characters `ç` in a word:

    let kelime = "çiçek ve çay"
    let sayi = 0
    for c içinde kelime
        if c == "ç"
            sayi = sayi + 1
        end
    end
    yazdır(sayi)
    yazdır(kelime[0])
