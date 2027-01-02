# 0042 — Interrupts, timer and tasks (0.101.0)

Status: accepted (0.101.0)

**Decision.** Freestanding code gets a new capability `hardware.cpu` and five builtins: `kesme_ac()` (sti), `kesme_kapat()` (cli), `bekle()` (hlt), `gorev_gec(eski_adres, yeni_esp)` (switches stacks) and `islev_adresi("ad")` (address of a function, compile-time name only).

A zero-parameter function named `kesme_<n>` (n < 256) becomes the handler for vector n: the bare platform emits a stub (`pushad; cld; call; popad; iretd`) and fills the IDT at start-up. Vectors below 32 without a handler stop the kernel with a message; other vectors are ignored. The PIC, PIT and end-of-interrupt are programmed in CAN with ports (`kernel/gorev.can`).

Tasks: each has its own stack; the timer handler (`kesme_32`) round-robins by swapping stacks. A new task's stack holds `[ebp][entry][gorev_bitti]`; the entry function must call `kesme_ac()` first because the switch happens inside the handler.

**Limits.** VM, interpreter and the Linux platform refuse these builtins with a clear error. Handlers must not use the text allocator (not reentrant). No priorities, sleeping or locks yet. The exception path (vectors < 32) is emitted but not exercised by a test.

**Verified** in v86 only: two tasks and the main task alternate (`ABABABABAB`); a mutation that disables switching fails the test. Not tried on QEMU or real hardware.
