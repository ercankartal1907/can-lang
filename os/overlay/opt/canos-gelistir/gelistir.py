#!/usr/bin/env python3
"""CAN OS gelistirici araci: eklenti (uygulama/tema/simge/CAN programi) ve ozel ISO.

Hafif: arka planda hicbir sey calismaz, yalnizca komut calisinca calisir (stdlib).
Guvenlik: eklentiler kullanici yetkisiyle kurulur, yonetici (root) yetkisi istemez/alamaz.
Eklentinin "izinler" listesi bir beyandir (kullaniciya gosterilir), kum havuzu degildir.
"""
import hashlib, json, os, re, shutil, stat, subprocess, sys, tarfile, tempfile, zipfile

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,31}$")
AD_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._ -]{0,63}$")
IZINLER = {"uygulama", "tema", "simge", "can-programi", "otomatik-baslat"}
YASAK_IZIN = {"root", "sudo", "sistem", "yonetici", "admin"}
UST = {"eklenti.json", "uygulamalar", "tema", "simgeler", "can", "bin", "autostart", "veri",
       "README.md", "README.txt", "LICENSE", "LICENSE.md", "LICENSE.txt"}
KOK_KOMUT = re.compile(r"(^|[\s;&|()`$=/\"'])(sudo|pkexec|su|doas|gksu|gksudo|kdesu|run0)([\s\"';&|)]|$)")
MAX_DOSYA, MAX_BOYUT = 2000, 50 * 1024 * 1024
PKT_RE = re.compile(r"^[a-z0-9][a-z0-9+.\-]*$")
KAYNAK = os.environ.get("CANOS_KAYNAK", "/usr/share/canos/kaynak/canos-linux-build-kit.tar.gz")
EK = "canos-eklenti-"


class Hata(Exception):
    pass


def home():
    return os.environ.get("HOME") or os.path.expanduser("~")


def kok():
    return os.environ.get("CANOS_EKLENTI_KOK") or os.path.join(home(), ".local/share/canos/eklentiler")


def yollar():
    h = home()
    return {"uyg": os.path.join(h, ".local/share/applications"), "tema": os.path.join(h, ".themes"),
            "simge": os.path.join(h, ".local/share/icons"), "oto": os.path.join(h, ".config/autostart")}


def _ic(yol, taban):
    yol, taban = os.path.realpath(yol), os.path.realpath(taban)
    return yol == taban or yol.startswith(taban + os.sep)


def _hash(d):
    h = hashlib.sha256()
    for r, ds, fs in os.walk(d):
        ds.sort()
        for f in sorted(fs):
            p = os.path.join(r, f)
            h.update(os.path.relpath(p, d).encode() + b"\0")
            with open(p, "rb") as g:
                for blok in iter(lambda: g.read(1 << 16), b""):
                    h.update(blok)
    return h.hexdigest()


# ---------------------------------------------------------------- dogrulama
def dogrula(d):
    """(manifest, hatalar, uyarilar) dondurur. Hic dosya calistirmaz."""
    hata, uyari, m = [], [], {}
    mp = os.path.join(d, "eklenti.json")
    try:
        with open(mp, encoding="utf-8") as f:
            m = json.load(f)
        if not isinstance(m, dict):
            raise ValueError("nesne degil")
    except (OSError, ValueError) as e:
        return {}, ["eklenti.json okunamadi: %s" % e], uyari
    for k in ("id", "ad", "surum"):
        if not isinstance(m.get(k), str) or not m[k].strip():
            hata.append("eklenti.json: '%s' eksik" % k)
    if isinstance(m.get("id"), str) and not ID_RE.match(m["id"]):
        hata.append("id kucuk harf/rakam/tire olmali (2-32 karakter)")
    iz = m.get("izinler", [])
    if not isinstance(iz, list) or not all(isinstance(x, str) for x in iz):
        hata.append("izinler bir liste olmali")
        iz = []
    for x in iz:
        if x in YASAK_IZIN:
            hata.append("'%s' izni yok: eklentiler yonetici yetkisi alamaz" % x)
        elif x not in IZINLER:
            hata.append("bilinmeyen izin: %s" % x)
    n, boyut = 0, 0
    for r, ds, fs in os.walk(d):
        for ad in ds + fs:
            p = os.path.join(r, ad)
            rel = os.path.relpath(p, d)
            if os.path.islink(p):
                hata.append("sembolik baglanti yasak: %s" % rel)
                continue
            if os.path.isfile(p):
                n += 1
                boyut += os.path.getsize(p)
                if os.stat(p).st_mode & (stat.S_ISUID | stat.S_ISGID):
                    hata.append("setuid/setgid yasak: %s" % rel)
    if n > MAX_DOSYA:
        hata.append("cok fazla dosya (%d > %d)" % (n, MAX_DOSYA))
    if boyut > MAX_BOYUT:
        hata.append("cok buyuk (%d MB > %d MB)" % (boyut >> 20, MAX_BOYUT >> 20))
    for e in sorted(os.listdir(d)):
        if e not in UST:
            hata.append("bilinmeyen ust oge: %s" % e)

    def gerek(klasor, izin):
        if os.path.isdir(os.path.join(d, klasor)) and izin not in iz:
            hata.append("%s/ icin '%s' izni beyan edilmeli" % (klasor, izin))
    gerek("uygulamalar", "uygulama"); gerek("tema", "tema"); gerek("simgeler", "simge")
    gerek("can", "can-programi"); gerek("autostart", "otomatik-baslat")
    for kl in ("uygulamalar", "autostart"):
        kd = os.path.join(d, kl)
        if not os.path.isdir(kd):
            continue
        for f in sorted(os.listdir(kd)):
            p = os.path.join(kd, f)
            if not f.endswith(".desktop") or not os.path.isfile(p):
                hata.append("%s/%s: yalnizca .desktop dosyasi" % (kl, f)); continue
            try:
                with open(p, encoding="utf-8") as g:
                    s = g.read()
            except (OSError, UnicodeDecodeError):
                hata.append("%s/%s okunamadi" % (kl, f)); continue
            if "Exec=" not in s:
                hata.append("%s/%s: Exec yok" % (kl, f))
            for satir in s.splitlines():
                if satir.startswith("Exec=") or satir.startswith("TryExec="):
                    if KOK_KOMUT.search(satir):
                        hata.append("%s/%s: yonetici komutu (sudo/pkexec...) yasak" % (kl, f))
                    if ".." in satir.replace("%EKLENTI%", ""):
                        uyari.append("%s/%s: Exec icinde '..' var" % (kl, f))
    for kl, uz in (("tema", None), ("simgeler", None)):
        kd = os.path.join(d, kl)
        if os.path.isdir(kd):
            for f in os.listdir(kd):
                if not AD_RE.match(f) or not os.path.isdir(os.path.join(kd, f)):
                    hata.append("%s/%s: gecersiz ad (klasor olmali, harf/rakam/._- )" % (kl, f))
    cd = os.path.join(d, "can")
    if os.path.isdir(cd):
        for f in os.listdir(cd):
            if not f.endswith(".can"):
                uyari.append("can/%s: .can degil" % f)
    if not any(os.path.isdir(os.path.join(d, k)) for k in ("uygulamalar", "tema", "simgeler", "can", "autostart")):
        uyari.append("eklenti hicbir sey eklemiyor")
    return m, hata, uyari


# ---------------------------------------------------------------- kurulum
def _guvenli_ac(src, hedef):
    if os.path.isdir(src):
        shutil.copytree(src, hedef, symlinks=True)
        return
    if not zipfile.is_zipfile(src):
        raise Hata("klasor ya da .zip degil: %s" % src)
    with zipfile.ZipFile(src) as z:
        top = 0
        for i in z.infolist():
            ad = i.filename
            if ad.startswith("/") or ".." in ad.replace("\\", "/").split("/") or ":" in ad.split("/")[0]:
                raise Hata("zip icinde tehlikeli yol: %s" % ad)
            if (i.external_attr >> 16) & 0o170000 == stat.S_IFLNK:
                raise Hata("zip icinde sembolik baglanti: %s" % ad)
            top += i.file_size
            if top > MAX_BOYUT or len(z.infolist()) > MAX_DOSYA:
                raise Hata("zip cok buyuk")
        z.extractall(hedef)
    ic = os.listdir(hedef)
    if len(ic) == 1 and os.path.isdir(os.path.join(hedef, ic[0])) and not os.path.exists(os.path.join(hedef, "eklenti.json")):
        t = os.path.join(hedef, ic[0])
        for e in os.listdir(t):
            shutil.move(os.path.join(t, e), hedef)
        os.rmdir(t)


def ozet(m, d):
    iz = m.get("izinler", [])
    s = ["%s %s (%s)" % (m.get("ad"), m.get("surum"), m.get("id")), "  Yazar: %s" % m.get("yazar", "?"),
         "  Aciklama: %s" % m.get("aciklama", "-"), "  Beyan edilen izinler: %s" % (", ".join(iz) or "yok")]
    for kl in ("uygulamalar", "tema", "simgeler", "can", "autostart"):
        kd = os.path.join(d, kl)
        if os.path.isdir(kd):
            s.append("  %s: %s" % (kl, ", ".join(sorted(os.listdir(kd)))))
    s.append("  Not: eklenti SENIN kullanici yetkinle calisir; guvenmedigin eklentiyi kurma.")
    return "\n".join(s)


def kur(src, evet=False, oto=False, onay=None, cikti=print):
    onay = onay or _sor
    tmp = tempfile.mkdtemp(prefix="canos-ek-")
    try:
        ac = os.path.join(tmp, "e")
        _guvenli_ac(src, ac)
        m, hata, uyari = dogrula(ac)
        if hata:
            raise Hata("Eklenti reddedildi:\n  - " + "\n  - ".join(hata))
        for u in uyari:
            cikti("uyari: " + u)
        cikti(ozet(m, ac))
        if not evet and not onay("Kurulsun mu?"):
            cikti("Vazgecildi."); return None
        otok = False
        if "otomatik-baslat" in m.get("izinler", []):
            otok = oto or (not evet and onay("Bu eklenti oturum acilinca otomatik baslamak istiyor. Izin verilsin mi?"))
        hedef = os.path.join(kok(), m["id"])
        if os.path.exists(hedef):
            kaldir(m["id"], cikti=lambda *_: None)
        os.makedirs(kok(), exist_ok=True)
        _kopya(ac, hedef)
        olusan = _entegre(m, hedef, otok, cikti)
        with open(os.path.join(hedef, ".kayit.json"), "w") as f:
            json.dump({"olusan": olusan, "sha256": _hash(ac), "otomatik": otok}, f)
        cikti("Kuruldu: %s -> %s" % (m["id"], hedef))
        return m["id"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _kopya(src, hedef):
    for r, ds, fs in os.walk(src):
        rel = os.path.relpath(r, src)
        for d in ds:
            os.makedirs(os.path.join(hedef, rel, d), mode=0o755, exist_ok=True)
        os.makedirs(os.path.join(hedef, rel), mode=0o755, exist_ok=True)
        for f in fs:
            s, t = os.path.join(r, f), os.path.join(hedef, rel, f)
            shutil.copyfile(s, t)
            yur = rel.split(os.sep)[0] in ("bin",)
            os.chmod(t, 0o755 if yur else 0o644)   # setuid vb. asla tasinmaz


def _entegre(m, hedef, otok, cikti):
    y, olusan, id_ = yollar(), [], m["id"]
    for kl, yk in (("uygulamalar", "uyg"), ("autostart", "oto")):
        kd = os.path.join(hedef, kl)
        if not os.path.isdir(kd) or (kl == "autostart" and not otok):
            continue
        os.makedirs(y[yk], exist_ok=True)
        for f in sorted(os.listdir(kd)):
            with open(os.path.join(kd, f), encoding="utf-8") as g:
                s = g.read().replace("%EKLENTI%", hedef)
            if "X-CAN-Eklenti" not in s:
                s = s.rstrip("\n") + "\nX-CAN-Eklenti=%s\n" % id_
            t = os.path.join(y[yk], "%s%s-%s" % (EK, id_, f))
            with open(t, "w", encoding="utf-8") as g:
                g.write(s)
            os.chmod(t, 0o644); olusan.append(t)
    for kl, yk in (("tema", "tema"), ("simgeler", "simge")):
        kd = os.path.join(hedef, kl)
        if not os.path.isdir(kd):
            continue
        os.makedirs(y[yk], exist_ok=True)
        for f in sorted(os.listdir(kd)):
            t = os.path.join(y[yk], f)
            if os.path.lexists(t):
                cikti("uyari: %s zaten var, atlandi (kendi kurdugun bir tema olabilir)" % t); continue
            os.symlink(os.path.join(kd, f), t); olusan.append(t)
    return olusan


def kaldir(id_, cikti=print):
    if not ID_RE.match(id_ or ""):
        raise Hata("gecersiz id")
    hedef = os.path.join(kok(), id_)
    if not os.path.isdir(hedef):
        raise Hata("kurulu degil: %s" % id_)
    try:
        with open(os.path.join(hedef, ".kayit.json")) as f:
            olusan = json.load(f).get("olusan", [])
    except (OSError, ValueError):
        olusan = []
    y = yollar()
    for t in olusan:
        ok = os.path.realpath(os.path.dirname(t)) in {os.path.realpath(b) for b in y.values()}
        if not ok or not os.path.lexists(t):
            continue
        if os.path.islink(t):
            if _ic(os.path.realpath(t), hedef):
                os.unlink(t)
        elif os.path.basename(t).startswith(EK):
            os.unlink(t)
    shutil.rmtree(hedef)
    cikti("Kaldirildi: %s" % id_)


def liste():
    out = []
    if os.path.isdir(kok()):
        for id_ in sorted(os.listdir(kok())):
            try:
                with open(os.path.join(kok(), id_, "eklenti.json"), encoding="utf-8") as f:
                    m = json.load(f)
                out.append((m.get("id", id_), m.get("surum", "?"), m.get("ad", ""), m.get("izinler", [])))
            except (OSError, ValueError):
                out.append((id_, "?", "(bozuk)", []))
    return out


# ---------------------------------------------------------------- iskele
def yeni(id_, hedef=None):
    if not ID_RE.match(id_):
        raise Hata("id: kucuk harf/rakam/tire, 2-32 karakter")
    d = hedef or os.path.join(os.getcwd(), id_)
    if os.path.exists(d):
        raise Hata("zaten var: %s" % d)
    for a in ("uygulamalar", "can"):
        os.makedirs(os.path.join(d, a))
    with open(os.path.join(d, "eklenti.json"), "w", encoding="utf-8") as f:
        json.dump({"id": id_, "ad": id_.capitalize(), "surum": "0.1.0", "yazar": "", "lisans": "",
                   "aciklama": "Ornek eklenti: bir CAN programi acan menu ogesi",
                   "izinler": ["uygulama", "can-programi"]}, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with open(os.path.join(d, "can", "merhaba.can"), "w", encoding="utf-8") as f:
        f.write('# %s eklentisi\ndeğişken isim = "%s"\nyazdır("Merhaba, " + isim)\n' % (id_, id_))
    with open(os.path.join(d, "uygulamalar", id_ + ".desktop"), "w", encoding="utf-8") as f:
        f.write("[Desktop Entry]\nType=Application\nName=%s\nComment=Ornek eklenti\n"
                "Exec=xfce4-terminal --hold -e \"can %%EKLENTI%%/can/merhaba.can\"\nIcon=utilities-terminal\n"
                "Terminal=false\nCategories=Development;\n" % id_.capitalize())
    return d


# ---------------------------------------------------------------- tema
def tema_uygula(ad, cikti=print, calistir=subprocess.run):
    if not AD_RE.match(ad):
        raise Hata("gecersiz tema adi")
    if not os.path.isdir(os.path.join(yollar()["tema"], ad)) and not os.path.isdir("/usr/share/themes/" + ad):
        raise Hata("tema bulunamadi: %s" % ad)
    calistir(["xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName", "-n", "-t", "string", "-s", ad], check=True)
    cikti("Tema uygulandi: %s (geri almak: canos-gelistir tema sifirla)" % ad)


def tema_sifirla(cikti=print, calistir=subprocess.run):
    calistir(["xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName", "-r"], check=False)
    cikti("Tema sistem varsayilanina dondu.")


# ---------------------------------------------------------------- ozel ISO
def _tar_guvenli(tf, hedef):
    for m in tf.getmembers():
        if m.name.startswith("/") or ".." in m.name.split("/") or not (m.isfile() or m.isdir()):
            raise Hata("kit icinde tehlikeli oge: %s" % m.name)
    tf.extractall(hedef, filter="data") if sys.version_info >= (3, 12) else tf.extractall(hedef)


OZEL_README = """CAN OS ozel katmani (bu klasor ISO'ya girer)
  overlay/     ISO'nun kok dizinine oldugu gibi kopyalanir (ornek: overlay/etc/skel/Desktop/x.desktop)
  paketler.txt her satira bir apt paketi (# yorum)
  kur.sh       imaj icinde ROOT olarak bir kez calisir. Yazdigini bilmedigin satiri koyma.
Denetle:  canos-gelistir iso-kontrol <bu klasorun ustu>
Derle:    sudo ./build.sh   (Ubuntu/WSL2, ~15 GB bos yer, 30-40 dk). Surum adi: CANOS_SURUM=3.4-ozel sudo -E ./build.sh
"""


def iso_hazirla(klasor):
    if not os.path.isfile(KAYNAK):
        raise Hata("Kaynak kiti yok: %s" % KAYNAK)
    if os.path.exists(os.path.join(klasor, "canos-linux")):
        raise Hata("%s/canos-linux zaten var" % klasor)
    os.makedirs(klasor, exist_ok=True)
    with tarfile.open(KAYNAK) as tf:
        _tar_guvenli(tf, klasor)
    oz = os.path.join(klasor, "canos-linux", "ozel")
    os.makedirs(os.path.join(oz, "overlay"), exist_ok=True)
    for ad, ic in (("paketler.txt", "# her satira bir apt paketi\n"), ("kur.sh", "#!/bin/bash\n# imaj icinde root olarak calisir\nset -e\n"),
                   ("README.txt", OZEL_README)):
        p = os.path.join(oz, ad)
        if not os.path.exists(p):
            with open(p, "w", encoding="utf-8") as f:
                f.write(ic)
    return os.path.join(klasor, "canos-linux")


def iso_kontrol(kit):
    oz = os.path.join(kit, "ozel")
    sorun, bilgi = [], []
    if not os.path.isdir(oz):
        return ["ozel/ klasoru yok"], bilgi
    pk = os.path.join(oz, "paketler.txt")
    if os.path.isfile(pk):
        for i, s in enumerate(open(pk, encoding="utf-8"), 1):
            s = s.split("#")[0].strip()
            if s and not PKT_RE.match(s):
                sorun.append("paketler.txt:%d gecersiz paket adi: %s" % (i, s))
            elif s:
                bilgi.append("paket: " + s)
    ov = os.path.join(oz, "overlay")
    for r, ds, fs in os.walk(ov):
        for ad in ds + fs:
            p = os.path.join(r, ad)
            rel = os.path.relpath(p, ov)
            if os.path.islink(p) and (os.path.isabs(os.readlink(p)) or not _ic(p, ov)):
                sorun.append("overlay: disari/mutlak baglanti: %s" % rel)
            elif os.path.isfile(p) and os.stat(p).st_mode & (stat.S_ISUID | stat.S_ISGID):
                sorun.append("overlay: setuid/setgid: %s" % rel)
            elif os.path.isfile(p):
                bilgi.append("dosya: /" + rel)
    ks = os.path.join(oz, "kur.sh")
    if os.path.isfile(ks):
        satir = [l for l in open(ks, encoding="utf-8").read().splitlines() if l.strip() and not l.startswith("#") and l.strip() != "set -e"]
        if satir:
            bilgi.append("kur.sh: %d komut, imajda ROOT olarak calisacak; oku:" % len(satir))
            bilgi += ["    " + l for l in satir[:20]]
    return sorun, bilgi


# ---------------------------------------------------------------- CLI
def _sor(soru):
    if not sys.stdin.isatty():
        raise Hata("Onay icin terminal gerekli (ya da --evet ver)")
    return input(soru + " [e/H] ").strip().lower() in ("e", "evet", "y", "yes")


YARDIM = """CAN OS gelistirici araci

Eklenti (uygulama, tema, simge, CAN programi; yonetici yetkisi YOK):
  canos-gelistir eklenti yeni <id>            ornek eklenti iskeleti olustur
  canos-gelistir eklenti dogrula <klasor>     kurmadan denetle
  canos-gelistir eklenti kur <klasor|.zip>    onayla ve kur  (--evet: sorma, --otomatik-baslat)
  canos-gelistir eklenti liste | kaldir <id>
  canos-gelistir tema uygula <ad> | tema sifirla
Sistemin kendisi:
  canos-gelistir iso-hazirla <klasor>         ISO kaynak kitini ac + ozel/ katmani olustur
  canos-gelistir iso-kontrol <klasor/canos-linux>
Kilavuz: /usr/share/doc/canos/GELISTIRICI.md   CAN dili: can --help
"""


def main(argv=None, cikti=print):
    a = list(sys.argv[1:] if argv is None else argv)
    evet = "--evet" in a; oto = "--otomatik-baslat" in a
    a = [x for x in a if x not in ("--evet", "--otomatik-baslat")]
    try:
        if not a or a[0] in ("yardim", "-h", "--help"):
            cikti(YARDIM); return 0
        c = a[0]
        if c == "eklenti" and len(a) >= 2:
            s = a[1]
            if s == "yeni" and len(a) == 3:
                cikti("Olusturuldu: " + yeni(a[2])); return 0
            if s == "dogrula" and len(a) == 3:
                tmp = tempfile.mkdtemp()
                try:
                    _guvenli_ac(a[2], os.path.join(tmp, "e"))
                    m, h, u = dogrula(os.path.join(tmp, "e"))
                finally:
                    shutil.rmtree(tmp, ignore_errors=True)
                for x in u: cikti("uyari: " + x)
                for x in h: cikti("HATA: " + x)
                cikti("Gecerli." if not h else "Gecersiz."); return 0 if not h else 1
            if s == "kur" and len(a) == 3:
                return 0 if kur(a[2], evet, oto, cikti=cikti) else 1
            if s == "liste":
                l = liste()
                for i, v, ad, iz in l: cikti("%-20s %-8s %s [%s]" % (i, v, ad, ",".join(iz)))
                if not l: cikti("Kurulu eklenti yok.")
                return 0
            if s == "kaldir" and len(a) == 3:
                kaldir(a[2], cikti); return 0
        if c == "tema" and len(a) >= 2:
            if a[1] == "uygula" and len(a) == 3: tema_uygula(a[2], cikti); return 0
            if a[1] == "sifirla": tema_sifirla(cikti); return 0
        if c == "iso-hazirla" and len(a) == 2:
            k = iso_hazirla(a[1])
            cikti("Hazir: %s\nOzel dosyalarini %s/ozel icine koy, sonra: cd %s && sudo ./build.sh" % (k, k, k)); return 0
        if c == "iso-kontrol" and len(a) == 2:
            sorun, bilgi = iso_kontrol(a[1])
            for x in bilgi: cikti(x)
            for x in sorun: cikti("SORUN: " + x)
            cikti("Temiz." if not sorun else "Duzelt ve tekrar dene."); return 0 if not sorun else 1
        cikti(YARDIM); return 2
    except Hata as e:
        cikti("Hata: %s" % e); return 1
    except subprocess.CalledProcessError as e:
        cikti("Komut basarisiz: %s" % e); return 1


if __name__ == "__main__":
    sys.exit(main())
