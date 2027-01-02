#!/usr/bin/env python3
"""Windows programı inceleme ve kısayol çevirme: python3 -B test/test_windows.py  (Wine çalıştırmaz)"""
import json, os, struct, sys, tempfile
E = tempfile.mkdtemp(); os.environ.update(HOME=E, WINEPREFIX=E + "/w", XDG_RUNTIME_DIR=E)
K = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/overlay/"; sys.path.insert(0, K + "opt/canos-windows")
import incele as I, kum
L = json.load(open(K + "etc/can-os/windows-parcalari.json"))["parcalar"]; I.WINE = E + "/yok"; C = E + "/w/drive_c"


def exe(y, mak=0x8664, dll=(), net=False, son=b""):
    pp = mak != 0x14C; b = bytearray(0x1000); b[:2] = b"MZ"; struct.pack_into("<I", b, 60, 128); b[128:132] = b"PE\0\0"; ops = 240 if pp else 224
    struct.pack_into("<HHIIIHH", b, 132, mak, 1, 0, 0, 0, ops, 0); o = 152; struct.pack_into("<H", b, o, 0x20B if pp else 0x10B); struct.pack_into("<I", b, o + (108 if pp else 92), 16); d = o + (112 if pp else 96)
    struct.pack_into("<II", b, d + 8, 0x1000 if dll else 0, 40); struct.pack_into("<II", b, d + 112, 0x1000 if net else 0, 72); struct.pack_into("<IIII", b, o + ops + 8, 0xC00, 0x1000, 0xC00, 0x400); a = 0xA00
    for i, n in enumerate(dll): struct.pack_into("<I", b, 0x400 + 20 * i + 12, 0x1000 + a - 0x400); b[a:a + len(n) + 1] = n.encode() + b"\0"; a += len(n) + 1
    os.makedirs(os.path.dirname(y), exist_ok=True); open(y, "wb").write(bytes(b) + son); return y


p = exe(E + "/p/a.exe", dll=["KERNEL32.dll", "MFC140U.dll", "yan.dll", "api-ms-win-crt-x.dll", "ozel.dll"]); exe(E + "/p/Yan.dll", dll=["MSVCR120.dll", "kernel32.dll"])
os.makedirs(C + "/windows/system32"); open(C + "/windows/system32/kernel32.dll", "w").close()
assert I.pe(p)["bit"] == 64 and set(I.eksikler(p, C)) == {"mfc140u.dll", "ozel.dll", "msvcr120.dll"}
assert [I.parca_bul(d, L) and I.parca_bul(d, L)["kimlik"] for d in ("mfc140u.dll", "MSVCR120.dll", "ozel.dll", "mscoree.dll")] == ["vc14", "vc12", None, "mono"]
assert I.pe(exe(E + "/p/b.exe", 0x14C, net=True))["net"] and I.pe(exe(E + "/p/c.exe", 0xAA64))["bit"] == "arm"
for i, h in enumerate((b"", b"MZ", b"MZ" + b"\0" * 70, b"PK\3\4", b"MZ" + b"\xff" * 200)):
    y = f"{E}/p/bozuk{i}.exe"; open(y, "wb").write(h); assert I.pe(y) is None
a = b'hostfxr.dll {"runtimeOptions": {"frameworks": [{"name": "Microsoft.NETCore.App", "version": "9.0.0"}, {"name": "Microsoft.WindowsDesktop.App", "version": "9.0.1"}]}}'
assert I.net_surum(exe(E + "/p/d.exe", son=a)) == ("Microsoft.WindowsDesktop.App", "9.0") and I.net_surum(exe(E + "/p/e.exe", son=a.replace(b"frameworks", b"includedFrameworks"))) is None
open(E + "/p/a.runtimeconfig.json", "w").write('{"runtimeOptions":{"framework":{"name":"Microsoft.NETCore.App","version":"8.0.0"}}}'); assert I.net_surum(p) == ("Microsoft.NETCore.App", "8.0")
assert not I.net_kurulu(("Microsoft.NETCore.App", "8.0"), 64, C); os.makedirs(C + "/Program Files/dotnet/shared/Microsoft.NETCore.App/8.0.11"); assert I.net_kurulu(("Microsoft.NETCore.App", "8.0"), 64, C)
os.mkdir(E + "/p/EasyAntiCheat"); assert I.hile_korumasi(p) == "Easy Anti-Cheat"
g = 'err:module:import_dll Library X.dll (which is needed by L"C:\\\\a.exe") not found\n'; assert I.gunluk_oku(g) == [] and I.gunluk_oku(g + 'err:module:loader_init Importing dlls for L"C:\\\\a.exe" failed, status c0000135\n') == ["x.dll"]
# kısayol: iki kat kaçışlı yol geri çözülüyor, yeni Exec satırı aynı yolu veriyor
y = kum.KOK + "/menu/applications/wine/Programs/Oyun/Güzel Oyun.desktop"; os.makedirs(os.path.dirname(y)); w = r"C:\ProgramData\Start Menu\Programs\Oyun\Güzel Oyun (x64).lnk"
import re
open(y, "w").write('[Desktop Entry]\nName=Güzel Oyun\nExec=env "WINEPREFIX=/home/can/.wine" wine ' + re.sub(r"([\\ ()])", r"\\\1", w).replace("\\", "\\\\") + "\nType=Application\nIcon=AB_oyun.0\n"); open(os.path.dirname(y) + "/Uninstall Oyun.desktop", "w").write("x")
assert kum._coz('"' + w.replace("\\", "\\" * 4) + '"') == w
kum.subprocess = type("S", (), {"run": staticmethod(lambda *a, **k: type("R", (), {"stdout": ""}))})
assert kum.menu() == ["Güzel Oyun"] and kum.menu() == []
try: import gi; from gi.repository import GLib
except ImportError: GLib = None
if GLib: k = GLib.KeyFile(); k.load_from_file(kum.kurulu_programlar()[0][2], 0); assert GLib.shell_parse_argv(k.get_string("Desktop Entry", "Exec"))[1] == ["canos-exe", w]
os.remove(y); kum.menu(); assert kum.kurulu_programlar() == []
# kapalı alan: gizli klasörler maskeli, Wine klasörü açık
os.makedirs(E + "/.mozilla"); open(E + "/.bash_history", "w").close(); kum.EV = E; k = " ".join(kum.kum("x")); assert f"--tmpfs {E}/.mozilla" in k and f"/dev/null {E}/.bash_history" in k and f"--tmpfs {kum.KOK}" not in k
for q in L:
    for f in q["dosya"]: assert f["url"].startswith("https://") and len(f.get("sha256", "0" * 64)) == 64
print("test_windows: tamam")
