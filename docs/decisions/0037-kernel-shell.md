# 0037 — A shell in the CAN kernel

Status: accepted (0.95.0)

## Why
With a console and a keyboard (0036) the kernel can talk to a person. A shell is the first program that uses them together, and it shows what kernel code in CAN looks like when it has no strings library: no substring, no split, no parsing.

## What
`kernel/kabuk.can`. The prompt is `can> `. The line stays in the console's raw-memory buffer (0x1000, up to 200 bytes) and the parser reads bytes from it directly: `bosluk_atla`, `sozcuk_sonu`, `sozcuk_esit` (word equals a literal), `sayi_oku` (decimal or `0x` hexadecimal, at most 15 digits, -1 on error). Commands:

| Command | What it does |
|---|---|
| `yardim` | list the commands |
| `temizle` | clear the screen |
| `yanki <metin>` | print the rest of the line |
| `topla A B`, `carp A B` | add / multiply (64-bit `tam`) |
| `oku ADRES` | read one byte, shown in hexadecimal; addresses 0 .. 0xFFFFFF |
| `yaz ADRES DEGER` | write one byte; value 0 .. 255 (0x800000 .. 0xFFFFFF in 0.95.0, narrowed in 0.96.0 by decision 0038) |
| `bellek` | 4096 byte RAM pattern test at 0x800000 |
| `dur` | stop the kernel |

Anything else prints `hata: bilinmeyen komut (yardim yazin)`. Errors never stop the shell. `yaz` refuses the kernel's own memory on purpose: a shell that can overwrite its code is a crash, not a feature.

Commands are ASCII words without accents so they can be typed on the emulated keyboard layout; the output texts are ASCII for the same reason (the VGA font here is code page 437 and the console shows other characters as `?`).

Language notes found while writing it: `son` and `yaz` are keywords, so variables cannot be called that; nested `eğer/değilse` chains are used for dispatch because there is no `else if`; scratch values between functions go through fixed memory addresses (0x640, 0x648) since functions cannot change globals.

## Checks
A scripted session of 14 lines runs in the v86 emulator and every output line is compared; the same shell runs on the VM against scripted scancodes. Four mutants of the address, value and digit checks fail the suite.

## Not decided here
Command history, line editing beyond backspace, running programs from disk (needs a file system, 0.97.0), arguments with spaces.
