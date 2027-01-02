# 0081 — Açılışta grafik masaüstü

Status: accepted (2.2.0)

CAN OS artık varsayılan olarak `kernel/ana_gui.can` ile açılır: 800x600 VBE masaüstü, Terminal/Dosyalar/Hesap/Sistem pencereleri, Başlat menüsü, görev çubuğu, fare ile sürükleme. Metin kabuğu, düzenleyici ve oyunlar Terminal penceresinde gölge metin tamponu (0x6B8) üzerinden değişmeden çalışır; grafik programları masaüstünü askıya alır. Klavye/fare kodu import döngüsü olmasın diye klavye_temel/fare_temel olarak bölündü. Test paketi metin kipinde ana.can ile çalışmaya devam eder.

**Verified** in v86 only.
