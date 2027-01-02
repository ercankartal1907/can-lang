# 0059 — Brick game example for the OS

Status: accepted (0.118.0)

**Decision.** `ornekler` also writes `ornek/tugla`, a brick breaker in the in-OS language. 8x5 bricks (5 colours), a
48-pixel paddle moved 16 pixels per press with the left/right arrows or a/d, 3 lives, 10 points per brick, a note per
brick row through `ses`. Before each serve the program waits ("bir tusa bas"); arrows move the paddle and ball together,
any other key serves, q quits. The ball bounces off the paddle at an angle chosen by where it hits.

**How.** It uses only existing built-ins (`grafik(1)`, `kutu`, `yazi`, `goster`, `tus`, `tus_bekle`, `bekle`, `ses`).
Bricks are redrawn only while the ball is in the brick zone; elsewhere just the ball and paddle rows are cleared.
In-OS variable names are limited to 8 letters (found while writing it).

**Verified** in v86 only (`BrickGameTests`): start screen pixels (40 bricks, paddle, ball), paddle movement, quit.
