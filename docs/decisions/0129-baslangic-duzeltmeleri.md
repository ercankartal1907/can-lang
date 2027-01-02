# 0129 — Studio başlangıcı, hazır örnekler, paket düzeni (2.18.3)

Status: accepted (2.18.3)

- **Paket**: `sablon.py` ve `test_sablon.py` 2.18.0'dan beri zip'in köküne düşmüştü; `can yeni` "No module named can.sablon" ile çöküyordu. `can/` ve `tests/` içine taşındı; `tests/test_baslangic.py` kökte `.py` kalmadığını ve `can yeni`nin açılmış ağaçtan çalıştığını denetler.
- **Studio**: açılış örneği artık geçerli ve etkileşimli (`istem`); eski örnek "0.23.0" yazıyordu ve satırlar boşlukla başlıyordu. Çıktı alanına yazmak (`console.write`) artık her zaman açık: önceden izin verilmeden `yazdır` bile reddediliyordu (Studio başlangıç örneği çalışmıyordu). Dosya/ağ izinleri değişmedi, "İzinler" düğmesiyle verilir.
- **Girdi**: `istem`/`satır_oku` Studio'da bir girdi kutusu açar (`run_source(reader=, prompt_sink=)`); kutu açılabilmesi için `console.read` yalnızca bir okuyucu verilince eklenir. İptal edilirse program "Girdi iptal edildi." ile durur. Girdi cevabı çıktıda gösterilir.
- **Örnekler**: `can/ornekler/` içinde 8 sıralı başlangıç programı (merhaba, isim sor, toplama, döngü, yaş kontrol, fonksiyon, liste, tahmin oyunu); Studio'da "Örnekler" menüsü. Örnek açılınca kayıtlı dosyanın üstüne yazmamak için dosya yolu boşaltılır. Ad güvenliği: yalnızca bu klasördeki `.can` dosyaları okunur.
Tk penceresi denenemedi (sandbox'ta tkinter yok); mantık `studio_core` içinde testli.
