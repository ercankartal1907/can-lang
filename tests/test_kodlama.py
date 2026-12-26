"""std/kodlama.can (2.19.1, decision 0127)."""
import base64
import binascii
import json
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent


def can(k, m):
    with tempfile.TemporaryDirectory() as d:
        y = Path(d) / "p.can"
        y.write_text('içe_aktar "std/kodlama.can"\n' + k, encoding="utf-8")
        return subprocess.run([sys.executable, "-m", "can", str(y), "--engine", m],
                              cwd=KOK, capture_output=True, text=True, encoding="utf-8")


class KodlamaTests(unittest.TestCase):
    def test_python_ile_ayni(self):
        k = []
        beklenen = []
        for s in ("", "a", "ab", "abc", "abcd", "123456789",
                  "".join(map(chr, range(32, 127))), "".join(map(chr, range(128))),
                  "ÇĞİÖŞÜçğıöşü", "a€b", "😀", "\u0080\u07ff\u0800\ud7ff\ue000\uffff\U00010000\U0010ffff"):
            b = s.encode("utf-8")
            h = binascii.hexlify(b).decode()
            a = base64.b64encode(b).decode()
            t = json.dumps(s, ensure_ascii=False)
            k.extend([f'yazdır(onaltilik_yaz({t}))', f'yazdır(base64_yaz({t}))',
                      f'yazdır(crc32({t}))', f'yazdır(onaltilik_coz("{h}") == {t})',
                      f'yazdır(onaltilik_coz("{h.upper()}") == {t})',
                      f'yazdır(base64_coz("{a}") == {t})'])
            beklenen.extend([h, a, str(zlib.crc32(b)), "True", "True", "True"])
        for m in ("interp", "vm"):
            with self.subTest(engine=m):
                r = can("\n".join(k) + "\n", m)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(r.stdout.splitlines(), beklenen)

    def hata(self, fn, s, mesaj):
        for m in ("interp", "vm"):
            with self.subTest(engine=m, fn=fn, s=s):
                r = can(f'yazdır({fn}("{s}"))\n', m)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(mesaj, r.stderr)

    def test_bozuk_utf8(self):
        for h in ("ff", "80", "c3", "c328", "c0af", "e282", "e08080", "eda080", "f0808080", "f4908080", "f5808080"):
            with self.assertRaises(UnicodeDecodeError):
                bytes.fromhex(h).decode("utf-8")
            self.hata("onaltilik_coz", h, "Geçersiz UTF-8")
        self.hata("base64_coz", "/w==", "Geçersiz UTF-8")

    def test_bayt_islevleri_iki_motorda_ayni(self):
        for k in ('yazdır(bayt_say("aç€😀"))', 'yazdır(bayt_al("aç€😀", 9))', 'yazdır(byte_at("ç", 0))',
                  'yazdır(kod_metin(231) + kod_metin(128512))', 'yazdır(bayt_al("abc", 3))',
                  'yazdır(bayt_al("abc", 0 - 1))', 'yazdır(kod_metin(55296))', 'yazdır(kod_metin(1114112))'):
            with self.subTest(k=k), tempfile.TemporaryDirectory() as d:
                y = Path(d) / "p.can"
                y.write_text(k + "\n", encoding="utf-8")
                i, v = (subprocess.run([sys.executable, "-m", "can", str(y), "--engine", m], cwd=KOK,
                                       capture_output=True, text=True, encoding="utf-8") for m in ("interp", "vm"))
                self.assertEqual((i.returncode, i.stdout), (v.returncode, v.stdout))
                if v.returncode:
                    self.assertIn(v.stderr.strip().split(": ", 2)[-1], i.stderr)

    def test_gecersiz(self):
        for s in ("a", "0g", "41 0"):
            self.hata("onaltilik_coz", s, "Geçersiz")
        for s in ("QQ", "Q===", "QQ==QQ==", "Q?AA", "QR==", "QUJ="):
            self.hata("base64_coz", s, "Geçersiz")
