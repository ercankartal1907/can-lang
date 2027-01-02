"""Canva baglantisi (canva.dev Connect API): OAuth (kod + PKCE, yerel donus adresi) ve .pptx aktarma. CANLI DENENMEDI.
Canva kullanicinin KENDI gelistirici uygulamasini ister (README 'Canva kurulum adimlari'). client_id/client_secret ve tokenlar yalniz
kullanicinin yapilandirma klasorundeki 0600 dosyada durur. Token alma adresi sabit (api.canva.com); donus adresi yalniz 127.0.0.1."""
import base64, hashlib, http.server, json, secrets, threading, time, urllib.parse, urllib.request

from . import baglanti

YETKI_URL = "https://www.canva.com/api/oauth/authorize"
TOKEN_URL = "https://api.canva.com/rest/v1/oauth/token"
KAPSAM = "design:content:write"
PORT = 53682
DONUS_ADRESI = f"http://127.0.0.1:{PORT}/oauth/redirect"


class CanvaHatasi(Exception):
    pass


def pkce_uret():
    """(kod_dogrulayici, kod_meydan_okumasi): RFC 7636 S256."""
    d = secrets.token_urlsafe(64)[:96]
    c = base64.urlsafe_b64encode(hashlib.sha256(d.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    return d, c


def yetki_adresi(client_id, yonlendirme, meydan_okuma, durum):
    q = {"code_challenge": meydan_okuma, "code_challenge_method": "s256", "scope": KAPSAM, "response_type": "code",
         "client_id": client_id, "state": durum, "redirect_uri": yonlendirme}
    return YETKI_URL + "?" + urllib.parse.urlencode(q)


def kod_bekle(durum, sure_sn=180, port=PORT):
    """127.0.0.1'de tek seferlik dinler; tarayici donunce yetki kodunu dondurur. state tutmazsa ya da sure dolarsa CanvaHatasi."""
    sonuc = {}

    class Isleyici(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            q = urllib.parse.parse_qs(u.query)
            if u.path != "/oauth/redirect":
                self.send_response(404); self.end_headers(); return
            if q.get("state", [""])[0] == durum and "code" in q:
                sonuc["kod"] = q["code"][0]; govde = "Canva bağlantısı tamamlandı. Bu sekmeyi kapatabilirsin."
                self.send_response(200)
            else:
                sonuc["hata"] = q.get("error", ["geçersiz dönüş"])[0]; govde = "Canva bağlantısı tamamlanamadı."
                self.send_response(400)
            self.send_header("Content-Type", "text/plain; charset=utf-8"); self.end_headers(); self.wfile.write(govde.encode("utf-8"))

        def log_message(self, *a):
            pass

    sunucu = http.server.HTTPServer(("127.0.0.1", port), Isleyici)
    sunucu.timeout = 1
    bitis = time.time() + sure_sn
    try:
        while not sonuc and time.time() < bitis:
            sunucu.handle_request()
    finally:
        sunucu.server_close()
    if "kod" in sonuc:
        return sonuc["kod"]
    raise CanvaHatasi("Canva girişi tamamlanmadı: " + sonuc.get("hata", "süre doldu"))


def _token_iste(govde, getir=None):
    ek = baglanti.ek_oku("canva")
    kimlik = base64.b64encode(f"{ek['client_id']}:{ek['client_secret']}".encode("utf-8")).decode("ascii")
    r = urllib.request.Request(TOKEN_URL, data=urllib.parse.urlencode(govde).encode("ascii"), method="POST",
                               headers={"Authorization": "Basic " + kimlik, "Content-Type": "application/x-www-form-urlencoded"})
    getir = getir or (lambda r: urllib.request.urlopen(r, timeout=30))
    try:
        with getir(r) as y:
            veri = json.loads(y.read().decode("utf-8"))
    except Exception as e:
        raise CanvaHatasi("Canva token isteği başarısız: " + (str(e) or e.__class__.__name__)) from e
    if "access_token" not in veri:
        raise CanvaHatasi("Canva erişim anahtarı vermedi.")
    baglanti.ek_yaz("canva", {"refresh_token": veri.get("refresh_token", ek.get("refresh_token", "")), "bitis": time.time() + int(veri.get("expires_in", 3600))},
                    anahtar=veri["access_token"])


def giris_ac(client_id, client_secret):
    """Baglantiyi kurar (henuz giris yapilmamis). Sonra giris_yap()."""
    if not (client_id or "").strip() or not (client_secret or "").strip():
        raise ValueError("Canva uygulamasının kimliği (client id) ve gizli anahtarı (client secret) gerekli.")
    baglanti.ac("canva", "", ["aktar"], ek={"client_id": client_id.strip(), "client_secret": client_secret.strip()})


def giris_yap(tarayici_ac, getir=None, sure_sn=180, port=PORT):
    """Tarayicida Canva girisini acar (tarayici_ac(url)), kodu bekler, token alir. Yalniz kullanici dugmeye bastiginda cagrilir."""
    ek = baglanti.ek_oku("canva")
    if not ek.get("client_id"):
        raise CanvaHatasi("Önce Canva uygulama bilgilerini gir.")
    dogrulayici, meydan = pkce_uret(); durum = secrets.token_urlsafe(16)
    sonuc = {}
    hata = []
    def dinle():
        try:
            sonuc["kod"] = kod_bekle(durum, sure_sn, port)
        except CanvaHatasi as e:
            hata.append(e)
    t = threading.Thread(target=dinle, daemon=True); t.start()
    tarayici_ac(yetki_adresi(ek["client_id"], f"http://127.0.0.1:{port}/oauth/redirect", meydan, durum))
    t.join(sure_sn + 5)
    if hata:
        raise hata[0]
    if "kod" not in sonuc:
        raise CanvaHatasi("Canva girişi tamamlanmadı: süre doldu")
    _token_iste({"grant_type": "authorization_code", "code": sonuc["kod"], "code_verifier": dogrulayici,
                 "redirect_uri": f"http://127.0.0.1:{port}/oauth/redirect"}, getir)


def yenile(getir=None):
    ek = baglanti.ek_oku("canva")
    if not ek.get("refresh_token"):
        raise CanvaHatasi("Yenileme anahtarı yok; Canva girişini yeniden yap.")
    _token_iste({"grant_type": "refresh_token", "refresh_token": ek["refresh_token"]}, getir)


def pptx_aktar(dosya, baslik, onay, getir=None, token_getir=None):
    """Sunumu Canva'ya yeni tasarim olarak yukler (import job baslatir). Onay yoksa None; yoksa is yaniti (dict).
    Token suresi dolmak uzereyse once yenilenir."""
    ek = baglanti.ek_oku("canva")
    if ek.get("refresh_token") and ek.get("bitis", 0) < time.time() + 60:
        yenile(token_getir)
    with open(dosya, "rb") as f:
        veri = f.read()
    meta = json.dumps({"title_base64": base64.b64encode(baslik.encode("utf-8")).decode("ascii")})
    sonuc = baglanti.istek("canva", "aktar", "POST", "/imports", onay, bayt=veri, getir=getir,
                           basliklar={"Content-Type": "application/octet-stream", "Import-Metadata": meta})
    if sonuc is None:
        return None
    kod, govde = sonuc
    if kod >= 400:
        raise baglanti.BaglantiHatasi(f"Canva hata verdi (kod {kod}).")
    return json.loads(govde.decode("utf-8") or "{}")
