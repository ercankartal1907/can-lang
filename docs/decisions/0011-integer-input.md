# 0011: reading a whole number from the user

Status: accepted (0.51.0).

## Decision
`tam_oku()` (English: `read_int()`) reads one line, like `satır_oku()`, and returns it as a whole number. It needs the same capability, `console.read`. If the line is not a whole number, the program stops with an error that shows the text it read.

```
let sayi = tam_oku()
yazdır(sayi * 2)
```

## Why
- Converting input with `tam_sayı(satır_oku())` already works. This helper is shorter and gives a clearer error for input that is not a number.
- It is built from the parts that exist: a console read, then the same text-to-integer conversion that `tam_sayı` uses. No new kind of value or instruction is needed.

## Not decided here
- Decimals (`ondalık_oku`). The same pattern would apply; it is left for a later step.
- Prompt text. Printing without a line break needs its own decision.
