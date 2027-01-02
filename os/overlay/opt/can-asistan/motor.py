"""CAN Asistan model sunucusu: gerektiginde acar, bosta kapatir (RAM ve VRAM'i serbest birakir)."""
import collections, concurrent.futures, json, os, socket, subprocess, threading, time, urllib.request

import donanim

DAR_S = 30   # bellek darken bosta bekleme suresi


def bos_port(tercih=8080):
    """8080: CAN'in std/yapay.can kutuphanesi yapay_yerel() ile bu adresi bekler. Doluysa bos bir port secilir."""
    for p in (tercih, 0):
        with socket.socket() as s:
            try: s.bind(("127.0.0.1", p)); return s.getsockname()[1]
            except OSError: continue
    return tercih


def saglik(port):
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2); return True
    except Exception:
        return False


def is_durumu(port):
    """(su an cevap uretiyor mu, son isin numarasi); sorulamazsa None. Modeli baska program da kullanabildigi icin gerekir."""
    try:
        s = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/slots", timeout=2))
        return any(x.get("is_processing") for x in s), [x.get("id_task") for x in s]
    except Exception:
        return None


# Ortak motor (sunucu.py) acikken Asistan ikinci bir model yuklemez; bu dosyada onun modeli ve plani durur.
def ortak_yolu(): return os.path.join(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}", "can-yerel-motor.json")


def ortak_yaz(bilgi):
    try:
        with open(ortak_yolu(), "w", encoding="utf-8") as f: json.dump(bilgi, f)
    except OSError: pass


def ortak_sil():
    try: os.unlink(ortak_yolu())
    except OSError: pass


def ortak_oku(model):
    try:
        with open(ortak_yolu(), encoding="utf-8") as f: b = json.load(f)
        os.kill(b["pid"], 0)
        return b["plan"] if b["model"] == model and saglik(8080) else None
    except Exception:
        return None


class Sure:
    """Bosta ne kadar beklenecegi: olagan sure, ama RAM ya da ekran karti bellegi baskasina gerekiyorsa DAR_S."""
    def __init__(self, idle_s): self.idle_s, self._kart = idle_s, (0, False)

    def doldu(self, bos):
        if bos > self.idle_s: return True
        if bos <= DAR_S: return False
        if donanim.bellek_dar(): return True
        t = time.monotonic()                              # nvidia-smi pahali: yarim dakikada bir
        if t - self._kart[0] > 30: self._kart = (t, donanim.vram_dar())
        return self._kart[1]


class Motor:
    def __init__(self, port=None, idle_s=300, popen=subprocess.Popen, bekle_s=240):
        port = port or bos_port()
        self.port, self.idle_s, self._popen, self.bekle_s = port, idle_s, popen, bekle_s
        self.proc = None; self.model = None; self.plan = None; self.bosta_cb = None; self.hata_satirlari = collections.deque(maxlen=12)
        self._son = time.monotonic(); self._mesgul = 0
        # Sunucuyu hep ayni is parcacigi acar: --pdeathsig, acan parcacik bitince ateslenir. Asistan cokerse model bellekte kalmaz.
        self._acici = concurrent.futures.ThreadPoolExecutor(1)
        self._ortak = False; self._is = None; self._sure = Sure(idle_s)
        self._lock = threading.Lock(); self._dur = threading.Event()
        threading.Thread(target=self._bekci, daemon=True).start()

    @property
    def calisiyor(self):
        if self._ortak: return self._saglik()
        return self.proc is not None and self.proc.poll() is None

    def _saglik(self): return saglik(self.port)

    def baslat(self, model, denemeler, say=lambda m: None):
        """denemeler: donanim.attempts() ciktisi. Acilan ilk plani dondurur, hic biri acilmazsa None."""
        with self._lock:
            if self.calisiyor and self.model == model: self.dokun(); return self.plan
            self._durdur()
            ortak = ortak_oku(model)
            if ortak:
                self.port, self._ortak, self.model, self.plan = 8080, True, model, ortak; self.dokun(); return ortak
            for plan, args in denemeler:
                say(("Ekran kartıyla yükleniyor" if plan["ngl"] else "İşlemciyle yükleniyor") + f" (bağlam {plan['ctx']})...")
                self.proc = self._acici.submit(self._popen, ["setpriv", "--pdeathsig", "TERM", "--", *args], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, errors="replace").result()
                self.hata_satirlari.clear()
                threading.Thread(target=self._oku, args=(self.proc,), daemon=True).start()
                t0 = time.monotonic()
                while time.monotonic() - t0 < self.bekle_s and self.proc.poll() is None and not self._dur.is_set():
                    if self._saglik():
                        self.model, self.plan = model, plan; self.dokun(); return plan
                    time.sleep(0.1)
                self._durdur()
                if self._dur.is_set(): break
            return None

    def _oku(self, p):
        try:
            for l in p.stderr:
                if l.strip(): self.hata_satirlari.append(l.strip()[:300])
        except Exception: pass

    @property
    def son_hata(self):
        """Sunucunun son hata satirlari (acilamadiysa nedenini gostermek icin)."""
        ipucu = [l for l in self.hata_satirlari if any(k in l.lower() for k in ("error", "failed", "cannot", "no such", "unknown", "invalid", "out of memory"))]
        return "\n".join((ipucu or list(self.hata_satirlari))[-3:])

    def dokun(self): self._son = time.monotonic()

    def mesgul(self, v):
        self._mesgul = max(0, self._mesgul + (1 if v else -1)); self.dokun()

    def sor(self, mesajlar, max_tokens=500, akis=None):
        """OpenAI uyumlu sohbet. akis(parca) verilirse parca parca gonderir. Tam cevabi dondurur."""
        body = json.dumps({"messages": mesajlar, "temperature": 0.4, "max_tokens": max_tokens, "stream": akis is not None}).encode()
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/v1/chat/completions", body, {"Content-Type": "application/json"})
        self.mesgul(True)
        try:
            r = urllib.request.urlopen(req, timeout=300)
            if akis is None: return json.load(r)["choices"][0]["message"]["content"].strip()
            tam = []
            for raw in r:
                s = raw.decode("utf-8", "replace").strip()
                if not s.startswith("data:") or s.endswith("[DONE]"): continue
                try: p = json.loads(s[5:])["choices"][0]["delta"].get("content") or ""
                except Exception: continue
                if p: tam.append(p); akis(p)
            return "".join(tam).strip()
        finally:
            self.mesgul(False)

    def _durdur(self):
        p, self.proc, self._ortak = self.proc, None, False   # ortak motoru biz kapatmayiz, bosta kalinca kendi biter
        if p and p.poll() is None:
            p.terminate()
            try: p.wait(5)
            except Exception: p.kill()

    def durdur(self):
        with self._lock: self._durdur()

    def _bekci(self):
        while not self._dur.wait(5):
            if self.idle_s and self.calisiyor and not self._mesgul and self._sure.doldu(time.monotonic() - self._son) and self._lock.acquire(False):
                try:
                    d = is_durumu(self.port)                  # CAN AI ayni modele soru sormus olabilir
                    if d and (d[0] or d[1] != self._is): self._is = d[1]; self.dokun(); continue
                    self._durdur(); self.bosta_cb and self.bosta_cb()
                finally: self._lock.release()

    def kapat(self): self._dur.set(); self.durdur()
