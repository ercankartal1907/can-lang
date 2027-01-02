# 0131 — Studio veri güvenliği, kurtarma, ikili arama (2.18.6)

Status: accepted (2.18.6)

Kaynak: çino'nun paylaştığı harici inceleme (CAN OS 3.6.0). İncelemedeki `studio.patch` ve `sayi.can` yalnızca başlangıç fikri olarak okundu; kod yeniden yazıldı ve testlendi.
- **Hata** (gerçek, kodda doğrulandı): `open()` önce `self.path`'i atayıp editörü siliyor, sonra dosyayı okuyordu; okuma hatasında boş editör + eski dosya yoluyla Ctrl+S dosyayı boşaltabilirdi. Ayrıca Yeni/Aç/Örnek/Kapat kaydedilmemiş metni sormadan siliyor, `save()` dosyayı yerinde yazıyordu.
- **Çözüm**: mantık `can/belge.py`'de (Tk'siz, testli): `Belge.ac` okuma başarılıysa durum değiştirir; `kaydet` geçici dosya + fsync + `os.replace`, kip bitleri korunur, diskte değişiklik/silinme `DiskteDegisti` ile sorulur (özet karşılaştırması), "farklı kaydet" var olan dosyanın üstüne sormadan yazmaz. Studio'da Türkçe üç yollu soru (Kaydet/Kaydetme/Vazgeç) ve iki yollu soru (varsayılan odak güvenli düğmede).
- **Kurtarma**: 30 sn'de bir, yalnızca değiştiyse ve içerik öncekinden farklıysa tek küçük JSON (0600, klasör 0700, ≤2 MB); her süreç kendi `kurtarma-<pid>.json` dosyasını yazar; açılışta sahibi çalışmayan dosyalar teklif edilir. Kurtarma hataları Studio'yu asla durdurmaz. Maliyet: değişmeyen metinde diske yazım yok; ek bellek ihmal edilebilir (bir metin kopyası).
- **Ctrl+G / F6**: `satir_numarasi` (üst sınır son satıra kıskaç).
- **std/sayi.can**: `alt_sinir` (ikili arama, ilk uygun yer), `ikili_ara` (ilk eşleşme ya da -1), `sirali_icinde_mi`; Python `bisect` ile 25 rastgele listede karşılaştırıldı, iki motorda aynı.
- Denenmedi: gerçek Tk penceresi (sandbox'ta tkinter yok); sahte tkinter + mantık testleri var. Harici incelemenin diğer maddeleri (Flatpak, Steam, model portu, yükseltici) CAN dili/Studio kapsamı dışında, ISO ekibine aittir.
