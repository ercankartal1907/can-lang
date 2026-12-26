# 0077 — Yüksek çözünürlük (Bochs VBE)

Status: accepted (1.8.0)

`grafik(0, 800, 600)` 640x480, 800x600 ve 1024x768 kiplerine geçer: Bochs VBE yazmaçları (G/Ç 0x1CE/0x1CF), 8 bit renk, doğrusal çerçeve arabelleği (adres PCI 1234:1111 BAR0'dan, bulunamazsa 0xE0000000), mevcut 256 renk paleti. `genislik()` ve `yukseklik()` ölçüyü verir; fare sınırları ölçüye uyar. Büyük kiplerde arka tampon 0x1800000'dadır (en az 32 MB RAM). VBE yoksa ya da boyut desteklenmiyorsa 'bu cozunurluk yok' hatası. 320x200 kip 13h eskisi gibi. 16/24/32 bit renk yok.

**Verified** in v86 only.
