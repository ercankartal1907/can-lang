"""The fast path of the VM (2.18.17, decision 0142): IR functions as Python functions, against the bytecode loop."""
import random
import unittest
from pathlib import Path
from unittest import mock

from can import pycode
from can.bytecode import VM, compile_module
from can.engine import load_program, try_lower
from can.ir.core import IRRuntimeError
from can.ir.eval import MAX_DEPTH
from can.lower import TOPLEVEL, lower_statements
from tests.test_x86_yapilar import Script

ROOT = Path(__file__).resolve().parent.parent
GRANT = {"console.write", "console.read"}


def module_of(source, root=None): return compile_module(lower_statements(load_program(source, root)))


def outcome(module, fast, max_steps=None, reader=None):
    """(printed lines, error text or None, steps or None): everything a program can show."""
    lines = []
    vm = VM(module, granted=GRANT, output=lines.append, max_steps=max_steps, fast=fast, reader=reader)
    try: vm.call(TOPLEVEL, [])
    except IRRuntimeError as exc: return lines, str(exc), None
    return lines, None, vm.steps


AB = '"ab"'

class Numbers:
    """A random program over numbers, texts and one list that often stops with a trap."""

    def __init__(self, rng): self.rng, self.lines, self.count = rng, [], 0

    def i(self, deep=0):
        r = self.rng
        if deep > 2 or r.random() < 0.35:
            return r.choice(["a", "b", "c", str(r.randint(0, 9)), "9223372036854775807", "(-9223372036854775807)", "4611686018427387904", "uzunluk(m)", "uzunluk(xs)"])
        if r.random() < 0.15: return f"xs[{self.i(deep + 1)} % 5]"
        if r.random() < 0.1: return f"g({self.i(deep + 1)}, {self.i(deep + 1)})"
        if r.random() < 0.1: return f"bit_ve({self.i(deep + 1)}, {self.i(deep + 1)})"
        if r.random() < 0.15: return f"({self.i(deep + 1)} % {r.choice(['a', 'b', 'c', '3', '(a - b)'])})"        # a literal 0 is refused before it runs
        return f"({self.i(deep + 1)} {r.choice('++--*')} {self.i(deep + 1)})"

    def f(self, deep=0):
        r = self.rng
        if deep > 2 or r.random() < 0.4: return r.choice(["x", "y", "0.5", "1e300", "0.0", "ondalık_sayı(a)"])
        if r.random() < 0.3: return f"({self.f(deep + 1)} / {r.choice(['x', 'y', '4.0', '(x - y)', 'ondalık_sayı(b % 3)'])})"
        return f"({self.f(deep + 1)} {r.choice('+-*')} {self.f(deep + 1)})"

    def b(self, deep=0):
        r = self.rng; op = r.choice(["==", "!=", "<", "<=", ">", ">="])
        if deep < 2 and r.random() < 0.3: return f"({self.b(deep + 1)} {r.choice(['ve', 'veya'])} {self.b(deep + 1)})"
        if deep < 2 and r.random() < 0.15: return f"(değil {self.b(deep + 1)})"
        return r.choice([f"({self.i(1)} {op} {self.i(1)})", f"({self.f(1)} {op} {self.f(1)})", f"(m {op} \"ab\")", 'içerir(m, "b")', 'başlar(m, "a")', 'biter(m, "b")'])

    def block(self, depth, n):
        r, e = self.rng, lambda text: self.lines.append("  " * depth + text)
        for _ in range(n):
            c = r.random()
            if c < 0.3: e(f"{r.choice('abc')} = {self.i()}")
            elif c < 0.42: e(f"{r.choice('xy')} = {self.f()}")
            elif c < 0.5: e(f"m = {r.choice(['m + metin_yap(a % 7)', 'metin_yap(x) + m', 'kırp(m)', 'm + m', AB])}")
            elif c < 0.56: e(f"xs[{self.i(1)} % 4] = {self.i(1)}")
            elif c < 0.6: e(f"a = tam_sayı({r.choice(['m', 'metin_yap(b)', 'x'])})")
            elif c < 0.75 and depth < 4:
                e(f"eğer {self.b()}"); self.block(depth + 1, r.randint(1, 3))
                if r.random() < 0.6: e("değilse"); self.block(depth + 1, r.randint(1, 3))
                e("son")
            elif c < 0.87 and depth < 4:
                self.count += 1; k = f"s{self.count}"
                e(f"değişken {k} = 0"); e(f"iken {k} < {r.randint(1, 5)}"); e(f"  {k} = {k} + 1"); self.block(depth + 1, r.randint(1, 3))
                if r.random() < 0.6: e(f"  eğer {self.b()}"); e(f"    {r.choice(['kır', 'devam'])}"); e("  son")
                if r.random() < 0.4: self.block(depth + 1, 1)
                e("son")
            else: e(f"yazdır({r.choice(['a', 'b', 'x', 'm', 'xs', self.b()])})")

    def text(self):
        self.lines += ["fn g(p: tam, q: tam): tam", "  eğer p > q", "    döndür p - 1", "  son", "  iken p < q", "    p = p + p + 1", "    eğer p % 3 == 0", "      döndür q % (p + 1)",
                       "    son", "  son", "  döndür p", "son", "değişken a = 3", "değişken b = 40", "değişken c = -7", "değişken x = 1.5", "değişken y = -2.0", 'değişken m = "ab"',
                       "değişken xs = [1, 2, 3, 4]"]
        self.block(0, 14)
        self.lines += [f"yazdır({v})" for v in ("a", "b", "c", "x", "y", "m", "xs")]
        return "\n".join(self.lines) + "\n"


class SameAsTheLoopTests(unittest.TestCase):
    def test_random_programs(self):
        traps = 0
        for kind, seed, count in ((Numbers, 17, 400), (Script, 18, 60)):
            rng = random.Random(seed)
            for _ in range(count):
                source = kind(rng).text()
                module = module_of(source)
                fast, loop = outcome(module, True), outcome(module, False)
                self.assertEqual(fast, loop, source)
                traps += fast[1] is not None
        self.assertGreater(traps, 40)                             # the traps are part of what is compared

    def test_every_step_budget_ends_at_the_same_place(self):
        source = ("fn f(n: tam): tam\n  eğer n < 2\n    döndür n\n  son\n  döndür f(n - 1) + f(n - 2)\nson\nlet i = 0\niken i < 4\n  i = i + 1\n  eğer i == 3\n    devam\n  son\n"
                  "  yazdır(f(i))\nson\nher k içinde [1, 2]\n  yazdır(k)\nson\n")
        module = module_of(source)
        total = outcome(module, False)[2]
        for budget in range(1, total + 2):
            self.assertEqual(outcome(module, True, budget), outcome(module, False, budget), budget)
        self.assertEqual(outcome(module, True, total)[2], total)
        self.assertIn("bütçesi", outcome(module, True, total - 1)[1])

    def test_both_sides_of_and_or_run(self):
        # the operations `and` and `or` of the IR; the language gives a right side that may stop its own block (decision 0143)
        for word in ("ve", "veya"):
            source = f"let xs = [1]\nlet i = 3\neğer (i {'<' if word == 've' else '>'} 2) {word} (xs[i] == 1)\n  yazdır(1)\nson\nyazdır(2)\n"
            with mock.patch("can.lower._may_stop", lambda e: False): module = module_of(source)
            self.assertEqual(outcome(module, True), ([], "Liste indeksi sınır dışı: 3", None))
            self.assertEqual(outcome(module, False), outcome(module, True))

    def test_the_first_of_two_traps_is_reported(self):
        for source in ("yazdır(xs[i] % s)", "let y = ondalık_sayı(tam_sayı(m)) / z", "yazdır(liste_ekle(uzun, xs[i]))"):
            module = module_of('let xs = [1]\nlet i = 3\nlet s = 0\nlet z = 0.0\nlet m = "a"\nlet uzun = liste_yap(10000, 1)\n' + source + "\n")
            loop = outcome(module, False)
            self.assertRegex(loop[1], "Liste indeksi|dönüştürülemedi")
            self.assertEqual(outcome(module, True), loop, source)

    def test_call_depth(self):
        source = "fn f(n: tam): tam\n  eğer n == 0\n    döndür 0\n  son\n  döndür f(n - 1)\nson\nyazdır(f({}))\n"
        for n, error in ((MAX_DEPTH - 1, None), (MAX_DEPTH, "Çağrı derinliği sınırı aşıldı.")):
            module = module_of(source.format(n))
            self.assertEqual(outcome(module, True), outcome(module, False))
            self.assertEqual(outcome(module, True)[1], error)

    def test_function_values_and_closures(self):
        source = ("fn iki(f: işlev(tam): tam, n: tam): tam\n  döndür f(f(n))\nson\nfn bir(n: tam): tam\n  döndür n + 1\nson\nlet k = 5\nlet g = fn(n: tam): tam\n  döndür n * k\nson\n"
                  "yazdır(iki(bir, 1))\nyazdır(iki(g, 2))\n")
        module = module_of(source)
        self.assertEqual(outcome(module, True), outcome(module, False))
        self.assertEqual(outcome(module, True)[0], ["3", "50"])

    def test_text_from_outside_that_is_too_long(self):
        source = "fn f(s: metin): tam\n  döndür uzunluk(s)\nson\nyazdır(f(satır_oku()))\n"
        for text in ("a" * 10, "a" * 2_000_000):
            fast, loop = (outcome(module_of(source), kind, reader=lambda: text) for kind in (True, False))
            self.assertEqual(fast, loop)


class CoverageTests(unittest.TestCase):
    def test_every_library_and_example_function_is_translated(self):
        slow = []
        for path in sorted([*ROOT.glob("can/stdlib/*.can"), *ROOT.glob("examples/*.can"), *ROOT.glob("can/ornekler/*.can")]):
            lowered = try_lower(path.read_text(encoding="utf-8"), path.parent)
            if lowered is None: continue                          # the whole file runs in the interpreter
            module = compile_module(lowered)
            for k, fn in enumerate(module.functions):
                try: compile(pycode._Function(module.program, k).source(), "test", "exec")
                except pycode.Unstructured: slow.append((path.name, fn.name))
        self.assertEqual(slow, [])

    def test_a_function_that_does_not_fit_runs_in_the_loop(self):
        source = "fn a(n: tam): tam\n  eğer n < 1\n    döndür 0\n  son\n  döndür b(n - 1) + 1\nson\nfn b(n: tam): tam\n  eğer n < 1\n    döndür 0\n  son\n  döndür a(n - 1) + 2\nson\nyazdır(a(7))\n"
        module, build = module_of(source), pycode._Function.source
        want = outcome(module, False)
        with mock.patch.object(pycode._Function, "source", lambda self: build(self) if self.fn.name != "b" else (_ for _ in ()).throw(pycode.Unstructured)):
            self.assertEqual(outcome(module_of(source), True), want)

    def test_program_text_never_becomes_code(self):
        evil = "'\"\\\\'); import os; ({}"
        source = 'let s = "' + evil.replace("\\", "\\\\").replace('"', '\\"') + '"\nyazdır(s)\nyazdır({s: 1})\n'
        module = module_of(source)
        self.assertEqual(outcome(module, True), outcome(module, False))
        self.assertEqual(outcome(module, True)[0][0], evil)


if __name__ == "__main__":
    unittest.main()
