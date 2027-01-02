# 0133 — Türkçe Python

Status: accepted

Bağlam: çino hazır dillerde (önce Python) Türkçe sözcük ve Türkçe harflerle yazmak istiyor.

Karar: belirteç düzeyinde çeviri (`can/turkpy.py`): yalnızca NAME belirteçleri, kullanıcının bağlamadığı adlar çevrilir; sonuç düz Python olarak `exec` edilir. Sözcükler CAN'la ortak tutuldu (tek set öğrenilsin). Neden çeviri: Python'un tüm kütüphaneleri ve hız aynen kalır, sıfır ek bağımlılık; satır numaraları korunduğu için hatalar doğru satırı gösterir.

Sınırlar: CAN izin sistemi yok (belgelendi); Studio'da `.tpy` ayrı süreçte, 30 sn sınırlı, `girdi()` yok; yöntem adı çevirisi `.ad` biçiminde sezgiseldir (kendi sınıfında `ekle` tanımlarsan çevrilmez). Başka diller için aynı kalıp kullanılabilir, şimdilik yok.
