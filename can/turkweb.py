"""Türkçe web uygulamaları (karar 0136): standart kütüphane http.server üzerine ince Türkçe katman, ek paket gerekmez.

    şuradan can.turkweb içe_aktar Uygulama
    uygulama = Uygulama("Merhaba")
    @uygulama.sayfa("/")
    fonksiyon ana(istek):
        döndür "<başlık1>Merhaba</başlık1>"       # Türkçe HTML otomatik HTML'e çevrilir
    uygulama.çalıştır(8000)

İstek: `istek.yol`, `istek.parametre("ad")` (adres ?ad=...), `istek.form("ad")` (POST gövdesi) — ikisi de HTML-güvenli (kaçışlı) döner; ham değer: `ham_parametre`/`ham_form`, `istek.yöntem`.
Yanıt: metin (HTML), `(metin, durum_kodu)`, ya da `Json({...})`. Yalnızca 127.0.0.1'de dinler (başka bilgisayarlar erişemez)
`dışarıya_aç=True` verilmedikçe. Korumalı alan değildir: işleyici kodu normal Python'dur."""
from __future__ import annotations

import html
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .turkjs import html_cevir


class Json:
    def __init__(self, veri):
        self.veri = veri


class İstek:
    def __init__(self, yöntem, yol, sorgu, gövde):
        self.yöntem, self.yol, self._sorgu, self._gövde = yöntem, yol, sorgu, gövde

    # Güvenlik: kullanıcıdan gelen değerler HTML'e girince kod çalıştırabilir (XSS). Bu yüzden parametre()/form() değeri
    # varsayılan olarak html.escape'ten geçer; ham değer yalnızca ham_parametre()/ham_form() ile (HTML'e koyma!) alınır.
    def parametre(self, ad, varsayılan=""):
        return html.escape(self.ham_parametre(ad, varsayılan))

    def form(self, ad, varsayılan=""):
        return html.escape(self.ham_form(ad, varsayılan))

    def ham_parametre(self, ad, varsayılan=""):
        return self._sorgu.get(ad, [varsayılan])[0]

    def ham_form(self, ad, varsayılan=""):
        return self._gövde.get(ad, [varsayılan])[0]


class Uygulama:
    def __init__(self, ad="CAN uygulaması", türkçe_html=True):
        self.ad, self.türkçe_html, self._yollar = ad, türkçe_html, {}
        self._sunucu = None

    def sayfa(self, yol, yöntemler=("GET", "POST")):
        """Dekoratör: işlevi bir adrese bağlar."""
        def bağla(işlev):
            for y in yöntemler:
                self._yollar[(y, yol)] = işlev
            return işlev
        return bağla

    def yanıt_ver(self, yöntem, yol, sorgu=None, gövde=None):
        """(durum, içerik_türü, bayt) döner; sunucu olmadan da denenebilir."""
        işlev = self._yollar.get((yöntem, yol))
        if işlev is None:
            return 404, "text/html; charset=utf-8", "<p>Sayfa bulunamadı</p>".encode()
        try:
            sonuç = işlev(İstek(yöntem, yol, sorgu or {}, gövde or {}))
        except Exception as exc:  # noqa: BLE001 - kullanıcı hatası sunucuyu düşürmesin
            return 500, "text/html; charset=utf-8", f"<p>HATA: {type(exc).__name__}: {exc}</p>".encode()
        durum = 200
        if isinstance(sonuç, tuple):
            sonuç, durum = sonuç
        if isinstance(sonuç, Json):
            return durum, "application/json; charset=utf-8", json.dumps(sonuç.veri, ensure_ascii=False).encode()
        metin = str(sonuç)
        if self.türkçe_html:
            metin = html_cevir(metin)
        return durum, "text/html; charset=utf-8", metin.encode()

    def sunucu_yap(self, port=8000, dışarıya_aç=False):
        uyg = self

        class İşleyici(BaseHTTPRequestHandler):
            def _ver(self, yöntem):
                u = urlparse(self.path)
                uzun = int(self.headers.get("Content-Length") or 0)
                gövde = parse_qs(self.rfile.read(min(uzun, 1_000_000)).decode("utf-8", "replace")) if uzun else {}
                durum, tür, veri = uyg.yanıt_ver(yöntem, u.path, parse_qs(u.query), gövde)
                self.send_response(durum)
                self.send_header("Content-Type", tür)
                self.send_header("Content-Length", str(len(veri)))
                self.end_headers()
                self.wfile.write(veri)

            def do_GET(self):
                self._ver("GET")

            def do_POST(self):
                self._ver("POST")

            def log_message(self, *a):
                pass

        return ThreadingHTTPServer(("0.0.0.0" if dışarıya_aç else "127.0.0.1", port), İşleyici)

    def çalıştır(self, port=8000, dışarıya_aç=False):
        self._sunucu = self.sunucu_yap(port, dışarıya_aç)
        print(f"{self.ad}: http://127.0.0.1:{self._sunucu.server_address[1]}  (durdurmak için Ctrl+C)", flush=True)
        try:
            self._sunucu.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            self._sunucu.server_close()

    def arka_planda_başlat(self, port=0):
        """Testler ve gömülü kullanım için: sunucuyu iş parçacığında başlatır, portu döner."""
        self._sunucu = self.sunucu_yap(port)
        threading.Thread(target=self._sunucu.serve_forever, daemon=True).start()
        return self._sunucu.server_address[1]

    def durdur(self):
        if self._sunucu:
            self._sunucu.shutdown()
            self._sunucu.server_close()
