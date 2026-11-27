# 0015: Turkish case rules for text

Status: accepted (0.65.0). Supersedes the limit in 0014 for `büyük_harf`/`küçük_harf` and their English names.

## Decision
Upper and lower case follow Turkish rules:

- `i` becomes `İ` (dotted capital I), and `I` becomes `ı` (dotless small i) in lower case.
- `ı` becomes `I`, and `İ` becomes `i` in upper and lower case respectively.
- Every other letter follows the default Unicode mapping.

So `büyük_harf("i")` is `İ`, `küçük_harf("I")` is `ı`, and `büyük_harf("ıslak")` is `ISLAK`.

## Why
CAN is written in Turkish first, and the default mapping gives wrong letters for Turkish text (`i` → `I`). The rules apply to `upper` and `lower` as well: the English names are aliases of the same built-ins and do not switch to English rules.

## Consequence for existing programs
A program that relied on `büyük_harf("i")` giving `I` gets `İ` now. This is the only change in behaviour.

## Implementation
One function applies the mapping, and the interpreter and the IR share it, so the four engines agree.
