# 0054 — Mouse and a back buffer for programs inside the OS

Status: accepted (0.113.0)

**Decision.** Programs get the PS/2 mouse: `fare_x()` (0-319), `fare_y()` (0-199) and `fare_tus()` (1 while the left
button is down). The mouse is switched on the first time one of them is called and starts at (160, 100). The positions
use the 320x200 graphics screen in text mode too (divide by 4 and 8 for a text cell).
`grafik(1)` switches to graphics with a back buffer: drawing goes to memory and `goster()` copies it to the screen in one
go, so animation does not flicker. `grafik()` without an argument draws straight to the screen, as in 0.112.0.
New example: `ornek/boya`, a paint program (left button paints, 1-9 colour, c clears, q quits).

**How.** Mouse and keyboard bytes arrive on the same port (0x60); bit 5 of the status port says which one. `klavye_tara`
now puts mouse bytes in their own 256-byte ring at 0x8CE000 instead of treating them as key codes; the mouse built-ins
drain the ring and the port (keyboard bytes they meet go to the keyboard queue) and decode 3-byte packets with
`fare_bayti` from `kernel/fare.can`. The back buffer is 64,000 bytes at 0x8E0000; every drawing function writes to the
current target (screen or buffer).

**Limits.** Left button only; no wheel. No mouse cursor is drawn for the program (`ornek/boya` draws its own).

**Verified** in v86 only (`tests/test_os_graphics.py`, `OsMouseAndBufferTests`), with mouse moves and clicks sent by the
emulator. Not tried on QEMU or real hardware.
