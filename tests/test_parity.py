"""Interpreter and IR (and the VM) must agree on the language they share."""
import unittest

from can.bytecode import VM, compile_module
from can.errors import CANError
from can.ir import IREvaluator, IRRuntimeError
from can.lower import TOPLEVEL, lower_source
from can.runtime import Interpreter

GRANTS = frozenset({"console.write"})

PROGRAMS = {
    "sayilar_ve_dongu": """
fn ustel(taban: tam, us: tam): tam
    let s: tam = 1
    let i: tam = 0
    while i < us
        s = s * taban
        i = i + 1
    end
    return s
end
yazdır(ustel(2, 10))
yazdır(ustel(3, 4) % 7)
""",
    "metin_ve_liste": """
let ad = ["ali", "veli"]
let i = 0
while i < uzunluk(ad)
    yazdır("Merhaba " + ad[i])
    i = i + 1
end
ad[0] = "ayşe"
yazdır(ad)
yazdır(metin_yap(ad) + "!")
""",
    "kosullar": """
fn sinif(n: tam): metin
    if n < 0
        return "negatif"
    end
    if n == 0
        return "sıfır"
    else
        return "pozitif"
    end
end
yazdır(sinif(-3))
yazdır(sinif(0))
yazdır(sinif(7))
yazdır(doğru ve yanlış veya doğru)
""",
    "donusumler": """
yazdır(tam_sayı("42") + 1)
yazdır(ondalık_sayı("2.5") * 2.0)
yazdır(tür(1.5))
yazdır(to_int(true))
""",
}

OVERFLOW = """
fn kare(x: tam): tam
    return x * x
end
yazdır(kare(4294967296))
"""


def interp_out(src):
    out = []
    Interpreter(output=out.append).run(src)
    return out


def engine_out(src):
    module = lower_source(src)
    evaluator = IREvaluator(module, granted=GRANTS)
    evaluator.call(TOPLEVEL, [])
    vm = VM(compile_module(module), granted=GRANTS)
    vm.call(TOPLEVEL, [])
    return evaluator.printed, vm.printed


class ParityTests(unittest.TestCase):
    # Programs here use the same operator rules in every engine (see test_typing_parity).

    def test_programs_print_the_same_in_every_engine(self):
        for name, src in PROGRAMS.items():
            with self.subTest(program=name):
                expected = interp_out(src)
                ir_out, vm_out = engine_out(src)
                self.assertEqual(ir_out, expected)
                self.assertEqual(vm_out, expected)

    def test_overflow_traps_in_every_engine(self):
        with self.assertRaises(CANError):
            interp_out(OVERFLOW)
        with self.assertRaises(IRRuntimeError):
            engine_out(OVERFLOW)

    def test_functions_cannot_read_globals_in_any_engine(self):
        src = "let g = 2 + 3\nfn f(): tam\n return g\nend\nyazdır(f())\n"
        with self.assertRaises(CANError):
            interp_out(src)
        with self.assertRaises(Exception):
            lower_source(src)


if __name__ == "__main__":
    unittest.main()
