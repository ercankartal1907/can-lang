"""Function values and closures in the native x86 back end (decision 0150): the VM's output and error text, and no block left behind."""
import random
import unittest

try:
    from test_x86 import FACTOR, HAVE, same
    from test_x86_yapilar import leaks
    from test_kernel import CAN_BOOT, boot
except ImportError:
    from tests.test_x86 import FACTOR, HAVE, same
    from tests.test_x86_yapilar import leaks
    from tests.test_kernel import CAN_BOOT, boot

LIBRARY = """kayıt Nokta
  x: tam
  ad: metin
son
fn iki(x: tam): tam
  döndür x * 2
son
fn eksi(x: tam): tam
  döndür x - 7
son
fn sec(b: mantıksal): işlev(tam): tam
  eğer b
    döndür iki
  son
  döndür eksi
son
fn bile(f: işlev(tam): tam, g: işlev(tam): tam): işlev(tam): tam
  fn h(x: tam): tam
    döndür g(f(x))
  son
  döndür h
son
fn topla(k: tam, ad: metin): işlev(tam): tam
  let l = [k, k * 2]
  let m = {ad: l}
  fn ic(x: tam): tam
    döndür m[ad][1] + l[0] * x + uzunluk(ad)
  son
  döndür ic
son
fn noktali(n: Nokta): işlev(tam): tam
  döndür fn(x: tam): tam
    eğer x > 100000
      döndür x % 1000
    son
    döndür n.x + x + uzunluk(n.ad)
  son
son
fn uygula(f: işlev(tam): tam, l: liste[tam]): liste[tam]
  değişken r = l
  değişken i = 0
  iken i < uzunluk(l)
    r[i] = f(l[i])
    i = i + 1
  son
  döndür r
son
"""


@unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
class Closures(unittest.TestCase):
    def check(self, src):
        got = same(self, src)
        if got[1] is None: self.assertEqual(leaks(src)[1], False, src)
        return got

    def test_values_and_captures(self):
        out, err = self.check(LIBRARY + "let a = topla(3, \"üç\")\nlet b = noktali(Nokta(5, \"n\"))\nyazdır(a(2))\nyazdır(uygula(b, [1, 200001]))\n"
                                        "yazdır(uygula(bile(a, bile(b, sec(yanlış))), [1, 2, 3]))\nlet s = sec(doğru)\nyazdır(s(21))\n")
        self.assertEqual((out, err), (["14", "[7, 1]", "[10, 13, 16]", "42"], None))

    def test_captured_values_are_copies(self):
        self.check("değişken l = [1, 2]\nlet f = fn(x: tam): tam\n  döndür l[0] + x\nson\nl[0] = 50\nyazdır(f(1))\nyazdır(l)\n")

    def test_no_arguments_no_result_and_mixed_types(self):
        self.check("let d = 1.5\nlet selam = fn(a: metin, b: ondalık, c: mantıksal): metin\n  eğer c\n    döndür a + metin_yap(b + d)\n  son\n  döndür a\nson\n"
                   "yazdır(selam(\"ş\", 2.25, doğru))\nyazdır(selam(\"ş\", 2.25, yanlış))\nlet yok = fn(): metin\n  döndür selam(\"iç\", d, doğru)\nson\nyazdır(yok())\n")

    def test_errors_inside(self):
        for body in ("döndür 1 // x", "döndür l[x + 5]", "döndür 9223372036854775807 + x + 1"):
            self.assertTrue(self.check(f"let l = [1]\nlet f = fn(x: tam): tam\n  {body}\nson\nyazdır(f(0))\n")[1])
        self.assertTrue(self.check("fn don(f: işlev(tam): tam, n: tam): tam\n  döndür don(f, f(n))\nson\nyazdır(don(fn(x: tam): tam\n  döndür x\nson, 1))\n")[1])

    def test_random_programs(self):
        rng = random.Random(152)
        for _ in range(12 * FACTOR):
            names, lines = [], []
            def value():
                k = rng.randrange(6 if names else 4)
                if k == 0: return f"sec({rng.choice(['doğru', 'yanlış'])})"
                if k == 1: return f"topla({rng.randint(-9, 9)}, \"{rng.choice(['', 'a', 'şöğ'])}\")"
                if k == 2: return f"noktali(Nokta({rng.randint(-99, 99)}, \"{'n' * rng.randrange(4)}\"))"
                if k == 3: return rng.choice(["iki", "eksi"])
                if k == 4: return rng.choice(names)
                return f"bile({value()}, {value()})"
            for n in range(rng.randint(2, 7)):
                if names and rng.random() < 0.3: lines.append(f"{rng.choice(names)} = {value()}")
                else: lines.append(f"değişken f{n}: işlev(tam): tam = {value()}"); names.append(f"f{n}")
                if rng.random() < 0.3:
                    a = rng.choice(names)
                    lines.append(f"eğer {a}({rng.randint(-5, 5)}) % 2 == 0\n  {a} = {value()}\nson")
                if rng.random() < 0.3:
                    lines.append(f"değişken i{n} = 0\niken i{n} < {rng.randint(1, 9)}\n  {rng.choice(names)} = {value()}\n  i{n} = i{n} + 1\nson")
            lines += [f"yazdır(uygula({name}, [0, 1, -3, 12]))" for name in names]
            self.check(LIBRARY + "\n".join(lines) + "\n")


@unittest.skipUnless(CAN_BOOT, "nasm or the v86 emulator is not available")
class BareClosures(unittest.TestCase):
    def test_a_booted_image_runs_closures(self):
        src = LIBRARY + "let a = topla(3, \"üç\")\nyazdır(uygula(bile(a, sec(yanlış)), [1, 2, 3]))\n"
        self.assertIn("[4, 7, 10]", boot(src)["serial"])


if __name__ == "__main__":
    unittest.main()
