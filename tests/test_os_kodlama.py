"""std/kodlama.can linked into the CAN OS kernel (2.18.16, decision 0140): hex, Base64 and CRC-32 in the booted system,
and next to it records, decimals and the reading of numbers (2.18.18, decision 0144).

The kernel is `kernel/ana.can` with the library's results written to the console before the shell starts, so the same
run also shows that the system still comes up and answers a command."""
import base64
import unittest
import zlib

from can.cli import BARE_GRANTS
from can.native import emulate
from can.native.bare import build_image
try:
    from test_kernel import CAN_BOOT, KERNEL, module
    from test_x86_yapilar import t
except ImportError:
    from tests.test_kernel import CAN_BOOT, KERNEL, module
    from tests.test_x86_yapilar import t

TEXTS = ["", "a", "123456789", "Merhaba CAN OS", "ÇĞİÖŞÜçğıöşü", "😀", "Selam çino 😀 ığüşöç"]
BROKEN = [("kodlama_hex_coz", "abc"), ("kodlama_hex_coz", "4g"), ("kodlama_base64_baytlar", "QQ"), ("kodlama_base64_baytlar", "Q?AA")]

RECORD = "kayıt Ölçü\n  ad: metin\n  değer: ondalık\nson\n"
LANGUAGE = [('metin_yap(Ölçü("boy", 0.1 + 0.2))', "Ölçü(ad: 'boy', değer: 0.30000000000000004)"), ('metin_yap(ondalık_sayı(7) / -3.0)', repr(7 / -3)),
            ('metin_yap(ondalık_dene(" 1_0e22 "))', "tamam(1e+23)"), ('metin_yap(ondalık_dene("1e999"))', "hata('Ondalık sayıya dönüştürülemedi.')"),
            ('metin_yap(ondalık_sayı("2.2250738585072014e-308"))', "2.2250738585072014e-308"), ('metin_yap(tam_sayı(-2.9))', "-2"), ('metin_yap([0.5, 1.5] == [0.5, 1.5])', "True"),
            ('metin_yap(tam_dene(" 1_000 "))', "tamam(1000)"), ('metin_yap(tam_dene("1x"))', "hata('Tam sayıya dönüştürülemedi.')"), ('metin_yap(-7 // 2)', "-4"), ('"Merhaba"[1:4]', "erh"),
            ('büyük_harf(kırp("  ığdır ß "))', "IĞDIR SS"), ('f"{içerir("çayır", "yı")} {[5, 6, 7][1:]}"'.replace('("çayır", "yı")', "('çayır', 'yı')"), "True [6, 7]")]


def program():
    calls, want = [], []
    for s in TEXTS:
        raw = s.encode()
        calls += [f"kodlama_hex_kodla(kodlama_baytlar({t(s)}))", f"kodlama_metin(kodlama_hex_coz({t(raw.hex())}))",
                  f"kodlama_base64_kodla({t(s)})", f"kodlama_base64_coz({t(base64.b64encode(raw).decode())})", f"metin_yap(kodlama_crc32({t(s)}))"]
        want += [raw.hex(), s, base64.b64encode(raw).decode(), s, str(zlib.crc32(raw))]
    calls += [f"metin_yap({name}({t(s)}))" for name, s in BROKEN] + ["kodlama_metin([195, 40])"]
    want += ["[]"] * len(BROKEN) + ["?("]
    calls += [call for call, _ in LANGUAGE]
    want += [result for _, result in LANGUAGE]
    source = (KERNEL / "ana.can").read_text(encoding="utf-8")
    source = 'içe_aktar "std/kodlama.can"\n' + RECORD + source.replace("kabuk()\n", "".join(f'konsol_yaz("<" + {c} + ">\\n")\n' for c in calls) + "kabuk()\n")
    return module(source, KERNEL), want


@unittest.skipUnless(CAN_BOOT, "nasm or the v86 emulator is not available (tools/setup_v86.sh)")
class InTheEmulator(unittest.TestCase):
    def test_the_library_and_the_language_in_can_os(self):
        kernel, want = program()                         # build_image refuses a kernel over the 1 MB limit
        r = emulate.boot(build_image(kernel, BARE_GRANTS), seconds=60, keys=[(300, "topla 40 2\n", "can> "), (100, "dur\n", "can> ")])
        self.assertTrue(r["ended"], r)
        lines = r["serial"].split("\n")
        self.assertEqual([l[1:-1] for l in lines if l.startswith("<")], want)
        self.assertIn("42", lines)


if __name__ == "__main__":
    unittest.main()
