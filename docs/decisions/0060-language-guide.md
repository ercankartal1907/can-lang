# 0060 — Language guide inside the OS

Status: accepted (0.119.0)

**Decision.** The shell command `dil` prints a one-screen reference of the in-OS language: variables, operators,
control flow, functions, `kullan`, and the built-ins grouped by area (text, lists, dicts, numbers, files, screen,
graphics, mouse, sound). `yardim` lists it. The text is plain ASCII and fits 25 lines.

**Why.** Programs are written inside the OS (`edit`, F5), so the reference should be there too.

**Verified** in v86 only (`LanguageGuideTests`).
