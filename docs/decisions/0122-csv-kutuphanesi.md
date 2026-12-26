# 0122 — std/csv.can

Status: accepted (2.14.2)

`std/csv.can`: csv_satir, csv_satirlar, csv_alan, csv_alan_yaz, csv_satir_yaz, csv_sutun_topla. Yeni yerleşik yok; CAN ile yazılmış, std/metin.can'a dayanır. Tırnaklı alan, `""` kaçışı, `\r\n` ve ayraç seçimi desteklenir; çok satırlı tırnaklı alanlar desteklenmez (satırlar önce `\n` ile bölünür). Yalnızca metin çalışır: dosya okumak için `dosya_oku` kullanılır. Her iki motorda aynı sonuç.
