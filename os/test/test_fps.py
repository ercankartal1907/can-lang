"""python3 -B test/test_fps.py"""
import os, sys, tempfile, unittest
K = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "overlay")
sys.path[:0] = [K + "/opt/oyun-merkezi", K + "/usr/lib/python3/dist-packages"]
os.environ["HOME"] = tempfile.mkdtemp(); os.environ.pop("XDG_CACHE_HOME", None)
import canos_ortak
canos_ortak.SISTEM = K + "/etc/can-os"
import donanim, fps

S = (1920, 1080, 60.0); KIP = [(1920, 1080, 60.0), (1600, 900, 60.0), (1280, 720, 60.0), (1024, 768, 60.0)]


def kaydet(f, kart, n=200):
    k = fps.KLASOR + "/steam-1"; os.makedirs(k, exist_ok=True)
    with open(k + "/a.csv", "w") as d: d.write("os,cpu,gpu\nx,y,z\nfps,frametime,cpu_load,gpu_load\n" + f"{f},1,50,{kart}\n" * n)


class Fps(unittest.TestCase):
    def setUp(self):
        donanim.ekran_kipleri = lambda: ("DP-1", S, KIP); fps.bildir = lambda m: self.m.append(m); self.m = []
        for d in (fps.KAYIT, donanim.PROFIL):
            if os.path.exists(d): os.remove(d)

    def test_akan_oyuna_dokunmaz(self):
        kaydet(75, 97); self.assertEqual(fps.bitti("steam-1", self.fail)["fps"], 75)

    def test_islemci_sinirliyorsa_sormaz(self):
        kaydet(30, 45); fps.bitti("steam-1", self.fail)

    def test_oner_kabul_ve_ise_yaramazsa_geri(self):
        kaydet(41, 98); fps.bitti("steam-1", lambda o, b: b == "1600x900" or b == "1280x720")
        b = donanim.profiller()["steam-1"]["boy"]; self.assertEqual(b, "1280x720")
        kaydet(42, 98); fps.bitti("steam-1", self.fail); self.assertNotIn("steam-1", {k for k, v in donanim.profiller().items() if v.get("boy")}); self.assertTrue(self.m)
        kaydet(41, 98); fps.bitti("steam-1", self.fail)            # ayni soru ikinci kez sorulmaz

    def test_ise_yararsa_kalir(self):
        kaydet(41, 98); fps.bitti("steam-1", lambda o, b: True); kaydet(62, 98); fps.bitti("steam-1", self.fail)
        self.assertEqual(donanim.profiller()["steam-1"]["boy"], "1280x720")

    def test_kisa_kayit(self):
        kaydet(20, 99, 10); self.assertIsNone(fps.bitti("steam-1", self.fail))


if __name__ == "__main__": unittest.main()
