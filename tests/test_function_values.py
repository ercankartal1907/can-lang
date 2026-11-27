import unittest

from can.bytecode import VM, compile_module
from can.bytecode_format import decode, encode
from can.engine import load_program
from can.errors import CANError
from can.ir import IRValidationError, validate_module
from can.ir.core import CANFunction, CANModule, CANType, Literal, TypeKind
from can.lower import LowerError, TOPLEVEL, lower_statements
from can.runtime import Interpreter

KARE = """
fn kare(x: tam): tam
    return x * x
end
"""
UYGULA = """
fn uygula(f: işlev(tam): tam, x: tam): tam
    return f(x)
end
"""


def interp(src):
    out = []
    Interpreter(output=out.append).run(src)
    return out


def all_engines(src):
    module = lower_statements(load_program(src))
    vm_out = []
    VM(compile_module(module), granted={"console.write"}, output=vm_out.append).call(TOPLEVEL, [])
    bc_out = []
    VM(decode(encode(compile_module(module))), granted={"console.write"},
       output=bc_out.append).call(TOPLEVEL, [])
    return interp(src), vm_out, bc_out


class FunctionValueTests(unittest.TestCase):
    def test_passed_as_argument_on_every_engine(self):
        src = KARE + UYGULA + "yazdır(uygula(kare, 4))\n"
        self.assertEqual(all_engines(src), (["16"], ["16"], ["16"]))

    def test_stored_in_a_variable_and_called(self):
        src = KARE + "let g = kare\nyazdır(g(3))\n"
        self.assertEqual(all_engines(src), (["9"], ["9"], ["9"]))

    def test_returned_from_a_function(self):
        src = KARE + ("fn ver(): işlev(tam): tam\n return kare\nend\n"
                      "let h = ver()\nyazdır(h(5))\n")
        self.assertEqual(all_engines(src), (["25"], ["25"], ["25"]))

    def test_wrong_signature_is_refused_by_both(self):
        src = ("fn yarim(x: ondalık): ondalık\n return x\nend\n" + UYGULA +
               "yazdır(uygula(yarim, 2))\n")
        with self.assertRaises(CANError):
            interp(src)
        with self.assertRaises(LowerError):
            lower_statements(load_program(src))

    def test_wrong_signature_in_a_declaration_is_refused_even_if_never_called(self):
        src = KARE + "let g: işlev(ondalık): ondalık = kare\n"
        with self.assertRaises(CANError):
            interp(src)
        with self.assertRaises(LowerError):
            lower_statements(load_program(src))

    def test_untyped_function_cannot_be_a_value(self):
        src = "fn kare2(x)\n return x * x\nend\nlet g = kare2\n"
        with self.assertRaises(CANError):
            interp(src)
        with self.assertRaises(LowerError):
            lower_statements(load_program(src))

    def test_function_values_cannot_be_compared(self):
        src = KARE + "yazdır(kare == kare)\n"
        with self.assertRaises(CANError):
            interp(src)
        with self.assertRaises(LowerError):
            lower_statements(load_program(src))

    def test_wrong_argument_count_through_a_value(self):
        src = KARE + UYGULA + "fn bozuk(f: işlev(tam): tam): tam\n return f(1, 2)\nend\n"
        with self.assertRaises(LowerError):
            lower_statements(load_program(src))

    def test_verifier_refuses_a_value_naming_a_missing_function(self):
        ghost = Literal(CANType(TypeKind.FUNCTION, signature=((), CANType(TypeKind.VOID))), "yok")
        from can.ir.core import CANBasicBlock, CANInstruction
        main = CANFunction(TOPLEVEL, [], CANType(TypeKind.VOID),
                           [CANBasicBlock("entry", [CANInstruction("const", [ghost], "v"),
                                                    CANInstruction("return", [])])])
        with self.assertRaisesRegex(IRValidationError, "tanımsız fonksiyonu"):
            validate_module(CANModule("m", functions=[main]))


if __name__ == "__main__":
    unittest.main()
