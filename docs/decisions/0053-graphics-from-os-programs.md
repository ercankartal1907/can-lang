# 0053 — Graphics from programs inside the OS

Status: accepted (0.112.0)

**Decision.** Programs run with `calistir` can switch the screen to 320x200 with 256 colours and draw:
`grafik()` (switch and clear), `nokta(x, y, renk)`, `kutu(x, y, w, h, renk)` (filled), `cerceve(x, y, w, h, renk)`,
`cizgi(x1, y1, x2, y2, renk)`, `daire(x, y, r, renk)`, `dolu_daire(x, y, r, renk)`, `yazi(x, y, deger, renk)`,
`nokta_oku(x, y)`, `rgb(r, g, b)` (0-255 each, gives the nearest colour of the palette) and `metin_modu()`.
Colours 0-15 are the usual text colours, 16-231 a 6x6x6 colour cube, 232-255 greys. Drawing before `grafik()` is an
error ("once grafik() cagrilmali"). When a program ends in graphics mode without an error the OS waits for a key, so the
picture stays on screen, then returns to text mode. On an error or ESC it returns at once and prints the error.
Two examples: `ornek/resim` (a picture) and `ornek/top` (a bouncing ball).

**How.** The kernel runs in protected mode, so the BIOS cannot change the mode. `kernel/vga_mod.can` writes the standard
register sets for mode 13h and mode 03h (misc, sequencer, CRTC, graphics controller, attribute controller). Mode 13h
overwrites plane 2, which holds the text font, so the 8 KB font is copied out before the switch and written back after
it; the text palette (DAC 0-63) is restored too. `yazi` draws with that saved 8x16 font. Drawing goes straight to video
memory at 0xA0000 (no back buffer), so a moving shape should be erased and redrawn right away to avoid flicker.

The register tables are stored as hex text because CAN text literals encode bytes 0x80 and above as two UTF-8 bytes.

**Limits.** One mode (320x200). No back buffer. No mouse for programs. `yaz` output is not visible while in graphics
mode (it still goes to the serial port).

**Verified** in v86 only (`tests/test_os_graphics.py`): pixels read back from video memory, the font plane is identical
before and after a round trip, and the shell works after returning. Not tried on QEMU or real hardware.
