"""Interpreter and IR apply the same operator type rules (0.13.0)."""
import unittest

from can.errors import CANError
from can.lower import LowerError, lower_source
from can.runtime import Interpreter

REJECTED = {
    "tam_ondalik_toplam": "1 + 2.5",
    "ondalik_carpim_tam": "2.5 * 2",
    "tam_bolme": "10 / 2",
    "ondalik_mod": "7.0 % 2",
    "tam_ondalik_esit": "1 == 1.0",
    "metin_tekrar": '"a" * 2',
    "mantiksal_toplam": "doğru + 1",
    "metin_sayi_siralama": '"a" < 1',
}

ACCEPTED = {
    "ondalik_carpim": ("2.5 * 2.0", "5.0"),
    "ondalik_bolme": ("10.0 / 4.0", "2.5"),
    "tam_mod": ("7 % 3", "1"),
    "metin_sira": ('"a" < "b"', "True"),
    "donusum_sonrasi": ('ondalık_sayı(3) + 0.5', "3.5"),
}


def interp_out(expr):
    out = []
    Interpreter(output=out.append).run(f"yazdır({expr})")
    return out


def lowers(expr):
    lower_source(f"fn f(): tam\n yazdır({expr})\n return 0\nend\n")


class TypingParityTests(unittest.TestCase):
    def test_mixed_and_invalid_operators_rejected_by_interpreter(self):
        for name, expr in REJECTED.items():
            with self.subTest(case=name):
                with self.assertRaises(CANError):
                    interp_out(expr)

    def test_mixed_and_invalid_operators_rejected_by_ir(self):
        for name, expr in REJECTED.items():
            with self.subTest(case=name):
                with self.assertRaises(LowerError):
                    lowers(expr)

    def test_valid_operators_accepted_by_both(self):
        for name, (expr, expected) in ACCEPTED.items():
            with self.subTest(case=name):
                self.assertEqual(interp_out(expr), [expected])
                lowers(expr)  # must not raise


NON_BOOL_CONDITIONS = {
    "ve_sayi": "yazdır(1 ve doğru)",
    "veya_metin": 'yazdır("a" veya yanlış)',
    "degil_sayi": "yazdır(değil 0)",
    "eger_sayi": "eğer 1\n yazdır(1)\nson",
    "iken_sayi": "iken 0\n yazdır(1)\nson",
}


class ConditionParityTests(unittest.TestCase):
    def test_non_bool_conditions_rejected_by_interpreter(self):
        for name, src in NON_BOOL_CONDITIONS.items():
            with self.subTest(case=name):
                with self.assertRaises(CANError):
                    Interpreter(output=[].append).run(src)

    def test_non_bool_conditions_rejected_by_ir(self):
        for name, src in NON_BOOL_CONDITIONS.items():
            with self.subTest(case=name):
                wrapped = "fn f(): tam\n" + src + "\n return 0\nend\n"
                with self.assertRaises(LowerError):
                    lower_source(wrapped)

    def test_bool_conditions_accepted(self):
        out = []
        Interpreter(output=out.append).run(
            "eğer doğru ve değil yanlış\n yazdır(\"tamam\")\nson\n"
            "iken yanlış\n yazdır(1)\nson")
        self.assertEqual(out, ["tamam"])


if __name__ == "__main__":
    unittest.main()
