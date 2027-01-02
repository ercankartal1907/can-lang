# 0061 — Tic-tac-toe example

Status: accepted (0.120.0)

**Decision.** `ornekler` also writes `ornek/xo`. The player is X and presses 1-9 (left to right, top to bottom); the
computer is O: it completes its own line if it can, blocks the player's, takes the centre, else a random free cell.
Text mode (`ciz`). Result lines: `kazandin!`, `bilgisayar kazandi`, `berabere`, `xo kapandi` (q).

**Notes.** Shows `fn` with array parameters and early `return` inside loops. `son` cannot be a variable name.

**Verified** in v86 only (`TicTacToeTests`).
