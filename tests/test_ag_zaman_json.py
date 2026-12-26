"""web_al, simdi, std/tarih.can, std/json.can (2.8.5, decision 0109)."""
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from can import netclient, sunucu

KOK = Path(__file__).resolve().parent.parent


def can(kaynak, motor, allow=None):
    with tempfile.TemporaryDirectory() as d:
        yol = Path(d) / "p.can"
        yol.write_text(kaynak, encoding="utf-8")
        komut = [sys.executable, "-m", "can", str(yol), "--engine", motor]
        if allow:
            komut += ["--allow", allow]
        return subprocess.run(komut, cwd=KOK, capture_output=True, text=True, encoding="utf-8")


class HttpAlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        site = 'fn istek(yol: metin, sorgu: metin): metin\n    eğer yol == "/json"\n        döndür "{\\"mesaj\\": \\"selam\\"}"\n    son\n    döndür "<p>merhaba</p>"\nson\n'
        cls.server = sunucu.create_server(program=sunucu.SiteProgram(site, KOK), port=0)
        cls.server.log = lambda m: None
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_fetches_text_on_both_engines(self):
        for motor in ("interp", "vm"):
            r = can(f'içe_aktar "std/json.can"\nyazdır(web_al("{self.url}/x"))\nyazdır(json_deger(web_al("{self.url}/json"), "mesaj"))\n',
                    motor, "network.connect")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.split("\n")[:2], ["<p>merhaba</p>", "selam"], motor)

    def test_needs_the_permission(self):
        for motor in ("interp", "vm"):
            r = can(f'yazdır(web_al("{self.url}/x"))\n', motor)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("network.connect", r.stderr + r.stdout)

    def test_bad_addresses_are_errors(self):
        for adres in ("file:///etc/passwd", "ftp://x/", "http://kullanici:parola@127.0.0.1/", "yok", "http://127.0.0.1:1/"):
            for motor in ("interp", "vm"):
                with self.subTest(adres=adres, motor=motor):
                    r = can(f'yazdır(web_al("{adres}"))\n', motor, "network.connect")
                    self.assertNotEqual(r.returncode, 0)
                    self.assertIn("web_al", r.stderr + r.stdout)

    def test_netclient_limits(self):
        class Yanit:
            def __init__(self, data): self.data = data
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, n): return self.data[:n]

        class Opener:
            def __init__(self, data): self.data = data
            def open(self, request, timeout=None): return Yanit(self.data)

        self.assertEqual(netclient.http_get("http://x/", Opener("merhaba ğ".encode("utf-8"))), "merhaba ğ")
        with self.assertRaises(netclient.NetError):
            netclient.http_get("http://x/", Opener(b"a" * (netclient.MAX_BYTES + 5)))
        with self.assertRaises(netclient.NetError):
            netclient.http_get("http://x/", Opener(b"\xff\xfe"))
        with self.assertRaises(netclient.NetError):
            netclient.http_get("http://x/" + "a" * 3000)


class ZamanTests(unittest.TestCase):
    def test_simdi_is_a_sensible_number_on_both_engines(self):
        for motor in ("interp", "vm"):
            r = can("yazdır(simdi() > 1700000000)\nyazdır(simdi() < 4000000000)\n", motor)
            self.assertEqual(r.stdout.split(), ["True", "True"], motor)

    def test_dates(self):
        kaynak = '''içe_aktar "std/tarih.can"
yazdır(zaman_metin(1700000000))
yazdır(hafta_gunu_adi(1700000000))
yazdır(zaman_metin(0))
yazdır(zaman_metin(951782400))
yazdır(zaman_metin(1709164799))
yazdır(zaman_yap(2023, 11, 14, 22, 13, 20))
yazdır(zaman_yap(2024, 3, 1, 0, 0, 0))
yazdır(ay_adi(tarih_ay(1700000000)))
yazdır(ayin_gun_sayisi(2024, 2))
yazdır(ayin_gun_sayisi(2023, 2))
yazdır(artik_yil_mi(1900))
yazdır(artik_yil_mi(2000))
'''
        beklenen = ["2023-11-14 22:13:20", "Salı", "1970-01-01 00:00:00", "2000-02-29 00:00:00", "2024-02-28 23:59:59",
                    "1700000000", "1709251200", "Kasım", "29", "28", "False", "True"]
        for motor in ("interp", "vm"):
            r = can(kaynak, motor)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.splitlines(), beklenen, motor)

    def test_matches_python_datetime_and_round_trips(self):
        import datetime
        stamps = [0, 86399, 86400, 68256000, 951782399, 951782400, 1078099200, 1234567890, 1700000000, 1709164800, 2000000000, 4102444799]
        for chunk in (stamps[:6], stamps[6:]):
            kaynak = 'içe_aktar "std/tarih.can"\n' + "".join(f"yazdır(zaman_metin({t}))\n" for t in chunk)
            r = can(kaynak, "vm")
            self.assertEqual(r.returncode, 0, r.stderr)
            beklenen = [datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S") for t in chunk]
            self.assertEqual(r.stdout.splitlines(), beklenen)
            kaynak = 'içe_aktar "std/tarih.can"\n' + "".join(
                f"yazdır(zaman_yap({d.year}, {d.month}, {d.day}, {d.hour}, {d.minute}, {d.second}))\n"
                for d in [datetime.datetime.fromtimestamp(t, datetime.timezone.utc) for t in chunk])
            r = can(kaynak, "vm")
            self.assertEqual(r.stdout.split(), [str(t) for t in chunk])


class JsonTests(unittest.TestCase):
    KAYNAK = r'''içe_aktar "std/json.can"
let j = json_nesne(["ad", "yas", "dil"], [json_metin("Can \"K\""), "15", json_liste(["1", "2", json_metin("x")])])
yazdır(j)
yazdır(json_deger(j, "ad"))
yazdır(json_deger(j, "yas"))
yazdır(json_ham(j, "dil"))
yazdır(json_dizi_deger(json_ham(j, "dil"), 2))
yazdır(json_dizi_uzunluk(json_ham(j, "dil")))
yazdır(json_deger("{ \"a\" : { \"b\": [1, {\"c\": 2}] }, \"z\": true }", "z"))
yazdır(json_deger(json_ham("{\"a\": {\"b\": 5}}", "a"), "b"))
yazdır(json_deger("{\"s\":\"a\\nb\"}", "s"))
yazdır(json_deger("{}", "yok") == "")
yazdır(json_deger("bozuk", "a") == "")
yazdır(json_deger("{\"a\": 1,}", "b") == "")
yazdır(json_dizi_uzunluk("[]"))
'''
    BEKLENEN = ['{"ad":"Can \\"K\\"","yas":15,"dil":[1,2,"x"]}', 'Can "K"', "15", '[1,2,"x"]', "x", "3", "true", "5", "a", "b",
                "True", "True", "True", "0"]

    def test_on_both_engines(self):
        for motor in ("interp", "vm"):
            r = can(self.KAYNAK, motor)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.splitlines(), self.BEKLENEN, motor)


if __name__ == "__main__":
    unittest.main()
