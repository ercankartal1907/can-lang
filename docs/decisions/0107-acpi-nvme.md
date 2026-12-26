# 0107 — ACPI kapatma ve NVMe disk

Status: accepted (2.9.0)

Gerçek PC'de 'kapat' ve 'yeniden' komutlarının çalışması için ACPI, yeni PC'lerde diskin görünmesi için NVMe gerekir. kernel/acpi.can: RSDP aranır (UEFI yükleyicinin bilgi bloğunda +28'e koyduğu adres, EBDA, 0xE0000-0xFFFFF), RSDT'den FADT bulunur, ACPI açılır (SMI_CMD), DSDT içindeki _S5_ nesnesinden SLP_TYP okunur ve PM1a/PM1b_CNT'ye yazılır; yeniden başlatmada FADT sıfırlama yazmacı, sonra klavye denetleyicisi, sonra 0xCF9 denenir. Masaüstündeki Kapat ve Yeniden bas. ile kabuktaki kapat/yeniden bunu kullanır. kernel/nvme.can (karar 0107): PCI sınıf 01/08/02, BAR0, yönetici kuyruk çifti ve bir G/Ç kuyruk çifti (16 girdi), ad alanı 1 (512 baytlık blok), okuma/yazma/flush, yoklamalı; disk.can AHCI'den sonra buna bakar. Sınama: Unicorn içinde sahte ACPI tabloları (tests/test_acpi.py) ve belirtimden yazılmış sahte NVMe (tests/nvme_fake.py, tests/test_nvme.py). Gerçek donanımda denenmedi; hepsi tek komutluk, kesmesiz yoklamadır.

**Verified** in v86 only.
