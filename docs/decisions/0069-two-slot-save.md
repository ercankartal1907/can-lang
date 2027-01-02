# 0069 — Power-loss safe save

Status: accepted (1.1.0)

**Decision.** `kaydet` writes two slots: A at sector 0, B at sector 1024. Each header carries a sequence number (offset 20; images from 0.98–1.0 have 0 there and still load). `kaydet` checks both slots completely (header, then the data checksum), writes the older or damaged one, data sectors first and the header last. `yukle` tries the newest valid slot and falls back to the other. A disk smaller than 1025 sectors (IDENTIFY tells the size) or data over 1023 sectors uses slot A in place, as before. The ATA driver no longer lets a leftover error bit of an earlier command block the next one, and `disk_boyut` reads the size with IDENTIFY (the simulated machine implements it too).

**Verified** in v86 only.
