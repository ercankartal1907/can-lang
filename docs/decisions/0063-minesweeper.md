# 0063 — Minesweeper example

Status: accepted (0.122.0)

**Decision.** `ornekler` also writes `ornek/mayin`: 8x8 board, 10 mines placed at the first open so it is never a mine. wasd moves the cursor `[x]`, space opens, f toggles a flag, q quits. Cells with no neighbouring mines open their neighbours by repeating passes until nothing changes. Text mode.

**Verified** in v86 only (`MinesweeperTests`).
