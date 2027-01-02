# 0074 — Profiler for programs inside the OS

Status: accepted (1.5.0)

**Decision.** `tools/profile_os.py` profiles the in-OS interpreter: it boots the kernel in v86, runs a program and samples the emulated instruction pointer every millisecond, mapping samples to kernel functions through the nasm listing. Findings for a loop of `i = i + 1; s = mutlak(i)`: the time is spread over the expression parser and the character scanners (`y_temel` 11%, `y_adim` 11%, `y_birli` 9%, `y_ilerle` 8%, `y_sozcuk` 8%, `y_rakam_mi` 5%, `y_harf_mi` 5%), not in one hot spot. Tried and measured: a cache that jumps straight to the right builtin group, and rewriting the character loops with local pointers; neither gave a difference outside the +-10% run-to-run noise, so both were dropped. A real speed-up needs a different design (tokenize each line once, then run the tokens) and is left for later. Kernel unchanged in this release.

**Verified** in v86 only.
