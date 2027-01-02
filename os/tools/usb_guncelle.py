"""usb_guncelle_yap.sh'ın işleri: iki kök arasındaki fark (kat biçiminde), paketleme, imza"""
import base64, fnmatch, glob, hashlib, io, json, os, shutil, stat, subprocess, sys, tarfile, tempfile
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ATLA = ("proc", "sys", "dev", "run", "tmp", "boot", "var/cache/apt", "var/lib/apt/lists", "var/log", "root/.cache", "usr/share/canos/canli", "*/__pycache__")


def ayni(a, b, s, t):
    if (s.st_mode, s.st_uid, s.st_gid, s.st_rdev) != (t.st_mode, t.st_uid, t.st_gid, t.st_rdev): return False
    if stat.S_ISLNK(s.st_mode): return os.readlink(a) == os.readlink(b)
    if not stat.S_ISREG(s.st_mode): return True
    if s.st_size != t.st_size: return False
    with open(a, "rb") as x, open(b, "rb") as y:
        while p := x.read(1 << 20):
            if p != y.read(1 << 20): return False
    return True


def fark(eski, yeni, hedef, disla):
    dis = [s.strip() for s in open(disla) if s.strip() and s[0] != "#"]; say = [0, 0]
    def atla(y): return any(fnmatch.fnmatchcase(y, d) for d in (*ATLA, *dis))
    def oz(k, h, s):
        os.chown(h, s.st_uid, s.st_gid, follow_symlinks=False)
        if stat.S_ISLNK(s.st_mode): return
        os.chmod(h, stat.S_IMODE(s.st_mode))
        for a in os.listxattr(k): os.setxattr(h, a, os.getxattr(k, a))
        os.utime(h, ns=(s.st_atime_ns, s.st_mtime_ns))
    def ust(y):
        if not y or os.path.isdir(f"{hedef}/{y}"): return
        ust(os.path.dirname(y)); os.mkdir(f"{hedef}/{y}"); oz(f"{yeni}/{y}", f"{hedef}/{y}", os.stat(f"{yeni}/{y}"))
    def gez(y):
        a = set(os.listdir(f"{yeni}/{y}")); b = set(os.listdir(f"{eski}/{y}")) if os.path.isdir(f"{eski}/{y}") and not os.path.islink(f"{eski}/{y}") else set()
        for ad in sorted(a | b):
            p = f"{y}/{ad}".lstrip("/")
            if atla(p): continue
            k, e, h = f"{yeni}/{p}", f"{eski}/{p}", f"{hedef}/{p}"
            if ad not in a: ust(y); os.mknod(h, stat.S_IFCHR, 0); say[1] += 1; continue      # silindi işareti
            s = os.lstat(k); t = os.lstat(e) if ad in b else None
            if stat.S_ISDIR(s.st_mode):
                if not t or not stat.S_ISDIR(t.st_mode) or (s.st_mode, s.st_uid, s.st_gid) != (t.st_mode, t.st_uid, t.st_gid): ust(p)
                gez(p); continue
            if stat.S_ISSOCK(s.st_mode) or (t and ayni(k, e, s, t)): continue
            ust(y); say[0] += 1
            if stat.S_ISLNK(s.st_mode): os.symlink(os.readlink(k), h)
            elif stat.S_ISREG(s.st_mode): shutil.copyfile(k, h)
            else: os.mknod(h, s.st_mode, s.st_rdev)
            oz(k, h, s)
        if y and os.path.isdir(f"{hedef}/{y}"): oz(f"{yeni}/{y}", f"{hedef}/{y}", os.stat(f"{yeni}/{y}"))
    oz(yeni, hedef, os.stat(yeni)); gez(""); print(f"fark: {say[0]} dosya değişti ya da eklendi, {say[1]} silindi")


def ozet(y): return hashlib.file_digest(open(y, "rb"), "sha256").hexdigest()


def paket(temel, temel_surum, surum, w, cikti):
    P = {a: {"boyut": os.path.getsize(f"{w}/{a}"), "sha256": ozet(f"{w}/{a}")} for a in ("katman.squashfs", "vmlinuz", "initrd") if os.path.exists(f"{w}/{a}")}
    b = json.dumps({"tur": "usb-guncelleme", "surum": surum, "temel_surum": temel_surum, "temel": hashlib.sha256(open(temel, "rb").read(96)).hexdigest(), "parca": P}).encode()
    yaz(cikti, b, b"yok", [(a, f"{w}/{a}") for a in P]); print(f"{cikti}: {os.path.getsize(cikti) >> 20} MB (imzasız)")


def yaz(cikti, b, imza, parca):
    with tarfile.open(cikti, "w", format=tarfile.USTAR_FORMAT) as t:
        for ad, v in (("bilgi", b), ("imza", imza.ljust(4096))):       # imza yeri sabit: sonradan yerinde yazılır
            m = tarfile.TarInfo(ad); m.size = len(v); t.addfile(m, io.BytesIO(v))
        for ad, y in parca:
            m = tarfile.TarInfo(ad); m.size = os.path.getsize(y)
            with open(y, "rb") as f: t.addfile(m, f)


def imza(is_, dosya, ek=None):
    with tarfile.open(dosya) as t: b = t.extractfile("bilgi").read(); m = t.getmember("imza"); once = t.extractfile(m).read().decode().strip()
    metin = b"CAN OS yukseltme\n" + hashlib.sha512(b).hexdigest().encode() + b"\n"
    if is_ == "metin": sys.stdout.write(metin.decode()); return
    with tempfile.TemporaryDirectory() as g:
        open(g + "/m", "wb").write(metin)
        if is_ == "imzala": subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", ek, "-rawin", "-in", g + "/m", "-out", g + "/i"], check=True)
        else: open(g + "/i", "wb").write(base64.b64decode(ek))
        i = base64.b64encode(open(g + "/i", "rb").read()).decode()
        ok = [os.path.basename(a) for a in glob.glob(D + "/overlay/etc/can-os/imza/*.pub") if not subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", a, "-rawin", "-in", g + "/m", "-sigfile", g + "/i"], capture_output=True).returncode]
    if not ok: print("UYARI: imza, overlay/etc/can-os/imza içindeki hiçbir anahtara uymuyor.")
    v = (i if once == "yok" else once + "," + i).encode().ljust(4096)
    with open(dosya, "r+b") as f: f.seek(m.offset_data); f.write(v)
    print("İmzalandı:", dosya, *ok)


if __name__ == "__main__":
    a = sys.argv[1:]; {"fark": fark, "paket": paket}.get(a[0], lambda *x: imza(a[0], *x))(*a[1:])
