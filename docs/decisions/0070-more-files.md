# 0070 — More files

Status: accepted (1.2.0)

**Decision.** The RAM file system keeps 128 directory entries instead of 32 (6 KB block, cleared with 32-bit writes). The disk format is unchanged; images with more than 128 files are refused. Measured for later: the in-OS interpreter runs about 13,000 loop iterations a second in v86 (`s = s + i * 2; i = i + 1`), so speed is the next limit.

**Verified** in v86 only.
