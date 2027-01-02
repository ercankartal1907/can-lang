# 0072 — Big files

Status: accepted (1.4.0)

**Decision.** Larger limits and a library for big files. The file heap grows from 2 MB to 6 MB (0xA00000-0x1000000; the in-OS interpreter arena stays at 0x1000000, so the OS now needs at least 24 MB of RAM), a file may be 4 MB (was 1 MB), the editor opens 256 KB (was 32 KB), `kaydet` accepts 4 MB of data (above 1023 sectors it writes slot A in place with a higher sequence number, so the two-slot safety only applies to data up to about 511 KB). New in-OS builtins `dosya_boyut`, `dosya_parca(ad, ofset, n)` and the native `dosya_satirlar`, `dosya_satir`, `dosya_sozler`, `dosya_ara`; library `lib/buyuk` (`satirsay`, `satiral`, `sozsay`, `bulsatir`, `kopya`) and example `ornek/buyuk`, both written by `ornekler`. Measured: the interpreter is too slow to scan 300 KB character by character (about 13,000 statements a second), hence the native builtins. Parallel parts (decision 0073): editor Ctrl+F / Ctrl+G, shell `agac` and `bul`.

**Verified** in v86 only.
