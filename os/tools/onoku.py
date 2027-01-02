#!/usr/bin/env python3
"""onoku.py SQUASHFS KOK SIRA: sıralı bölümlerin squashfs içindeki yerini (MB) yazar: ad başlangıç uzunluk. Dosya yerleri inode tablosundan okunur."""
import os, struct, subprocess, sys
f = open(sys.argv[1], "rb"); kok = sys.argv[2]; MB = 1 << 20
sb = struct.unpack("<IIIIIHHHHHHQQQQQQQQ", f.read(96))
inode_say, blok, bitis, inode_t, dizin_t = sb[1], sb[3], sb[12], sb[15], sb[16]
assert sb[0] == 0x73717368 and sb[5] == 6, "zstd squashfs değil"
f.seek(inode_t); ham = f.read(dizin_t - inode_t); p = 0; parca = []; sikis = []
while p < len(ham):
    n = struct.unpack_from("<H", ham, p)[0]; b = n & 0x7fff; parca.append((n >> 15, ham[p + 2:p + 2 + b])); p += 2 + b
acik = iter(())
z = b"".join(v for a, v in parca if not a)          # ardışık zstd çerçeveleri tek seferde açılır
d = subprocess.run(["zstd", "-dc"], input=z, capture_output=True, check=True).stdout
if any(a for a, _ in parca):                        # sıkışmamış blok varsa sırayla birleştir
    ust = b""; k = 0
    for a, v in parca:
        if a: ust += v
        else: ust += d[k:k + 8192]; k += 8192
    d = ust
yer = {}; i = 0; boyut = {}
for _ in range(inode_say):
    t = struct.unpack_from("<H", d, i)[0]; i += 16
    if t == 1: i += 16
    elif t in (2, 9):
        if t == 2: bas, fr, _, boy = struct.unpack_from("<IIII", d, i); i += 16
        else: bas, boy, _, _, fr, _, _ = struct.unpack_from("<QQQIIII", d, i); i += 40
        n = boy // blok if fr != 0xffffffff else -(-boy // blok)
        uz = sum(x & 0xffffff for x in struct.unpack_from(f"<{n}I", d, i)); i += 4 * n
        if n: boyut.setdefault(boy, []).append((bas, bas + uz))
    elif t in (3, 10):
        n = struct.unpack_from("<II", d, i)[1]; i += 8 + n + (4 if t == 10 else 0)
    elif t in (4, 5): i += 8
    elif t in (6, 7): i += 4
    elif t == 8:
        say = struct.unpack_from("<H", d, i + 16)[0]; i += 24
        for _ in range(say): i += 12 + struct.unpack_from("<I", d, i + 8)[0] + 1
    elif t in (11, 12): i += 12
    elif t in (13, 14): i += 8
    else: raise SystemExit(f"bilinmeyen inode {t}")
ad = None; b = {}
for l in open(sys.argv[3], encoding="utf-8"):
    l = l.rstrip("\n")
    if l.startswith("["): ad = l[1:-1]; b[ad] = []
    elif l.startswith("/") and os.path.isfile(kok + l):
        y = boyut.get(os.path.getsize(kok + l), [])
        if len(y) == 1: b[ad].append(y[0])           # boyu tek olan dosya kesin bulunur
for ad, y in b.items():
    s, e = min(x[0] for x in y) // MB, -(-max(x[1] for x in y) // MB); ic = sum(x[1] - x[0] for x in y) / MB
    assert e - s < 1.4 * ic + 20, f"{ad}: bölüm dağınık ({e - s} MB içinde {ic:.0f} MB)"
    print(ad, s, e - s)
print("dizin", inode_t // MB, -(-bitis // MB) - inode_t // MB)
