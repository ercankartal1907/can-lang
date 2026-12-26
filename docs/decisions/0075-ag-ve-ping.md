# 0075 — Ağ: NE2000 sürücüsü, ARP ve ping

Status: accepted (1.6.0)

NE2000 (G/Ç 0x300) kartı yoklamalı (kesmesiz) sürülür: sıfırlama, PROM'dan MAC, alma halkası (0x46–0x80), uzak DMA ile gönderme. Ethernet, ARP (istek ve yanıt) ve IPv4/ICMP yankı yazıldı; kabukta `ag` ve `ping A.B.C.D`. Sabit adres 10.0.2.15/24, ağ geçidi 10.0.2.2 (QEMU kullanıcı ağı). Zaman aşımı PIT sayacıyla ölçülür. TCP/UDP, DHCP ve DNS yok. Test için v86 çalıştırıcısına sahte bir ağ eşi eklendi (ARP ve ICMP yanıtlar).

**Verified** in v86 only.
