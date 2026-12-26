# 0071 — Text tools

Status: accepted (1.3.0)

**Decision.** The shell gets `ara METIN DOSYA` (prints the lines that contain the text, with line numbers, and a count) and `say DOSYA` (lines, words, bytes). Tried and dropped: rewriting `y_bosluk`/`y_sozcuk` of the in-OS interpreter with fewer calls gave no measurable speed-up in v86, so the interpreter is unchanged.

**Verified** in v86 only.
