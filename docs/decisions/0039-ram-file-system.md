# 0039 — A file system in RAM

Status: accepted (0.97.0)

## Why
The last piece of the plan: named, stored data the shell can create, read and remove. There is no disk driver yet, so this is a file system *in memory*: it gives the kernel the interface of a file system, and everything in it is lost at reset. It is built on the allocator (0038), which is what it is meant to exercise.

## What
`kernel/dosya.can`. A flat directory of 32 records of 48 bytes (name, zero padded, 32 bytes; data address; size; in-use flag), allocated once by `fs_hazirla()`. File contents are blocks from `ayir`. Names are 1–31 bytes of visible ASCII (33–126, so no spaces), unique, case sensitive. At most 32 files, at most 1 MiB each.

| Function | Meaning |
|---|---|
| `fs_yaz(ad, uz, veri, n, ekle)` | write `n` bytes at memory address `veri` to the file named by the `uz` bytes at `ad` (created if missing); `ekle = 1` appends. 0 ok, 1 bad name, 2 directory full, 3 out of memory, 4 too big |
| `fs_boyut`, `fs_veri` | size (or -1) and data address (0 for empty or missing) |
| `fs_sil` | 0 deleted, 1 no such file |
| `fs_say` | number of files |
| `fs_yaz_metin`, `fs_oku_metin`, `fs_sil_metin` | the same with text arguments (content at most 200 bytes, ASCII for reading), for kernel code and tests |

A write allocates the new content first and frees the old only afterwards, so a write that fails (code 3 or 4) leaves the file as it was. Zero-length files hold no block. Names and data travel as memory addresses because text values cannot be cut into pieces natively; the text functions copy into scratch buffers at 0x1100 (name) and 0x1200 (content). The directory address is at 0x6C0.

Shell: `dosya AD ICERIK` (create or replace, the rest of the line is the content, leading spaces dropped), `ekle AD ICERIK`, `goster AD`, `sil AD`, `dizin` (names, sizes, count).

## Limits, said plainly
No disk, so no persistence. No subdirectories, no timestamps, no permissions, no binary-safe shell commands (content comes from the typed line). Linear lookups. The VM stops a program after a million operations, so megabyte-size tests run natively only.

## Checks
Random scripts of writes, appends, reads, deletes, bad names and counts are compared with a Python dict model on the VM and natively, with the allocator's chain checker after every operation; the 32 file limit; a megabyte file, running out of memory, the size limit; a refused write changes nothing; after creating and deleting 50 files only the directory block stays allocated; seven mutants (prefix names matching, directory-full code, append offset, missing free, name length, name characters, size limit) fail the suite. The shell commands run in the v86 emulator.

## Not decided here
A disk driver and a real on-disk format (the floppy image is the only disk the emulator has), subdirectories, loading and running programs from files, a system-call interface for programs written in CAN.
