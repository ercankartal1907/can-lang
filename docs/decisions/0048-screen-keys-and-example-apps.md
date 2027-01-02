# 0048 — Screen, keys, sleep and example apps in the in-OS language

Status: accepted (0.107.0)

**Decision.** Programs written inside the OS can draw and react to keys, so games and full-screen apps can be written in the in-OS language itself. New built-ins: `temizle()` clears the screen, `konum(satir, sutun)` moves the cursor (the next `yaz` starts there), `ciz(satir, sutun, metin_ya_da_kod, renk)` writes straight into the 80x25 text screen (colour optional, default 7; nothing goes to the serial port), `tus()` returns a key without waiting (0 if none; arrows are 257 up, 258 down, 259 left, 260 right, as in the editor), `tus_bekle()` waits for one, `bekle(ms)` sleeps up to 10 s by polling the PIT counter, `cikar(a)` removes and returns an array's last element. A program that waits (`tus`, `tus_bekle`, `bekle`, `oku`) is interactive: its step counter starts again, so games are not stopped by the 3,000,000-step limit.

The shell command `ornekler` writes four example programs into `ornek/`: `yilan` (snake: arrows, q), `tahmin` (guess the number), `notlar` (notes kept in `notlar.txt`; `kaydet` puts them on disk) and `asal` (sieve of Eratosthenes). They are written in the in-OS language and live in `kernel/ornekler.can` as text.

**Why a command and not files at boot.** Putting them in the file table at boot would take 5 of its 32 records and change what `dizin` shows on every boot.

**Limits.** `bekle` assumes the BIOS left PIT channel 0 at its usual 18.2 Hz period. A program stuck in a loop that never waits still needs the step limit; there is no key to stop a running program yet.

**Verified** in v86 only (`tests/test_os_language.py`, class `ExampleAppsTests`: the four examples, the snake's screen after a turn). Not tried on QEMU or real hardware.
