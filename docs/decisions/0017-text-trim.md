# 0017: trimming the ends of a text

Status: accepted (0.72.0).

## Decision
`kırp(metin)` (English: `trim(text)`) returns the text without the whitespace at its start and end: spaces, tabs and line breaks. The text in the middle is unchanged. It takes one text and needs no capability.

```
yazdır("[" + kırp("  kalem \n") + "]")   // [kalem]
```

## How
- The IR gets a unary text operation `text_trim`, following the pattern of `text_upper` and `text_lower`. All four engines use the same operation.
- It uses Python's whitespace definition, which is the same for Turkish and English text.

## Not decided here
- Trimming only one end (`kırpbaş`, `kırpson`).
