# 0040 — ATA disk driver and a file system that survives a reset

Status: accepted (0.98.0)

## Why
The RAM file system (0039) loses everything at reset. A disk fixes that, and it needs no interrupts: an ATA disk can be driven by polling.

## What
**Driver** (`kernel/disk.can`): primary IDE channel, first drive, LBA28, programmed I/O through ports 0x1F0–0x1F7. `disk_var()` (selects the drive, then an empty channel reads 0xFF or, on QEMU, 0; a present disk must also hold two different values written to the sector count and LBA registers — corrected in 0.99.0 after a QEMU report), `disk_oku(lba, adres)`, `disk_yaz(lba, adres)` (512 bytes, write is followed by a cache flush), each returning 0 or 1. Waits are bounded (200,000 polls), so a dead drive is an error, not a hang. It only reads and writes whole sectors; there is no partition table and no IDENTIFY, so the disk size is not checked (a sector beyond the disk is the controller's error).

**Format** (`kernel/kalici.can`), written to sector 0 and up of the *data disk* (the boot floppy is never written):

| Offset | Content |
|---|---|
| sector 0 | `CANF` (0x43414E46), version 1, file count, byte length L of the data, checksum (sum of the data's 32-bit words mod 2³²); little endian; the rest of the sector is zero |
| from sector 1 | per file: 32-byte name (zero padded), 4-byte size, the content padded with zeros to a multiple of 4 |

`kaydet()`: 0 saved, 1 no disk, 2 more than 1 MiB of data, 3 out of memory, 4 disk error. `yukle()`: 0 loaded, 1 no disk, 2 no valid file system on the disk, 3 out of memory, 4 disk error. Loading checks the magic, the version, the count (at most 32), the length (at most 1 MiB, multiple of 4), the checksum, that every name ends inside its 32 bytes and that every record fits in L, and only then deletes the current files and creates the saved ones. A bad image therefore changes nothing. The two functions allocate a staging buffer from the allocator and free it again.

Shell: `disk` (is there a disk), `kaydet`, `yukle`. Nothing is loaded automatically at boot, and `kaydet` writes the whole file system, replacing what was there.

**Not a journal.** Power loss in the middle of `kaydet` leaves a half-written disk; the checksum notices that on the next `yukle`, but the old copy is gone. A two-slot scheme would fix it.

**Test machinery.** `Machine.disk` (a `bytearray`) gives the simulated machine an ATA disk with the same register protocol, so the VM runs the driver without an emulator. `emulate.boot(..., disk=bytes)` attaches a disk to v86's IDE controller and returns its bytes after the run, so a second boot can start from them. `VM(..., max_steps=N)` and `run_program(..., max_steps=N)` raise the VM's operation budget (default still 1,000,000): booting the whole kernel on the VM takes more than that.

## Checks
Sector round trip, errors and untouched neighbours on the simulated disk; high sector numbers (above 65,535); the written image compared byte for byte with an independent Python writer, and images made in Python loaded by the kernel; random sets of files saved, deleted and loaded back; eleven kinds of bad image (magic, version, checksum, blank, flipped data bit, length, count over 32, 33 valid files, name without end, record past the end); the same through the v86 emulator over **two separate boots** (save in the first, an empty start and `yukle` in the second, the disk identical afterwards); no disk and a blank disk; a 600,000 byte file saved and loaded and a 1.2 MB set refused. Mutants of the validation, the checksum, the length field, the LBA byte split and the cache flush fail the suite.

## Not decided here
Interrupt-driven disk I/O, IDENTIFY and disk size, partitions, a block layer shared with a real on-disk file system (this one is saved and loaded as a whole), the second IDE channel, SATA.
