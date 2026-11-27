# 0014: upper and lower case for text

Status: accepted (0.64.0).

## Decision
Two built-ins change the case of a text: `büyük_harf(metin)` (English: `upper`) and `küçük_harf(metin)` (English: `lower`). Each takes one text and returns a text. They need no capability.

```
let kelime = "kayak"
yazdır(büyük_harf(kelime))
```

## How
- The IR gets two text operations, `text_upper` and `text_lower`, that follow the same pattern as `to_text`. The evaluator, the VM and the bytecode format treat them the same way.
- The interpreter runs the same operation through the same built-in table as the other text functions.
- A result longer than the text limit is refused, as for any other text.

## Limit: Turkish case rules are not applied
Python's default Unicode case mapping is used. It does not apply the Turkish rules, so `i` becomes `I` (Turkish: `İ`) and `I` becomes `i` (Turkish: `ı`). Programs that need Turkish case must handle those letters themselves. This is recorded here so the limit is not a surprise; a locale-aware mapping is a later decision.

## Not decided here
- Title case and other transformations.
