# 0041 — Graphics mode, mouse and a desktop

Status: accepted (0.100.0)

## Why
Text and a shell are not much of an operating system to look at. A desktop with a mouse is the next visible step, and it needs no compiler change.

## What
**Graphics mode.** `can build --graphics` (`build_image(..., graphics=True)`) makes the boot sector call the BIOS (`int 10h`, AX=0013h) before entering protected mode: VGA mode 13h, 320x200, 256 colours, one byte per pixel at 0xA0000. The text console of `yazdır` keeps writing to 0xB8000, which is not shown in this mode, so a graphical program should use the serial port (`seri.can`) for messages.

**`kernel/grafik.can`.** Palette (16 EGA colours + desktop teal, title blue, shadow), `nokta`, `dikdortgen`, `cerceve`, `harf`, `yazi`, `yazi_bellekten`, all clipped to the screen; drawing goes to a back buffer at 0x300000 and `ekrana_kopyala()` copies it to the screen (no flicker, no per-pixel video writes). **Font:** the 8x8 table of the PC BIOS at physical 0xFFA6E, first 128 characters. SeaBIOS (QEMU, v86) has it; a BIOS without it would draw blanks or garbage.

**`kernel/fare.can`.** PS/2 mouse: enable the auxiliary device (0xA8), defaults (0xF6), data reporting (0xF4); the three-byte packets are decoded (sign bits, sync bit 3, buttons) and the position is clamped to the screen. Mouse and keyboard bytes arrive on the same port 0x60; bit 5 of status 0x64 says which. `girdi_yokla()` is the one shared poll (the keyboard translation `klavye_cevir` was split out of `klavye_harf`). Polling, no interrupts.

**`kernel/masaustu.can`, `masaustu_ana.can`.** Teal desktop, three windows (Notlar: typed text; Dosyalar: the RAM file system; Hakkinda), a task bar with the mouse position. Click raises a window, dragging a title bar moves it (it may leave the screen on the left, not the title bar's top), the focused window has a blue title bar, typed characters go into Notlar, Esc leaves. The whole desktop is redrawn on every event; that is fast enough because the native code is, and would not be on the VM (a redraw is several million VM operations).

**Test machinery.** `Machine.mouse` queues mouse bytes (taken before keyboard bytes, status bit 5); `emulate.boot` accepts mouse steps (`"\x02" + JSON {"d": [dx, dy], "b": [left, middle, right]}`, dy positive = down, at most about 120 per step) and returns the mode 13h frame (`frame_pixels`, `save_png`). v86 keeps the mode 13h frame in `vga_memory` with pixel i at plane i&3, offset i&~3.

## Honest status
Verified in v86 only: drag, focus and typing in the emulator, and a screenshot is in the project files. Not tried in QEMU or on real hardware (the PS/2 mouse initialisation is the part most likely to differ: real controllers can need the sequence repeated or a longer wait). No interrupts, no window close/resize, no overlapping redraw optimisation, text only in the Notlar window, no mouse wheel.

## Not decided here
Interrupt-driven input, a window manager as separate tasks (needs multitasking, next), higher resolutions (VESA), a proper font with accents.
