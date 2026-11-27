# 0013: printing a prompt before reading

Status: accepted (0.53.0). Implemented: `istem` writes the prompt, flushes, then reads one line; it needs `console.write` and `console.read`.

## Context
A program that asks a question wants the question and the answer on the same line, for example `Adın: Ada`. `yazdır` always ends the line, and `satır_oku()` cannot print anything.

## Proposal
Add `istem(metin)` (English: `prompt(text)`). It writes the text without a line break, then reads one line and returns it as text. It needs both `console.write` and `console.read`.

```
let ad = istem("Adın: ")
yazdır("Merhaba " + ad)
```

## Decided in 0.53.0
- `istem` is a helper: its lowering is a prompt syscall (`console.write`) followed by a read (`console.read`).
- The prompt is written by the host through a prompt sink, so tests can capture it; the command line writes it to standard output and flushes.

## Open questions
- Output without a line break is a new kind of output for the console sink. The sink, the host and the IR syscall table all change.
- Whether `istem` should be only a helper for `console.write` followed by `console.read`, or its own capability. The proposal above keeps it as a helper: both capabilities are still required.
- Flushing: the text must appear before the program waits for input; the console sink needs to flush before reading.
