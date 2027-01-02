"""Windows programını çalıştırmadan inceler: kaç bit, .NET mi, hangi parça eksik. Yalnız okur; ekran ve Wine gerektirmez."""
import fnmatch, glob, mmap, os, re, struct

WINE = "/opt/canos-wine/lib/wine"
MAKINE = {0x8664: 64, 0x14C: 32, 0xAA64: "arm", 0xA641: "arm", 0x1C4: "arm"}
HILE = {"easyanticheat": "Easy Anti-Cheat", "easyanticheat_eos_setup.exe": "Easy Anti-Cheat", "battleye": "BattlEye", "beservice.exe": "BattlEye", "beservice_x64.exe": "BattlEye", "gameguard": "GameGuard", "xigncode": "XIGNCODE", "vgc.exe": "Vanguard"}


def pe(yol):
    """{bit, net, dll:[...]} ya da None (Windows programı değil, 16 bit ya da bozuk)"""
    try:
        with open(yol, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
            if m[:2] != b"MZ": return None
            b = struct.unpack_from("<I", m, 60)[0]
            if m[b:b + 4] != b"PE\0\0": return None
            mak, bolum, _, _, _, ops, _ = struct.unpack_from("<HHIIIHH", m, b + 4)
            o = b + 24; pp = struct.unpack_from("<H", m, o)[0] == 0x20B; say = struct.unpack_from("<I", m, o + (108 if pp else 92))[0]
            dizin = lambda i: struct.unpack_from("<II", m, o + (112 if pp else 96) + 8 * i) if i < min(say, 16) else (0, 0)
            s = [struct.unpack_from("<IIII", m, o + ops + 40 * i + 8) for i in range(min(bolum, 96))]

            def yer(rva):
                for sanal, va, ham, d in s:
                    if va <= rva < va + max(sanal, ham): return rva - va + d
                raise ValueError
            r = {"bit": MAKINE.get(mak), "net": bool(dizin(14)[0]), "dll": []}; i = dizin(1)[0]
            if i:
                i = yer(i)
                for _ in range(512):
                    ad = struct.unpack_from("<I", m, i + 12)[0]
                    if not ad: break
                    a = yer(ad); r["dll"].append(m[a:a + 260].split(b"\0")[0].decode("latin-1").lower()); i += 20
            return r
    except (OSError, ValueError, struct.error, IndexError): return None


def net_surum(yol):
    """Yeni .NET ile yazılmış ve .NET'i yanında getirmeyen program: (çerçeve adı, "8.0") ya da None"""
    try:
        y = os.path.splitext(yol)[0] + ".runtimeconfig.json"
        if os.path.exists(y):
            with open(y, "rb") as f: t = f.read(65536)
        else:
            with open(yol, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:      # tek dosyalık program ayarı içinde taşır
                if m.find(b"hostfxr") < 0: return None
                i = m.find(b'"runtimeOptions"')
                if i < 0: return None
                t = m[i:i + 4096]
    except (OSError, ValueError): return None
    if b'"includedFrameworks"' in t: return None
    l = re.findall(rb'"name":\s*"(Microsoft\.(?:WindowsDesktop|NETCore|AspNetCore)\.App)",\s*"version":\s*"(\d+\.\d+)', t)
    return max(((a.decode(), v.decode()) for a, v in l), key=lambda x: x[0] == "Microsoft.WindowsDesktop.App", default=None)


def klasor_bul(ad, *klasorler):
    """Büyük küçük harf ayırmadan dosya arar"""
    for k in klasorler:
        try:
            for f in os.listdir(k):
                if f.lower() == ad: return f"{k}/{f}"
        except OSError: pass


def eksikler(yol, c, bilgi=None):
    """Programın ve yanında getirdiği DLL'lerin istediği, hiçbir yerde olmayan dosyalar. c: Wine'ın drive_c klasörü"""
    bilgi = bilgi or pe(yol)
    if not bilgi or bilgi["bit"] not in (32, 64): return []
    w = c + "/windows/"; sis = w + ("system32" if bilgi["bit"] == 64 else "syswow64"); k = os.path.dirname(yol)
    var = set()
    for d in (sis, w, WINE + ("/x86_64-windows" if bilgi["bit"] == 64 else "/i386-windows")):
        try: var |= {f.lower() for f in os.listdir(d)}
        except OSError: pass
    yan = {}
    try: yan = {f.lower(): f"{k}/{f}" for f in os.listdir(k)}
    except OSError: pass
    eksik, sira, gorulen = [], [bilgi], set()
    while sira and len(gorulen) < 2000:
        for d in sira.pop()["dll"]:
            if d in gorulen: continue
            gorulen.add(d)
            if d in yan:
                b = pe(yan[d])
                if b and len(gorulen) < 200: sira.append(b)
            elif d not in var and not d.startswith(("api-ms-win-", "ext-ms-")) and not glob.glob(f"{glob.escape(w)}winsxs/*/{glob.escape(d)}"): eksik.append(d)
    return eksik


def parca_bul(dll, parcalar):
    return next((p for p in parcalar if any(fnmatch.fnmatch(dll.lower(), k) for k in p["dll"])), None)


def kurulu(p, c): return all(glob.glob(f"{glob.escape(c)}/{v}") for v in p["var"])


def net_kurulu(n, bit, c):
    k = f"{c}/Program Files{'' if bit == 64 else ' (x86)'}/dotnet/shared/{n[0]}"
    try: return any(x.split(".")[0] == n[1].split(".")[0] for x in os.listdir(k))
    except OSError: return False


def hile_korumasi(yol):
    """Oyun klasöründe çekirdek düzeyinde hile koruması var mı? Adı ya da None"""
    try: return next((HILE[f.lower()] for f in os.listdir(os.path.dirname(yol)) if f.lower() in HILE), None)
    except OSError: return None


def gunluk_oku(metin):
    """Wine'ın hata satırlarından programın açılmasını engelleyen eksik dosyalar"""
    if "loader_init Importing dlls for" not in metin and "failed to load" not in metin: return []
    return list(dict.fromkeys(x.lower() for x in re.findall(r"import_dll Library (\S+) \(which is needed by", metin) if not x.lower().startswith(("api-ms-win-", "ext-ms-"))))
