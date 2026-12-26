# 0080 — Tab tamamlama ve çekirdeğin 1 MB üstüne taşınması

Status: accepted (2.1.0)

Kabukta `Tab` son sözcüğü tamamlar: ilk sözcük için komut listesinden, sonrakiler için çalışma dizinine göre dosya ve dizin adlarından (dizin adlarına `/` eklenir, tek aday sonuna boşluk, çok aday ortak başlangıç ya da liste). Konsol satır okuyucusu Tab'de kabuğa döner (`TAB_ISTE`/`TAB_N`, 0x6B0/0x6B4) ve `konsol_satir_oku_n` ile devam eder. Tab kodu çekirdeği 568 KB sınırının üstüne çıkardığı için (kod üreteci ~140 bayt/satır verir) çekirdek artık 0x100000'a yüklenir: önyükleme sektörü her sektörü 0x8000'e okuyup BIOS int 15h/87h ile yukarı kopyalar; `KERNEL_BASE` 0x100000, `MAX_KERNEL` 1 MB (yığın 0x200000'da başlar). Gerçek BIOS'larda int 15h/87h standarttır; QEMU ve v86'da bu yol sınanmıştır, gerçek donanımda sınanmadı.

**Verified** in v86 only.
