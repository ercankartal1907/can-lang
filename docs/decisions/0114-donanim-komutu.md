# 0114 — `pci` ve `donanim` komutları (2.12.0)

Status: accepted (2.12.0)

## Bağlam
CAN OS gerçek PC'lerde hiç denenmedi; bir şey çalışmazsa neyin bulunamadığı görülemiyordu.

## Karar
`kernel/donanim.can`: `pci` komutu PCI aygıtlarını `yol:aygıt.işlev satıcı:aygıt sınıf` olarak listeler (yalnızca `pci_tara()`'nın bulduğu yollar, köprüler dahil), `donanim` komutu PCI sayısını, USB durumunu ve hangi disk sürücüsünün (AHCI, NVMe, IDE) etkin olduğunu yazar. Kullanıcı çıktıyı olduğu gibi bildirebilir.

## Sonuç
Yalnızca okuma yapar; yeni PCI taraması eklemez (önbelleği kullanır), açılışı yavaşlatmaz.
