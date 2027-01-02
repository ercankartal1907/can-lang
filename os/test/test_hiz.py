"""Hız ve Görüntü denemeleri: ekran, internet ve root gerektirmez."""
import json, os, re, subprocess, sys, tempfile, unittest, xml.dom.minidom
K = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "overlay"); EV = tempfile.mkdtemp(); os.environ["HOME"] = EV
sys.path[:0] = [K + "/opt/canos-hiz", K + "/opt/oyun-merkezi", K + "/usr/lib/python3/dist-packages"]
import canos_ortak; canos_ortak.SISTEM = K + "/etc/can-os"; canos_ortak.KULLANICI = EV + "/.config/can-os"
import ag, donanim, goruntu, olc
KAPI = K + "/usr/lib/canos/hiz-kapi"


def kapi(kok, *k):
    r = subprocess.run([sys.executable, "-I", KAPI], input="\n".join(k) + "\n", capture_output=True, text=True, env={**os.environ, "CANOS_HIZ_TEST": "1", "CANOS_HIZ_KOK": kok}); return r.stdout.splitlines()[1:]


def koy(y, d):
    os.makedirs(os.path.dirname(y), exist_ok=True)
    with open(y, "wb" if isinstance(d, bytes) else "w") as f: f.write(d)
def al(y):
    with open(y) as f: return f.read()


class Kapi(unittest.TestCase):
    def test_islemci_gider_gelir(self):
        k = tempfile.mkdtemp(); p = k + "/sys/devices/system/cpu/cpufreq/policy0/"
        koy(p + "scaling_available_governors", "performance powersave"); koy(p + "scaling_governor", "powersave"); koy(p + "energy_performance_preference", "balance_performance")
        koy(k + "/sys/firmware/acpi/platform_profile_choices", "low-power balanced performance"); koy(k + "/sys/firmware/acpi/platform_profile", "balanced")
        self.assertEqual(kapi(k, "islemci-hizli", "islemci-hizli"), ["tamam 2/2"] * 2); self.assertEqual(al(p + "scaling_governor"), "performance"); self.assertTrue(os.path.lexists(k + "/etc/systemd/system/multi-user.target.wants/canos-hiz.service"))
        kapi(k, "islemci-geri"); self.assertEqual((al(p + "scaling_governor"), al(k + "/sys/firmware/acpi/platform_profile"), al(p + "energy_performance_preference")), ("powersave", "balanced", "balance_performance"))
        self.assertFalse(os.path.exists(k + "/var/lib/canos/hiz/islemci.json")); self.assertFalse(os.path.lexists(k + "/etc/systemd/system/multi-user.target.wants/canos-hiz.service"))

    def test_kotu_girdi(self):
        k = tempfile.mkdtemp(); u = "0" * 8 + "-0000-0000-0000-" + "0" * 12
        for x in ("rm -rf /", "dns x 1.1.1.1", f"dns {u} 1.1.1.1;reboot", f"wifi {u} sil", f"kuyruk ../x {u} 1000 1000", f"kuyruk lo {u} 1000 9;9", "kuyruk lo", f"dns {u}"): self.assertTrue(kapi(k, x)[0].startswith("hata"), x)

    def test_ram(self):
        k = tempfile.mkdtemp(); a = bytearray(0x28); a[0], a[1] = 17, 0x28
        for o, v in ((0x0C, 8192), (0x15, 3200), (0x20, 2133)): a[o:o + 2] = v.to_bytes(2, "little")
        bos = bytearray(a); bos[0x0C:0x0E] = b"\0\0"
        koy(k + "/sys/firmware/dmi/tables/DMI", bytes(a) + b"DIMM0\0\0" + bytes(bos) + b"\0\0" + b"\x7f\x04\0\0\0\0"); r = json.loads(kapi(k, "ram")[0][6:])
        self.assertEqual(r, [[8192, 3200, 2133]]); self.assertEqual(olc.ram_sorunu(r)["kimlik"], "xmp"); self.assertEqual(olc.ram_sorunu([[8192, 3200, 3200]])["kimlik"], "tek"); self.assertIsNone(olc.ram_sorunu([[8192, 3200, 3200]] * 2))


W = "*:Ev:6:2437 MHz:80:130 Mbit/s\n :Ev:44:5220 MHz:70:540 Mbit/s\n :Kom\\:su:6:2437 MHz:70:130 Mbit/s\n :B:7:2442 MHz:60:130 Mbit/s\n :C:1:2412 MHz:20:54 Mbit/s"


class Ag(unittest.TestCase):
    def olcum(self, **k):
        g = lambda o: {"orta": o, "kotu": o, "kayip": 0}
        return {"bag": {"aygit": "eth0", "uuid": "u", "gecit": "192.168.1.1", "dns": ["192.168.1.1"], "tur": "ethernet"}, "bos": g(10), "ev": g(1), "dns": 12, "dns_en": "Google", "dns_hiz": 10, "inen": 50.0, "giden": 5.0, "inen_g": g(15), "giden_g": g(20), "modem": {"hat": None}, **k}

    def test_wifi(self):
        l = ag.wifi_oku(W); b = l[0]; self.assertEqual(l[2]["ad"], "Kom:su"); self.assertTrue(ag.bes_ghz(l, b)); self.assertEqual(ag.kanal_oner(l, b), 11 if False else 1)

    def test_aday(self):
        self.assertEqual(ag.aday(self.olcum()), []); self.assertEqual(ag.aday(self.olcum(giden_g={"orta": 200, "kotu": 300}, dns=60)), ["dns", "kuyruk"]); self.assertEqual(ag.modem_onerisi(self.olcum()), [])
        self.assertIn("QoS", ag.modem_onerisi(self.olcum(giden_g={"orta": 200, "kotu": 300}))[0][0]); self.assertIn("Hat ile", ag.modem_onerisi(self.olcum(modem={"hat": (100.0, 8.0)}))[0][0])

    def test_ise_yaramayan_geri(self):
        k = []; ag.time.sleep, e = (lambda s: None), ag.time.sleep; h, g = ag.hat, ag.gecikme
        try:
            o = self.olcum(giden_g={"orta": 200, "kotu": 300}); ag.gecikme = lambda *a, **b: {"orta": 10, "kotu": 10}; ag.hat = lambda a, y, *b: (49.0 if y == "inen" else 4.5, {"orta": 190, "kotu": 200})
            self.assertFalse(ag.duzelt(o, k.append)[0][3]); self.assertEqual(k, ["kuyruk eth0 u 45000 4500", "kuyruk-geri"]); k.clear()
            ag.hat = lambda a, y, *b: (45.0 if y == "inen" else 4.5, {"orta": 18, "kotu": 20}); self.assertTrue(ag.duzelt(o, k.append)[0][3]); self.assertEqual(len(k), 1)
        finally: ag.time.sleep, ag.hat, ag.gecikme = e, h, g


class Goruntu(unittest.TestCase):
    def test_kademe(self):
        self.assertEqual([len(goruntu.kademeler(k)) for k in ([], [("RTX 3050", 4096, "nvidia")], [("Intel", 0, "i915")], [("NVIDIA", 0, "nouveau")])], [0, 2, 1, 0])

    def test_keskinlik(self):
        donanim.VKBASALT = __file__; o = donanim.ayar_sec("dengeli", [("RTX 3050", 4096, "nvidia")], 144, True, {"keskin": "guclu"})[0]
        self.assertEqual(o["ENABLE_VKBASALT"], "1"); self.assertIn("casSharpness = 0.7", al(o["VKBASALT_CONFIG_FILE"])); self.assertNotIn("ENABLE_VKBASALT", donanim.ayar_sec("dengeli", [], 60)[0]); self.assertIn("ENABLE_VKBASALT", donanim.YONETILEN)

    def test_basit_resim(self):
        from PIL import Image
        y = EV + "/a b.png"; Image.new("RGBA", (40, 30), (200, 10, 10, 128)).save(y); s, t = goruntu.guzellestir(y, 2, yapay=False); s2 = goruntu.guzellestir(y, 2, yapay=False)[0]
        self.assertEqual((t, Image.open(s).size, Image.open(s).mode), ("basit", (80, 60), "RGBA")); self.assertNotEqual(s, s2); self.assertTrue(os.path.exists(y))


class Kit(unittest.TestCase):
    def test_xml_ve_kabuk(self):
        for f in ("etc/xdg/Thunar/uca.xml", "usr/share/polkit-1/actions/org.canos.policy"): xml.dom.minidom.parse(f"{K}/{f}")
        for f in ("usr/local/bin/can-tv", "usr/local/bin/canos-hiz", "etc/NetworkManager/dispatcher.d/60-canos-hiz"): self.assertEqual(subprocess.run(["sh", "-n", f"{K}/{f}"]).returncode, 0)
        for f in ("usr/local/bin/canos-ayarlar", "opt/oyun-merkezi/oyun_merkezi.py", "opt/canos-hiz/pencere.py"): compile(al(f"{K}/{f}"), f, "exec")


if __name__ == "__main__": unittest.main()
