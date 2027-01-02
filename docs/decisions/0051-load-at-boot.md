# 0051 — Load the disk at boot, run "baslat"

Status: accepted (0.110.0)

**Decision.** When the shell starts and an IDE disk with a valid CAN file system is attached, its files are loaded (as `yukle` does) and the shell says `diskten yuklendi: N dosya`. If the root holds a file named `baslat`, it is run as an in-OS program right away (ESC stops it). A blank or foreign disk is left alone and the shell starts empty, as before. `kaydet` is still manual.

**Why.** Saved work should come back without typing `yukle`, and a start-up program lets the person make the OS greet them, open a menu, or start a game.

**Changed test.** `tests/test_disk.py::test_files_survive_a_reboot` expected an empty file list right after the second boot; it now expects the loaded files.

**Verified** in v86 only (`tests/test_apps.py`, class `BootTests`: save, reboot from the saved disk, `baslat` runs; a blank disk boots empty). Not tried on QEMU or real hardware.
