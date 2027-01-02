# 0111 — Realtek RTL8169/8168 ağ kartı

Status: accepted (2.11.0)

Çoğu masaüstü anakartta Intel değil Realtek Gigabit (RTL8168/8111, RTL8169) kartı vardır. kernel/rtl8169.can: PCI'da Realtek 10EC:8168/8169/8161/8167 aranır, bellek BAR'ı açılır, kart sıfırlanır (CR.RST), MAC adresi kimlik yazmaçlarından (0x00-0x05) okunur, 8 girişlik alma ve gönderme halkaları kurulur (16 baytlık tanımlayıcılar: OWN, EOR, FS, LS, uzunluk), TNPDS/RDSAR yazılır, RCR hepsini kabul eder, CR'de RE|TE açılır. Gönderme TPPoll.NPQ ile tetiklenir, alma OWN bitinin inmesiyle yoklanır, 4 baytlık CRC atılır. ag.can sırayla NE2000, e1000, Realtek dener. Sınama: tests/rtl_fake.py, r8169 programlama modelinden yazılmış sahte kart Unicorn içinde çekirdeği çalıştırır (tests/test_rtl8169.py). Gerçek donanımda denenmedi; kayıt adresleri ve tanımlayıcı bitleri belleğimden (Linux r8169 sürücüsünün bilinen modeli), çip sürümüne göre ek PHY/MAC kurulumu gerekebilir, o durumda kart çalışmayabilir. QEMU bu kartı taklit etmez (rtl8139 ayrı bir çiptir, desteklenmiyor).

**Verified** in Unicorn only.
