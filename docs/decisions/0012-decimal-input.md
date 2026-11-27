# 0012: reading a decimal number from the user

Status: accepted (0.52.0).

## Decision
`ondalık_oku()` (English: `read_float()`) reads one line, like `tam_oku()`, and returns it as a decimal number. It needs `console.read`. Text that is not a decimal number stops the program with the text it read. So does a value that is not finite, such as `inf` or `nan`: the language has only finite decimals.

```
let fiyat = ondalık_oku()
yazdır(fiyat * 2.0)
```

## Why
- Same pattern as `tam_oku()`: a console read, then the existing decimal conversion (`ondalık_sayı`), which already refuses non-finite values.

## Not decided here
- Prompt text (decision 0013).
