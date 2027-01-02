"""python3 -B test/test_oyun_merkezi.py : paket kurma, dogrulama ve ayar secimi."""
from unittest import mock
import hashlib, json, os, subprocess, sys, tarfile, tempfile, time, unittest, zipfile
K = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "overlay")
sys.path[:0] = [K + "/opt/oyun-merkezi", K + "/usr/lib/python3/dist-packages"]
os.environ["HOME"] = tempfile.mkdtemp()
import canos_ortak
canos_ortak.SISTEM = K + "/etc/can-os"
import bilgisayar_testi as bt, donanim, oyunlar, steamayar


def paket(dosyalar):
    yol = os.path.join(tempfile.mkdtemp(), "o.canoyun")
    with zipfile.ZipFile(yol, "w") as z:
        for ad, ic in dosyalar.items():
            z.writestr(ad, ic if isinstance(ic, (str, bytes)) else json.dumps(ic))
    return yol


class BilgisayarTesti(unittest.TestCase):
    def test_surucusuz_parca(self):
        m = ("01:00.0 VGA compatible controller: NVIDIA AD107 (rev a1)\n\tKernel driver in use: nvidia\n"
             "05:00.0 Ethernet controller: Realtek RTL8125 (rev 0c)\n\tSubsystem: x\n00:01.0 Host bridge: AMD\n")
        self.assertEqual(bt.surucusuz(m), ["Realtek RTL8125"])

    def test_internet(self):
        with mock.patch.object(bt, "calistir", return_value=(0, "")):
            self.assertEqual(bt.internet()[0], bt.KOTU)
        with mock.patch.object(bt, "calistir", return_value=(0, "default via 1.1.1.1 dev enp5s0 proto dhcp\n")):
            self.assertEqual(bt.internet(ac=mock.Mock(side_effect=OSError))[0], bt.KOTU)

    def test_kart_ve_islemci_cizimi(self):
        for ad, tur, beklenen in (("NVIDIA GeForce RTX 4060", "DiscreteGpu", bt.IYI), ("llvmpipe (LLVM)", "Cpu", bt.KOTU)):
            with mock.patch.object(bt, "cizim", return_value=(5000, f"Selected GPU 0: {ad}, type: {tur}")):
                self.assertEqual(bt.uc_boyut()[0], beklenen)

    def test_bozuk_sinama_digerlerini_durdurmaz(self):
        self.assertEqual(bt.guvenli(mock.Mock(side_effect=ValueError))[0], bt.DIKKAT)


class Paket(unittest.TestCase):
    T = {"kimlik": "deneme", "ad": "Deneme", "calistir": "oyna.sh"}

    def test_kur_ve_guncelle(self):
        for ad in ("Deneme", "Deneme 2"):
            self.assertEqual(oyunlar.can_kur(paket({"oyun.json": {**self.T, "ad": ad}, "oyna.sh": "#!/bin/sh\n"})), ad)
            self.assertEqual([o["ad"] for o in oyunlar.can_oyunlari()], [ad])
        self.assertTrue(os.access(oyunlar.can_oyunlari()[0]["yol"], os.X_OK))
        self.assertEqual(os.listdir(oyunlar.CAN_DIZIN[1]), ["deneme"])

    def test_web_oyunu(self):
        oyunlar.can_kur(paket({"oyun.json": {"kimlik": "aweb", "ad": "A", "tur": "web", "calistir": "www/index.html"}, "www/index.html": "x"}))
        self.assertEqual(oyunlar.can_oyunlari()[0]["komut"],
                         ["canos-web-oyun", "aweb", os.path.realpath(oyunlar.CAN_DIZIN[1] + "/aweb"), "www/index.html"])
        oyunlar.shutil.rmtree(oyunlar.CAN_DIZIN[1] + "/aweb")

    def test_kotu_paketler(self):
        for d in ({"../kac": "x", "oyun.json": self.T}, {"oyun.json": {**self.T, "calistir": "/bin/sh"}},
                  {"oyun.json": {**self.T, "kimlik": "../x"}, "oyna.sh": ""}, {"oyun.json": self.T}, {"baska": ""}):
            with self.assertRaises((ValueError, OSError)):
                oyunlar.can_kur(paket(d))
        self.assertFalse([k for k in os.listdir(oyunlar.CAN_DIZIN[1]) if k.startswith(".")])


class Ayar(unittest.TestCase):
    def test_sinir_ekrani_gecmez(self):
        for hz, beklenen in ((24, 24), (30, 30), (60, 45), (144, 72)):
            self.assertEqual(donanim.ayar_sec("serin", [], hz)[1]["fps"], f"{beklenen} FPS")
        self.assertEqual(donanim.ayar_sec("serin", [], 60, profil={"kare": 144})[0]["DXVK_FRAME_RATE"], "60")

    def test_profil(self):
        o = donanim.ayar_sec("dengeli", [], 60, profil={"mod": "akici", "fsr": "quality"})[0]
        self.assertEqual(o, {"WINE_FULLSCREEN_FSR": "1", "WINE_FULLSCREEN_FSR_MODE": "quality"})
        self.assertNotIn("DXVK_FRAME_RATE", donanim.ayar_sec("serin", [], 60, profil={"kare": 0})[0])
        donanim.profil_yaz("steam-1", {"kare": 40})
        self.assertEqual(donanim.profiller(), {"steam-1": {"kare": 40}})
        donanim.profil_yaz("steam-1", {})
        self.assertEqual(donanim.profiller(), {})

    def test_fsr_onerisi(self):
        for vram, g, y, beklenen in ((8188, 3840, 2160, "quality"), (8188, 1920, 1080, ""), (4096, 3840, 2160, "performance"),
                                     (24576, 3840, 2160, ""), (0, 3840, 2160, ""), (8188, 0, 0, "")):
            self.assertEqual(donanim.fsr_onerisi(vram, g * y), beklenen, (vram, g))

    def test_ekran(self):
        tv = "HDMI-0 connected {}3840x2160+{}+0 (normal left) 1mm x 1mm\n   3840x2160     60.00*+  50.00  \n   1920x1080    119.88    60.00  \n"
        mon = "DP-0 connected {}2560x1440+{}+0 (normal left) 1mm x 1mm\n   2560x1440     60.00 + 239.97*  \nDP-1 disconnected (normal left)\n"
        bas = "Screen 0: minimum 8 x 8, current 6400 x 2160, maximum 32767 x 32767\n"
        for metin, beklenen in ((tv.format("primary ", 0) + mon.format("", 3840), (3840, 2160, 60)),
                                (tv.format("", 0) + mon.format("primary ", 3840), (2560, 1440, 240)),
                                (tv.format("", 2560) + mon.format("", 0), (2560, 1440, 240)),
                                (tv.format("", 0), (3840, 2160, 60)), ("", (0, 0, 60))):
            with mock.patch.object(donanim.subprocess, "run", return_value=mock.Mock(stdout=bas + metin)):
                self.assertEqual(donanim.ekran(), beklenen)

    def test_ara_kare(self):
        katman = os.path.join(tempfile.mkdtemp(), "k.json")
        with open(katman, "w") as f:
            f.write('"VK_LAYER_NV_present"')
        donanim.NV_KATMAN = katman
        for ad, uygun in (("NVIDIA GeForce RTX 4060", True), ("NVIDIA GeForce RTX 5090 Laptop GPU", True), ("NVIDIA GeForce RTX 4070 Ti SUPER", True),
                          ("NVIDIA GeForce RTX 3090", False), ("NVIDIA GeForce GTX 1650", False), ("NVIDIA RTX 4000 Ada", False)):
            self.assertEqual(donanim.ara_kare_uygun([(ad, 8192, "nvidia")]), uygun, ad)
        o = donanim.ayar_sec("dengeli", [("RTX 4060", 8192, "nvidia")], 144, profil={"ara": 1})[0]
        self.assertEqual((o["NVPRESENT_ENABLE_SMOOTH_MOTION"], o["DXVK_FRAME_RATE"]), ("1", "72"))
        o = donanim.ayar_sec("dengeli", [("RTX 4060", 8192, "nvidia")], 60, profil={"ara": 1, "kare": 144})[0]
        self.assertEqual((o.get("NVPRESENT_ENABLE_SMOOTH_MOTION"), o["DXVK_FRAME_RATE"]), (None, "60"))
        o = donanim.ayar_sec("dengeli", [("RTX 3090", 24576, "nvidia")], 144, profil={"ara": 1})[0]
        self.assertEqual((o.get("NVPRESENT_ENABLE_SMOOTH_MOTION"), o["DXVK_FRAME_RATE"]), (None, "144"))

    def test_her_donanim(self):
        rtx, igpu = ("RTX", 4096, "nvidia"), ("Intel", 0, "i915")
        o, b = donanim.ayar_sec("dengeli", [rtx, igpu], 144)
        self.assertEqual((o["DXVK_FRAME_RATE"], o["__GLX_VENDOR_LIBRARY_NAME"], b["doku"]), ("144", "nvidia", "Orta"))
        o, b = donanim.ayar_sec("akici", [("3090", 24576, "nvidia"), igpu], 165, True)
        self.assertEqual((o, b["doku"]), ({"__GL_SHADER_DISK_CACHE_SKIP_CLEANUP": "1", "MESA_SHADER_CACHE_MAX_SIZE": "5G"}, "Ultra"))
        self.assertEqual(donanim.ayar_sec("serin", [], 60)[1], {"fps": "45 FPS", "doku": "Orta"})


HESAP = '''"UserLocalConfigStore"
{
\t"Software"
\t{
\t\t"valve"
\t\t{
\t\t\t"Steam"
\t\t\t{
\t\t\t\t"apps"
\t\t\t\t{
\t\t\t\t\t"10"
\t\t\t\t\t{
\t\t\t\t\t\t"LastPlayed"\t\t"5"
\t\t\t\t\t}
\t\t\t\t\t"20"
\t\t\t\t\t{
\t\t\t\t\t\t"LaunchOptions"\t\t"A=\\"x y\\" %command% -novid"
\t\t\t\t\t}
\t\t\t\t}
\t\t\t}
\t\t}
\t}
\t"son"\t\t"{ \\\\ }"
}
'''


class Steam(unittest.TestCase):
    def setUp(self):
        self.kok = tempfile.mkdtemp()
        for d in ("steamapps", "config", "userdata/7/config", "compatibilitytools.d/GE-Proton9-27", "compatibilitytools.d/GE-Proton11-16-x86_64"):
            os.makedirs(os.path.join(self.kok, d))
        for d in ("GE-Proton9-27", "GE-Proton11-16-x86_64"):
            open(os.path.join(self.kok, "compatibilitytools.d", d, "proton"), "w").close()
        self.hesap, self.genel = self.kok + "/userdata/7/config/localconfig.vdf", self.kok + "/config/config.vdf"
        self.yaz(self.hesap, HESAP)
        self.yaz(self.genel, '"InstallConfigStore"\n{\n\t"Software"\n\t{\n\t}\n}\n')
        oyunlar.STEAM[:] = [self.kok]
        steamayar.steam_acik = lambda: False
        for k in list(donanim.profiller()):
            donanim.profil_yaz(k, {})

    def yaz(self, yol, ic):
        with open(yol, "w") as f:
            f.write(ic)

    def secenek(self, kimlik):
        return steamayar.vdf_oku(open(self.hesap).read(), steamayar.UYG + [kimlik, "LaunchOptions"])

    def test_bagla(self):
        for k in ("10", "20", "30"):
            donanim.profil_yaz("steam-" + k, {"kare": 40})
        self.assertFalse(steamayar.bagli("10"))
        self.assertTrue(steamayar.uygula())
        self.assertEqual(self.secenek("10"), steamayar.CAGRI)
        self.assertEqual(self.secenek("20"), f'A="x y" {steamayar.CAGRI} -novid')
        self.assertEqual(self.secenek("30"), steamayar.CAGRI)
        self.assertTrue(steamayar.bagli("30"))
        yeni = open(self.hesap).read()
        self.assertEqual(steamayar.vdf_oku(yeni, ["UserLocalConfigStore", "son"]), "{ \\ }")
        self.assertEqual([s for s in HESAP.splitlines() if s not in yeni.splitlines()], [s for s in HESAP.splitlines() if "LaunchOptions" in s])
        self.assertEqual(open(self.hesap + ".canos-yedek").read(), HESAP)
        steamayar.uygula()
        self.assertEqual(open(self.hesap).read(), yeni)      # ikinci kez bir sey degistirmez

    def test_ayarsiz_oyunlar(self):
        for k in ("10", "20", "40"):
            self.yaz(f"{self.kok}/steamapps/appmanifest_{k}.acf", f'"AppState"\n{{\n"appid" "{k}"\n"name" "O{k}"\n}}\n')
            if k != "40":
                os.makedirs(f"{self.kok}/steamapps/compatdata/{k}")
        self.assertTrue(steamayar.uygula())
        self.assertEqual((self.secenek("10"), self.secenek("20"), self.secenek("40")),
                         (steamayar.CAGRI, 'A="x y" %command% -novid', None))  # kullanicinin secenegine dokunulmaz

    def test_acik_steam_ve_bozuk_dosya(self):
        donanim.profil_yaz("steam-10", {"kare": 40})
        steamayar.steam_acik = lambda: True
        self.assertFalse(steamayar.uygula())
        steamayar.steam_acik = lambda: False
        for bozuk in (HESAP[:200], "", HESAP + "}"):
            self.yaz(self.hesap, bozuk)
            self.assertFalse(steamayar.uygula())
            self.assertEqual(open(self.hesap).read(), bozuk)

    def test_fsr_araci(self):
        self.assertEqual(steamayar.ge_kurulu(), ["GE-Proton11-16-x86_64", "GE-Proton9-27"])
        donanim.profil_yaz("steam-10", {"fsr": "quality", "arac": "GE-Proton11-16-x86_64"})
        steamayar.uygula()
        self.assertEqual(steamayar.vdf_oku(open(self.genel).read(), steamayar.ARAC + ["10", "name"]), "GE-Proton11-16-x86_64")

    def test_ge_indir(self):
        ic = tempfile.mkdtemp()
        os.makedirs(ic + "/GE-Proton12-1-x86_64")
        self.yaz(ic + "/GE-Proton12-1-x86_64/proton", "x")
        ad = ic + "/GE-Proton12-1-x86_64.tar.gz"
        with tarfile.open(ad, "w:gz") as t:
            t.add(ic + "/GE-Proton12-1-x86_64", "GE-Proton12-1-x86_64")
        ozet = hashlib.sha512(open(ad, "rb").read()).hexdigest()
        self.yaz(ic + "/surum", json.dumps({"assets": [{"name": n, "browser_download_url": f"file://{ic}/{n}"} for n in (
            "GE-Proton12-1-aarch64.tar.gz", "GE-Proton12-1-x86_64.tar.gz", "GE-Proton12-1-x86_64.sha512sum")]}))
        steamayar.GE_SURUM = f"file://{ic}/surum"
        self.yaz(ic + "/GE-Proton12-1-x86_64.sha512sum", "0" * 128 + "  x\n")
        with self.assertRaises(ValueError):
            steamayar.ge_indir()
        self.assertEqual(len(steamayar.ge_kurulu()), 2)
        self.yaz(ic + "/GE-Proton12-1-x86_64.sha512sum", ozet + "  x\n")
        self.assertEqual(steamayar.ge_indir(), "GE-Proton12-1-x86_64")
        self.assertEqual(steamayar.ge_kurulu()[0], "GE-Proton12-1-x86_64")
        self.assertFalse([d for d in os.listdir(self.kok) if d.startswith(".canos")])

    def test_betik(self):
        """Steam gibi: genel ayar ortamda, oyun ayari onu degistirir; ayar yoksa genel ayar kalir."""
        donanim.profil_yaz("steam-10", {"mod": "akici"})
        betik = open(K + "/usr/local/bin/canos-oyun-ayar").read().replace("/opt/oyun-merkezi/donanim.py", self.kok + "/d.py")
        self.yaz(self.kok + "/d.py", f"import sys, runpy\nsys.path[:0] = [{K + '/usr/lib/python3/dist-packages'!r}]\nimport canos_ortak\n"
                 f"canos_ortak.SISTEM = {K + '/etc/can-os'!r}\nrunpy.run_path({K + '/opt/oyun-merkezi/donanim.py'!r}, run_name='__main__')")
        ortak = {**os.environ, "DXVK_FRAME_RATE": "60"}
        for kimlik, beklenen in (("10", ""), ("99", "60")):
            c = subprocess.run(["sh", "-c", betik, "x", "sh", "-c", "echo $DXVK_FRAME_RATE"], env={**ortak, "SteamAppId": kimlik},
                               capture_output=True, text=True)
            self.assertEqual(c.stdout.strip(), beklenen, c.stderr)
        # Betik yoksa oyun yine acilir
        c = subprocess.run(["sh", "-c", steamayar.CAGRI.replace("%command%", "echo acildi")], env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
        self.assertEqual(c.stdout.strip(), "acildi")

    def test_oyun_cozunurlugu(self):
        """Ekran yalniz oyun acikken kuculur; oyun cokse de, betik oldurulse de eski haline doner."""
        kutuk, k = self.kok + "/kutuk", self.kok + "/bin/"
        os.makedirs(k)
        self.yaz(self.kok + "/x.txt", "Screen 0: minimum 8 x 8\nHDMI-0 connected primary 1920x1080+0+0 (normal) 1mm x 1mm\n"
                 "   3840x2160     30.00\n   1920x1080     60.00*+  120.00\n   1600x900      60.00    59.94\n   1280x1024     60.00\n   1280x720     50.00\n   640x360      60.00\n")
        self.yaz(k + "xrandr", f'#!/bin/sh\n[ "$1" = --current ] && exec cat {self.kok}/x.txt\necho "$*" >> {kutuk}\n')
        self.yaz(k + "canos-oyun-an", open(K + "/usr/local/bin/canos-oyun-an").read())
        self.yaz(self.kok + "/d.py", f"import sys, runpy\nsys.path[:0] = [{K + '/usr/lib/python3/dist-packages'!r}]\nimport canos_ortak\n"
                 f"canos_ortak.SISTEM = {K + '/etc/can-os'!r}\nrunpy.run_path({K + '/opt/oyun-merkezi/donanim.py'!r}, run_name='__main__')")
        for d in ("xrandr", "canos-oyun-an"):
            os.chmod(k + d, 0o755)
        betik = open(K + "/usr/local/bin/canos-oyun-ayar").read().replace("/opt/oyun-merkezi/donanim.py", self.kok + "/d.py")
        ortam = {**os.environ, "PATH": k + ":" + os.environ["PATH"], "XDG_RUNTIME_DIR": self.kok, "SteamAppId": "77"}
        kucuk, eski = "--output HDMI-0 --mode 1600x900 --rate 60.00", "--output HDMI-0 --mode 1920x1080 --rate 60.00"

        def oyna(oyun):
            open(kutuk, "w").close()
            c = subprocess.run(["sh", "-c", betik, "x", "sh", "-c", oyun], env=ortam, capture_output=True, text=True)
            return c, open(kutuk).read().splitlines()
        donanim.profil_yaz("steam-77", {"boy": "1600x900"})
        c, satir = oyna("exit 7")
        self.assertEqual((c.returncode, satir), (7, [kucuk, eski]))
        self.assertEqual(oyna("kill -SEGV $$")[1], [kucuk, eski])
        self.assertEqual(oyna("kill -KILL $PPID; sleep .2")[1], [kucuk])
        subprocess.run(["sh", k + "canos-oyun-an", "bitir"], env=ortam)
        self.assertEqual(open(kutuk).read().splitlines(), [kucuk, eski])
        for boy in ("1280x1024", "640x360", "1x1; echo kotu"):  # ekranin vermedigi ya da oranina uymayan kip denenmez
            donanim.profil_yaz("steam-77", {"boy": boy})
            self.assertEqual(oyna("true")[1], [])

        # Steam disi oyun: baslatici kapanip oyun surerken ekran kucuk kalir; surec oldurulurse bekci geri alir
        del ortam["SteamAppId"]; ortam["CANOS_OYUN"] = "windows-abc"
        donanim.profil_yaz("windows-abc", {"boy": "1600x900"})
        t = time.monotonic(); _, satir = oyna("sleep 3 >/dev/null 2>&1 & exit 0")
        self.assertEqual(satir, [kucuk, eski]); self.assertGreater(time.monotonic() - t, 3)
        ortam["XDG_CACHE_HOME"] = self.kok + "/onbellek"; mod = self.kok + "/onbellek/canos-oyun-an"
        self.assertEqual(oyna(f"mkdir -p {os.path.dirname(mod)}; echo false > {mod}; kill -KILL $PPID; sleep .2")[1], [kucuk])
        bekle = time.monotonic() + 15
        while time.monotonic() < bekle and (os.path.exists(mod) or len(open(kutuk).read().splitlines()) < 2): time.sleep(.2)
        self.assertEqual(open(kutuk).read().splitlines(), [kucuk, eski]); self.assertFalse(os.path.exists(mod))
        # Iki oyun: once kapanan, ekrani son kucultenin elinden almaz
        self.yaz(self.kok + "/canos-oyun-ekran", "--eski"); self.yaz(self.kok + "/canos-oyun-ekran.kim", "b"); open(kutuk, "w").close()
        for kim, beklenen in (("a", []), ("b", ["--eski"])):
            subprocess.run(["sh", k + "canos-oyun-an", "ekran", kim], env=ortam); self.assertEqual(open(kutuk).read().splitlines(), beklenen)

    def test_exe_ayni_adi_hesaplar(self):
        import importlib.machinery, importlib.util
        oyunlar.windows_ekle("/tmp/Oyun.exe"); open("/tmp/Oyun.exe", "a").close()
        kaynak = open(K + "/usr/local/bin/canos-exe", encoding="utf-8").read().replace("sys.exit(main())", "").replace('"/opt/canos-windows"', repr(K + "/opt/canos-windows"))
        ad = {}; exec(compile(kaynak, "canos-exe", "exec"), ad)
        self.assertEqual(ad["oyun"]("/tmp/Oyun.exe"), oyunlar.anahtar({"tur": "windows", "yol": "/tmp/Oyun.exe"}))
        self.assertIsNone(ad["oyun"]("/tmp/baska.exe"))


unittest.main(warnings='ignore')
