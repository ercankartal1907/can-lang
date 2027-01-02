# 0038 — Kernel memory allocator

Status: accepted (0.96.0)

## Why
Everything so far used fixed addresses. A file system and programs need memory handed out and taken back. The native back end's own heap (text concatenation) never frees, and WASM's reference counts are not available on bare metal, so the kernel gets an allocator written in CAN.

## What
`kernel/ayirici.can`, a first-fit allocator over a chain of blocks in raw memory, 0xA00000–0xC00000 (2 MB). Each block has an 8-byte header (payload size, a multiple of 8, and a state word) followed by the payload. State words are `0xA110C8ED` (in use) and `0xF2EEF2EE` (free); ordinary data rarely looks like either, so a wrong or repeated free is noticed.

| Function | Meaning |
|---|---|
| `yigin_hazirla()` | one free block covering the heap |
| `ayir(n)` | payload address of a block of at least `n` bytes (rounded up to 8), or 0 when `n` is not in 1..2 MB or nothing fits; first fit; a block is split when the rest holds a header and 8 bytes |
| `birak(adres)` | 0 freed, 1 not a payload address (outside the heap, unaligned, not a block header behind it), 2 already free; every free merges neighbouring free blocks in one pass over the chain |
| `yigin_dogrula()` | 0 when the chain is consistent (valid states, sizes aligned, blocks end exactly at the heap end), else the address of the first bad block |
| `yigin_durumu()` | writes used bytes, free bytes, largest free block and block count to 0x6A0–0x6AC |
| `yuk_icinde(adres)` | 1 when the address lies in the payload of a block in use |

Costs: `ayir` and `birak` walk the chain, so they are linear in the number of blocks. That is fine for a few hundred blocks and wrong for anything larger; a size-class free list is the next step if it matters.

Shell: `ayir N`, `birak ADRES`, `yigin`. `yaz` may now write to the scratch area 0x800000–0x9FFFFF or inside a block in use, never into headers or free blocks (the shell cannot corrupt the heap by accident; `bellek_yaz*` from kernel code still can).

Zeroing is not done: a fresh block holds whatever was there. Memory is not shared with the native back end's concatenation heap (0x200000–0x600000).

## Checks
A Python model of the same algorithm (first fit, split rule, merge after free) is compared line by line with the CAN code on random scripts of allocations, frees, wrong frees and zero or oversized requests, on the VM and as native code, with `yigin_dogrula()` after every fifth operation; freeing 40 random blocks in random order leaves one block; a directed split-threshold test; corruption is reported. Mutants (split threshold, rounding mask, no merging, `>` for `>=`) fail the suite. The shell commands run in the v86 emulator.

## Not decided here
Zeroed allocation, `resize`, alignment above 8, a free list per size, locking (there are no interrupts), giving `ayir` to the language itself (a `bellek_ayir` system call).
