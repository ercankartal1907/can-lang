"""WASM equality and text of containers (0.90.0, decision 0032).

Every program runs on the VM and on WASM with the same output (or the same error text), and after a normal
end the WASM heap must hold no blocks (`live == 0`)."""
import unittest

from can.engine import load_program, lower_statements, run_program
from can.errors import CANError
from can.native.wasm import run_wasm

GRANT = frozenset({"console.write"})
RECORDS = "kayıt Kişi\n  ad: metin\n  yaş: tam\n  notlar: liste[tam]\nson\n"


def wasm_run(src):
    out, stats = [], {}
    try:
        run_wasm(lower_statements(load_program(src)), GRANT, out.append, stats=stats)
        return out, None, stats
    except CANError as exc:
        return out, str(exc), stats


def vm_run(src):
    out = []
    try:
        run_program(src, grants=GRANT, output=out.append, engine="vm")
        return out, None
    except CANError as exc:
        return out, str(exc)


def no_leak(test, src):
    out, err, stats = wasm_run(src)
    test.assertEqual(vm_run(src), (out, err), src)
    test.assertIsNone(err, src)
    test.assertEqual(stats.get("live"), 0, src)
    return out


class Equality(unittest.TestCase):
    def test_lists(self):
        out = no_leak(self, 'değişken a = [1, 2, 3]\nyazdır(a == [1, 2, 3])\nyazdır(a != [1, 2, 3])\nyazdır(a == [1, 2])\n'
                            'yazdır([1, 2] == a)\nyazdır(a == [1, 2, 4])\nyazdır(["x", "y"] == ["x", "y"])\nyazdır(["x"] == ["y"])\n'
                            'yazdır([[1], [2, 3]] == [[1], [2, 3]])\nyazdır([[1], [2, 3]] == [[1], [2, 4]])\n'
                            'yazdır([1.5, 2.0] == [1.5, 2.0])\nyazdır([true, false] == [true, true])\n')
        self.assertEqual(out[:3], ["True", "False", "False"])

    def test_floats_follow_python(self):
        no_leak(self, 'değişken z = 0.0\nyazdır([z] == [0.0 * -1.0])\nyazdır([1.5] == [1.5000001])\n')

    def test_records(self):
        no_leak(self, RECORDS + 'değişken a = Kişi("Ali", 3, [1, 2])\nyazdır(a == Kişi("Ali", 3, [1, 2]))\n'
                               'yazdır(a == Kişi("Ali", 3, [1, 3]))\nyazdır(a != Kişi("Veli", 3, [1, 2]))\n'
                               'yazdır([a] == [Kişi("Ali", 3, [1, 2])])\n')

    def test_maps_ignore_order(self):
        no_leak(self, 'değişken d: sözlük[metin, tam] = {"a": 1, "b": 2}\ndeğişken e: sözlük[metin, tam] = {"b": 2, "a": 1}\n'
                      'yazdır(d == e)\ne["a"] = 5\nyazdır(d == e)\nyazdır(d != e)\n')

    def test_results(self):
        no_leak(self, 'yazdır(tam_dene("12") == tam_dene("12"))\nyazdır(tam_dene("x") == tam_dene("y"))\n')

    def test_order_comparison_is_refused(self):
        out, err, _ = wasm_run('yazdır([1] < [2])\n')
        self.assertIsNotNone(err)


class TextOfContainers(unittest.TestCase):
    def test_lists_and_records(self):
        no_leak(self, RECORDS + 'değişken a = Kişi("Ali", 3, [1, 2])\nyazdır(metin_yap([1, 2, 3]) + "!")\nyazdır(metin_yap(a))\n'
                               'yazdır(metin_yap(["a", "it\'s", "q\\"t"]))\nyazdır(metin_yap([1.5, 2.0, 1e20]))\n'
                               'yazdır(metin_yap([true, false]))\nyazdır(uzunluk(metin_yap([[1], [2]])))\n')

    def test_maps_and_results(self):
        no_leak(self, 'değişken d: sözlük[metin, tam] = {"a": 1, "b": 2}\nyazdır(metin_yap(d))\n'
                      'yazdır(metin_yap(tam_dene("7")))\nyazdır(metin_yap(tam_dene("x")))\n'
                      'yazdır("d: " + metin_yap(anahtarlar(d)))\n')

    def test_special_characters(self):
        no_leak(self, 'yazdır(metin_yap(["a\\nb", "tab\\t", "ü", "\\u00a0"]))\n')


if __name__ == "__main__":
    unittest.main()
