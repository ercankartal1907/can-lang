# 0062 — Memory game example

Status: accepted (0.121.0)

**Decision.** `ornekler` also writes `ornek/hafiza`: 4x4 hidden cards (8 letter pairs, shuffled), keys a-p open two cards,
matches stay open, a miss hides both after 700 ms, the move counter is shown, q quits. Text mode.

**Notes.** Names of variables and functions are at most 8 letters and may not be built-in names (`harf`).

**Verified** in v86 only (`MemoryGameTests`).
