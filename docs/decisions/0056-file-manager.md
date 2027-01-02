# 0056 — A full-screen file manager

Status: accepted (0.115.0)

**Decision.** New shell command `dosyalar`: a full-screen list of the working directory (".." first, then directories,
then files with their sizes). Up/Down/Home/End select; Enter enters a directory or opens a file in the editor; F5 runs
the selected program; Delete removes it after an "e" (a directory must be empty); `n` creates a file (asks for the name,
then opens the editor); `d` creates a directory; ESC goes back to the shell. After editing or running, the list comes
back.

**How.** `kernel/dosyalar.can` draws the screen and returns an action (0 quit, 1 edit, 2 run) with the chosen path; the
shell (`dosya_yoneticisi` in `kabuk.can`) does the editing and running, since the editor and the interpreter are
imported there. The list is rebuilt from the file table after every key.

**Limits.** The RAM file system holds 32 entries, so the list needs no paging beyond simple scrolling. No rename or copy
in the manager yet (the shell has `tasi` and `kopyala`).

**Verified** in v86 only (`tests/test_apps.py`, `FileManagerTests`). Not tried on QEMU or real hardware.
