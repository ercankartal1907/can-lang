# 0125 — Disk yazma güvenliği, `kur` ve USB kurulum kılavuzu (2.17.0)

Status: accepted (2.17.0)

Gerçek PC'de AHCI/NVMe sürücüleri açıkken `kaydet` eskiden 0. sektöre CAN başlığı yazıyordu; bu Windows diskinin MBR/GPT'sini ezerdi. Karar: `kaydet` yalnızca (a) diskte zaten CAN başlığı varsa, (b) 0. sektör bütünüyle sıfır ve 1. sektör "EFI PART" değilse ya da (c) `kur EVET` ile açıkça izin verildiyse yazar; aksi hâlde hata 5 ve hiçbir şey yazılmaz. `kur` (EVET olmadan) yalnızca disk boyutunu ve uyarıyı yazar. `docs/KURULUM.md`: Rufus/Etcher/dd ile USB'ye yazma, BIOS/UEFI açılış adımları, Secure Boot, tanılama komutları (`donanim`, `pci`, `usb`, `ag`, `tus`). `tools/imaj_denetle.py`: imajın MBR/ESP/çekirdek yapısını ve SHA-256'sını denetler. Kapsam dışı (2.18.0'da yapıldı, karar 0126): önyükleyiciyi iç diske yazan gerçek yükleyici (imajın tamamı RAM'de yok; UEFI için ESP ve FAT yazımı gerekir), bu sonraki iş.
