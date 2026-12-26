# 0050 — File tools and the real-time clock

Status: accepted (0.109.0)

**Decision.** New shell commands: `kopyala KAYNAK HEDEF` and `tasi KAYNAK HEDEF` (copy / move a file; if HEDEF is a directory the file goes inside it with the same name; directories themselves are not copied or moved, and copying a file onto itself is refused), `saat` (date and time `YYYY-MM-DD SS:DD:SS` from the CMOS clock), `bilgi` (version, file records in use, kernel heap use, history size). In-OS language built-ins `saat()` and `tarih()` return the time and date as text.

**How.** `kernel/saat.can` reads CMOS registers 0, 2, 4, 7, 8, 9 through ports 0x70/0x71, waits while the update-in-progress bit is set and converts BCD when register B says so. The clock is whatever the machine says: QEMU gives UTC unless started with `-rtc base=localtime`; v86 gives the host's time. A move is a copy followed by a delete.

**Limits.** 24-hour mode is assumed; the century is taken as 20xx.

**Verified** in v86 only (`tests/test_apps.py`, class `ToolTests`). Not tried on QEMU or real hardware.
