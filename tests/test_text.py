import unittest

from can.bytecode import VM, compile_module
from can.ir import IREvaluator, IRRuntimeError, dumps, loads
from can.lower import LowerError, lower_source
from can.runtime import Interpreter

from test_lower import interp

GREET = """
fn selamla(ad: metin): metin
    return "Merhaba " + ad
end
fn uret(n: int): metin
    let s: metin = ""
    let i: int = 0
    while i < n
        s = s + "ab"
        i = i + 1
    end
    return s
end
fn sirala(a: metin, b: metin): bool
    return a < b
end
fn ayni(a: metin, b: metin): bool
    return a == b
end
fn duyur(ad: metin)
    yazdır("Selam, " + ad + "!")
    yazdır(ad == "Ada")
end
"""


def run_both(src, call_name, args):
    module = lower_source(src)
    evaluator = IREvaluator(module, granted={"console.write"})
    value = evaluator.call(call_name, args)
    vm = VM(compile_module(module), granted={"console.write"})
    vm_value = vm.call(call_name, args)
    return value, evaluator.printed, vm_value, vm.printed


class TextTests(unittest.TestCase):
    def test_concatenation_matches_interpreter(self):
        value, _, vm_value, _ = run_both(GREET, "selamla", ["Ada"])
        self.assertEqual(value, "Merhaba Ada")
        self.assertEqual(vm_value, value)
        self.assertEqual(interp(GREET, "selamla", ["Ada"]), value)

    def test_loop_builds_text_through_phi(self):
        value, _, vm_value, _ = run_both(GREET, "uret", [4])
        self.assertEqual(value, "abababab")
        self.assertEqual(vm_value, value)
        self.assertEqual(interp(GREET, "uret", [4]), value)

    def test_comparisons_match_interpreter(self):
        for args in (["a", "b"], ["b", "a"], ["x", "x"]):
            with self.subTest(args=args):
                value, _, vm_value, _ = run_both(GREET, "sirala", args)
                self.assertEqual(vm_value, value)
                self.assertEqual(interp(GREET, "sirala", args), str(value))
                value, _, vm_value, _ = run_both(GREET, "ayni", args)
                self.assertEqual(vm_value, value)
                self.assertEqual(interp(GREET, "ayni", args), str(value))

    def test_print_of_text_matches_interpreter(self):
        out = []
        Interpreter(output=out.append).run(GREET + '\nduyur("Ada")')
        _, printed, _, vm_printed = run_both(GREET, "duyur", ["Ada"])
        self.assertEqual(printed, out)
        self.assertEqual(vm_printed, out)

    def test_text_roundtrips_through_serialization(self):
        module = loads(dumps(lower_source(GREET)))
        self.assertEqual(IREvaluator(module).call("selamla", ["Çağrı"]), "Merhaba Çağrı")

    def test_concatenation_limit(self):
        import can.ir.eval as ev
        old = ev.MAX_STRING_CHARS
        ev.MAX_STRING_CHARS = 10
        try:
            with self.assertRaisesRegex(IRRuntimeError, "sınırı"):
                IREvaluator(lower_source(GREET)).call("uret", [10])
        finally:
            ev.MAX_STRING_CHARS = old


class TextRejectTests(unittest.TestCase):
    def test_text_minus_rejected(self):
        with self.assertRaisesRegex(LowerError, "desteklenmiyor"):
            lower_source('fn f(a: metin, b: metin): metin\n return a - b\nend\n')

    def test_text_times_int_rejected(self):
        with self.assertRaises(LowerError):
            lower_source('fn f(a: metin): metin\n return a * 2\nend\n')

    def test_text_plus_int_rejected(self):
        with self.assertRaises(LowerError):
            lower_source('fn f(a: metin): metin\n return a + 1\nend\n')


if __name__ == "__main__":
    unittest.main()
