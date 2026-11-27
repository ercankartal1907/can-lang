# 0010: reading a line from the user

Status: accepted (0.49.0).

## Decision
A program can read one line from the user with `satır_oku()` (English: `read_line()`). It returns text, without the line break. It needs the capability `console.read`. Without it, the call is refused on every engine.

```
let ad = satır_oku()
yazdır("Merhaba " + ad)
```

Run it with the capability: `python -m can ad.can --allow console.read`. The command line does not grant it by default, unlike `console.write`, because reading is more sensitive than printing.

## Why
- Programs that take input are the most common kind of small tool; without this, a CAN program cannot ask anything.
- It uses the same capability and system-call path as the file functions: the module declares `console.read`, the grant is checked at run time, and the four engines share one host.
- End of input is a runtime error, not an empty line, so a program cannot loop on it silently.

## Not decided here
- Reading numbers directly, prompts with text, and reading several values in one call. A program converts the text with `tam_sayı` or `ondalık_sayı`.
- Input in the interactive REPL.
