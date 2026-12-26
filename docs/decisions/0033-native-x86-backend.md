# 0033 — Native x86 back end

Status: accepted (0.91.0)

## Why
The far goal of this project is an operating system written in CAN. An OS cannot run on the Python VM or under node: it needs code the processor runs by itself. 0.83.0 to 0.90.0 built a WebAssembly back end, which proves that CAN IR can be compiled; this release compiles the same IR to the machine code of a real processor family.

## What
`can/native/x86.py` turns verified CAN IR into NASM assembly for **32-bit x86 (i386)** and assembles and links it with the system's `nasm` and `ld`. The assembler is the "toolchain" for now; writing machine code bytes ourselves is a later, optional step.

**Why 32-bit and not x86-64.** The way this project can *check* that an OS boots is an emulator that runs in the sandbox. QEMU cannot be installed here (the package archive is not reachable); the emulator that can be installed is v86 (npm), which emulates a 32-bit PC with a real BIOS and does not implement 64-bit mode. A 64-bit kernel could be written but never booted and checked here, and the rule of this project is that nothing is called "booting" until it has booted. The 32-bit image also runs unchanged on QEMU (`qemu-system-i386`) and on 32-bit-capable PCs.

**Integers.** A `tam` is still a signed 64-bit integer. Every value occupies an 8-byte slot in the stack frame (low dword, high dword); `bool` is 0 or 1, fixed-width integers are kept sign- or zero-extended, pointers are 32-bit. Arithmetic uses register pairs. The traps are the VM's, with the VM's texts: overflow of `+`, `-`, `*` (checked on the 128-bit-style partial products), `Sıfıra bölme.`, `Tam sayı taşması (u8).` for checked casts, `Kaydırma miktarı 0..N aralığında olmalı.`, `Çağrı derinliği sınırı aşıldı.` at depth 257 like the VM. Modulo follows Python (the sign of the divisor); `div` truncates (it is only reachable from IR, `/` on integers is not in the language).

**Code shape.** One 32-bit function per IR function. Parameters are 8-byte slots above the frame pointer, SSA values are 8-byte slots below it, results come back in `edx:eax`. `phi` is a parallel copy on each edge (push all, pop all). It is a plain stack machine: no register allocation, so the code is slow compared to what a compiler would make. Correctness first; speed is not a goal of this release.

**Text.** The same layout as the WASM back end: `[byte length][character length][UTF-8 bytes]`. Literals live in the data section. `+` allocates from a bump heap that is never freed (32 MiB in the hosted platform); `uzunluk`, comparisons (byte order is code-point order) and `metin_yap` of integers, booleans and text work. A program that concatenates in an endless loop stops with `Bellek sınırı aşıldı.`.

**Platforms.** The code generator is separate from the platform. `linux` (this release) produces an ELF32 program: output through `write`, traps to standard error with exit status 1, no libc. `bare` (0.93.0) produces a freestanding image for the kernel. `can --engine native` and `run_x86` use `linux`; the hosted program runs on any x86-64 Linux kernel that still accepts 32-bit programs (the tests skip themselves otherwise).

**Capabilities.** `console.print` needs `console.write` as everywhere: without the grant the compiled program stops at the first print with the VM's message. The generated program has no other way to touch the outside world.

## Not supported yet (NativeError)
Floats (`ondalık`), lists, records, maps, results, closures, `tam_sayı`/`ondalık_sayı` of text, text functions (`içerir`, `büyük_harf`, ...), file and input system calls. Some of these are not needed for a kernel; lists and records come back when the kernel needs them (0.94.0 and later).

## How it was checked
Every program runs on the VM and natively and must print the same lines or stop with the same error text. Random arithmetic (about 1,000 expressions per default run), single operations near the 64-bit limit (products around 2^63 to 4·2^63, where the partial-product carries matter), every signed division and modulo case on boundary values, the recursion limit at depths 250 to 300, and random shifts and bit operations on all six fixed-width types.

## Example
A recursive function with 64-bit results, text building and a checked conversion, as a native program.

    fonksiyon faktöriyel(n: tam): tam
      eğer n <= 1
        döndür 1
      son
      döndür n * faktöriyel(n - 1)
    son
    yazdır(faktöriyel(20))
    değişken s = ""
    değişken i = 0
    while i < 4
      s = s + metin_yap(i * i) + ","
      i = i + 1
    son
    yazdır(s)
    yazdır(u8(200))
