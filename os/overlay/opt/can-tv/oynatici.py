"""mpv'yi (hafif, donanım çözmeli) tek pencerede yönetir. Bağlantı komut satırına KONMAZ (ps'te görünmesin);
mpv'ye yalnızca sahibine ait bir soket üzerinden gönderilir. mpv çıktısı atılır, günlüğe yazılmaz."""
import json, os, shutil, socket, subprocess, tempfile, threading, time

import iptv

MPV_ARG = ["--idle=yes", "--force-window=yes", "--no-terminal", "--really-quiet", "--no-config",
           "--load-scripts=no", "--ytdl=no", "--title=CAN TV", "--autofit=70%x70%",
           "--hwdec=auto-safe", "--cache=yes", "--cache-secs=20", "--demuxer-max-bytes=32MiB",
           "--demuxer-max-back-bytes=4MiB", "--network-timeout=15", "--keep-open=no", "--audio-display=no",
           "--stream-lavf-o=reconnect=1,reconnect_streamed=1,reconnect_delay_max=5"]


class Oynatici:
    def __init__(self, mpv="mpv", ekstra=None, hata_cb=None):
        self.mpv, self.hata_cb = mpv, hata_cb
        self.ekstra = list(ekstra) if ekstra is not None else os.environ.get("CAN_TV_MPV_EKSTRA", "").split()
        self.proc = self.sock = self.dizin = None
        self._kilit, self._rid, self._bekleyen = threading.Lock(), 0, {}

    def mpv_var_mi(self): return shutil.which(self.mpv) is not None

    def acik_mi(self): return self.proc is not None and self.proc.poll() is None and self.sock is not None

    def _baslat(self):
        self._temizle()
        taban = os.environ.get("XDG_RUNTIME_DIR")
        self.dizin = tempfile.mkdtemp(prefix="can-tv-", dir=taban if taban and os.path.isdir(taban) else None)   # 0700
        yol = os.path.join(self.dizin, "mpv.sock")
        self.proc = subprocess.Popen([self.mpv] + MPV_ARG + self.ekstra + ["--input-ipc-server=" + yol],
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        bit = time.time() + 8
        while time.time() < bit:
            if self.proc.poll() is not None:
                break
            try:
                s = socket.socket(socket.AF_UNIX)
                s.connect(yol)
                self.sock = s
                threading.Thread(target=self._oku, args=(s,), daemon=True).start()
                return
            except OSError:
                s.close()
                time.sleep(0.05)
        self._temizle()
        raise iptv.IptvHata("Oynatıcı (mpv) açılamadı.")

    def _oku(self, s):
        tampon = b""
        try:
            while True:
                b = s.recv(65536)
                if not b: break
                tampon += b
                while b"\n" in tampon:
                    satir, tampon = tampon.split(b"\n", 1)
                    try: o = json.loads(satir)
                    except ValueError: continue
                    rid = o.get("request_id")
                    if rid in self._bekleyen:
                        self._bekleyen[rid]["yanit"] = o
                        self._bekleyen[rid]["olay"].set()
                    elif o.get("event") == "end-file" and o.get("reason") == "error" and self.hata_cb:
                        self.hata_cb("Yayın açılamadı (bağlantı kapalı, süresi dolmuş ya da yayın şu an yok).")
        except OSError:
            pass

    def komut(self, *args, bekle=False, zaman=5):
        with self._kilit:
            self._rid += 1
            rid = self._rid
            bk = {"olay": threading.Event(), "yanit": None}
            self._bekleyen[rid] = bk
            try:
                self.sock.sendall((json.dumps({"command": list(args), "request_id": rid}) + "\n").encode())
            except OSError:
                self._bekleyen.pop(rid, None)
                raise iptv.IptvHata("Oynatıcıyla bağlantı koptu.") from None
        if not bekle:
            self._bekleyen.pop(rid, None)
            return None
        bk["olay"].wait(zaman)
        self._bekleyen.pop(rid, None)
        return bk["yanit"]

    def al(self, ozellik):
        y = self.komut("get_property", ozellik, bekle=True)
        return y.get("data") if y and y.get("error") == "success" else None

    def oynat(self, kanal):
        if iptv.sema(kanal.url) not in iptv.IZINLI:
            raise iptv.IptvHata("Bu bağlantı türü oynatılamaz.")
        if not self.acik_mi():
            self._baslat()
        self.komut("set_property", "user-agent", kanal.ua or iptv.UA)
        self.komut("set_property", "http-header-fields", ["Referer: " + kanal.ref] if kanal.ref else [])
        self.komut("set_property", "force-media-title", kanal.ad)
        self.komut("loadfile", kanal.url, "replace")

    def durdur(self):
        if self.acik_mi():
            try: self.komut("quit")
            except iptv.IptvHata: pass
            try: self.proc.wait(3)
            except subprocess.TimeoutExpired: self.proc.kill()
        self._temizle()

    def _temizle(self):
        if self.sock:
            try: self.sock.close()
            except OSError: pass
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
        self.proc = self.sock = None
        if self.dizin:
            shutil.rmtree(self.dizin, ignore_errors=True)
            self.dizin = None
