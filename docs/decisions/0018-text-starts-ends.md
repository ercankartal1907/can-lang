# 0018: does a text start or end with another text?

Status: accepted (0.74.0).

## Decision
`başlar(metin, önek)` (English: `starts(text, prefix)`) returns `doğru` when `metin` starts with `önek`. `biter(metin, sonek)` (English: `ends(text, suffix)`) does the same for the end. Both take two texts and need no capability. Like `içerir`, they are case-sensitive, and an empty second text always matches.

    if başlar("kalem", "ka")
        yazdır("evet")
    end

## How
- Two binary IR operations, `text_starts` and `text_ends`, follow the pattern of `text_contains`. Bytecode runs them as the comparisons `starts` and `ends`.

## Not decided here
- Matching at a given position, and ignoring case.
