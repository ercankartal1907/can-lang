#!/usr/bin/env python3
"""Windows'tan gelene tanıdık adlar. Paketlerin çevirisine dokunmaz: LANGUAGE=tr@can:tr iken önce bu küçük dosyalara bakılır, yoksa asıl Türkçe çeviri okunur."""
import os, subprocess, sys
KUTU = "Geri Dönüşüm Kutusu"
A = {
 "thunar": {"Home": "Dosyalarım", "Computer": "Bu bilgisayar", "File System": "Yerel Disk", "Places": "Hızlı erişim", "Devices": "Sürücüler", "Browse Network": "Ağ", "Trash": KUTU, "T_rash": "_" + KUTU, "_Empty Trash": KUTU + "'nu _Boşalt", "Empty Trash": KUTU + "'nu Boşalt",
   "Mo_ve to Trash": "_Sil", "_Delete": "Kalıcı olarak _sil", "Recent": "Son kullanılanlar", "Cu_t": "K_es", "_Copy": "_Kopyala", "_Paste": "_Yapıştır", "Create _Folder...": "Yeni _klasör", "Create _Document": "Yeni _belge", "_Rename...": "Ye_niden adlandır", "_Properties...": "Ö_zellikler", "Open With": "Birlikte aç", "Ope_n With": "_Birlikte aç", "_Send To": "_Gönder",
   "Thunar": "Dosya Gezgini", "Thunar File Manager": "Dosya Gezgini", "Open Terminal Here": "Terminal'de aç", "Run in _terminal": "_Terminal'de çalıştır", "Arran_ge Items": "_Sırala"},
 "xfdesktop": {"Home": "Dosyalarım", "File System": "Yerel Disk", "Trash": "Geri Dönüşüm", "_Empty Trash": KUTU + "'nu _Boşalt", "Arrange Desktop _Icons": "Simgeleri _sırala", "Desktop _Settings...": "_Kişiselleştir", "Create _Launcher...": "Yeni _kısayol...", "Create _URL Link...": "Yeni _site kısayolu...", "Create _Folder...": "Yeni k_lasör...", "Create _Document": "Yeni _belge", "Properties": "Özellikler", "_Applications": "_Uygulamalar"},
 "xfce4-terminal": {"Terminal": "Terminal", "_Terminal": "_Terminal", "Xfce Terminal": "Terminal", "Terminal Emulator": "Terminal"},
 "mousepad": {"Mousepad": "Not Defteri"},
 "gvfs": {"Computer": "Bu bilgisayar", "File System": "Yerel Disk", "Trash": KUTU, "Recent": "Son kullanılanlar"},
 "xfwm4": {"Mi_nimize": "Simge durumuna _küçült", "Ma_ximize": "_Ekranı kapla", "Unma_ximize": "_Önceki boyut", "_Close": "Ka_pat"},
}
kok, cikis = sys.argv[1:3]; os.makedirs(cikis, exist_ok=True)
for ad, d in A.items():
    asil = subprocess.run(["msgunfmt", "--no-wrap", next(y for y in (f"{kok}/usr/share/{l}/tr/LC_MESSAGES/{ad}.mo" for l in ("locale", "locale-langpack")) if os.path.exists(y))], capture_output=True, text=True, check=True).stdout
    var = {k: v for k, v in d.items() if f'\nmsgid "{k}"\n' in asil or (ad == "xfwm4" and k in asil)}
    print(ad, "tutmayan:", [k for k in d if k not in var])
    po = 'msgid ""\nmsgstr "Content-Type: text/plain; charset=UTF-8\\nLanguage: tr\\nPlural-Forms: nplurals=2; plural=(n > 1);\\n"\n' + "".join(f'\nmsgid "{k}"\nmsgstr "{v}"\n' for k, v in var.items())
    subprocess.run(["msgfmt", "-o", f"{cikis}/{ad}.mo", "-"], input=po, text=True, check=True)
