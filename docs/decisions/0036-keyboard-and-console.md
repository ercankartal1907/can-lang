# 0036 — Keyboard driver and console in the CAN kernel

Status: accepted (0.94.0)

## Why
A shell needs input. No language or compiler change was needed: the keyboard is two ports (0x60 data, 0x64 status), already reachable through `port_oku8`. This release is kernel code written in CAN, plus the checks that it works on the emulated PS/2 controller.

## What
`kernel/klavye.can`: polling driver for scancode set 1. `klavye_tara()` returns a scancode or -1 (status bit 0 says a byte is waiting), `klavye_harf()` returns an ASCII code or 0 without waiting, `klavye_oku()` waits. Two lookup tables (normal and shifted, 58 entries) are text constants indexed with `bayt_al`. Shift state (either shift key, make and break) lives at 0x608. Releases (bit 7), extended prefixes (0xE0) with their codes and keys beyond the table return 0. Caps Lock, Ctrl, Alt and the arrow keys are ignored for now. No interrupts: the driver spins.

`kernel/konsol.can`: `konsol_harf`/`konsol_yaz` write to serial and screen together; `konsol_satir_oku` reads a line with echo, backspace (also erases on screen) and a 200 byte limit, in a raw-memory buffer at 0x1000 because the native back end has no substring operation. Only printable ASCII is accepted.

`kernel/ana.can` now runs the memory test, asks for a line and echoes it with its length.

## Checks
In the v86 emulator the line `Ab!?x`, two backspaces (raw scancodes) and `Z` give `Ab!Z` on serial and screen; shift and the layout come from v86's own keyboard translation, so the table is tested against an independent producer. On the VM the test feeds hand-written scancodes (shift, backspace, releases, 0xE0 sequences) to `Machine.keys`. A memory-test run on a `Machine` with a stuck bit reports errors.

## Not decided here
Interrupt-driven input, key repeat, Caps Lock, other layouts, a key event queue.
