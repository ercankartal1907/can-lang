# 0034 — Raw memory, I/O ports and byte-level text

Status: accepted (0.92.0)

## Why
A kernel has to read and write memory the language did not allocate (video memory, device buffers, its own tables) and talk to devices through I/O ports. CAN had no way to say either. The security model of this project is "nothing happens unless a capability allows it", so these abilities must be capabilities too, and they must work on the VM (so kernel code can be tested without booting anything) as well as on the machine.

## What
**Capabilities.** `hardware.memory` and `hardware.port`, added to the known capabilities. Without the grant the VM stops with `İzin reddedildi: '...' yeteneği verilmedi.`, and so does native code (the grant is fixed when the program is compiled; a program built without it stops at the first such call). The bare-metal build of the kernel is given both, because the kernel *is* the owner of the hardware; the capability still documents, in the IR module, what the program needs.

**Built-in functions** (Turkish name, English alias). Every function is one IR system call, so all engines that run IR see them the same way.

| Function | System call | Meaning |
|---|---|---|
| `bellek_oku8/16/32(adres)` `mem_read8/16/32` | `mem.read8..` | little-endian read, result 0 .. 2^N-1 |
| `bellek_yaz8/16/32(adres, değer)` `mem_write8..` | `mem.write8..` | write; value must be in 0 .. 2^N-1 |
| `port_oku8/16/32(port)` `port_read8..` | `port.read8..` | `in` from a port |
| `port_yaz8/16/32(port, değer)` `port_write8..` | `port.write8..` | `out` to a port |
| `bellek_metin(adres, sayı)` `memory_text` | `mem.text` | a text made of `sayı` bytes of memory; every byte must be below 0x80 (ASCII), at most 1,000,000 |
| `bayt_al(metin, i)` `byte_at` | `text.byte` | byte `i` of the UTF-8 encoding |
| `bayt_say(metin)` `byte_count` | `text.bytes` | number of UTF-8 bytes (`uzunluk` counts characters) |
| `kod_metin(kod)` `text_from_code` | `text.chr` | the one-character text for a code point (not a surrogate, at most 0x10FFFF) |

The last three need no capability (they are pure; `SyscallSpec.capability` may now be `None`). Writes return no value: `x = bellek_yaz8(...)` is a lowering error, a call as a statement is fine. Addresses and ports are `tam`; an address outside memory stops with `Bellek adresi sınır dışı: <adres>`, a port outside 0..65535 with `Port numarası sınır dışı: <port>`, a value that does not fit the width with `Tam sayı taşması (u8).` (the address or port is checked first), a bad byte index with `Bayt indeksi sınır dışı: <i>`, a bad code point with `Geçersiz karakter kodu: <n>`.

**Hexadecimal and binary integer literals** (`0xB8000`, `0b1010`) are new in the lexer, because addresses and masks are unreadable in decimal.

**The simulated machine** (`can/ir/machine.py`). On the VM and the IR evaluator these calls go to a `Machine`: 16 MiB of RAM, a serial port at 0x3F8 (writes are collected, the line-status port says "ready"), a keyboard controller at 0x60/0x64 (scancodes queued by the test come out one by one, bit 0 of 0x64 says one is waiting), and a log for every other port write. Video memory at 0xB8000 is just RAM, so `machine.screen()` shows what a program put on the 80x25 text screen. Pass your own with `run_program(..., machine=Machine())`. This is what lets kernel code be tested without an emulator; the real hardware behaviour is checked separately by booting (0.93.0).

**Native code.** Memory calls compile to `mov`/`movzx` through the address in `ebx`, port calls to `in`/`out`. On the hosted Linux platform "memory" is a 16 MiB array in the program (addresses are checked like the VM's machine, so the same programs print the same lines); ports are refused there. On the freestanding platform (0.93.0) addresses are real and are only checked to fit in 32 bits, because the kernel owns all memory; a wrong address is a processor fault, not a CAN error.

**The interpreter and WASM** do not run these functions: the interpreter stops with a message that says to use the VM; WASM refuses the system calls like every system call other than printing.

## Not decided here
Interrupt handlers, I/O port permission bitmaps, 64-bit reads and writes, a way to give a memory region a name and a type (records over raw memory).

## Example
Writing a character to the text screen and to the serial port, then reading it back. Run with `can --engine vm --allow hardware.memory,hardware.port`.

```
bellek_yaz8(0xB8000, 72)
bellek_yaz8(0xB8001, 0x07)
port_yaz8(0x3F8, bayt_al("H", 0))
yazdır(bellek_oku16(0xB8000))
yazdır(bellek_metin(0xB8000, 1))
```
