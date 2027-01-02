# 0067 — Shell and interpreter robustness

Status: accepted (0.126.0)

**Decision.** A robustness test feeds the shell 40 bad lines (missing arguments, bad addresses, huge numbers, long lines) and then runs `sinama`. It found two bugs. (1) `dil` returned the "stop" code, so it halted the kernel; it now returns to the prompt. (2) Integer overflow in the in-OS language (literals, `+ - *`, `us`) hit the 64-bit overflow panic and stopped the OS; results now wrap to signed 32 bits (`y_sar`), the width in which values are stored.

**Verified** in v86 only.
