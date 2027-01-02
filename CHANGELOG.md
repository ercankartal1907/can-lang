# Changelog

## 2.18.21 — Native: satır_oku, dosyalar, kapanışlar
- Decision 0150. `--engine native` ve `can build --target linux`: `satır_oku`, `istem`, `tam_oku`, `dosya_oku`, `dosya_yaz`, `dosya_var`, `dizin_listele` çalışır; kurallar ve hata metinleri VM ile aynıdır. İzin derlerken verilir (`--allow console.read,filesystem.read`).
- İşlev değerleri ve kapanışlar native'de ve çekirdek görüntüsünde çalışır; tuttukları değerler iş bitince geri verilir.
- Düzeltme: `dosya_oku("a.txt/b")` ve 255 bayttan uzun adlar Python hatasıyla çökmek yerine CAN hatası verir; bozuk UTF-8 girdi de öyle.

## 2.18.20 — Oyunlar 2-3 kat, liste_ekle 40 kat hızlı; Türkçe json/url; dosya_var; ChatGPT paketi 2
- Decision 0148 (yama ChatGPT'den, denetlenip alındı). `std/oyun.can` durumu parçalamadan okur ve yazar, 16 MiB sanal bellek ilk kullanımda ayrılır; uzay oyununda bir adım 21 ms'den 7 ms'ye indi. Döngüde büyüyen listeye `liste_ekle` yerinde ekler (yalnızca liste hiç paylaşılmamışsa). `json_coz_metin` Türkçe harfleri, `url_coz` UTF-8'i çözer. Yeni `dosya_var` (`file_exists`). Yorumlayıcıda içe aktarılan sabitler işlevlerde görünür ve `kod_metin` çalışır; `kod_metin` WASM'da da var.
- Decision 0149. ChatGPT'nin ikinci paketi: `std/` isaretleme, kombinatorik, grafik, tahta, kelime_oyunu, mors; oyunlar `ornek_dort_tas/sudoku/ucan_kus/sokoban/kule/yaris/adam_asmaca`; program `ornek_grafik_ciz`.
- Testler: `tests/test_can19_regression.py`, `tests/chatgpt/`; ölçüm: `tools/olc19.py`.

## 2.18.19 — Kısa yazımlar ve native'de bütün metin işlemleri
- Decision 0146. Yeni yazımlar: `x += 1` (ve `-= *= /= //= %=`; `l[i].can -= 5` de olur), `yoksa eğer` / `elif` (zincire tek `son`), `her i içinde 0:5` (`10:0:-1` geri sayar), `f"Puan: {p}"`, `yazdır(a, b)`. Hepsi önceden söz dizimi hatasıydı, eski programlar aynı çalışır. Studio, sonucu kullanılmayan `liste_ekle(l, x)` için uyarır.
- Decision 0147. Native'de `büyük_harf`, `kırp`, `içerir`, `başlar`; metin ve liste dilimi tek seferde kopyalanır (eleman eleman kopyalama metin belleğini dolduruyordu).
- Testler: `tests/test_yazim_kolayliklari.py`; `test_x86_yapilar`, `test_os_kodlama` büyüdü. Native'in reddettiği işlem örnekleri artık `satır_oku` ve kapanış.

## 2.18.18 — Dilin eksikleri ve native'de kayıt, ondalık, tam_dene
- Decision 0143. Yeni: `//` (tam sayı bölmesi, aşağı yuvarlar), `m[a:b]` (metin ve liste dilimi), `l[i].x = v` / `m[y][x] = v` / `k.liste[i] = v`, `can test` (`can sına`). `ve`/`veya` artık kısa devre yapar. Boş liste `[]` türü bilinen yerde IR'a iner (program artık yavaş yorumlayıcıya düşmüyor). Çalışma anı hataları satır numarası ve ipucu gösterir. CLI ve Studio'nun adım bütçesi 200 milyon oldu. İki kütüphanede aynen bulunan işlev içe aktarmayı durdurmuyor (`std/oyun` + `std/matematik`).
- Decision 0144. `--engine native`, `can build` ve CAN OS çekirdeği kayıtları, ondalık sayıları, `tam_dene`, `ondalık_dene` ve metinden sayıya dönüşümü derliyor (`can/native/x86_heap.py`, `can/native/x86_float.py`). Bunları kullanmayan çekirdek 2.18.17'dekiyle aynı boyda.
- Decision 0145. ChatGPT'nin yazdığı ilk paket: `std/takvim.can`, `std/sayi_yazi.can`, `std/kume.can`, `std/ayar.can`; oyunlar `ornek_2048/mayin/tugla/hafiza`; pencereli programlar `ornek_yapilacaklar/kronometre/birim_cevir/takvim_goster`. Hepsi `can pencere examples/<ad>.can` ile açılır.
- Düzeltildi: Studio'nun yardımcısı, içe aktarılan kütüphanenin listede olmayan işlevlerine "tanımsız" diyordu.
- Testler: `tests/test_dil_eksikleri.py`, `tests/test_chatgpt.py`; `test_x86_yapilar` ve `test_os_kodlama` büyüdü. `test_x86`'daki reddedilme örnekleri hâlâ desteklenmeyen işlemlere çevrildi.

## 2.18.17 — Oyunlar 50–230 kat hızlandı ve pencerede açılıyor; disk ve UEFI düzeltmeleri
- Decision 0142. VM işlevleri ilk çağrıda Python işlevine çevirir (`can/pycode.py`); sonuç, hata ve adım sayısı aynı. `std/metin.can` ve `std/oyun.can` daha az adımla aynı sonucu verir. `can pencere` ve Studio, `arayuz`süz (`DURUM:` satırlı) programları da açar: sekiz `ornek_*.can` ilk kez pencerede çalışıyor. Uzay oyununda boşluk tuşu artık ateş ediyor.
- Decision 0141. 2.19.2'deki disk yazma sırası, UEFI bellek denetimi ve çekirdek değişkenlerinin yeni yeri bu kola taşındı; düzenleyici alanının çakışması giderildi; çekirdek derlemesi 130 saniyeden 3 saniyeye indi. Paketteki `canos_2.18.0*.img` dosyaları eski çekirdektir.
- Testler: `tests/test_pycode.py`, `tests/test_bellek_haritasi.py`; `test_disk`, `test_uefi`, `test_apps`, `test_pencere`, `test_baslangic` büyüdü.

## 2.18.16 — Native derleyicide liste, sözlük, sonuç, metin[i], biter, küçük_harf
- Decision 0140. `--engine native`, `can build` ve CAN OS çekirdeği artık listeleri, sözlükleri, sonuçları, `metin[i]`, `biter` ve `küçük_harf`i derliyor (`can/native/x86_heap.py`; bellek geri verilir). `std/kodlama.can` (hex, Base64, CRC-32) native'de ve v86'da açılan CAN OS çekirdeğinde çalışıyor. Programın ulaşmadığı kütüphane işlevleri native derlemeyi artık durdurmuyor. Çekirdekteki `sinirla` → `fare_sinirla` (`std/matematik.can` ile ad çakışması). Çekirdeğin kendisi bayt bayt aynı.
- Testler: `tests/test_x86_yapilar.py`, `tests/test_os_kodlama.py`. Düzeltildi: `test_programs`, `test_os_graphics` ve `test_gui` tuşları ilk komut satırı gelmeden (ya da menü tıklaması işlenmeden) basıyordu; artık bekliyor.

## 2.18.15 — Gemini 3.+4. tur: 7 kütüphane, 2 oyun, 25 ders
- Decision 0139. Yeni `std/`: geometri, oyun_yapayzeka, oyun_envanter, karar, cizge, birim, buyuk_sayi; `examples/ornek_ciftlik.can`; `docs/CAN_DERSLERI.md` (25 ders, çalıştırılıp doğrulandı); örnekler `ornek_tetris/uzay/platform/butce/kelime` (uzay çok yavaş, ayrıntı 0139); `examples/ornek_zindan.can` (çakışan içe aktarma, eksik başlangıç, yavaş çizim düzeltildi). Testler ve yardımcı girdileri eklendi.

## 2.18.14 — Gemini taslağı 14 standart kütüphane + yılan örneği
- Decision 0138. Yeni `std/`: dogrusal, oyun_fizik, ml, sinir, metin_ai, renk, yapi, oyun_efekt, oyun_animasyon, oyun_harita, oyun_yol, bicim, desen, kodlama; `examples/ornek_yilan.can`. Gemini kodu çalıştırılmadan gelmişti: eksik kısımlar tamamlandı, hatalar ve yavaş döngüler düzeltildi (ayrıntı 0138), `tests/test_stdlib_gemini.py` (14 modül) ve yardımcı (`can/yardimci.py`) girdileri eklendi.

## 2.18.13 — Türkçe form/web düzeltmeleri (gerçek Tk denemesinden)
- Düzeltildi: `can.turkform` kullanan .tpy dosyalarında argüman adları (`komut=`, `doldur=`, `metin=`…) tkinter adlarına çevrilip "unexpected keyword argument 'fill'" / "multiple values for 'command'" hatası veriyordu; artık o dosyalarda tkinter-türü adlar çevrilmez ve turkform İngilizce adları da kabul eder. Güvenlik: `can.turkweb` `istek.parametre()/form()` değerleri artık HTML-kaçışlı (XSS); ham değer `ham_parametre()/ham_form()`. Çevrilen form örneğini gerçekten çalıştıran test eklendi (sahte tkinter). Kaynak: CAN OS 3.8.1 gerçek Tk denemesi.

## 2.18.12 — C++, Rust, C# kütüphane komut listeleri
- Decision 0137. `can cpp|rust|cs kutuphane <ad>` ve `kur <ad>`: kurulu kütüphanenin komutları (özgün ad, imza, tür, Türkçe karşılık varsa, açıklama). C++ başlık taraması (yaklaşık), Rust crate kaynağı + `///`, C# NuGet XML belgesi. `can/turkkut.py`, 6 yeni test. C# gerçek paketle denenmedi (.NET yok).

## 2.18.11 — Türkçe form ve web uygulamaları, JS kütüphane listesi
- Decision 0136. `can.turkform` (Pencere, Düğme, Girdi… tkinter üzerine Türkçe), `can.turkweb` (Uygulama, @sayfa, Json; yalnızca 127.0.0.1; Türkçe HTML), `can js kur|kutuphane <paket>`. Türkçe Python'da çağrı argümanları (`metin=`, `komut=`, `ayırıcı=`) doğru çevrilir ve yerleşik adları bozmaz. Studio form/web programlarını arka planda başlatır. docs/turkce_uygulama.md, examples/turkce_uygulama/, 8 yeni test. Form katmanı gerçek pencerede denenmedi (sahte tkinter).

## 2.18.10 — Türkçe C++, Rust, C#
- Decision 0135. `can cpp|rust|cs prog.tcpp|.trs|.tcs` (g++, rustc, dotnet; yoksa kurulum ipucu), `--goster`, Studio F5. Ortak çekirdek `can/turkc.py`; derleyici hataları doğru satırı gösterir. C++ ve Rust gerçekten derlenip çalıştı, C# çalıştırma sınanamadı (.NET yok). docs/turkce_cpp_rust_cs.md, examples/turkce_cpp/, 8 yeni test.

## 2.18.9 — Türkçe JavaScript ve HTML
- Decision 0134. `can js prog.tjs` (node ile), `can html sayfa.thtml` (Türkçe etiket/öznitelik/CSS/JS -> HTML, `--ac` tarayıcıda açar), three.js başlangıç karşılıkları. Studio `.tjs`/`.thtml` dosyalarını çalıştırır/açar. `can/turkjs.py`, docs/turkce_js.md, examples/turkce_js/, 6 yeni test. Korumalı alan değildir.

## 2.18.8 — Türkçe Python
- Decision 0133. `can py prog.tpy` (ya da `can prog.tpy`): Python'u Türkçe sözcük ve Türkçe harflerle yaz, düz Python olarak çalışır (tüm Python kütüphaneleri). CAN'la ortak sözcükler (`eğer`, `değilse`, `her … içinde`, `yazdır`…), Türkçe hata mesajları, `--goster`. CAN Studio `.tpy` dosyalarını açar/çalıştırır. `can/turkpy.py`, docs/turkce_python.md, examples/turkce_python/, tests/test_turkpy.py. Kendi adların çevrilmez. `can py kur <paket>` / `can py kutuphane <modül>`: kurulu kütüphanenin komut listesi (özgün ad, imza, Türkçe karşılık varsa, açıklama), kendi sözlüğün `~/.can/turkpy/sozluk.json`. Uyarı: CAN izin sistemi uygulanmaz.

## 2.18.7 — Kurtarma sorusu güvenli varsayılan
- Decision 0132. Geri yükleme sorusunda odak ve turuncu renk "Geri yükle"de; pencere çarpıyla ya da Esc ile kapatılırsa kurtarma dosyası silinmez (bir sonraki açılışta yine sorulur). `evet_hayir(varsayilan=, kapat=)`. Gerçek Tk denemesinden gelen not (CAN OS 3.7 denemesi).

## 2.18.6 — Studio veri güvenliği
- Decision 0131. Studio: açılamayan dosya artık editörü/yolu bozmuyor (Ctrl+S ile dosya boşalması önlendi); Yeni/Aç/Örnek/Kapat kaydedilmemiş değişiklikte soruyor; kayıt atomik (geçici dosya + fsync + replace, izinler korunur) ve dışarıdan değişen/silinen dosyada soruyor; 30 sn'de bir otomatik kurtarma (çökme sonrası geri yükleme önerisi); Ctrl+G satıra git, F6 denetle. Kitaplık: `std/sayi.can` (`ikili_ara`, `alt_sinir`, `sirali_icinde_mi`), örnek 12. `can/belge.py`, `tests/test_belge.py`.

## 2.18.5 — Studio cilası (gerçek Tk denemesinden gelen notlar)
- Örnekler menüsünde Türkçe harfler, girdi kutusunda Tamam/Vazgeç düğmeleri, "Kaç!" bitiş mesajı kısaldı (pencere genişlemez), Studio ve pencereli programlar CAN OS koyu teması + turuncu vurgu (#ff8c24) kullanır (`studio_core.TEMA`). Notlar CAN OS 3.6 üzerinde Studio 2.18.4'ün gerçek Tk'de denenmesinden geldi. Tema yalnızca renk: bellek/hız etkisi ölçülmedi, pratikte yok.

## 2.18.4 — Studio büyüdü: kütüphane gezgini, renklendirme, hata satırı, pencere/oyun
- Decision 0130. CAN Studio: sol panelde aranabilir kütüphane (çift tıkla `içe_aktar` + örnek eklenir), sözdizimi renklendirme, hatalı satırı kırmızı işaretleme, `fn arayuz`/`fn olay` programlarını pencere olarak çalıştırma, 11 örnek. `can pencere`: `tuval` (çizim + tıklama), `zaman` (animasyon), `klavye` öğeleri; olay başına derleme kaldırıldı (~100 → ~30 ms). Yeni `std/cizim.can` (6 işlev), `std/oyun.can` (7 işlev), 3 yeni örnek (çizim, yakala, ok tuşları oyunu), Yardımcı'ya 3 tarif ve 18 kütüphane girişi. docs/studio.md. Tk gövdesi sahte tkinter ile sınandı, gerçek ekranda denenmedi.

## 2.18.3 — Yeni başlayan için düzeltmeler
- Decision 0129. `can yeni` düzeltildi (sablon.py yanlış yerdeydi, 2.18.0–2.18.2'de çöküyordu). CAN Studio: geçerli açılış örneği, "Örnekler" menüsü (8 sıralı program), `istem` için girdi kutusu, ekrana yazma izni hep açık (önceden `yazdır` bile reddediliyordu). `tests/test_baslangic.py`. Tk penceresi denenmedi.

## 2.18.2 — Pencereli programlar (`can pencere`)
- Decision 0128. `can pencere program.can`: program `arayuz(durum)` ve `olay(ad, degerler, durum)` yazar, CAN Tk penceresini çizer (başlık, yazı, girdi, alan, liste, düğme, ayırıcı). `std/pencere.can` (9 işlev), `examples/pencere/` (sayaç, hesap makinesi, not defteri), `docs/pencere.md`. `--yaz` / `--tikla` ile Tk'siz sınama. `tests/test_pencere.py` (10 test). Tk penceresi gerçekte denenmedi.

## 2.18.1 — Yapay zekâyla konuşma ve dosya yolu kütüphaneleri
- Decision 0127. Yeni yerleşik `web_gonder(adres, govde)` (POST, `network.connect`, `web_al` ile aynı sınırlar). `std/yapay.can`: yerel/uyumlu yapay zekâ sunucusuyla sohbet (`yapay_sor`, çok turlu istek, cevap ayrıştırma, `yapay_kod_ayikla`). `std/dosya.can`: yol işleri (`yol_birlestir`, `dosya_adi`, `uzanti`, `uzantiya_gore`, `satirlara_bol` ...). `can ne` bilgi tabanına 19 giriş; `tests/test_yapay_dosya.py`. Çekirdek ve imajlar 2.18.0 ile aynı.

## 2.18.0 — İç diske kurulum (`kurulum`)
- Decision 0126. `kurulum` önce diski inceler (bölüm özeti); `kurulum EVET` BIOS (MBR) + UEFI (FAT16 EFI bölümü, BOOTX64.EFI) önyüklenebilir CAN OS'u diske yazar, her sektörü geri okuyup doğrular. Windows görünen diske (NTFS/FAT/WinRE MBR türleri, Microsoft GPT bölümleri, NTFS/BitLocker/exFAT açılış sektörü) hiçbir koşulda yazmaz; boş olmayan başka disk için diskin MB boyutu da yazılmalı. Kurulu diskte dosya deposu 10 MB'tan sonra başlar. v86'da sınandı (boş diske kur, o diskten aç, dosyalar kalır); gerçek donanımda denenmedi.

## 2.17.0 — Gerçek PC için disk güvenliği ve USB kılavuzu
- Decision 0125. `kaydet` artık bölüm tablosu olan (Windows) diskleri ezmez; `kur EVET` ile boş disk hazırlanır. `docs/KURULUM.md` (Rufus/Etcher/dd, BIOS/UEFI, tanılama), `tools/imaj_denetle.py`. Gerçek donanımda denenmedi; diske önyüklenebilir kurulum yok.

## 2.16.0 — Düzenleyicide Türkçe harfler
- Decision 0124. `edit` UTF-8 uyumlu: Türkçe harfler yazılır, çizilir, ok/Backspace/Del ile bütün harf olarak işlenir. v86'da sınandı, gerçek donanımda değil.

## 2.15.0 — Türkçe harfler (ı ğ ş İ Ğ Ş ç ö ü)
- Decision 0123. Türkçe düzende kabuk satırına Türkçe harf yazılır (UTF-8), masaüstü yazı tipine ı İ ğ Ğ ş Ş eklendi, ekran UTF-8 çözer. Düzenleyici/not defteri henüz değil. v86'da sınandı, gerçek donanımda değil.

## 2.14.2 — CSV kütüphanesi
- Decision 0122. `std/csv.can` (csv_satir, csv_satirlar, csv_alan, csv_alan_yaz, csv_satir_yaz, csv_sutun_topla; tırnak ve "" kaçışı); `can ne` girişleri; `tests/test_csv.py`. Kernel ve imajlar 2.14.0 ile aynı.

## 2.14.1 — Bellek metni UTF-8
- Decision 0121. `bellek_metin` artık geçerli UTF-8 baytlarını okur (Türkçe harfler dahil); sayı bayt sayısı, `uzunluk` karakter sayısı. VM ve x86 aynı kuralları uygular, geçersiz dizi `Bellek metni UTF-8 olmalı.` verir. Kernel ve imajlar 2.14.0 ile aynı (OS bu özelliği çizimde kullanabilir).

## 2.14.0 — Türkçe Q varsayılan (masaüstü imajı)
- Decision 0120. Açılış imajında klavye Türkçe Q; `klavyeus` ile US. Menü enjeksiyonu etkin düzeni ve Shift'i kullanır; test_gui'deki grafik testi `klavyeus` yazar. Gerçek Windows QEMU'da denenmedi.

## 2.13.2 — Rastgele sayı kütüphanesi
- Decision 0119. `std/rastgele.can` (tohumlu LCG: rastgele_sonraki, rastgele_aralik, rastgele_karistir, rastgele_sec; gerçek rastgelelik için tohum `simdi()`); `can ne` girişleri; `tests/test_rastgele.py`. Kernel ve imajlar 2.13.1 ile aynı.

## 2.13.1 — Türkçe Q klavye düzeni ve `tus`
- Decision 0118. Gerçek QEMU/Windows denemesinde rakam, noktalama ve Türkçe karakterler yazılmadı (v86'da yazılıyor; neden henüz kesin değil). `klavyetr`/`klavyeus` komutları: konumsal Türkçe Q tabloları (Shift, AltGr, ISO tuşu <), Türkçe harfler ASCII'ye indirgenir. `tus` komutu ham tarama kodlarını gösterir. Varsayılan hâlâ US.

## 2.13.0 — Realtek RTL8139 ağ kartı
- Decision 0117. kernel/rtl8139.can; ag.can NE2000, e1000, RTL8169, RTL8139 sırasıyla dener; sahte kart testi (tests/test_rtl8139.py). QEMU'da `-nic user,model=rtl8139` ile denenebilir ama burada denenmedi. OS 2.12.0 (`pci`, `donanim`, karar 0114) bunun altında; dil 2.12.1 (karar 0116) ile birleştirildi.

## 2.12.1 — JSON kaçış dizileri
- Decision 0116. `json_coz_metin`: `\r \b \f \/` ve ASCII `\uXXXX` desteği (ASCII dışı kodlar `?`); test eklendi. Kernel ve imajlar 2.12.0 ile aynı.

## 2.12.0 — Donanım tanılama (`pci`, `donanim`)
- Decision 0114. kernel/donanim.can: `pci` PCI aygıtlarını (yol:aygıt.işlev satıcı:aygıt sınıf) listeler, `donanim` sürücü özetini yazar; gerçek PC'de neyin bulunmadığını görmek için. v86'da sınandı (5 aygıt listelendi); gerçek donanımda denenmedi. Tab listesine `usb` da eklendi. 64-bit çekirdek: ayrı, büyük iş olarak ertelendi (v86 32-bit; yalnız Unicorn ile sınanabilir).

## 2.11.2 — İstatistik kütüphanesi
- Decision 0115. `std/istatistik.can`: ist_aralik, ist_medyan, ist_mod, ist_varyans, ist_standart_sapma, ist_yuzde; `can ne` bilgi tabanına 6 giriş; `tests/test_istatistik.py` (iki motorda aynı sonuç). Not: VM'de `and` kısa devre yapmaz, `devam` değişken adı olamaz.

## 2.11.1 — Birleştirme (OS 2.11.0 + dil 2.10.1) ve `can yaz`
- Decision 0113. `can yaz "istek" [-o dosya.can]`: Claude programı yazar, CAN söz dizimi/içe aktarma/tür/tanımsız ad denetimi yapar, hata varsa hatayı modele geri verip en çok 3 kez düzelttirir (ANTHROPIC_API_KEY gerekir; yoksa çevrimdışı öneri). `tests/test_program_yaz.py` (10 test, sahte model). Dil 2.10.1 (`can yeni`, JSON okuma işlevleri, dizin_listele düzeltmesi) OS 2.11.0 üzerine birleştirildi; `can yeni` kararı 0112 olarak yeniden numaralandı (OS 0111'i Realtek için kullanmıştı).

## 2.11.0 — Realtek RTL8169/8168 ağ kartı
- Decision 0111. kernel/rtl8169.can; ag.can NE2000, e1000, Realtek sırasıyla dener; sahte kart testi (1 test). Yalnız Unicorn'da sınandı, çip sürümüne göre çalışmayabilir.

## 2.10.1 — Hazır projeler (`can yeni`) ve JSON okuma işlevleri
- Decision 0112. `can yeni web|hesap|oyun|not|veri <klasör>` çalışan başlangıç projeleri oluşturur; `json_var_mi/json_sayi/json_ondalik/json_mantiksal_oku`; hata düzeltmesi: henüz oluşmamış sandbox'ta `dizin_listele()` artık boş liste verir; `tests/test_sablon.py`.

## 2.10.0 — Intel e1000 ağ kartı
- Decision 0110. kernel/e1000.can; ag.can NE2000 yoksa e1000'e düşer (`-nic user,model=e1000`); sahte e1000 testi (1 test). I219/Realtek henüz yok.

## 2.9.1 — Birleştirme: OS 2.9.0 + dil 2.8.4/2.8.5
- İşletim sistemi 2.9.0 (AHCI/NVMe/ACPI) ile dil tarafındaki 2.8.4 (web sunucusu, std/web.can) ve 2.8.5 (http_al, simdi, std/tarih.can, std/json.can) tek ağaçta. Karar numaraları: OS 0106/0107, dil 0108/0109. Çekirdek ve imajlar 2.9.0 ile aynıdır (canos_2.9.0*.img).

## 2.9.0 — SATA (AHCI), NVMe ve ACPI (gerçek PC'de disk ve kapatma)
- Decision 0106, 0107. kernel/ahci.can SATA sürücüsü, kernel/nvme.can NVMe sürücüsü (disk.can ikisine de bakar, yoksa IDE); kernel/acpi.can ile `kapat`/`yeniden` ve masaüstündeki Kapat/Yeniden bas.; UEFI yükleyici RSDP adresini çekirdeğe geçirir; PCI tek seferde köprüler izlenerek taranır (açılış yavaşlamaz); sahte denetleyicilerle 6 yeni test (AHCI, NVMe, ACPI).

## 2.8.5 — İnternet istemcisi, zaman, tarih, JSON
- Decision 0109. `web_al(adres)` (network.connect; ilk adı http_al'dı, OS çekirdeğinin kendi `http_al` işleviyle çakıştığı için değişti), `simdi()`, `std/tarih.can`, `std/json.can`, hızlı `bolum`, `tests/test_ag_zaman_json.py` (8 test, gerçek HTTP), docs/ag.md.

## 2.8.4 — Web sitesi yazmak
- Decision 0108. `std/web.can` (sayfa, tablo, form, html_kacis, sorgu_al …), `can sunucu klasör` (statik), `can web program.can` (CAN ile dinamik site, yalnızca localhost), `examples/web/site.can`, docs/web.md, `tests/test_sunucu.py` (12 test, gerçek HTTP).

## 2.8.3 — CAN Studio'da yardımcı
- CAN Studio: "Yardımcı" kutusu (Öner, Koda ekle, Kontrol; `ai ...` Claude'a sorar), çalıştırma artık `içe_aktar "std/…"` ve hata ipuçlarını destekler. Mantık `can/studio_core.py` içinde (Tkinter'siz, 9 test); pencerenin kendisi bu ortamda tkinter olmadığı için elle denenmedi.

## 2.8.2 — Gelişmiş örnek programlar
- `examples/gelismis/`: kelime sıklığı (sözlük), öğrenci notları (liste_ekle + ondalık), asal tablosu, CSV toplamı (ayir + tam_dene), kelime çevirici; hepsi yorumlayıcıda ve VM'de testli (`tests/test_gelismis_ornekler.py`).

## 2.8.1 — Hata ipuçları
- Tanımsız bir fonksiyon/değişken hatasının altına "bunu mu demek istedin" ve eksik `içe_aktar` ipucu eklenir (`yardimci.hata_ipucu`, 4 test). Dil ve çekirdek değişmedi.

## 2.8.0 — Büyüyen listeler, yeni kütüphaneler ve çok adımlı öneri
- Decision 0105. Yeni yerleşik komutlar `liste_yap(n, değer)` ve `liste_ekle(liste, değer)` (yorumlayıcı, IR, VM ve .canbc; WASM henüz değil); `std/ondalik.can`; `std/liste.can`, `std/metin.can` genişledi (kütüphane artık 73 işlev, `ayir`, `birlestir`, `degistir`, `liste_araligi`, `yuvarla` …); yardımcı karmaşık istekleri adımlara böler (`can ne "A ve sonra B"`); `tests/test_liste_buyut.py`.

## 2.7.0 — Standart kütüphane ve akıllı komut yardımcısı
- Decision 0104. `std/matematik.can`, `std/metin.can`, `std/liste.can` (42 işlev, `içe_aktar "std/…"`); `can oner "…"`, `can kontrol`, `can tamamla`, `can yardim [--ai]`, `can>` isteminde `?istek`; isteğe bağlı Claude yardımı (ANTHROPIC_API_KEY); `tests/test_yardimci.py` (18 test).

## 2.6.0 — USB klavye ve fare (xHCI)
- Decision 0085. kernel/usb.can xHCI sürücüsü: klavye ve fare, `usb` komutu; UEFI hibrit imaj (2.5) ile birlikte; sahte xHCI testi (4 test).

## 2.5.0 — UEFI ile açılış (hibrit USB görüntüsü)
- Decision 0084. UEFI yükleyici (BOOTX64.EFI), hibrit USB görüntüsü (BIOS+UEFI), FAT16 yazıcı, seri port zaman aşımı, RGB/BGR piksel sırası, 6 yeni test, kılavuzda UEFI bölümü.

## 2.4.0 — USB ve sabit diskten açılış
- Decision 0083. USB/sabit disk görüntüsü (build_hdd_image), VBE yükleyici, 8/32 bit çerçeve belleği, ROM yazı tipi, bellek sıfırlama, 5 yeni test, kılavuzda USB bölümü.

## 2.3.0 — Yeni görünüm ve uygulamalar
- Decision 0082. Görsel masaüstü: palet, gölge, simgeler, Saat ve Çizim uygulamaları, 2 yeni test.

## 2.2.0 — Açılışta grafik masaüstü
- Decision 0081. Masaüstü (gui.can), ana_gui.can açılışı, masaustu komutu, 7 yeni test (tests/test_gui.py), kılavuzda masaüstü bölümü.

## 2.1.0 — Tab tamamlama ve çekirdeğin 1 MB üstüne taşınması
- Decision 0080. New: Tab completion in the shell (commands, files, directories, common prefix, candidate list); the kernel moved to 0x100000 (boot sector copies it with int 15h/87h), size limit 1 MB; `tests/test_tab.py` (4 tests).

## 2.0.0 — Programlar için ağ: indir()
- Decision 0079. New: `indir(ad, yol)` builtin for programs, example `ornek/web`; `http` shares `ag_indir`; 2 new tests.

## 1.9.0 — TCP istemcisi ve http komutu
- Decision 0078. New: `http AD [YOL]` (TCP client + HTTP/1.0 GET in `kernel/ag.can`); fake v86 web server; 2 new tests in `tests/test_network.py`.

## 1.8.0 — Yüksek çözünürlük (Bochs VBE)
- Decision 0077. New: `grafik(tamponlu, genislik, yukseklik)`, `genislik()`, `yukseklik()`, example `ornek/genis`; `tests/test_vbe.py` (3 tests); the v86 runner reports the SVGA size.

## 1.7.0 — UDP, DNS ve DHCP
- Decision 0076. New: `dhcp`, `dns AD`, `ping AD` (UDP, DNS, DHCP in `kernel/ag.can`); fake v86 peer answers DNS and DHCP; 3 new tests in `tests/test_network.py`.

## 1.6.0 — Ağ: NE2000 sürücüsü, ARP ve ping
- Decision 0075. New: `ag` and `ping A.B.C.D` shell commands; NE2000 driver, ARP and ICMP echo in `kernel/ag.can`; v86 runner got a fake network peer (`boot(net=...)`); `tests/test_network.py` (4 tests).

## 1.5.0 — Profiler for programs inside the OS
- Decision 0074. Profiler `tools/profile_os.py` and the measurements behind decision 0074. No kernel change; two speed-ups were tried and dropped because they did not beat the noise.

## 1.4.0 — Big files
- Decision 0072. Big files: 6 MB heap, 4 MB files, 256 KB editor, `dosya_boyut`/`dosya_parca`/native line-word-search builtins, `lib/buyuk`, `ornek/buyuk`.
- Kernel size limit raised from 448 KB to 568 KB (`MAX_KERNEL`, below the BIOS data area); the merged kernel is about 465 KB.
- Editor: Ctrl+F search, Ctrl+G go to line, line count in the status line. Shell: `agac`, `bul`. (Built as three parallel parts and merged.)
- Test count 775. Tests: `BigFileTests`, `tests/test_p_editor.py`, `tests/test_p_shell.py`, `tests/test_p_interp.py`; limits in the file-system and allocator tests updated.

## 1.3.0 — Text tools
- Decision 0071. `ara` and `say` shell commands.
- Tests: `TextToolTests` (v86); the guide test covers the new commands.

## 1.2.0 — More files
- Decision 0070. File limit 32 → 128 (`bilgi`, `dosyalar`, `dizin dolu` messages follow `KAYIT_SAYISI`).
- Tests adapted (limits, allocator addresses); VM tests of the file system get a bigger step budget.

## 1.1.0 — Power-loss safe save
- Decision 0069. Two-slot save (`kaydet`/`yukle`) survives a write cut short; ATA error bit no longer sticks; `disk_boyut` (IDENTIFY).
- Tests: `TwoSlots` (3) in `tests/test_disk.py`; the old disk tests pass unchanged except the sequence number in the header. Verified in v86 and the simulated machine only.

## 1.0.0 — CAN OS 1.0.0
- Decision 0068. First stable release of CAN OS: version strings, docs and status brought up to date; 767 tests pass on Linux/Python 3.13 with v86.

## 0.126.0 — Shell and interpreter robustness
- Decision 0067. `dil` no longer halts the kernel; in-OS integer overflow wraps to signed 32 bits instead of panicking (`hesap 99999999999*99999999999`, `us(7, 64)`).
- Tests: `ShellRobustnessTests` (v86). Verified in v86 only.

## 0.125.0 — OS user guide and run scripts
- Decision 0066. Turkish guide `docs/CAN_OS_KILAVUZ.md`, QEMU run scripts.
- Tests: `tests/test_guide.py` (3).

## 0.124.0 — System commands
- Decision 0065. `surum`, `sinama`, `kapat`, `yeniden` shell commands.
- Tests: `SystemCommandTests` (v86). Verified in v86 only.

## 0.123.0 — 2048 example
- Decision 0064. `ornek/2048`: 4x4 sliding tiles, wasd, score = tile sum, game over when no move is left. `ornekler` writes 13 programs.
- Tests: `Game2048Tests` (v86). Verified in v86 only.

## 0.122.0 — Minesweeper example
- Decision 0063. `ornek/mayin`: 8x8 board, 10 mines, wasd moves, space opens (first open is safe, zero cells flood-fill), f flags, q quits. `ornekler` writes 12 programs.
- Tests: `MinesweeperTests` (v86). Verified in v86 only.

## 0.121.0 — Memory game example
- Decision 0062. `ornek/hafiza`: 16 cards, 8 pairs, keys a-p open cards, shuffled with `rastgele`. `ornekler` writes 11 programs.
- Found: built-in names such as `harf` cannot be used as variable names, and function names are limited to 8 letters too.
- Tests: `MemoryGameTests` (v86). Verified in v86 only.

## 0.120.0 — Tic-tac-toe example
- Decision 0061. `ornek/xo`: tic-tac-toe against the computer (wins when it can, blocks, takes the centre, else random).
  Written with several `fn`s that take arrays. `ornekler` now writes 10 programs.
- Found: `son` is a keyword in the in-OS language too (use another variable name).
- Tests: `TicTacToeTests` (v86). Verified in v86 only.

## 0.119.0 — Language guide inside the OS
- Decision 0060. `dil` prints a short guide to the in-OS language (syntax, built-ins by group, graphics, files); listed in `yardim`.
- Tests: `LanguageGuideTests` (v86). Verified in v86 only.

## 0.118.0 — Brick game for the OS
- Decision 0059. `ornek/tugla`: brick breaker written in the in-OS language (arrow keys or a/d move the paddle, any
  other key serves the ball, q quits; 40 bricks, 3 lives, score, a sound per brick). It is the biggest graphics program
  the OS runs so far: back buffer, per-frame collision, paddle-angle bounces.
- `ornekler` now writes 9 programs.
- Tests: `BrickGameTests` in `tests/test_os_graphics.py` (v86). Verified in v86 only.
## 0.117.0 — Libraries for programs inside the OS
- Decision 0058. `kullan "ad"` loads another file's functions; errors name the library and its line.
- Fixed: mouse bytes could become key presses during long programs (ESC check ignored the mouse bit).
- Tests: `LibraryTests`, `test_mouse_bytes_do_not_become_keys` (v86). Verified in v86 only.

## 0.116.0 — Standard library for the in-OS language
- Decision 0057. `sirala`, `ters`, `birlestir`, `buyuk`, `kucuk`, `kirp`, `baslar`, `biter`, `degistir`, `mutlak`,
  `karekok`, `us`, `en_kucuk`, `en_buyuk`, `dosya_listesi`, `dosya_sil`.
- Tests: `StdlibTests` in `tests/test_os_language.py` (v86). Verified in v86 only.

## 0.115.0 — File manager
- Decision 0056. `dosyalar`: full-screen list; Enter opens, F5 runs, Delete removes, n new file, d new directory.
- Tests: `FileManagerTests` in `tests/test_apps.py` (v86). Verified in v86 only.

## 0.114.0 — Sound from the PC speaker
- Decision 0055. `ses(frekans, ms)`, `sessiz()`; example `ornek/piyano`.
- Tests: `OsSoundTests` in `tests/test_os_graphics.py` (v86). Verified in v86 only.

## 0.113.0 — Mouse and a back buffer for programs
- Decision 0054. `fare_x()`, `fare_y()`, `fare_tus()`; `grafik(1)` + `goster()` for flicker-free animation.
- `klavye_tara` keeps mouse bytes out of the keyboard input (own ring).
- Example `ornek/boya` (paint with the mouse).
- Tests: `OsMouseAndBufferTests` in `tests/test_os_graphics.py` (v86). Verified in v86 only.

## 0.112.0 — Graphics from programs inside the OS
- Decision 0053. `grafik()`, `nokta`, `kutu`, `cerceve`, `cizgi`, `daire`, `dolu_daire`, `yazi`, `rgb`, `nokta_oku`, `metin_modu()`.
- `kernel/vga_mod.can`: switches between text mode and 320x200x256 by writing VGA registers; saves and restores the font.
- Examples `ornek/resim` and `ornek/top`.
- Tests: `tests/test_os_graphics.py` (v86). Verified in v86 only.

## 0.111.0 — Dictionaries in the in-OS language
- Decision 0052. `{"k": v}`, `d[k]`, `d[k] = v`, `for k in d`, `anahtarlar`, `degerler`, `sil`, `icerir`, `sozluk()`.
- Tests: `DictTests` in `tests/test_os_language.py` (v86). Verified in v86 only.

## 0.110.0 — Load the disk at boot
- Decision 0051. A valid disk is loaded when the shell starts; a root file `baslat` runs as a start-up program. The version string lives in one constant (`OS_SURUM` in `kernel/kabuk.can`).
- Tests: `BootTests` in `tests/test_apps.py`; `test_disk` updated for the new boot. Verified in v86 only.

## 0.109.0 — File tools and the clock
- Decision 0050. `kopyala`, `tasi`, `saat`, `bilgi`; `saat()` and `tarih()` in the in-OS language; `kernel/saat.can` (CMOS clock).
- Tests: `ToolTests` in `tests/test_apps.py` (v86). Verified in v86 only.

## 0.108.0 — ESC stops a program, command history
- Decision 0049. ESC ends a running program; the up/down arrows recall the last 16 lines typed. The keyboard driver has a type-ahead queue (`klavye_kuyruga`).
- Tests: `ShellTests` in `tests/test_apps.py` (v86). Verified in v86 only.

## 0.107.0 — Screen, keys and example apps
- Decision 0048. In-OS language: `temizle`, `konum`, `ciz`, `tus`, `tus_bekle`, `bekle`, `cikar`; waiting resets the step counter. Shell command `ornekler` writes `ornek/yilan` (snake), `ornek/tahmin`, `ornek/notlar`, `ornek/asal`.
- Tests: `ExampleAppsTests` in `tests/test_os_language.py` (v86). Verified in v86 only.

## 0.106.0 — for loops and files in the in-OS language
- Decision 0047. `for x in ...` (array, text, number), `break`/`continue`; `dosya_oku`, `dosya_yaz`, `dosya_ekle`, `dosya_var`, `bol`, `bul`, `aralik`, `rastgele`.
- Tests: `LoopsAndFilesTests` in `tests/test_os_language.py` (v86). Verified in v86 only.

## 0.105.0 — Functions, arrays and text in the in-OS language
- Decision 0046. `fn ad(p)` ... `return` ... `end` with recursion; arrays (`[1, 2]`, `dizi`, `ekle`, `a[i] = v`); text values (`+`, `s[i]`, `parca`, `uzunluk`, `metin`, `sayi`, `kod`, `karakter`); `and`/`or`/`not`; `oku()` reads a line. The calculator shows text and arrays too.
- Native: on the `bare` platform the kernel stack is 2 MB at 0x800000 and the call-depth limit is 3000.
- Tests: `tests/test_os_language.py` (v86). Verified in v86 only.

## 0.104.0 — Editor and calculator
- Decision 0045. `edit AD`: full-screen editor (arrows, Home/End, PgUp/PgDn, Delete; ESC save, F5 save and run, F10 discard), `kernel/editor.can`. `hesap`: calculator with variables, one-shot or interactive. The keyboard driver reads arrow and function keys (`klavye_tus_oku`).
- Tests: `tests/test_apps.py` (v86). Verified in v86 only.

## 0.103.0 — Directories
- Decision 0044. `mkdir`, `cd`, `pwd`; paths in every file command; `dizin` lists the current directory; directories are saved to disk (bit 31 of the size word). `kernel/dizinler.can`.
- Tests: `tests/test_dirs.py` (v86, with a reboot). Verified in v86 only.

## 0.102.0 — Programs written and run inside the OS
- Decision 0043. Shell commands `duzenle AD` (type lines, end with `.`) and `calistir AD`; `kernel/yorumlayici.can` is an interpreter for a small CAN subset (variables, `yaz`, `harf`, `while`, `if`/`degilse`/`end`, arithmetic, comparisons) written in CAN. Errors name the line; a step limit stops endless loops.
- Tests: `tests/test_programs.py` (v86). Verified in v86 only.

## 0.101.0 — Interrupts, timer and multitasking
- Decision 0042. New capability `hardware.cpu`; builtins `kesme_ac`, `kesme_kapat`, `bekle`, `gorev_gec`, `islev_adresi`; functions named `kesme_<n>` become interrupt handlers (IDT built at start-up). `kernel/gorev.can` programs PIC/PIT and does round-robin task switching from the timer interrupt; `kernel/gorev_ana.can` is a demo with two tasks.
- Tests: 710 pass (5 new in `tests/test_multitask.py`). Verified in v86 only.

## 0.100.0 — Graphics mode, mouse and a desktop
- Decided in `docs/decisions/0041-graphics-and-desktop.md`. `can build --graphics` boots into VGA mode 13h. New kernel files `grafik.can` (clipped drawing, BIOS 8x8 font, palette, back buffer), `fare.can` (PS/2 mouse and the shared keyboard/mouse poll), `masaustu.can` / `masaustu_ana.can` (three draggable windows, typing, file list, task bar). The keyboard driver's translation is now `klavye_cevir`.
- Test machinery: `Machine.mouse`; `emulate.boot` mouse steps and the mode 13h frame (`frame_pixels`, `save_png`); the harness now writes its result with a synchronous write (large results were cut off when piped). A screenshot of the desktop from v86 is `masaustu_0.100.0.png` in the project files.
- Verified in v86 only. Not run on QEMU or real hardware.

## 0.99.0 — Disk detection fix
- Found by the person on QEMU 11.1.0 (Windows): with no IDE disk attached, `disk` said "disk var" and `kaydet`/`yukle` said "disk hatasi", because an empty channel reads status 0 there and `disk_var` only knew 0xFF. `disk_var` now selects the drive first (v86 reads 0 before a drive is selected, so status 0 alone cannot be trusted before that), treats status 0 and 0xFF as absent, and writes two different values to the sector count and LBA registers and reads them back: a status byte alone no longer makes a disk. `Machine.empty_status` simulates either behaviour.
- Tests: 697 run, all passing (4 new in `tests/test_disk.py`: both empty-channel statuses, a status register without working registers, five register-latch variants). The boot-time behaviour was not run on QEMU by this build.

## 0.98.1 notes (folded into 0.98.0)
- Test fixes from a Windows run: native-engine checks skip when `ld` is missing (`HAVE_NASM` for tests that only need nasm), and skip messages say what is missing. The stray `qemu-0.0.0a1-py3-none-any.whl` is no longer in the zip root. The person reported the kernel booting in QEMU 11.1.0 on Windows.

## 0.98.0 — ATA disk driver and a file system that survives a reset
- Decided in `docs/decisions/0040-disk-and-persistence.md`. `kernel/disk.can` (polling IDE driver), `kernel/kalici.can` (`kaydet`/`yukle`: the RAM file system saved to and loaded from a checked disk image), shell commands `disk`, `kaydet`, `yukle`.
- Test machinery: the simulated `Machine` has an ATA disk (`Machine.disk`); `can.native.emulate.boot(..., disk=...)` attaches an IDE disk to v86 and returns its bytes afterwards.
- Checked: files saved in one emulator boot are loaded in another; image bytes compared with an independent Python writer/reader; eleven bad images are refused without changing anything; mutants fail the suite. Emulated disk only: no real disk, no QEMU.

## 0.97.0 — A file system in RAM
- Decided in `docs/decisions/0039-ram-file-system.md`. `kernel/dosya.can`: flat directory (32 files, 1 MiB each, names of 1–31 visible characters) over the allocator; shell commands `dosya`, `ekle`, `goster`, `sil`, `dizin`. **Memory only: nothing survives a reset.** No compiler change.
- Found on the way: `dosya_yaz`, `dosya_oku` and `dosya_sil` are built-in names, so the kernel's text helpers are called `fs_yaz_metin`, `fs_oku_metin`, `fs_sil_metin`.
- Checked against a Python dict model on random scripts (VM and native) with the allocator's chain check after each step, plus limits, failure atomicity and leak checks; seven mutants fail the suite. Shell session runs in v86.

## 0.96.0 — Kernel memory allocator
- Decided in `docs/decisions/0038-kernel-allocator.md`. `kernel/ayirici.can`: first-fit block allocator with splitting, merging, double-free and bad-pointer detection and a chain checker, over 0xA00000–0xC00000; shell commands `ayir`, `birak`, `yigin`; `yaz` is limited to the scratch area or blocks in use. No compiler change.
- Checked against a Python model of the algorithm on random scripts on the VM and natively, with the chain checker after every few operations; four mutants fail the suite. Shell commands run in v86.

## 0.95.0 — A shell
- Decided in `docs/decisions/0037-kernel-shell.md`. `kernel/kabuk.can`: prompt, byte-level parser over the console's line buffer, commands `yardim temizle yanki topla carp oku yaz bellek dur`; `kernel/ana.can` boots into it. No compiler change.
- Checked: a 14-line session in the v86 emulator (every output line compared) and on the VM with scripted scancodes. Four mutants of the checks fail the suite (one survived at first and led to a new test line). Still not QEMU or real hardware.

## 0.94.0 — Keyboard driver and console
- Decided in `docs/decisions/0036-keyboard-and-console.md`. No compiler change: `kernel/klavye.can` (polling PS/2 driver, scancode set 1, shift, releases ignored), `kernel/konsol.can` (serial + screen output, line input with echo and backspace), `kernel/ana.can` reads a line and echoes it.
- Checked in the v86 emulator with typed text, shift and raw backspace scancodes, and on the VM with scripted scancodes and a RAM with a stuck bit. Still not QEMU or real hardware; no interrupts.
- Tests: 666 run, all passing (2 new in `tests/test_kernel.py`).

## 0.93.0 — Freestanding platform, boot image and the first CAN kernel
- Decided in `docs/decisions/0035-freestanding-kernel.md`. New `can/native/bare.py` (freestanding x86 platform, BIOS boot sector, 1.44 MB floppy image), `can/native/emulate.py` (v86 harness), `tools/setup_v86.sh`, commands `can build --target bare|linux` and `can emulate`.
- First CAN kernel in `kernel/` (own serial and VGA drivers, memory test). **Booted in the v86 emulator** and checked by `tests/test_kernel.py`; not tried on QEMU or real hardware.
- Native back end: 64-bit shifts. Language: top-level `let`s bound to a literal and never assigned are constants functions can read (inlined in lowering; the tree interpreter does not support this).
- Tests: new `tests/test_kernel.py` (boot tests skip without v86). Mutants of the shift code and the constant rule fail the suite.

## 0.92.0 — Raw memory, I/O ports and a simulated machine
- Decided in `docs/decisions/0034-hardware-access.md`. New capabilities `hardware.memory` and `hardware.port`; new built-in functions `bellek_oku8/16/32`, `bellek_yaz8/16/32`, `port_oku8/16/32`, `port_yaz8/16/32`, `bellek_metin` (English aliases `mem_read8`, `port_write16`, `memory_text`, ...) and the pure helpers `bayt_al`, `bayt_say`, `kod_metin` (`byte_at`, `byte_count`, `text_from_code`). Each is one IR system call, so the verifier, evaluator, bytecode and its format carry them without new opcodes; `SyscallSpec.capability` may now be `None` for pure calls.
- On the VM and the IR evaluator the calls go to a simulated machine, `can/ir/machine.py`: 16 MiB RAM, a serial port (0x3F8), a keyboard controller (0x60/0x64) with queued scancodes, a port log, and `screen()` to read the text screen at 0xB8000. Kernel code can be tested without booting. `run_program(..., machine=Machine())`.
- Native x86: memory calls compile to `mov`/`movzx`, port calls to `in`/`out`, the byte helpers to a few instructions and two runtime routines (UTF-8 encoding of a code point, ASCII text from memory). On the hosted Linux platform "memory" is a 16 MiB array with the same bounds as the simulated machine, so memory and text programs print the same lines and stop with the same error text on both; ports are refused there and come with the freestanding platform. The interpreter says plainly that these functions need the VM or native code.
- Hexadecimal and binary integer literals: `0xB8000`, `0b1010`.
- Writes return no value; `x = bellek_yaz8(...)` is a lowering error. The built-in rule sweep now expects that.
- Tests: 645 run, all passing (16 new in `tests/test_hardware.py`: widths and byte order, every error text on both engines, text from memory, capability denial, random write/read round trips, every UTF-8 length class, the simulated serial/keyboard/screen, hex literals, the decision example). Eight mutants of the native bounds checks and UTF-8 code fail the suite (address checks, byte index, surrogate range, 3-byte limit, ASCII test, range of `bellek_metin`, value width).

## 0.91.0 — Native x86 back end
- Decided in `docs/decisions/0033-native-x86-backend.md`. New `can/native/x86.py` compiles verified CAN IR to NASM assembly for 32-bit x86 and assembles and links it with `nasm` and `ld`; `can --engine native` runs the result as a Linux program (`run_x86`). The generator is separate from the platform: `linux` now, a freestanding `bare` platform for the kernel in 0.93.0.
- Why 32-bit: this project checks an OS by booting it in an emulator, and the only emulator installable in the sandbox (v86) is 32-bit only; QEMU could not be installed. The same image runs on `qemu-system-i386`. A 64-bit kernel that could never be booted here would not be checked, so it was not chosen.
- Supported: `tam` as real 64-bit integers on a 32-bit machine (register pairs) with the VM's overflow, division and cast traps and texts; `mantıksal`; fixed-width integers and the bit functions; text (literals, `+`, `uzunluk`, comparisons, `metin_yap` of integers, booleans and text); functions, recursion with the VM's depth limit, loops and `phi` copies; `console.print` behind the `console.write` capability.
- Refused with `X86Error`: floats, lists, records, maps, results, closures, text functions, `tam_sayı`/`ondalık_sayı` of text, input and file calls. Text concatenation uses a bump heap that never frees.
- Code quality: a plain stack machine with no register allocation, so it is slow. Correctness first.
- Tests: 629 run, all passing (15 new in `tests/test_x86.py`, 1 acceptance test, acceptance program `yerel_sayisal`, the 0033 example). Every program runs on the VM and natively and must print the same lines or stop with the same error text. Fuzzing: random expressions, single operations, products around 2^63 to 4·2^63, all signed division/modulo cases on boundary values (through IR, because `/` on integers is not in the language), recursion depth 250 to 300, random shifts and bit operations on all fixed-width types. Eleven mutants of the arithmetic routines, shifts and wrapping fail the suite. The tests skip themselves when `nasm`, `ld` or 32-bit programs are not available.
- Found on the way: two of my first tests passed for the wrong reason (a misspelled built-in made the VM and the native run fail with the same message). The test helper now lowers the program first, so a program the language rejects is a broken test.

## 0.90.0 — Equality and text of containers in WASM
- Decided in `docs/decisions/0032-wasm-equality-and-container-text.md`. On `--engine wasm`, `==` and `!=` on lists, records, maps and results (nested to any depth) and `metin_yap` of lists, records, maps and results now work, with the VM's output. Two new host imports read values from linear memory with the print type table: `eq_deep` (Python's `==`; maps compare without regard to order) and `fmt_value` (Python's `str()`, with `repr` for text and floats inside containers). They only read memory, so the reference-count rules of 0029 are unchanged.
- Still refused with `NativeError`: closures, empty lists, system calls other than printing. Empty lists need an IR change (the verifier, evaluator, bytecode and its format); closures and system calls need a change to the calling convention. They are deliberately left for later; the next releases go to the native back end and the kernel work (CAN OS).
- Tests: 613 run, all passing (9 new in `tests/test_wasm_equality.py`; acceptance program `wasm_esitlik`; the 0032 example runs on all engines). Four old tests that asserted the refusals now assert what is still refused (ordering comparisons are a type error in the language). Six mutants (missing negation, float comparison, map value check, missing-key result, length check, quote choice) fail the suite; deep fuzzing at factor 60 passes.

## 0.89.0 — Text functions in WASM
- Decided in `docs/decisions/0031-wasm-text-functions.md`. On `--engine wasm`, `içerir`, `başlar`, `biter`, `kırp`, `metin[i]` (and so `for c in metin`) now run inside the compiled module: a byte search over UTF-8, a trim that removes exactly the code points Python's `str.strip()` removes, and a character index that counts characters and stops with the VM's `Liste indeksi sınır dışı` message. `metin_yap` works for text, `mantıksal` (`True`/`False`), integers of every width and `ondalık`.
- Through the node host: `büyük_harf` and `küçük_harf` (Turkish rules of 0015; the per-character tables are made by the compiling Python from the VM's own `turkish_upper`/`turkish_lower`, so the answer does not depend on node's Unicode version; only the final-sigma context test uses node's data), `metin_yap` of numbers (floats print like Python's `repr`), and `tam_sayı`/`ondalık_sayı` of a text (the 0030 parser, now answering "not a number", "a number" or "out of range or not finite", so each VM error text is reproduced; a text over 128 characters stops first). A host text enters memory through a `take` import into a normal counted block, so reference counts need nothing special.
- Still refused with `NativeError`: `metin_yap` of lists, records, maps and results, equality of lists, records and maps, closures, empty lists, system calls other than printing.
- **Fixes found on the way:** `metin[i]` in a WASM program used to end in a Python `AttributeError`; `tam_sayı`/`ondalık_sayı` on a text used to read the text pointer as a number (the compiler looked at the machine type, not the CAN type); a program whose text literals exceeded 64 KiB failed at start-up ("data segment is out of bounds") because linear memory always started at one page. Memory now starts with as many pages as the literals need.
- Known limit: a loop over a long non-ASCII text is quadratic (`metin[i]` walks to character `i`); all-ASCII text indexes in constant time.
- Tests: 605 run, all passing (33 new in `tests/test_wasm_text_functions.py`; acceptance program `wasm_metin_islevleri`; the 0031 example runs on the interpreter, the VM and WASM). Every program compares output and error text with the VM and checks `live == 0`. Sweeps: `kırp` over every white-space code point, case mapping of every code point below U+20000 against Python (the whole range at factor 10 and up), the final sigma in 26 contexts, about 900 random doubles against `repr`, 60 integer and float strings through four parsing functions. Twenty-three mutants fail the suite and one was equivalent and removed; deep fuzzing at factor 60 passes (378 s for all 605 tests).

## 0.88.0 — Maps and results in WASM
- Decided in `docs/decisions/0030-wasm-maps-results.md`. A map is a pointer to `[count][pad]` and 16-byte entries (key slot, value slot) in insertion order, with a linear lookup (maps stop at 10,000 entries, and every write copies the map anyway). A result is a pointer to `[tag][pad][payload slot]`. Both are heap values with the 0029 reference counts: a map owns its text keys and pointer values, a result its text; trees are freed at once; `map_get`, `değer` and `hata_metni` hand out an owned reference like `list_get`.
- Supported on `--engine wasm`: `{...}` literals (a repeated key stops the program), `d[k]`, `d[k] = v`, `anahtar_var`, `anahtarlar`, `değerler`, `anahtar_sil`, `uzunluk(d)`, maps as arguments, return values, record fields, list elements and map values; `tamam`, `hata`, `başarılı`, `değer`, `hata_metni`, `==` and `!=` on results, `tam_dene`, `ondalık_dene`. Printing and trap messages equal the VM's (a missing key shows its repr, a failed `değer` shows the error text).
- `tam_dene` and `ondalık_dene` parse in the node harness with the VM's rules (whitespace, sign, single underscores, any Unicode digit, at most 128 characters, 64-bit range, finite floats). The harness gained `trap_text` and `parse_num`; WASM imports can now declare a result.
- Still refused with `NativeError`: equality of maps (and of lists and records), closures, text functions, `to_text`, empty lists, system calls other than printing.
- **Parser fix:** an `eğer` without `değilse`, closed by its own `son` inside the first branch of an outer `eğer ... değilse`, used to take the outer `değilse`, and the program stopped with "blok kapatılmalı". Found by the random tests; it affected every engine. New `tests/test_nested_else.py`.
- `can/lower.py`: the module docstring no longer says "CAN 0.23.0" and describes what lowers today.
- Tests: 572 run, all passing (23 new in `tests/test_wasm_maps_results.py` and 1 in `tests/test_nested_else.py`; acceptance programs `wasm_sozluk` and `wasm_sonuc`; the 0030 example runs on the interpreter, the VM and WASM). Every program compares output and error text with the VM and checks `live == 0`. Thirteen mutants fail the suite (one more is equivalent); deep fuzzing at factor 60 passes (2,400 random map and result programs).

## 0.87.0 — Freeing memory in WASM
- Decided in `docs/decisions/0029-wasm-freeing-memory.md`: reference counts. Every heap value has an 8-byte header (count, size class) just before its pointer; blocks are powers of two with one free list per size class; text literals are never counted. Each pointer SSA value owns one reference and gives it back after its last use, found by liveness analysis (also on the edge of a branch where it is not needed). Freeing a value frees everything inside it.
- Arenas were weighed and not chosen: they do not free inside a long loop, which is the case decision 0026 names.
- `run_wasm(..., stats={})` reports `live` (blocks still held, 0 after every clean run) and `heap_top`. The module exports `live` and `heap_top`.
- The 0026 copy loop (40,000 copies of a 1,000-element list) now runs; its heap stays under 64 KiB. Live data past 256 MiB still stops with "Bellek sınırı aşıldı.".
- Tests: 548 run, all passing (13 new in `tests/test_wasm_memory.py`, each checking VM parity and no leaks; acceptance program `wasm_bellek`; the 0029 example). The old 0026 limit test now checks that the loop runs. Eight mutants (edge drop, retain on read, retain after copy, phi copy, free-list reuse, argument retain, overwritten field drop, child drop) all fail the suite; deep fuzzing at factor 60 passes.

## 0.86.0 — WASM records
- Decided in `docs/decisions/0028-wasm-records.md`: a record is a pointer to one 8-byte slot per field; `record_make`, `record_get`, `record_set` (copying); fields and list elements may be text, records or lists; printing uses a host-side type table so nested values print exactly like the VM.
- `compile_to_wasm` now returns `(wasm, trap messages, print type table)`.
- Tests: 535 run, all passing (3 new record tests, acceptance program `wasm_kayit`); five mutants (field offset, copy-on-write, field order, returning the old record, list slot offset) all fail the suite; deep fuzzing at factor 60 passes.

## 0.85.0 — WASM text
- Decided in `docs/decisions/0027-wasm-text.md`: `metin` as a pointer to `[byte length][char length][UTF-8]`, literals in a data segment, internal `compare` and `concat` helpers, `uzunluk` in characters, all six comparisons, `yazdır` through hex so any Unicode and newlines survive; the 1,000,000-character concatenation limit matches the VM.
- Refused with `NativeError`: text functions, text inside lists, `to_text`.
- Tests: 532 run, all passing (6 new text tests, acceptance program `wasm_metin`); five mutants run, four fail the suite, one is equivalent; a mutant that read past the shorter text led to a new test; deep fuzzing at factor 60 passes.

## 0.84.0 — WASM memory model
- Decided in `docs/decisions/0026-wasm-memory-model.md`: lists of `tam`/`ondalık`/`mantıksal`/fixed-width ints compile to an i32 pointer into one exported linear memory (length + 8-byte slots), bump allocator (256 MiB cap, never freed), copy-on-write `list_set`, `len`, `list_get` with the VM's index message, host-side list printing. Functions take and return lists.
- Refused with `NativeError`: list equality, empty lists, nested lists, text.
- Tests: 526 run, all passing (5 new list tests, acceptance program `wasm_liste`); four of five mutants fail the suite (the fifth is equivalent); deep fuzzing at factor 60 passes.

## 0.83.0 — WebAssembly back end
- Decided in `docs/decisions/0025-wasm-backend.md`: `--engine wasm` compiles the numeric subset of verified IR (tam, ondalık, mantıksal, fixed-width ints, control flow, calls, `yazdır`) to a `.wasm` binary written by `can/native/wasm.py` (no external toolchain) and runs it under node. Phi nodes become parallel copies; control flow is a loop plus `br_table`.
- Traps use the VM's messages (64-bit and fixed-width overflow, division by zero, non-finite floats, shift count, float to int range); output before a trap is kept; missing `console.write` is denied the same way. Floats return as raw bits and are formatted by Python, so output matches the VM exactly.
- Not supported (refused with `NativeError`): text, lists, records, maps, results, closures, other syscalls. No step limit in wasm (30 s process timeout).
- Tests: 521 run, all passing (16 new in `tests/test_wasm.py`: fixed programs, trap parity, hand-built IR for integer division, random programs); acceptance program `wasm_sayisal` on every engine; tutorial section 17; eight mutants (floor mod, add overflow, unsigned shr, shift bound, mul by -1, cast range, finite check, phi order) fail the suite; deep fuzzing at factor 60 passes.

## 0.82.0 — Modules
- Decided in `docs/decisions/0024-modules.md`: an imported file may hold records and constants (a top-level `değişken` with a literal value) as well as functions; names are unique across files; a name starting with `_` is private to its file, checked on tokens so text literals do not count.
- `expand_imports` takes the main file's tokens (from `load_program`) so the private-name check covers it. No IR or bytecode change.
- The 0.77.0 refusal of records in imported files is lifted (its test now checks the new behaviour).
- Tests: 505 run, all passing (9 new in `tests/test_modules.py`, including the `examples/acceptance/moduller` project on both engines); tutorial section 16; two mutants (private check off, any `let` accepted as a constant) fail the suite.

## 0.81.0 — Maps (`sözlük[K, V]`)
- Decided in `docs/decisions/0023-maps.md`: literal `{"a": 1}`, `{}` typed by context, `d[k]`, `d[k] = v` (a new map), `anahtar_var`, `anahtarlar`, `değerler`, `anahtar_sil` (English `has_key`, `map_keys`, `map_values`, `remove_key`), `uzunluk`. Keys are `tam` or `metin`; values may be scalars, fixed-width integers, lists, records or maps. Value semantics; equality ignores order; printing keeps insertion order. A missing key or a repeated key in a literal stops the program.
- IR: `map` type with a `key` type (encoded only for maps, so older files still load) and `map_make`, `map_get`, `map_set`, `map_has`, `map_keys`, `map_values`, `map_remove`. Bytecode `MKMAP`, `MGET`, `MSET`, `MHAS`, `MKEYS`, `MVALS`, `MDEL`. Lexer: `{` and `}`.
- Fix (tests only): three IR-validator tests added in 0.79.0 and 0.80.0 built their module wrongly and passed because of an unrelated error; they now build it correctly and still pass.
- Tests: 496 run, all passing (15 new in `tests/test_maps.py`); new acceptance program `sozluk`; tutorial section 15; two mutants (in-place `map_set`, missing key returning a default) fail the suite; deep fuzzing at factor 60 passes.

## 0.80.0 — Lists of records and nested lists
- Decided in `docs/decisions/0022-lists-of-records-and-nested-lists.md`: `liste[Nokta]`, `liste[liste[tam]]` at any depth, record fields of those types. Elements share one type; `liste[liste]` is refused; lists still cannot hold results or functions.
- IR: an `array` element may be `array` or `struct`; no new opcodes or bytecode. The interpreter checks declared list types recursively. The parser reads the element type of `liste[...]` as a full type, so record names keep their case.
- Fix: a record inside a list printed as a Python object; it now prints like a record on its own.
- Tests: new `tests/test_nested_lists.py` (9); three old tests that expected the 0.77.0 refusals now test the new behaviour; new acceptance program `liste_ic_ice`; tutorial section 14; two mutants (no element check, no record repr) fail the suite; deep fuzzing at factor 60 passes.

## 0.79.0 — Fixed-width integers and bytes
- Decided in `docs/decisions/0021-fixed-width-integers.md`: `u8`, `u16`, `u32`, `i8`, `i16`, `i32`; a byte array is `liste[u8]`. Conversion is explicit and checked (`u8(x)`, `tam_sayı(x)`); `+ - * %` need one width and trap when the result does not fit; no `/`; unary minus on signed widths only.
- Bit functions on every integer width: `bit_ve`, `bit_veya`, `bit_özel`, `bit_değil`, `sola_kaydır`, `sağa_kaydır` (English `bit_and`, `bit_or`, `bit_xor`, `bit_not`, `shift_left`, `shift_right`). Shift amount is checked; shifting left drops the bits shifted out.
- IR: `int_cast` and `bit_and/or/xor/not/shl/shr`; lowering adds an `int_cast` after fixed-width arithmetic. Bytecode `ICAST`, `BIT` with verifier checks. The interpreter carries the width in an `int` subclass; lists, records, results and parameters hold fixed widths and refuse the wrong one.
- Tests: 473 run, all passing (20 new in `tests/test_fixed_ints.py`, including a random-program agreement test over all engines); new acceptance program `bayt`; tutorial section 13; four mutants (no range check after arithmetic, no mask in `bit_not`, interpreter mixing `tam` and `u8`, logical shift for signed) fail the suite; deep fuzzing at factor 60 passes.

## 0.78.0 — Result values (`sonuç[T]`)
- Failures as values, decided in `docs/decisions/0020-result-values.md`: `tamam(x)`, `hata("neden")`, `başarılı(r)`, `değer(r)`, `hata_metni(r)`, and the non-stopping conversions `tam_dene` / `ondalık_dene`. English names `ok`, `err`, `is_ok`, `value`, `error_text`, `try_int`, `try_float`.
- `hata(...)` takes its `sonuç[T]` from `return`, a declared `let`, an assignment or an argument. Elsewhere only the interpreter runs it, and the engine falls back to it.
- IR: `result` type (value type as its element) and `result_ok`, `result_err`, `result_is_ok`, `result_value`, `result_error`, `try_int`, `try_float`. Bytecode `MKOK`, `MKERR`, `ISOK`, `RVAL`, `RERR`, `TRY`. All engines share one `Result` class and one text form.
- Tests: 453 run, all passing (24 new in `tests/test_results.py`); new acceptance program `sonuc`; tutorial section 12; two mutants (no int64 range in `tam_dene`, `değer` of a failure) fail the suite; deep fuzzing at factor 60 passes.

## 0.77.0 — Records (`kayıt`)
- User-defined record types, decided in `docs/decisions/0019-records.md`: `kayıt Nokta` / `x: tam` / `son`; constructor `Nokta(1, 2)`; field read `p.x`; field change `p.x = 5` and through nested records `ç.baş.x = 5`, with value semantics; `==` and `!=`; printing as `Nokta(x: 1, y: 2)`; `tür(p)` is the name; records as parameters, results, in loops, branches and captured by closures.
- Fields: `tam`, `ondalık`, `mantıksal`, `metin`, `liste[...]` of those, and earlier records. Lists of records and records in imported files are refused for now.
- Front end: keyword `kayıt`/`record`, the `.` token, `field` and `field_assign` AST nodes, type names keep their case. Shared declaration checks in `can/records.py`.
- IR: `struct` types carry their fields; `record_make`, `record_get`, `record_set`; verifier checks arity, field names and field types. JSON IR and binary bytecode encode struct fields (other types encode as before, so existing `.canbc` files still load). Bytecode `MKREC`, `RGET`, `RSET` with verifier checks.
- All four engines agree (interpreter, IR evaluator, VM, VM from decoded bytecode).
- Fix: the interpreter negated any value Python could negate (`-"a"` crashed with a Python error, `-doğru` gave -1). Now an error, like lowering. Found by deep fuzzing with the new keyword in the mutation pool.
- Fix: the IR evaluator evaluated every comparison for each `eq`/`lt` instruction, which would have failed on records; it now runs only the requested one.
- Tests: 429 run, all passing (40 new in `tests/test_records.py`); new acceptance program `kayit`; the decision example is checked on every engine. Three mutants fail the suite.

## 0.76.0 — Multiplication table example
- `examples/uygulamalar/carpim_tablosu.can`: reads a number with `istem` and prints its table from 1 to 10 with a `while` loop. Expected output written by hand, not taken from an engine. Tested on the interpreter and the VM, and listed in the guide.
- Tests: no new test function (the app joins the example-app test); 389 run on Linux, all passing. A loop bound changed to `<` fails the test.

## 0.75.0 — Letter grade example
- `examples/uygulamalar/not_derecesi.can`: turns a score into a letter grade (A 90+, B 80+, C 70+, otherwise D). Tested and listed in the guide.
- Tests: 388 run, all passing. A mutant that moves a threshold fails.

## 0.74.0 — Starts and ends (`başlar`, `biter`)
- `başlar(metin, önek)` / `starts(text, prefix)` and `biter(metin, sonek)` / `ends(text, suffix)`. Case-sensitive; an empty part always matches. Decided in `docs/decisions/0018-text-starts-ends.md`.
- Two binary IR operations; bytecode runs them as the comparisons `starts` and `ends`. All four engines agree.
- Tests: 388 run, all passing. A mutant that swaps the two fails.

## 0.73.0 — E-mail shape check example
- `examples/uygulamalar/eposta_kontrol.can`: trims the input with `kırp` and checks for `@` with `içerir`. A rough shape check, not a validation. Tested and listed in the guide.
- Tests: 386 run, all passing. A mutant that checks for the wrong character fails.

## 0.72.0 — Trim built-in (`kırp`)
- `kırp(metin)` / `trim(text)`: removes whitespace (spaces, tabs, line breaks) at both ends of a text. Decided in `docs/decisions/0017-text-trim.md`.
- A unary IR operation `text_trim`, following the pattern of `text_upper`; all four engines agree.
- Tests: 386 run, all passing. A mutant that leaves the text unchanged fails.

## 0.71.0 — Text contains (`içerir`)
- `içerir(metin, parça)` / `contains(text, part)`: returns whether `parça` occurs in `metin`. Case-sensitive; an empty part is always found. Decided in `docs/decisions/0016-text-contains.md`.
- A binary IR operation `text_contains`; bytecode runs it as the comparison `contains`, so the VM needs no new instruction. All four engines agree.
- Tests: 384 run, all passing. A mutant that reverses the test fails.

## 0.70.0 — Letter count example; version 0.70.0
- `examples/uygulamalar/harf_say.can`: counts how often a letter occurs in a word, read with `istem`, using a for-each loop. Tested and listed in the guide.
- Version numbers in the code and metadata brought to 0.70.0.
- Tests: 381 run, all passing.

## 0.69.0 — Password length check example
- `examples/uygulamalar/sifre_kontrol.can`: says whether a password has at least 8 characters, read with `istem`. Tested and listed in the guide.

## 0.68.0 — Age example
- `examples/uygulamalar/yas_hesapla.can`: computes an age from a birth year and the current year, read with `istem`. Tested and listed in the guide.

## 0.67.0 — Bill splitter example; release records caught up
- `examples/uygulamalar/bolusum.can`: splits an amount among people. Reads the amount with `istem` as a decimal and the count as a whole number, prints the share. Tested and listed in the guide.
- Version strings, changelog, roadmap, build status and test results brought up to 0.67.0 in the repository.
- Windows SyntaxWarning: not reproduced in the current tree under cp1254 with warnings as errors; monitored.
- Tests: 381 run, all passing.

## 0.66.0 — Word reverser example
- `examples/uygulamalar/kelime_ters.can`: reverses a word read with `istem`, using a loop that counts down and text indexing. Tested and listed in the guide.
- Tests: 382 → 381. A wrong starting index fails the test.

## 0.65.0 — Turkish case rules
- `büyük_harf`/`upper` and `küçük_harf`/`lower` follow Turkish rules: `i` → `İ`, `ı` → `I`, `I` → `ı`, `İ` → `i`. Decided in `docs/decisions/0015-turkish-case.md`; it closes the limit recorded in 0014.
- One shared mapping for the interpreter and the IR, so the four engines agree.
- Behaviour change: `büyük_harf("i")` is now `İ` (it was `I`).
- Tests: 382 → 381. Removing the Turkish mapping fails the test.

## 0.64.0 — Upper and lower case for text
- `büyük_harf(metin)` / `upper(text)` and `küçük_harf(metin)` / `lower(text)`. Decided in `docs/decisions/0014-text-case.md`. No capability needed.
- Two IR operations (`text_upper`, `text_lower`) follow the pattern of the conversion operations; the evaluator, the VM and bytecode use them the same way.
- Known limit, recorded: Python's Unicode case mapping is used, so Turkish `i`/`ı` rules are not applied (`i` becomes `I`).
- Tests: 379 → 381. An operation that returns upper case for lower fails the test.

## 0.63.0 — Prime check example
- `examples/uygulamalar/asal_mi.can`: says whether a number is prime, using `%` and a loop that stops early with `kır`. Tested with the number 9 (a composite) and listed in the guide.
- Tests: 379 → 378. A loop bound changed to `<` fails the test.

## 0.62.0 — Sum-until-zero example
- `examples/uygulamalar/sayi_toplam.can`: reads numbers with `istem` until 0, then prints the total. Uses `kır` to leave the loop. Tested and listed in the guide.
- Tests: 379 → 378. Removing the stop check fails the test.

## 0.61.0 — Palindrome example
- `examples/uygulamalar/palindrom.can`: reads a word with `istem` and says whether it reads the same backwards. Tested and listed in the guide.
- Tests: 379 → 378. An inverted comparison fails the test.
- Open: a SyntaxWarning about an invalid escape sequence shows in some Windows runs; its source was not located. CI is green.

## 0.60.0 — Temperature converter example; Windows test fix carried forward
- `examples/uygulamalar/sicaklik_donustur.can`: converts Celsius to Fahrenheit, reading the value with `istem`. Tested and listed in the guide.
- Test files: child processes and expected files use UTF-8 explicitly (the Windows CI fix from commit b1f3ca6, now in the source tree).
- Tests: 379 → 378. A changed formula fails the test.

## 0.59.0 — Grade average example
- `examples/uygulamalar/not_ortalamasi.can`: asks how many grades, reads them with `istem`, prints the average as a decimal. Tested with its input and listed in the guide.
- Tests: 379 → 378. A wrong divisor in the average fails the test.

## 0.58.0 — Guessing game example
- `examples/uygulamalar/sayi_tahmin.can`: a guessing game that prompts for a guess (`istem`), answers "Daha büyük" or "Daha küçük", and stops with `kır` on the right number. Tested with its input and listed in the guide.
- Tests: 379 → 378. A flipped comparison in the game fails the test.

## 0.57.0 — Fibonacci app; example tests now check prompts
- `examples/uygulamalar/fibonacci_say.can`: asks how many Fibonacci numbers to print (`istem`), then prints them. Listed in the guide.
- The example-app test now records prompts and output in one stream, so a prompt that gets a line break fails the test.
- Tests: 379 → 378.

## 0.56.0 — Example apps, tested
- `examples/uygulamalar/`: four small programs that do real work: factorial (recursion), a calculator (`--allow console.read`), a word counter (`--allow console.read`), and a note file (`--allow filesystem.read,filesystem.write`). Each has its expected output; the test suite runs them with the input and grants they need, on the interpreter and, where they lower, on the VM.
- The guide (`docs/baslangic.md`) lists them.
- Tests: 378 → 378. A mutant that changes the factorial's recursive step fails the test.

## 0.55.0 — Debugging section in the guide, tested
- `docs/baslangic.md` has a debugging section with a type error and an undefined name. The error text in the guide is compared with the message CAN really raises, including the line and column.
- Tests: 377 → 377. A changed column number in the guide fails the test.

## 0.54.0 — Input in the guide, tested
- `docs/baslangic.md` has an input section: `satır_oku`, `tam_oku`, `ondalık_oku`, `istem`. Each example shows the typed input and the printed text.
- `tests/test_tutorial_input.py` runs those examples with the typed input and checks the printed text, including the prompt on the same line.
- The guide's code-block parser no longer runs from one block into the next.
- Tests: 376 → 376. A changed expected output in the guide fails the test.

## 0.53.0 — Prompts: `istem`
- `istem(metin)` / `prompt(text)`: writes the text without a line break, flushes, then reads one line and returns it as text. It needs `console.write` and `console.read`. Decision 0013 accepted.
- All four engines share one prompt sink, so tests can capture the prompt; the command line writes it to standard output.
- Tests: 372 → 375. A mutant that adds a line break after the prompt fails the tests, including a command-line test that checks the exact output.

## 0.52.0 — Reading a decimal; prompt text decided
- `ondalık_oku()` / `read_float()`: reads a line as a decimal number, with the same `console.read` capability. Text that is not a decimal, and values that are not finite (`inf`, `nan`, `1e999`), stop the program. Decided in `docs/decisions/0012-decimal-input.md`.
- Prompt text (`istem`) is only a proposal: `docs/decisions/0013-prompt-text.md` (status proposed). It needs output without a line break, which changes the console sink; not implemented.
- Tests: 367 → 371. A mutant that accepts non-finite decimals fails the tests.

## 0.51.0 — Reading a whole number
- `tam_oku()` / `read_int()`: reads a line and returns it as a whole number, using the same `console.read` capability as `satır_oku()`. Text that is not a number stops the program with the text it read. Decided in `docs/decisions/0011-integer-input.md`.
- Built from the existing parts: a console read, then the `tam_sayı` conversion.
- Prompt text and decimal input are still open.
- Tests: 364 → 366. A mutant that skips the conversion fails the tests.

## 0.50.0 — Tutorial that is tested
- `docs/baslangic.md`: a beginner's guide in Turkish. Every example that needs no extra permission runs in the test suite, and its printed output is compared with the text shown in the guide.
- The examples that need `--allow` (files, input) are shown but not run by the test; their own tests cover them.
- Input helpers (numbers, prompts) were planned for this step; they are deferred to a later decision record.
- Tests: 363 → 363. A changed expected output in the guide fails the test.

## 0.49.0 — Reading a line from the user
- `satır_oku()` / `read_line()` returns one line of input as text. It needs the new capability `console.read`, which the command line does not grant by default (pass `--allow console.read`). Decided in `docs/decisions/0010-console-input.md`.
- All four engines share one input source (`reader`), so tests can feed fixed lines. End of input is a runtime error.
- Tests: 358 → 361. A mutant that reads without the grant fails the denial test.

## 0.48.0 — A new line that starts with `(` is a syntax error
- A call continues only on the same line. A `(` at the start of a new line after a finished statement is no longer read as a call on the previous result; it is a syntax error that says so. Decided in `docs/decisions/0009-line-breaks-and-calls.md`.
- Calls with arguments spread over several lines are unchanged.
- Tests: 355 → 357. A mutant without the line rule fails the test.

## 0.47.0 — Calling the result of a call
- `ver()(3)` and `ver()(3)(4)`: a call can be followed by another call when the result is a function value. Decided in `docs/decisions/0008-calls-on-call-results.md`.
- Fixed: a named function used as a value had no body attached, so it could not be called after being returned (0005 gap). It now carries its body.
- Known limit: a new line that starts with `(` after a call is read as a call on that call (the grammar has no statement terminator).
- Tests: 351 → 354. A parser mutant that refuses the call-on-result is caught.

## 0.46.0 — Calling an anonymous function in place
- `(fn(x: tam): tam ... end)(3)`: an anonymous function can be called where it is written. Arguments are checked like any other call. Decision 0007 updated.
- The interpreter's call code is now one method (`invoke`), shared by named calls and in-place calls.
- Calls on other expressions (such as the result of a call) are not part of this step.
- Tests: 349 → 350. A mutant that skips the argument check for in-place calls fails the tests.

## 0.45.0 — Anonymous functions
- `fn(x: tam): tam ... end` is a function value, written where a value is expected. Decided in `docs/decisions/0007-anonymous-functions.md`.
- It is a closure (captures values by copy, cannot write captured variables) and must declare all its types. It runs on all three engines.
- The rule against writing a captured variable is now applied by lowering too, so the interpreter and the IR agree.
- Not yet: calling an anonymous function directly without a name; recursion.
- Tests: 342 → 348. A mutant that removes the write check from lowering fails the tests.

## 0.44.0 — Nested functions in the IR
- A nested function is lifted to a top-level IR function whose first parameters are the captured values. Where it is written, a `make_closure` instruction builds the closure value. Calls through the value add the captured values in front of the arguments.
- New runtime closure value in the IR evaluator, the VM (`MKCL`) and bytecode (`CALLV` accepts closures). The verifier checks captured operands against the lifted function's parameters and derives the closure's type.
- Nested functions no longer fall back to the interpreter under `auto`; they run on the VM.
- A nested function that calls itself is refused by both engines. Anonymous functions and capture by reference remain open (decision 0006).
- Tests: 340 → 341. A mutant that drops captured values in the IR evaluator fails the closure tests.

## 0.43.0 — Nested functions capture values (interpreter)
- A function written inside another function captures the values visible at that point, as copies. Decision 0006, the narrow case.
- Writing a captured variable inside the nested function is refused when it is defined. Each call gets a fresh copy of the captured values.
- Runs on the interpreter only. The lowered subset refuses nested functions, so `auto` falls back to the interpreter.
- Deliberate simplifications: captures every visible value (not only the used names); a nested function cannot call itself by name.
- Tests: 334 → 339. A mutant that captures a live scope fails the closure tests.

## 0.42.0 — Closures: decision record (not implemented)
- `docs/decisions/0006-closures.md` (proposed): closures capture the variables they use, by value, when the function value is created; the IR gets captured values as operands of a `make_closure` instruction. Capture by reference and anonymous function syntax are left open.
- A test checks that a proposed record has no indented example that the suite would run.
- No language behaviour changed in this release.
- Tests: 333 → 333.

## 0.41.0 — Functions as values
- A top-level function can be passed as an argument, stored in a `let`, returned, and called through its name. The type is written `işlev(T...): R`. Decided in `docs/decisions/0005-function-values.md`.
- Works on the interpreter, the VM and in bytecode files. The IR has a `call_value` opcode; `CANType` carries a signature for function types; the verifier checks that a function value names a real function with exactly its signature.
- Only fully typed functions can be values. Function values cannot be compared with `==`. No closures.
- Parser: `int`/`float`/`bool`/`text` are read as their Turkish names (`tam`, `ondalık`, `mantıksal`, `metin`), so both spellings give the same type.
- Tests: 324 → 332. A mutant that skips the signature check on declarations fails the tests.

## 0.40.0 — Decision: functions as values (no code yet)
- `docs/decisions/0005-function-values.md`: top-level functions can be passed, stored and called through a name; a function type is written `işlev(T...): R`; no closures. The example is fenced because it does not run yet.
- `tests/test_decisions_present.py` checks that every numbered decision record has a title and a status line.
- No language behaviour changed in this release.
- Tests: 322 → 323.

## 0.39.0 — Indexing text
- `metin[i]` returns the character at `i` (zero-based, whole number, inside the text; negative is an error). Decided in `docs/decisions/0004-text-indexing.md`.
- The lowered subset accepts it, using the existing `list_get` opcode; the result is text. For-each works on text as a consequence.
- Text indexing counts code points, so Turkish letters are one character in every engine.
- Text stays immutable: `s[0] = "x"` is refused.
- Tests: 318 → 322. A verifier mutant that refuses text indexing fails the tests.

## 0.38.0 — The decision records are tested
- Each decision record in `docs/decisions/` has a runnable example. `tests/test_decision_examples.py` checks that each example prints what its decision says, and that the VM agrees with the interpreter wherever the example lowers.
- A mutant that makes `devam` a no-op fails the decision tests.
- Tests: 315 → 317.

## 0.37.0 — break and continue in the lowered subset
- `kır` and `devam` now lower to IR edges (decision in `docs/decisions/0003-break-continue-in-ir.md`). Each break adds an edge to the loop exit, each continue an edge to the header. The exit and header phis take each variable's value on every incoming edge.
- Loops without break or continue lower exactly as before.
- Programs with `kır`/`devam` now run on the VM under `auto` and under `--engine vm`. Output matches the interpreter, including variable values after the loop.
- Tests: 312 → 314. A mutant that ignores break edges fails the tests.

## 0.36.0 — break and continue
- `kır`/`break` and `devam`/`continue` leave or advance the innermost while or for-each loop. Only inside a loop body; a function starts with no loop open. Decided in `docs/decisions/0002-break-continue.md`.
- They run on the interpreter. The lowered subset refuses them with a clear message, so `auto` falls back to the interpreter and `--engine vm` reports the limit.
- The for-each loop now advances its index at the start of each turn, so `devam` cannot skip the advance.
- Tests: 304 → 311. A mutant that makes `devam` a no-op fails the tests.

## 0.35.0 — for-each loops over lists
- `her x içinde liste ... son` and `for x in liste ... end`. Decided in `docs/decisions/0001-for-each.md`.
- The parser rewrites the loop into existing statements: the list is bound once, an index counts to `uzunluk(list)`, and the body starts with `let x = list[index]`. The interpreter, the checker, lowering and the VM need no changes.
- The list is read once at the start: changing the list's variable inside the loop does not change the iteration.
- New keywords: `for`, `her`, `in`, `içinde`. A loop variable that shadows an outer name is a shadowing error in the lowered subset.
- Acceptance program `for_dongusu` runs on all engines. A mutant that re-evaluates the list on every turn fails the for-each tests.
- Tests: 295 → 303.

## 0.34.0 — The typing doc is tested
- `tests/test_docs_examples.py` runs every code block in `docs/typing.md` through the interpreter, and checks that the function example also lowers. A doc that drifts from the language now fails the suite.
- Tests: 293 → 294.

## 0.33.0 — Test hygiene and Windows preparation
- The sandbox root is created on first use, not when an interpreter is built. Building a program no longer touches the disk, and the test suite no longer leaves `.can_sandbox*` folders in the working directory.
- The CLI never crashes on a character the console code page cannot show (a Windows pipe in cp1254). A test simulates this and fails without the fix.
- Checked, no change needed: CRLF source files lex correctly; the symbolic-link test skips where links need privileges.
- Tests: 291 → 292.

## 0.32.0 — CI plan and typing modes
- `.github/workflows/test.yml`: the suite on Ubuntu and Windows, Python 3.10 and 3.12, a deep fuzzing run, and the example programs. The file is valid YAML and its commands pass locally. It has not been run on GitHub from this environment, so treat the CI as unverified until it runs.
- `docs/typing.md`: declared, inferred and dynamic types, and which engine runs a program.
- Tests: 291 → 290.

## 0.31.0 — Deep fuzzing and a fallback acceptance program
- `CAN_FUZZ_FACTOR=N` multiplies the number of fuzzed inputs (same seeds, so failures reproduce). The default is 1.
- `geri_donus_yorumlayici`: a variable without a declared type changes type. The interpreter allows it, lowering does not. The acceptance test checks that `auto` falls back to the interpreter and prints the expected output.
- Tests: 290 → 290.

## 0.30.0 — More acceptance programs
- `ic_ice_fonksiyonlar`: untyped functions whose parameter and return types are inferred from call sites, run on the interpreter, the VM and as bytecode.
- `proje2`: a project whose imported module writes and reads a file in the sandbox. The test runs a copy in a temporary directory with grants, so the repository is not written to.
- Tests: 289 → 289.

## 0.29.0 — Seeded fuzzing of the untrusted inputs
- `tests/test_fuzz.py`: seeded (reproducible) mutation tests for the source parser, lowering and checker, the interpreter, the bytecode decoder and the project loader. Each input must succeed or raise a CAN error.
- The fuzzing found three real bugs, fixed in this release:
  - the bytecode decoder raised `TypeError` for a dictionary key that was a list or dictionary;
  - the project loader raised `TypeError` for a non-text `sandbox`;
  - a NUL character in a project or import path raised `ValueError` from the OS.
- The source front end, lowering and the interpreter held up.
- Tests: 284 → 288.

## 0.28.0 — Acceptance programs
- New `examples/acceptance/`: five whole programs with expected output: Fibonacci, bubble sort on `liste[tam]` (uses list element assignment), text joining on `liste[metin]`, sandboxed file I/O (grants in `dosya.grants`), a type error that must report line 4, and a project with an import.
- `tests/test_acceptance.py` runs each program on the interpreter, on `auto`, and as encoded-decoded-verified bytecode on the VM, and compares the output with the expected file. The error program must report its line. The project runs through the CLI.
- A mutant that flips `>` in the VM fails the acceptance test, so these programs catch semantic breaks in common code.
- Tests: 281 → 284.

## 0.27.0 — Front end split into `compiler/`
- `runtime.py` was 590 lines and mixed the front end with the interpreter. It is now split:
  - `can/compiler/lexer.py`: keywords, token patterns, `lex`
  - `can/compiler/ast.py`: `Expr`, `Stmt`
  - `can/compiler/parser.py`: `Parser`
  - `can/runtime.py`: the interpreter, environments and declared-type checks (313 lines)
- `runtime.py` still re-exports `Parser`, `lex`, `Token`, `Expr`, `Stmt`, so existing imports keep working. A structure test checks that the re-exports are the same objects.
- Internal imports (lowering, the engine, imports) now use the new modules directly.
- No behaviour change. A static undefined-name scan of the new modules found nothing.
- Tests: 279 → 281.

## 0.26.0 — Imports between project files
- New keyword `içe_aktar` / `import` with a file name: `içe_aktar "lib.can"`. Imports are expanded before the program runs, for both the interpreter and the VM.
- Only function definitions can be imported. Top-level code in an imported file is an error; importing never runs code.
- Paths are relative to the project root, must end in `.can`, and must stay inside the root. Cycles are errors. A file is imported once. A function name may be defined only once across the files.
- Without a project root (for example in a program run from a string), an import is refused.
- The interpreter gained `run_statements`, and lowering gained `lower_statements`, so both take parsed programs.
- Tests: 269 → 279.

## 0.25.0 — Project files (`.canproj`)
- New `can/project.py`: a JSON project file with `format` (`canproj-v1`), `name`, `version`, `entry`, optional `sandbox` and `permissions`. Unknown fields, wrong formats, unknown permissions and missing entry files are errors.
- `entry` and `sandbox` must be relative paths inside the project directory. Absolute paths and `..` are refused.
- `permissions` are requested capabilities only. Running a project warns about each requested capability that the command line did not grant. The manifest never grants anything.
- `can <proje.canproj> [--allow ...]` runs the entry file. `can compile <proje.canproj> -o out.canbc` compiles it.
- Not yet: several source files per project (there is no import system yet, so one entry file per project).
- Tests: 260 → 269. Removing the containment check fails the project tests.

## 0.24.0 — Bytecode from the command line
- `can compile <dosya.can> -o <dosya.canbc>`: lowers the program, compiles it and writes the binary bytecode. A program outside the lowered subset is refused and no file is written.
- `can <dosya.canbc> [--allow ...] [--sandbox ...]`: decodes and verifies the file, then runs it on the VM. Console output is granted by default, as for `.can` files.
- Tests: 256 → 260. The compiled file and the source produce the same output; a corrupted file exits with an error.

## 0.23.0 — Binary bytecode format
- New `can/bytecode_format.py`: `encode` and `decode` for compiled bytecode. The file starts with the magic `CANB` and a u16 version (1). Values are tagged binary (int64, float64, UTF-8 text, types, tuples, lists, dicts).
- `decode` treats its input as untrusted: magic, version, lengths, tags, UTF-8 and finite floats are checked, and trailing bytes are rejected.
- `verify` checks the bytecode itself: opcodes and operand counts, jump targets, slot indexes, function indexes, call arity, system call names and argument counts, and that every function ends in a jump or a return. `decode` always runs it.
- A decoded module runs on the VM and produces the same output as the compiled one.
- Not yet: a CLI command to write or run `.canbc` files; the format is library-only.
- Tests: 240 → 256. A decoder that skips the verifier fails the bytecode format tests.

## 0.22.0 — Dominance analysis in the IR verifier
- A value is visible where its definition dominates the use: the defining block dominates the using block, or the definition comes earlier in the same block. Before, visibility followed the order of blocks in the list, which rejected some valid uses that come through a back edge or from a block listed later.
- Blocks are checked in reverse postorder, so types are known before they are used.
- A phi's incoming value must dominate its incoming block.
- An unreachable block is an error.
- Lowering output already satisfied these rules; all 234 earlier tests still pass.
- Tests: 234 → 240. Removing the visibility check fails the dominance tests.

## 0.21.0 — One table for the built-in functions
- `rules.py` now holds the built-in functions: arity, argument kinds and result type, with aliases (`len`, `to_int`, `read_text`, ...). The AST checker and lowering both use it. Lowering only chooses the IR to emit.
- Removed the duplicated builtin tables from `typecheck.py` and `lower.py`, and the unused `fs_builtin` helper.
- A sweep test checks every built-in name, every arity 0–2 and every argument type from a pool of five: lowering accepts exactly what the table accepts, with the table's result type.
- Message texts are unchanged where tests depend on them.
- Tests: 231 → 234.

## 0.20.0 — One table for the operator rules
- New `can/rules.py`: the operator and unary type rules. The AST checker and lowering both call it. Before, the rules were written twice.
- A sweep test checks every operator against every pair of the four scalar types: lowering accepts exactly what the rules accept, with the rules' result type. A mutant that changes one rule fails the sweep.
- Builtin argument tables still live in the checker and in lowering; moving them into the table is the next step.
- Tests: 227 → 231.

## 0.19.0 — AST type checker before lowering
- New `can/typecheck.py`. It applies the lowering's type rules on the AST, before any IR is built. Errors come with positions and the prefix `tür uyuşmazlığı`.
- It reports only when the types involved are known. Unknown types are left for lowering, so an uninferable parameter still says `tür gerekli`.
- Its errors are `LowerError`s, so the engine still falls back to the interpreter for a program the checker rejects; the interpreter then reports the same line.
- Lowering keeps its own checks as a second line of defence.
- Message changes: some lowering messages now come from the checker (`... türler uyuşmuyor ...`, `... bu türde desteklenmiyor ...`). Affected tests were updated.
- Tests: 218 → 227. Disabling the checker fails the typecheck and lowering tests.

## 0.18.0 — Column numbers and expression positions
- Tokens carry a column. Every expression node and statement records its line and column.
- Errors are located at the innermost expression: `3. satır, 8. sütun: Tanımsız değişken: zorunlu`. Statement-only locations (`3. satır: ...`) still appear when the expression has no position.
- Applies to the interpreter and to lowering. Syntax errors keep their line.
- Message format change: located errors now have `, M. sütun` when a column is known. Tests that matched `N. satır:` exactly were updated to match the line prefix.
- Tests: 218 → 219. Ignoring columns fails the location test.
- Limit: positions are the start of an expression, not the exact operator; multi-line string tokens report their first line.

## 0.17.0 — Source line numbers in errors
- Statements now carry their source line. Runtime and lowering errors start with `N. satır:`. The innermost statement wins, so an error inside a function body reports the line in the body.
- Syntax errors already had lines; they are unchanged.
- Fallback errors are located too: a program that falls back to the interpreter reports the interpreter's line.
- Decision: the REPL stays on the interpreter. Its state persists between lines, and a line is not a whole program.
- Tests: 210 → 218. Removing the interpreter's line prefix fails 4 location tests.

## 0.16.0 — Type inference for untyped parameters and returns
- New `can/infer.py`. An untyped parameter gets the type its call sites agree on. Two different types at call sites are an error. A function that is never called gets no type (as before).
- An untyped function that returns a value gets that value's type. A function with no value returns is void.
- Bare `liste`/`list` parameters are inferred from call sites. `let x: list = ...` accepts any list value; the element type comes from the value.
- Lowering still checks every call, operator and condition, so a wrong inference can only make a program fall back to the interpreter.
- All five shipped examples now lower and run on the VM (`--engine vm`). Their output matches the interpreter.
- Tests: 200 → 210. Disabling the inference fails 7 tests.
- Changed expectations: a function returning a value without a declared return type now lowers (its type is inferred), instead of being rejected.

## 0.15.0 — Engine selection for `can <file>`
- New `can/engine.py`. `auto` (default): lower the file to CAN IR and run it on the VM when it is inside the lowered subset; otherwise run it on the interpreter. `interp` forces the interpreter, `vm` forces the VM (error outside the subset).
- Only `LowerError` (valid CAN outside the subset) falls back. Syntax and IR validation errors still surface.
- CLI: new `--engine` option. The REPL stays on the interpreter, because its state persists between lines.
- Printing (`console.write`) is granted by default in the CLI, because the VM path gates it and printing to one's own terminal is low risk. The library default stays strict (no grants).
- Examples: `can_features.can` and `filesystem_demo.can` run on the VM and match the interpreter. The other three use untyped parameters and stay on the interpreter.
- Known difference: resource budgets differ (interpreter step budget vs VM step budget). Results match for the programs tested; budget errors are not compared.
- Tests: 192 → 200.

## 0.14.0 — Conditions take bool only
- `eğer`, `iken`, `değil`, `ve`, `veya` now require bool operands in the interpreter, as in IR. There is no truthiness any more: `eğer 1`, `iken 0`, `değil 0`, `1 ve doğru` are type errors.
- The shipped examples already use bool conditions and are unchanged.
- Parity: the interpreter and IR now agree on the operator and condition rules for the subset they share.
- Tests: 189 → 192. Restoring truthiness in the interpreter fails the condition tests.
- Still open: the CLI runs the interpreter. Choosing the engine is the next decision.

## 0.13.0 — One set of operator type rules
- Decision: no implicit conversion between `tam` and `ondalık`. The interpreter now rejects mixed operands (`1 + 2.5`, `2.5 * 2`, `1 == 1.0`), like IR already did.
- The interpreter follows the IR rules: `/` only on ondalık (use `10.0 / 4.0`), `%` only on tam, `+` and ordering on tam/ondalık/metin, `-` and `*` on tam/ondalık, `==`/`!=` only between values of the same type. Lists cannot be added with `+` in either engine.
- Explicit conversions (`ondalık_sayı`, `tam_sayı`, `metin_yap`) are the way to mix types.
- Not changed yet: `ve`/`veya` in the interpreter still accept any value (truthiness); IR requires bool. This is the next parity gap.
- Tests: 186 → 189. Seven typing tests fail if the interpreter's operator rules are removed.

## 0.12.0 — Interpreter and IR agree
- Integers are 64-bit in the interpreter too. Before, the interpreter allowed up to 4096 bits (the Shield limit) while IR traps at 64. Both now trap at 64 bits.
- Functions no longer see top-level variables in the interpreter. Before, they could read them; IR never could. Functions now get only their parameters.
- New `tests/test_parity.py`: programs print the same in the interpreter, IR and VM; overflow and global access trap in every engine. Two mutants (64-bit check, global environment) are caught.
- Known gap (kept on purpose for now): the interpreter accepts mixed int/float arithmetic (`2.5 * 2`); IR rejects it at lowering. A language decision is needed: implicit promotion or an error.
- The CLI still runs the interpreter. Switching it to IR/VM is a later decision, now much smaller.
- Tests: 183 → 186.

## 0.11.0 — Top-level code in lowered programs
- A program's top-level statements (`let`, `yazdır`, `if`, `while`, calls, assignments) now lower into one entry function, `__can_toplevel__`. Run it with `IREvaluator(module, ...).call(TOPLEVEL, [])`.
- Matches the interpreter on the rules that matter: a function must be defined before the top-level code calls it (the interpreter fails otherwise); functions cannot read top-level variables. Both are lowering errors.
- `return` at top level is rejected at lowering.
- The name `__can_toplevel__` is reserved.
- Tests: 174 → 183. A mutant that removes the call-order check is caught.
- Still missing: the default engine is still the AST interpreter. Known difference: the interpreter lets functions read globals; lowered programs reject that.

## 0.10.0 — List element assignment (value semantics)
- Syntax: `xs[i] = v`. Both the interpreter and lowered programs use value semantics: the variable gets a new list, and other variables that held the old list keep it. Verified with an aliasing test (`let b = a; b[0] = 9` leaves `a` unchanged).
- IR opcode `list_set` is copy-on-write: it returns a new list and never changes its input. The verifier checks container kind, index type and element type. The evaluator and the VM bounds-check the index.
- Interpreter: index assignment checks bounds (negative and too large) and, when the variable has a declared type, the element type.
- Known difference: undeclared lists in the interpreter are dynamic, so `xs[0] = "a"` is allowed there. Lowering rejects it.
- Tests: 168 → 174 (+ one test file, test_list_mutation). A mutant that updates the list in place is caught by the aliasing test.
- Still missing: top-level code in lowered programs. The default engine is still the AST interpreter.

## 0.9.0 — Filesystem builtins in lowered programs
- Lowered: `dosya_oku`/`read_text`, `dosya_yaz`/`write_text`, `dizin_listele`/`list_directory` (0 or 1 argument). They lower to the system calls `fs.read`, `fs.write`, `fs.list`.
- System calls now carry a result type and an argument arity table (`SyscallSpec`). The verifier checks both.
- New `ir/host.py`: one place where system calls touch the outside world. It checks the grant first, then uses the same `SandboxFileSystem` adapter as the interpreter, so path, symlink, size and UTF-8 rules are identical. The evaluator and the VM both use it.
- Evaluator and VM take `sandbox=` (the root directory). File calls without a root trap.
- Bug fix: reading a missing file raised a raw `FileNotFoundError` (the adapter called `resolve(strict=True)` before its own check). It now raises the adapter's "bulunamadı" error in every engine.
- `IRRuntimeError` moved to `ir/core.py` so host and evaluator share it.
- Tests: 156 → 168. A host-check mutant is caught.
- Still missing: list mutation, top-level code in lowered programs. The default engine is still the AST interpreter.

## 0.8.0 — Conversion builtins in lowered programs
- Lowered: `metin_yap`/`to_string` (any scalar or list to text), `tam_sayı`/`to_int` (text, bool, int, float to int), `ondalık_sayı`/`to_float` (text, bool, int, float to float).
- New IR opcodes `to_text`, `to_int`, `to_float`. The evaluator and the VM share one `convert` function that mirrors the interpreter's builtins. Numeric text is bounded to 128 characters; non-finite results and 64-bit overflow trap.
- `tür`/`type_of` folds to a constant at lowering time, because the type is static. The argument is still evaluated, so calls inside it still run.
- Builtins win over user functions with the same name, as in the interpreter (unchanged rule).
- Tests: 149 → 156. A mutant that drops the numeric text length bound is caught.
- Still missing: list mutation, `dosya_*` builtins (need the filesystem capabilities in the IR), top-level code in lowered programs. The default engine is still the AST interpreter.

## 0.7.0 — List types in signatures and declarations
- Type syntax `liste[tam]`, `liste[ondalık]`, `liste[mantıksal]`, `liste[metin]` (English `list[int]`, `list[text]` also work) for parameters, return types and `let` declarations. Nested lists are not supported.
- Lowered functions can take and return lists. The IR checks element types at call sites and at run time (evaluator and VM).
- Interpreter: list-typed parameters, return values and declarations check every element. Bare `liste` still means "any list" in the interpreter; the lowering needs `liste[...]`.
- Tests: 138 → 149. A mutant that skips the list-argument element check is caught.
- Still missing: list mutation, builtins other than `uzunluk`/`len`, top-level code in lowered programs. The default engine is still the AST interpreter.

## 0.6.0 — Lists and length in lowered programs
- New IR type: `ARRAY` with a scalar element type (`CANType.element`). Serialized as an optional `element` field.
- New IR opcodes: `list_make` (list literal), `list_get` (indexing, bounds-checked at run time), `len` (length of a list or text). The verifier checks element types, index types and container kinds.
- Lowering: list literals, `xs[i]`, `uzunluk(x)` and `len(x)` (builtins win over user functions, as in the interpreter). Lists print through `console.print`.
- Interpreter: negative list indexes are now rejected. Before, Python wraparound made `xs[-1]` return the last element. IR and VM reject negative indexes too.
- Limits: list parameters and return values are not supported (no type syntax for them yet). Empty list literals are rejected (no element type to infer). Lists are not mutable from the lowered subset.
- Tests: 124 → 138. A VM mutant without the bounds check is caught.
- Still missing from the lowered subset: list parameters and returns, builtins other than `uzunluk`/`len`, top-level code. The default engine is still the AST interpreter.

## 0.5.0 — Text in lowered programs
- Text (`metin`/`text`) lowers: string literals, `+` concatenation, `==`, `!=`, and ordering (`<`, `<=`, `>`, `>=`). Text parameters and return values are supported.
- Printing text lowers to `console.print`. Output matches the interpreter.
- The verifier allows `add` on text only. Other arithmetic on text is rejected. Text values in calls are checked by the evaluator and the VM.
- Concatenation is bounded (1,000,000 characters) in the evaluator and the VM.
- Tests: 115 → 124. Two earlier rejection tests were updated: text is now supported, and lists are the new unsupported example.
- Still missing from the lowered subset: lists, builtins (`uzunluk`, `metin_yap`, ...), top-level code. The default engine is still the AST interpreter.

## 0.4.0 — System calls and printing from lowered programs
- New IR opcode `syscall`. Each system call names the capability it needs (`can/ir/syscalls.py`). The verifier requires the module to declare that capability.
- `console.write` capability added to CAN Shield. The runtime needs a separate grant to run a call. A declaration alone never authorizes anything.
- `yazdır`/`print` of int, float or bool now lowers to `console.print`. Lowered modules declare `console.write` automatically.
- `ve`/`veya` whose right side calls a function now short-circuit with control flow, like the interpreter. Expressions without calls stay eager.
- IR evaluator and VM accept `granted` and `output` arguments. Without a grant, a print traps.
- Tests: 107 → 115. A mutant with short-circuit disabled fails the and/or tests.
- Known gap: the default engine is still the AST interpreter. Lowered programs can now print, but only the subset above lowers.

## 0.3.0 — Bytecode and stack VM for lowered CAN
- New `can/bytecode.py`: compiles verified CAN IR to stack bytecode and runs it in a VM. Same overflow, division and budget rules as the IR evaluator (shared code).
- Phi nodes become moves on edges. Moves are staged on the operand stack, so phis that swap values stay correct. Conditional branches whose targets need phi moves use edge stubs.
- `disassemble()` prints the bytecode for debugging.
- Tests: the VM matches the IR evaluator and the interpreter on all 10 lowering programs, and on a swap-phi program. The swap test was checked against a mutant with naive sequential moves: the mutant fails, the real VM passes.
- Limits: the VM runs only the lowered subset. The interpreter is still the default engine. There is no binary bytecode format yet.
- Tests: 99 → 107.

## 0.2.0 — AST → CAN IR lowering with type checking
- New `can/lower.py`: lowers typed `fn` definitions to CAN IR. It type-checks while lowering. There is no separate AST type-checker pass yet.
- Typed function signatures: `fn name(a: tam, b: float): bool`. Parameter types are required for IR. The interpreter now also checks parameter and return types at call time.
- Lowering covers let/assign, if/else, while, return, calls, + - * / % comparisons, and/or/not, with variables in SSA form. Branch joins and loop headers use `phi`.
- CAN IR 1 gained `phi` and a `TypeOperand`. The verifier checks phi placement, that incoming blocks equal the predecessors exactly, and the incoming types. Phi incoming values are checked against the whole function, so loop back edges pass.
- New `can/ir/eval.py`: a reference evaluator for IR. It traps on 64-bit overflow, division by zero, and step or depth budgets.
- Tests check that IR results match the tree interpreter for 10 programs (loops, nested loops, recursion, floats, bools, negative modulo, void calls).
- Bug fix (since 0.3): `if` without `else` was a syntax error ("'son' bekleniyordu"). The parser consumed `end` twice.
- Version bumped to 0.2.0. The project was renamed to CAN in 0.1.0.
- Tests: 72 → 99.

## 0.1.0 — CAN (renamed from OMNIX 0.4.0)
- Renamed OMNIX → CAN: package `can`, CLI `can`, extension `.can`, manifest `can.permissions.json` (format `can-capabilities-v1`), sandbox `.can_sandbox`, Studio, docs, tests, examples.
- Kept: bilingual interpreter, typed variables, lists, functions, if/while, CAN Shield limits, capability-gated filesystem API, Studio permission dialog.
- CAN IR 1 model, verifier and JSON serializer with schema checks.
- `can migrate <old> <new>`: non-destructive OMNIX → CAN project copy.
- Runtime: capability errors report the permission message (previously wrapped as a "conversion error").
- Manifest loader accepts the legacy `omnix-capabilities-v1` id only for migration. It still grants nothing.
- Removed `load`/`store` from the IR opcode set until a pointer type model exists.

## 0.4.0 — OMNIX (historical)
- Capability-gated, sandbox-rooted UTF-8 text-file API. Added `filesystem.list`, bounded file I/O, path and symlink checks, explicit CLI grants, Studio permission dialog.

## 0.3.0 — OMNIX Shield foundation (historical)
- Default-deny capability model, manifest validation, resource limits, security architecture document.
