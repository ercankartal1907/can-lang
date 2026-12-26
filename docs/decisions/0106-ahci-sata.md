# 0106 — SATA disk (AHCI)

Status: accepted (2.9.0)

Yeni PC'lerde disk IDE değil SATA/AHCI olarak görünür; yalnızca IDE sürücüsüyle `kaydet` gerçek PC'de çalışmaz. kernel/ahci.can: PCI'da sınıf 01/06/01 aranır, ABAR (BAR5) açılır, AE bayrağı ve bağlı ilk ATA bağlantı noktası kurulur (komut listesi ve FIS 0x19E0000'da), IDENTIFY ile sektör sayısı okunur, okuma/yazma LBA48 DMA ile 512 baytlık bir ara bellek üzerinden yapılır, yazmadan sonra FLUSH CACHE EXT gönderilir. disk.can'daki disk_var/disk_boyut/disk_oku/disk_yaz ilk çağrıda AHCI diskine bakar; yoksa IDE yoluna düşer, böylece kalici.can ve diğer her şey değişmeden çalışır. Sınama: tests/ahci_fake.py, AHCI 1.3 belirtiminden yazılmış sahte denetleyici (komut başlığı, H2D FIS, PRDT, CI) Unicorn içinde çekirdeği çalıştırır. Gerçek donanımda denenmedi; yalnız ilk bağlantı noktası, tek sektörlük aktarım, kesme yok; NVMe ayrı sürümde.

**Verified** in v86 only.
