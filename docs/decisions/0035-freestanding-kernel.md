# 0035 — Freestanding platform, boot image and the first CAN kernel

Status: accepted (0.93.0)

## Why
The goal is an operating system written in CAN. Until 0.92.0 CAN could compile to native code and touch memory and ports, but only as a Linux program. 0.93.0 makes the generated code run with nothing under it, and checks that by booting it.

## What
**`bare` platform** (`can/native/bare.py`). The same x86 generator as the hosted platform, with another start-up and runtime. 32-bit protected mode, flat memory, interrupts off. `yazdır` writes to COM1 and to the 80x25 text screen. Memory map: kernel at 0x10000 (at most 512 KB), stack top 0x90000, heap of the generated code (text concatenation, never freed) 0x200000–0x600000, everything from 0x800000 is the program's own through `bellek_*`. Memory and port calls are real machine accesses; addresses are checked only to fit in 32 bits, so a wrong address is a processor fault. A CAN trap prints `PANIK: <message>` on both outputs, sends the byte 0x04 on the serial port ("the program has ended", used by the test harness) and halts.

**Boot sector.** 512 bytes, BIOS int 13h reads the kernel from the floppy to 0x10000, A20 opens, a flat GDT loads, protected mode starts, jump to the kernel. The image is padded to 1,474,560 bytes (a 1.44 MB floppy; SeaBIOS refuses shorter images). It should boot on `qemu-system-i386 -fda` and other BIOS PCs, but **only v86 has been tried** (QEMU cannot be installed in the build sandbox; no real hardware).

**Emulator harness** (`can/native/emulate.py`, `tools/setup_v86.sh`). Runs an image in the v86 emulator under node, captures the serial port and the screen text, stops at the end byte, at a text or after a time limit. Tests that need it skip themselves when v86 is not installed.

**Commands.** `can build <file.can|.canproj> --target bare|linux -o <out>` (bare default grants: `console.write`, `hardware.memory`, `hardware.port`) and `can emulate <image> [--seconds N] [--until TEXT] [--screen]`.

**64-bit shifts** in the native back end (they were refused before). Counts 32–63 swap the halves; the checks and trap text are the VM's.

**Constants for functions.** Functions could not see top-level variables, which made driver code unreadable (`0xB8000` everywhere). A top-level `let` that is declared once, bound to a literal (or a negated number literal), has no type annotation and is never assigned is now a *constant*: functions may read it and the lowering inlines the value. A name a function declares itself shadows it. This is lowering only: the typed IR still has no global state. The tree interpreter still does not give functions access to them (use `--engine vm`/`native`/`wasm`; `auto` already picks the VM when the program lowers).

**First kernel** (`kernel/`, project `can_os.canproj`): `seri.can` (COM1 driver, polling), `ekran.can` (VGA driver with cursor, scrolling, backspace; the cursor lives at fixed memory addresses 0x600/0x604 because functions cannot change global variables), `bellek_testi.can` (pattern test of a RAM region), `ana.can` (banner, memory test, report). It uses `port_*` and `bellek_*` only, not `yazdır`.

## Honest status
Booted: the kernel image boots in the **v86 emulator** and prints its report on serial and screen (tests/test_kernel.py). Not done: QEMU, real hardware, interrupts, keyboard, a shell, an allocator, a file system. Text concatenation still never frees. Floats, lists, records, maps and closures are refused by the native back end, so kernel code uses integers, text and raw memory for now.


**QEMU (reported, not run by the build sandbox):** on 2026-11-29 the person booted the 0.97.0 image in real QEMU 11.1.0 on Windows and the shell worked. The tests here still only use v86.

## Not decided here
Interrupt handling, a growable heap or `free` for native code, how kernel modules share mutable state (raw memory is used for now), a 64-bit kernel.
