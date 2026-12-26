"""WASM back end (0.83.0): differential tests against the VM."""
import os
import random
import unittest

from can.engine import run_program
from can.errors import CANError
from can.native.wasm import NativeError, compile_to_wasm

FACTOR = int(os.environ.get("CAN_FUZZ_FACTOR", "1"))
GRANT = frozenset({"console.write"})


def run(src, engine, grants=GRANT):
    out = []
    try:
        run_program(src, grants=grants, output=out.append, engine=engine)
        return out, None
    except CANError as exc:
        return out, str(exc)


def same(test, src, grants=GRANT):
    vm, wasm = run(src, "vm", grants), run(src, "wasm", grants)
    test.assertEqual(vm, wasm, src)
    return wasm


class Programs(unittest.TestCase):
    def test_factorial_loop(self):
        out, err = same(self, "fonksiyon f(n: tam): tam\n  değişken r: tam = 1\n  değişken i: tam = 1\n  while i <= n\n    r = r * i\n    i = i + 1\n  son\n  return r\nson\nyazdır(f(20))\n")
        self.assertEqual((out, err), (["2432902008176640000"], None))

    def test_factorial_overflow_trap(self):
        out, err = same(self, "fonksiyon f(n: tam): tam\n  değişken r: tam = 1\n  değişken i: tam = 1\n  while i <= n\n    r = r * i\n    i = i + 1\n  son\n  return r\nson\nyazdır(f(21))\n")
        self.assertEqual(err, "Tam sayı taşması (64 bit).")

    def test_recursion(self):
        same(self, "fonksiyon fib(n: tam): tam\n  eğer n < 2\n    return n\n  değilse\n    return fib(n - 1) + fib(n - 2)\n  son\nson\nyazdır(fib(15))\n")

    def test_floats_and_bools(self):
        same(self, "yazdır(1.5 + 2.25)\nyazdır(10.0 / 4.0)\nyazdır(0.1 + 0.2)\nyazdır(3 < 4)\nyazdır(2.5 >= 2.5)\n")

    def test_division_and_mod_signs(self):
        for a, b in [(7, 2), (-7, 2), (7, -2), (-7, -2), (0, 5)]:
            out, err = same(self, f"değişken a: tam = {a}\ndeğişken b: tam = {b}\nyazdır(a % b)\n")
            self.assertIsNone(err)

    def test_traps(self):
        for body in ["yazdır(1 % (1 - 1))", "yazdır(1.0 / 0.0)",
                     "değişken m: tam = 9223372036854775807\nyazdır(m + 1)",
                     "değişken m: tam = 9223372036854775807\nyazdır(0 - m - 2)",
                     "değişken m: tam = 0 - 9223372036854775807 - 1\nyazdır(m * (0 - 1))",
                     "değişken m: tam = 0 - 9223372036854775807 - 1\nyazdır((0 - 1) * m)",
                     "değişken x: ondalık = 1.0e300\nyazdır(x * x)",
                     "yazdır(u8(256))", "yazdır(i8(0 - 129))", "yazdır(tam_sayı(1.0e30))"]:
            out, err = same(self, body + "\n")
            self.assertIsNotNone(err, body)

    def test_output_before_trap(self):
        out, err = same(self, "yazdır(1)\nyazdır(2)\nyazdır(1 % (1 - 1))\nyazdır(3)\n")
        self.assertEqual((out, err), (["1", "2"], "Sıfıra bölme."))

    def test_capability_denied(self):
        out, err = same(self, "yazdır(1)\n", grants=frozenset())
        self.assertIn("console.write", err)

    def test_fixed_ints_and_bits(self):
        same(self, "değişken a: u8 = u8(200)\nyazdır(a + u8(50))\nyazdır(bit_ve(a, u8(15)))\nyazdır(bit_değil(a))\n"
                   "yazdır(sola_kaydır(a, 1))\nyazdır(sağa_kaydır(a, 3))\nyazdır(bit_özel(a, u8(255)))\n")
        same(self, "değişken a: i8 = i8(0 - 100)\nyazdır(sola_kaydır(a, 1))\nyazdır(sağa_kaydır(a, 2))\nyazdır(bit_değil(a))\nyazdır(a * i8(1))\n")
        same(self, "değişken a: u8 = u8(1)\nyazdır(sola_kaydır(a, 8))\n")
        same(self, "değişken a: u32 = u32(4000000000)\nyazdır(sola_kaydır(a, 3))\nyazdır(tam_sayı(a) + 1)\n")

    def test_conversions(self):
        out, err = same(self, "yazdır(tam_sayı(3.99))\nyazdır(tam_sayı(0.0 - 3.99))\nyazdır(ondalık_sayı(7))\nyazdır(tam_sayı(true))\n")
        self.assertIsNone(err)

    def test_unsupported_is_refused(self):
        with self.assertRaises(CANError):
            run_program('değişken a: sözlük[metin, tam] = {"a": 1}\nyazdır(a < a)\n', grants=GRANT, output=lambda s: None, engine="wasm")

    def test_integer_division_ir(self):
        from can.ir.core import SysRef, CANBasicBlock, CANFunction, CANInstruction, CANModule, CANType, Literal, TypeKind, VarRef
        INT = CANType(TypeKind.INT, bits=64, signed=True)
        for a, b in [(7, 2), (-7, 2), (7, -2), (-7, -2), (5, 0), (-(1 << 63), -1)]:
            ins = [CANInstruction("div", [Literal(INT, a), Literal(INT, b)], "q"),
                   CANInstruction("syscall", [SysRef("console.print"), VarRef("q")]), CANInstruction("return", [])]
            fn = CANFunction("__can_toplevel__", [], CANType(TypeKind.VOID), [CANBasicBlock("entry", ins)])
            module = CANModule("m", functions=[fn])
            vm_out, wasm_out = [], []
            res = []
            for engine_run, sink in ((lambda m, o: __import__("can.bytecode", fromlist=["x"]).__dict__["VM"](
                    __import__("can.bytecode", fromlist=["x"]).compile_module(m), granted=GRANT, output=o).call("__can_toplevel__", []), vm_out),
                                     (lambda m, o: __import__("can.native.wasm", fromlist=["x"]).run_wasm(m, GRANT, o), wasm_out)):
                try: engine_run(module, sink.append); res.append(None)
                except CANError as exc: res.append(str(exc))
            self.assertEqual((vm_out, res[0]), (wasm_out, res[1]), (a, b))

    def test_lists(self):
        out, err = same(self, "değişken l: liste[tam] = [1, 2, 3]\nl[1] = 9\nyazdır(l)\nyazdır(uzunluk(l))\nyazdır(l[2])\n")
        self.assertEqual((out, err), (["[1, 9, 3]", "3", "3"], None))
        same(self, "değişken f: liste[ondalık] = [0.1, 2.0, 1.5e300]\nyazdır(f)\nyazdır(f[0] + f[1])\n")
        same(self, "değişken b: liste[mantıksal] = [doğru, yanlış]\nyazdır(b)\nyazdır(b[1])\n")
        same(self, "değişken u: liste[u8] = [u8(1), u8(255)]\nyazdır(u)\nu[0] = u8(7)\nyazdır(u)\n")

    def test_list_copy_on_write_and_functions(self):
        out, err = same(self, "fonksiyon topla(l: liste[tam]): tam\n  değişken s: tam = 0\n  değişken i: tam = 0\n  while i < uzunluk(l)\n    s = s + l[i]\n    i = i + 1\n  son\n  return s\nson\n"
                              "fonksiyon artir(l: liste[tam], k: tam): liste[tam]\n  l[k] = l[k] + 1\n  return l\nson\n"
                              "değişken a: liste[tam] = [1, 2, 3]\ndeğişken b: liste[tam] = artir(a, 0)\nyazdır(a)\nyazdır(b)\nyazdır(topla(a) + topla(b))\n")
        self.assertEqual(out[:2], ["[1, 2, 3]", "[2, 2, 3]"])

    def test_list_traps(self):
        for body in ["değişken l: liste[tam] = [1]\nyazdır(l[1])", "değişken l: liste[tam] = [1]\nyazdır(l[0 - 1])",
                     "değişken l: liste[tam] = [1, 2]\nl[5] = 0", "değişken l: liste[tam] = [1, 2]\nyazdır(l[7 - 7 + 2])"]:
            out, err = same(self, body + "\n")
            self.assertIn("Liste indeksi sınır dışı", err)

    def test_list_ordering_is_refused(self):
        with self.assertRaises(CANError):
            run_program("değişken a: liste[tam] = [1]\nyazdır(a < a)\n", grants=GRANT, output=lambda s: None, engine="wasm")

    def test_memory_limit_traps(self):
        # 0.84.0 stopped this loop with "Bellek sınırı aşıldı."; since 0.87.0 (decision 0029) old copies
        # are freed, so it runs like the VM. Live data past the limit still stops: tests/test_wasm_memory.py.
        src = ("değişken l: liste[tam] = [" + ", ".join(["0"] * 1000) + "]\ndeğişken i: tam = 0\n"
               "while i < 40000\n  l[i % 1000] = i\n  i = i + 1\nson\nyazdır(l[0])\n")
        out, err = run(src, "wasm")                # too long for the VM's operation budget
        self.assertEqual((out, err), (["39000"], None))

    def test_text(self):
        out, err = same(self, 'değişken a: metin = "merhaba"\ndeğişken b: metin = a + " dünya ğ"\nyazdır(b)\nyazdır(uzunluk(b))\nyazdır(a == "merhaba")\nyazdır(a != b)\nyazdır(a < b)\nyazdır("b" > "a")\nyazdır("")\n')
        self.assertEqual(out[:2], ["merhaba dünya ğ", "15"])
        same(self, 'yazdır("ab" < "abc")\nyazdır("abc" < "ab")\nyazdır("abd" <= "abc")\nyazdır("é" > "z")\nyazdır("😀" + "x")\nyazdır(uzunluk("😀x"))\n')

    def test_text_functions_and_loops(self):
        out, err = same(self, 'fonksiyon tekrar(s: metin, n: tam): metin\n  değişken r: metin = ""\n  değişken i: tam = 0\n  while i < n\n    r = r + s\n    i = i + 1\n  son\n  return r\nson\n'
                              'fonksiyon selam(ad: metin): metin\n  eğer ad == ""\n    return "kim?"\n  değilse\n    return "merhaba " + ad\n  son\nson\n'
                              'yazdır(tekrar("ab", 4))\nyazdır(selam(""))\nyazdır(selam("can"))\nyazdır(uzunluk(tekrar("çö", 50)))\n')
        self.assertEqual(out[0], "abababab")

    def test_text_limit_trap(self):
        out, err = same(self, 'değişken s: metin = "ab"\ndeğişken i: tam = 0\nwhile i < 30\n  s = s + s\n  i = i + 1\nson\nyazdır(uzunluk(s))\n')
        self.assertEqual(err, "Metin birleştirme sınırı aşıldı.")

    def test_prefix_comparison_never_reads_past_the_shorter_text(self):
        e = "x" * 65
        same(self, f'değişken e: metin = "{e}"\ndeğişken a: metin = "abcdefg" + "h"\ndeğişken d: metin = e + e\n'
                   'değişken b: metin = "abcdefgh" + "i"\nyazdır(a < b)\nyazdır(b > a)\nyazdır(a == b)\nyazdır(uzunluk(d))\n')

    def test_text_with_newlines(self):
        same(self, 'yazdır("a\\nb")\nyazdır("x" + "\\t" + "y")\n')

    def test_records(self):
        decl = 'kayıt Nokta\n  x: tam\n  y: ondalık\n  ad: metin\n  ok: mantıksal\nson\n'
        out, err = same(self, decl + 'değişken p: Nokta = Nokta(1, 2.5, "a\'b", doğru)\nyazdır(p)\nyazdır(p.x + 2)\nyazdır(p.ad + "!")\n'
                                     'değişken q: Nokta = p\nq.x = 7\nq.ad = "ğ"\nyazdır(q)\nyazdır(p)\nyazdır(p.ok)\n')
        self.assertEqual(out[0], "Nokta(x: 1, y: 2.5, ad: \"a'b\", ok: True)")

    def test_records_in_functions_lists_and_nesting(self):
        decl = ('kayıt Nokta\n  x: tam\n  y: tam\nson\nkayıt Cizgi\n  a: Nokta\n  b: Nokta\n  etiket: metin\nson\n'
                'fonksiyon uzun(c: Cizgi): tam\n  return (c.b.x - c.a.x) * (c.b.x - c.a.x) + (c.b.y - c.a.y) * (c.b.y - c.a.y)\nson\n'
                'fonksiyon kaydir(n: Nokta, d: tam): Nokta\n  n.x = n.x + d\n  return n\nson\n')
        out, err = same(self, decl + 'değişken c: Cizgi = Cizgi(Nokta(0, 0), Nokta(3, 4), "e")\nyazdır(c)\nyazdır(uzun(c))\n'
                                     'değişken ns: liste[Nokta] = [Nokta(1, 2), kaydir(Nokta(5, 5), 1)]\nyazdır(ns)\nyazdır(ns[1].x)\n'
                                     'ns[0] = Nokta(9, 9)\nyazdır(ns)\n'
                                     'değişken ls: liste[metin] = ["a", "b\'"]\nyazdır(ls)\n'
                                     'değişken iç: liste[liste[tam]] = [[1, 2], [3]]\nyazdır(iç)\nyazdır(iç[0][1])\n')
        self.assertEqual(out[1], "25")

    def test_record_ordering_is_refused(self):
        with self.assertRaises(CANError):
            run_program("kayıt A\n  x: tam\nson\nyazdır(A(1) < A(1))\n", grants=GRANT, output=lambda s: None, engine="wasm")

    def test_binary_header(self):
        from can.engine import lower_statements, load_program
        wasm, _, _ = compile_to_wasm(lower_statements(load_program("yazdır(1)\n")))
        self.assertEqual(wasm[:8], b"\x00asm\x01\x00\x00\x00")


def gen_int_expr(rng, names, depth):
    if depth == 0 or rng.random() < 0.25:
        return rng.choice(names + [str(rng.randint(0, 12))])
    a, b = gen_int_expr(rng, names, depth - 1), gen_int_expr(rng, names, depth - 1)
    return f"({a} {rng.choice(['+', '-', '*', '%'])} {b})"


def gen_program(rng):
    lines = ["fonksiyon g(a: tam, b: tam): tam"]
    lines.append(f"  return {gen_int_expr(rng, ['a', 'b'], 3)}")
    lines.append("son")
    lines.append("değişken x: tam = " + str(rng.randint(-5, 30)))
    lines.append("değişken y: tam = " + str(rng.randint(-5, 30)))
    lines.append("değişken f: ondalık = " + str(rng.choice([0.5, 1.25, 3.0, 1e150])))
    for _ in range(rng.randint(2, 6)):
        kind = rng.random()
        if kind < 0.4:
            lines.append(f"x = {gen_int_expr(rng, ['x', 'y'], 3)}")
        elif kind < 0.6:
            lines.append(f"y = g({gen_int_expr(rng, ['x', 'y'], 2)}, {gen_int_expr(rng, ['x', 'y'], 2)})")
        elif kind < 0.75:
            lines.append(f"f = f {rng.choice(['+', '-', '*', '/'])} {rng.choice(['f', '2.0', '0.5', '0.0'])}")
        elif kind < 0.9:
            lines.append(f"eğer x {rng.choice(['<', '>', '==', '!=', '<=', '>='])} y\n  yazdır(x)\ndeğilse\n  yazdır(y)\nson")
        else:
            lines.append(f"değişken k: u8 = u8({gen_int_expr(rng, ['x', 'y'], 2)})\nyazdır(k + u8(1))")
        lines.append("yazdır(x)\nyazdır(f)")
    return "\n".join(lines) + "\n"


class Fuzz(unittest.TestCase):
    def test_random_programs_match_vm(self):
        rng = random.Random(83)
        for _ in range(25 * FACTOR):
            same(self, gen_program(rng))

    def test_random_text_match_vm(self):
        rng = random.Random(85)
        alphabet = ["a", "b", "z", "é", "ğ", "😀", " ", ""]
        for _ in range(10 * FACTOR):
            x, y = ("".join(rng.choice(alphabet) for _ in range(rng.randint(0, 5))) for _ in range(2))
            src = (f'değişken x: metin = "{x}"\ndeğişken y: metin = "{y}"\nyazdır(x + y)\nyazdır(uzunluk(x + y))\n'
                   + "".join(f"yazdır(x {c} y)\n" for c in ["==", "!=", "<", "<=", ">", ">="]))
            same(self, src)

    def test_random_loops_match_vm(self):
        rng = random.Random(84)
        for _ in range(10 * FACTOR):
            n, step = rng.randint(1, 30), rng.randint(1, 4)
            src = (f"değişken i: tam = 0\ndeğişken s: tam = {rng.randint(-5, 5)}\nwhile i < {n}\n"
                   f"  s = s * {rng.randint(1, 9)} + i % {rng.randint(1, 7)}\n  i = i + {step}\nson\nyazdır(s)\nyazdır(i)\n")
            same(self, src)


if __name__ == "__main__":
    unittest.main()
