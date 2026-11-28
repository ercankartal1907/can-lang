# 0016: does a text contain another text?

Status: accepted (0.71.0).

## Decision
`içerir(metin, parça)` (English: `contains(text, part)`) returns `doğru` when `parça` occurs inside `metin`, otherwise `yanlış`. Both arguments must be text. It needs no capability.

    if içerir("kalem", "ale")
        yazdır("var")
    end

## Rules
- Case-sensitive: `içerir("Kalem", "ale")` is `yanlış`. Use `küçük_harf` first if case should not matter.
- An empty `parça` is always found, as in most languages.

## How
- The IR gets a binary text operation `text_contains`. The interpreter and the IR evaluator check the operands are text and test containment.
- Bytecode runs it as the comparison `contains` on the existing comparison instruction, so the VM needs no new instruction.

## Not decided here
- Position of the match, replacement, and splitting text into parts.
