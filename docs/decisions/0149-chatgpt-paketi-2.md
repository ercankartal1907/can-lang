# 0149 — ChatGPT'nin yazdığı ikinci paket

Status: accepted

Paket: 6 kütüphane (isaretleme, kombinatorik, grafik, tahta, kelime_oyunu, mors), 7 oyun (dort_tas, sudoku, ucan_kus, sokoban, kule, yaris, adam_asmaca), 1 program (grafik_ciz). Teslim denetleyicisinden geçti, değiştirilmeden alındı.

Kurallar: isaretleme küçük bir Markdown alt kümesidir, HTML özel karakterlerini kaçırır, yalnızca http/https bağlantısı kurar. Permütasyon n ≤ 20, kombinasyon n ≤ 66, alt küme en çok 12 farklı karakter. Grafik 360×240 tuvalde 1-8 değer çizer.

Test: `tests/test_chatgpt.py` ve `tests/chatgpt/` (VM ve yorumlayıcıda aynı sonuç, pencerelerde senaryo ve rastgele olay). Tk penceresi bu ortamda açılamadı.
