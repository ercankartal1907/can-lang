# 0065 — System commands

Status: accepted (0.124.0)

**Decision.** The shell gets `surum` (prints the version), `sinama` (self-test: RAM, allocator chain, file-system round trip; prints `hepsi tamam` or the number of failures), `kapat` (ACPI power-off through ports 0x604 and 0xB004, works on QEMU and Bochs) and `yeniden` (reset through the keyboard controller, port 0x64 value 0xFE).

**Verified** in v86 only.
