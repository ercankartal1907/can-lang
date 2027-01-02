# 0117 — Realtek RTL8139 ağ kartı (2.13.0)

Status: accepted (2.13.0)

QEMU'nun `-nic user,model=rtl8139` kartı ve birçok eski PC bu çipi kullanır. `kernel/rtl8139.can`: PCI 10EC:8139, G/Ç portu BAR0, sıfırlama CR 0x37, MAC portlardan, 8 KiB halka alım arabelleği (RBSTART 0x30, RCR 0x8F, WRAP), 4 gönderim yuvası (TSAD 0x20, TSD 0x10, OWN biti beklenir), CAPR (0x38) = ofset - 16. `ag.can` NE2000, e1000, RTL8169'dan sonra bunu dener (EB_ETKIN 3). Durum 0x8A1830, DMA 0x19F8000-0x19FD000. Yalnız Unicorn'da sahte kartla sınandı (`tests/r8_fake.py`); QEMU'da ve gerçek donanımda denenmedi.
