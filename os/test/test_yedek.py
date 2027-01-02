"""python3 -B test/test_yedek.py : gerçek rsync, geçici klasörler"""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../overlay/usr/lib/python3/dist-packages"))
import canos_yedekle as y


def yaz(p, m, z=None):
    os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(m)
    if z: os.utime(p, (z, z))
def oku(p): return open(p).read()


class Yedek(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.ev = self.t.name + "/ev"; os.environ["HOME"] = self.ev; os.environ.pop("XDG_CONFIG_HOME", None)
        yaz(self.ev + "/Belgeler/a b'ş.txt", "bir", 1000); yaz(self.ev + "/Resimler/r.png", "resim"); yaz(self.ev + "/.config/user-dirs.dirs", 'XDG_DOWNLOAD_DIR="$HOME/"\n')
        self.d = {"yol": self.t.name + "/usb", "tur": "ext4"}; os.mkdir(self.d["yol"])
    def tearDown(self): self.t.cleanup()

    def test_tur(self):
        for tur in ("ext4", "exfat", "vfat"):
            self.d["tur"] = tur; r = y.yedekle(self.d, ["Belgeler", "Resimler"]); self.assertEqual(r["sorun"], [])
        g = y.yer(self.d) + "/guncel"; self.assertEqual(oku(g + "/Belgeler/a b'ş.txt"), "bir"); self.assertEqual(len(y.yedekler(self.d)), 1)

    def test_eski_hal_kalir_ve_silinen_yedekte_durur(self):
        y.yedekle(self.d, ["Belgeler", "Resimler"]); yaz(self.ev + "/Belgeler/a b'ş.txt", "iki!", 9000); os.remove(self.ev + "/Resimler/r.png"); y.yedekle(self.d, ["Belgeler", "Resimler"])
        k = y.yer(self.d); self.assertEqual(oku(k + "/guncel/Belgeler/a b'ş.txt"), "iki!"); self.assertEqual(oku(k + "/guncel/Resimler/r.png"), "resim")
        e = os.listdir(k + "/eski"); self.assertEqual(oku(f"{k}/eski/{e[0]}/Belgeler/a b'ş.txt"), "bir")

    def test_geri_yukle_var_olana_dokunmaz(self):
        y.yedekle(self.d, ["Belgeler", "Resimler"]); yaz(self.ev + "/Belgeler/a b'ş.txt", "yeni iş", 500); os.remove(self.ev + "/Resimler/r.png"); os.rmdir(self.ev + "/Resimler")
        r = y.geri_yukle(y.yedekler(self.d)[0][0]); self.assertEqual(r["sorun"], []); self.assertEqual(oku(self.ev + "/Belgeler/a b'ş.txt"), "yeni iş"); self.assertEqual(oku(self.ev + "/Resimler/r.png"), "resim")

    def test_yer_yetmezse_baslamaz(self):
        asil = y.gereken; y.gereken = lambda *_: 10**18
        try: self.assertRaises(OSError, y.yedekle, self.d, ["Belgeler"])
        finally: y.gereken = asil

    def test_diskler(self):
        j = {"blockdevices": [{"name": "sda", "model": "ASolid ", "children": [{"name": "sda1", "mountpoint": "/media/c/USB", "label": None, "fstype": "exfat", "size": 9, "fsavail": 5, "ro": False}]},
                              {"name": "sdb", "mountpoint": "/cdrom", "ro": True}, {"name": "nvme0n1", "children": [{"name": "p2", "mountpoint": "/", "ro": False}]}]}
        j["blockdevices"].append({"name": "sdc", "path": "/dev/sdc", "rm": True, "fstype": "vfat", "ro": False}); self.assertEqual([(d["ad"], d["bos"]) for d in y.diskler(json.dumps(j))], [("ASolid", 5)])
        i = []; y.diskler(json.dumps(j), lambda a: i.append(a)); self.assertEqual(i, ["/dev/sdc"])                      # bağlı olmayan yalnız takılabilir disk

    def test_ev_klasoru_yedeklenmez(self): self.assertNotIn("İndirilenler", y.klasorler())


if __name__ == "__main__": unittest.main()
