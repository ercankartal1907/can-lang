# 0044 — Directories

Status: accepted (0.103.0)

**Decision.** Directories are path names on top of the existing flat record table: a file is stored under the name `a/b/c`, and a record whose byte 44 is 1 is a directory. The shell keeps a current directory (`kernel/dizinler.can`, fixed addresses 0x880240/0x880244); `dosya`, `ekle`, `goster`, `sil`, `duzenle` and `calistir` resolve their name against it (a leading `/` means absolute). New commands: `mkdir AD`, `cd AD` (also `cd ..` and `cd /`), `pwd`; `dizin` lists the current directory only (`name/  dizin` for directories). `mkdir` needs an existing parent directory; `sil` refuses a directory that still has entries.

**Disk format.** Unchanged (version 1): a directory is saved as an entry with size 0 whose size word has bit 31 set; older images have no such entries and load as before.

**Limits.** The whole path counts against the 31-byte name limit and the table still holds 32 records, so deep trees are tiny. No `..` inside longer paths (only `cd ..`), no rename or move, no `rmdir` (use `sil` on an empty directory). Files created with `ekle` in a path whose parent is missing are not rejected.

**Verified** in v86 only (`tests/test_dirs.py`, including a reboot from the saved disk; dropping the bit-31 flag from `kaydet` is caught). Not tried on QEMU or real hardware.
