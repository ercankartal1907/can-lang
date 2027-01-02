"""CAN'a Öğret: kullanıcının öğrettiği bilgiyi yerelde saklar, internet yokken kuyrukta tutar, bağlanınca ana beyne yollar,
ana beyinden onaylanmış bilgileri alır. Arka planda çalışan süreç YOK: eşitleme açılışta, kayıttan sonra ve düğmeyle yapılır.
Paylaşım yalnız kullanıcı kutuyu işaretlerse olur; gönderilen metin kişisel veri temizliğinden geçer."""
import hashlib, json, os, re, time, uuid
import urllib.error, urllib.request

DIZIN = os.path.expanduser("~/.local/share/can-asistan/ogret")
AYAR = "/etc/can-asistan/ogret.json"
TURLER = ("soru_cevap", "duzeltme", "kod")
SORU_MAX, CEVAP_MAX = 500, 3000
TOPLU = 20
YENIDEN_DK = 15

_GIZLE = [  # (ad, desen, yerine)
    ("e-posta", re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+"), "<e-posta>"),
    ("IBAN", re.compile(r"\bTR\d{2}(?:\s?\d{4}){5}\s?\d{2}\b", re.I), "<iban>"),
    ("T.C. kimlik no", re.compile(r"(?<!\d)\d{11}(?!\d)"), "<no>"),
    ("telefon", re.compile(r"(?<!\d)(?:\+90|0)?\s?5\d{2}[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}(?!\d)"), "<telefon>"),
    ("anahtar/parola", re.compile(r"\b(?:sk-[\w-]{16,}|gh[pousr]_\w{20,}|AKIA[0-9A-Z]{12,}|[A-Za-z0-9+/_-]{40,})\b"), "<anahtar>"),
    ("klasör yolu", re.compile(r"(?:/home/[^/\s]+|/Users/[^/\s]+|[A-Za-z]:\\Users\\[^\\\s]+)"), "<ev>"),
    ("IP adresi", re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])"), "<ip>"),
]


def gizle(metin):
    """-> (temizlenmis metin, bulunan kişisel veri türleri)"""
    bulunan = []
    for ad, d, y in _GIZLE:
        metin, n = d.subn(y, metin)
        if n: bulunan.append(ad)
    return metin, bulunan


def kucuk(s): return s.replace("İ", "i").replace("I", "ı").lower()


def kokler(s):
    return {w[:5] for w in re.findall(r"\w+", kucuk(s)) if len(w) >= 3}


def ayar():
    try: return json.load(open(AYAR))
    except Exception: return {}


class Depo:
    def __init__(self, dizin=DIZIN):
        self.d = dizin; os.makedirs(dizin, mode=0o700, exist_ok=True)
        self.bilgi, self.ana = self._oku("bilgi.jsonl"), self._oku("ana.jsonl")
        try: self.durum = json.load(open(os.path.join(dizin, "durum.json")))
        except Exception: self.durum = {}

    def _oku(self, ad):
        out = []
        try:
            for s in open(os.path.join(self.d, ad), encoding="utf-8"):
                try: out.append(json.loads(s))
                except ValueError: pass
        except OSError: pass
        return out

    def _yaz(self, ad, satirlar):
        yol = os.path.join(self.d, ad); gecici = yol + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            for s in satirlar: f.write(json.dumps(s, ensure_ascii=False) + "\n")
        os.replace(gecici, yol)

    def _durum_yaz(self):
        yol = os.path.join(self.d, "durum.json")
        json.dump(self.durum, open(yol + ".tmp", "w")); os.replace(yol + ".tmp", yol)

    def ekle(self, tur, soru, cevap, paylas=False, dogrula=None):
        """Yerel öğrenme. Hata varsa ValueError (kullanıcıya gösterilecek metin). dogrula(kod)->None|hata (CAN kodu için)."""
        soru, cevap = soru.strip(), cevap.strip()
        if tur not in TURLER: raise ValueError("Bilinmeyen tür.")
        if not soru or not cevap: raise ValueError("Soru ve cevap boş olamaz.")
        if len(soru) > SORU_MAX or len(cevap) > CEVAP_MAX: raise ValueError(f"Çok uzun (soru en çok {SORU_MAX}, cevap {CEVAP_MAX} karakter).")
        if tur == "kod" and dogrula:
            h = dogrula(cevap)
            if h: raise ValueError("CAN kodu denetimden geçmedi: " + str(h))
        for e in self.bilgi:
            if e["soru"] == soru and e["cevap"] == cevap: return e
        e = {"id": uuid.uuid4().hex, "tur": tur, "soru": soru, "cevap": cevap, "zaman": int(time.time()),
             "paylas": bool(paylas), "gonderildi": False}
        self.bilgi.append(e); self._yaz("bilgi.jsonl", self.bilgi); return e

    def sil(self, id_):
        self.bilgi = [e for e in self.bilgi if e["id"] != id_]; self._yaz("bilgi.jsonl", self.bilgi)

    def kuyruk(self): return [e for e in self.bilgi if e["paylas"] and not e["gonderildi"]]

    def onizleme(self, e):
        """Gönderilecek hâl: (soru, cevap, bulunan kişisel veri türleri)"""
        s, b1 = gizle(e["soru"]); c, b2 = gizle(e["cevap"])
        return s, c, sorted(set(b1 + b2))

    def bul(self, soru, en_cok=2):
        """Soruya uyan öğretilmiş bilgiler (önce kullanıcının kendi öğrettikleri). Basit kök örtüşmesi, hafif."""
        q = kokler(soru)
        if not q: return []
        aday = []
        for sira, e in enumerate(self.bilgi + self.ana):
            k = kokler(e["soru"])
            if not k: continue
            ortak = len(q & k)
            puan = ortak / len(k)
            if puan >= 0.6 and (ortak >= 2 or len(k) == 1): aday.append((puan, -sira, e))
        aday.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return [e for _, _, e in aday[:en_cok]]

    def baglam(self, soru):
        """Modele o tur eklenecek kısa not ('' ise bir şey eklenmez)."""
        b = self.bul(soru)
        if not b: return ""
        return "Kullanıcının öğrettiği bilgiler (doğruysa kullan):\n" + "\n".join(f"- S: {e['soru']}\n  C: {e['cevap']}"[:900] for e in b)

    def esitle_gerekli(self, simdi=None):
        simdi = simdi or time.time()
        if not ayar().get("sunucu"): return False
        son = self.durum.get("son_deneme", 0)
        if self.kuyruk(): return simdi - son > YENIDEN_DK * 60
        return simdi - self.durum.get("son_esitleme", 0) > 24 * 3600 and simdi - son > YENIDEN_DK * 60

    def esitle(self, sunucu=None, http=None):
        """Kuyruğu gönderir, onaylanmış yeni bilgileri alır. -> (gönderilen, alınan). İnternet/sunucu yoksa ConnectionError."""
        a = ayar(); anahtar = a.get("anahtar", "")      # anahtar = Supabase'in HERKESE AÇIK (anon/publishable) anahtarı; sır değil
        sunucu = (sunucu or a.get("sunucu") or "").rstrip("/")
        if not sunucu: raise ConnectionError("Ana beyin adresi ayarlanmamış.")
        if not (sunucu.startswith("https://") or sunucu.startswith("http://127.0.0.1")): raise ConnectionError("Yalnız https adresi kullanılır.")
        http = http or _http
        self.durum["son_deneme"] = time.time(); self._durum_yaz()
        gonderilen = 0
        try:
            while True:
                bekle = self.kuyruk()[:TOPLU]
                if not bekle: break
                yuk = []
                for e in bekle:
                    s, c, _ = self.onizleme(e); yuk.append({"id": e["id"], "tur": e["tur"], "soru": s, "cevap": c})
                if anahtar:
                    for y in yuk:      # tek tek: aynı bilgi başkasından geldiyse (409) sorun değil, gönderilmiş say
                        try: http("POST", sunucu + "/rest/v1/can_ogret", y, anahtar)
                        except urllib.error.HTTPError as e:
                            if e.code != 409: raise
                else: http("POST", sunucu + "/ogret", {"girdiler": yuk})
                for e in bekle: e["gonderildi"] = True
                self._yaz("bilgi.jsonl", self.bilgi); gonderilen += len(bekle)
            alinan = 0
            while True:
                if anahtar:
                    yeni = http("GET", sunucu + f"/rest/v1/can_ogret?select=seq,id,tur,soru,cevap&seq=gt.{self.durum.get('after', 0)}&order=seq&limit=200", None, anahtar)
                    r = {"girdiler": yeni, "son": yeni[-1]["seq"] if yeni else self.durum.get("after", 0)}
                else:
                    r = http("GET", sunucu + f"/bilgi?after={self.durum.get('after', 0)}", None)
                    yeni = r.get("girdiler", [])
                if not yeni: break
                var = {e["id"] for e in self.ana}
                for g in yeni:
                    if g.get("id") not in var and g.get("tur") in TURLER and len(g.get("soru", "")) <= SORU_MAX and len(g.get("cevap", "")) <= CEVAP_MAX:
                        self.ana.append({k: g[k] for k in ("id", "tur", "soru", "cevap")}); alinan += 1
                self.durum["after"] = r.get("son", self.durum.get("after", 0))
                self._yaz("ana.jsonl", self.ana); self._durum_yaz()
                if len(yeni) < 200: break
        except (OSError, ValueError) as e:
            raise ConnectionError(str(e))
        self.durum["son_esitleme"] = time.time(); self._durum_yaz()
        return gonderilen, alinan


def _http(yontem, url, govde, anahtar=""):
    veri = json.dumps(govde).encode() if govde is not None else None
    h = {"Content-Type": "application/json", "User-Agent": "can-asistan"}
    if anahtar: h.update({"apikey": anahtar, "Prefer": "return=minimal"})
    if anahtar.startswith("eyJ"): h["Authorization"] = "Bearer " + anahtar    # eski JWT anahtar; sb_publishable_ yalnız apikey ister
    r = urllib.request.Request(url, data=veri, method=yontem, headers=h)
    with urllib.request.urlopen(r, timeout=10) as a:
        return json.loads(a.read(2_000_000) or b"{}")
