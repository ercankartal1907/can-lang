# 0055 — Sound from the PC speaker

Status: accepted (0.114.0)

**Decision.** Programs can play tones: `ses(frekans, ms)` plays `frekans` Hz (20-20000) for `ms` milliseconds (0-10000)
and stops; with `ms` 0 the tone keeps playing until `sessiz()` or the end of the program. New example `ornek/piyano`
(keys a s d f g h j k play do re mi fa sol la si do, q quits).

**How.** PIT channel 2 in square-wave mode with divisor 1193182 / frekans (ports 0x43, 0x42); bits 0 and 1 of port 0x61
connect it to the speaker. The interpreter always switches the speaker off when a program ends.

**Limits.** One tone at a time, square wave only; the program waits while a timed tone plays.

**Verified** in v86 only (`OsSoundTests`): the channel 2 divisor is read back from the emulated PIT. Nobody has listened
to it yet; QEMU needs `-audiodev` and `-machine pcspk-audiodev=` to make the speaker audible.
