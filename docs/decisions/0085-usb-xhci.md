# 0085 — USB klavye ve fare (xHCI)

Status: accepted (2.6.0)

USB klavye/fare olmadan yeni PC'ler kullanılamaz (çoğu masaüstünde PS/2 yok). kernel/usb.can bir xHCI (USB 3 denetleyicisi) yoklama sürücüsüdür: PCI'da sınıf 0x0C0330 aranır, BIOS'tan devralınır, sıfırlanır, komut ve olay halkaları kurulur; kök portlardaki aygıtlar adreslenir, HID önyükleme klavyesi ve faresi yapılandırılır (hub yok). Klavye raporları tarama kodlarına (set 1), fare raporları PS/2 paketlerine çevrilip mevcut kuyruklara verilir; böylece kabuk, masaüstü ve fare kodu değişmez. Açılışta ana_gui.can usb_hazirla() çağırır, klavye_tara_ham boştayken usb_yokla() çağırır. PS/2 durum baytı 0xFF ise (i8042 yok) PS/2 okunmaz. Sınama: tests/xhci_fake.py, belirtimden yazılmış sahte xHCI denetleyicisi (halkalar, bağlamlar, betimleyiciler) Unicorn içinde çekirdeği çalıştırır. Gerçek donanımda denenmedi; yalnızca BIOS tarafından 32 bit BAR0 olan denetleyiciler, hub ve USB 2 ayrı denetleyici (EHCI) desteklenmez.

**Verified** in v86 only.
