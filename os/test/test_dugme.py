#!/usr/bin/env python3
"""Düğmelerim: kayıt ve iş mantığı. python3 -B test/test_dugme.py  (gerçek komut çalıştırmaz)"""
import os, sys, tempfile
E = tempfile.mkdtemp(); os.environ.update(HOME=E, XDG_DATA_HOME=E + "/veri"); os.makedirs(E + "/Desktop")
K = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/overlay/opt/"
sys.path[:0] = [K + "canos-dugme", K + "can-asistan"]
import isler as I
I.masaustu = lambda: E + "/Desktop"
d = {"kimlik": "d1", "ad": "Film\ngecesi \\n", "simge": "folder", "isler": [{"is": "bitir", "deger": "kapat"}, {"is": "ses", "deger": "40"}]}
assert I.oku() == []
I.kaydet(d); assert I.oku() == [d] and I.masaustunde(d) and os.access(f"{E}/Desktop/canos-dugme-d1.desktop", os.X_OK)
m = open(f"{I.UYG}/canos-dugme-d1.desktop").read(); assert "Name=Film gecesi \\\\n\nExec=canos-dugme-calistir d1\n" in m
I.kaydet({**d, "ad": "Yeni"}, False); assert len(I.oku()) == 1 and I.oku()[0]["ad"] == "Yeni" and not I.masaustunde(d)
I.sil(d); assert I.oku() == [] and not os.listdir(I.UYG)
open(I.DOSYA, "w").write("{bozuk"); assert I.oku() == [] and os.path.exists(I.DOSYA + ".bozuk")
for a, b in {"youtube.com": "https://youtube.com", "http://a.b/c?d=1": "http://a.b/c?d=1", "localhost:8080": "https://localhost:8080", "": None, "a b.com": None, "javascript:alert(1)": None, "file:///etc": None, "--help": "https://--help"}.items(): assert I.adres(a) == b, (a, I.adres(a))
S = []; I.IS = {k: (*v[:6], lambda x, k=k: S.append((k, x)) or "", v[7]) for k, v in I.IS.items()}
assert I.calistir(d) == [] and S == [("ses", "40"), ("bitir", "kapat")]; assert "kapanacak" in I.soru(d) and not I.soru({"isler": [{"is": "ses"}]})
assert I.calistir({"isler": [{"is": "yok"}]}) == ["bilinmeyen iş"]; assert I.uygulama("canos-dugme-d1.desktop") and I.yuzde("x") == 50 and I.yuzde("900") == 100
print("test_dugme: tamam")
