"""IR verifier dominance rules (0.22.0). Modules are built by hand so every case is explicit."""
import unittest

from can.ir import validate_module
from can.ir.core import (
    BlockRef, CANBasicBlock, CANFunction, CANInstruction, CANModule, CANType,
    IRValidationError, Literal, TypeKind, TypeOperand, VarRef,
)

I64 = CANType(TypeKind.INT, "", 64, True)
BOOL = CANType(TypeKind.BOOL)


def ins(op, operands=(), result=None):
    return CANInstruction(op, list(operands), result)


def module(blocks, ret=I64):
    return CANModule("m", functions=[CANFunction("f", [], ret, blocks)])


def const(value, typ, result):
    return ins("const", [Literal(typ, value)], result)


class DominanceTests(unittest.TestCase):
    def test_definition_in_a_later_listed_block_that_dominates_the_use(self):
        # The old verifier rejected this because `use` is listed before `def_block`.
        m = module([
            CANBasicBlock("entry", [ins("branch", [BlockRef("def_block")])]),
            CANBasicBlock("use", [ins("add", [VarRef("v"), VarRef("v")], "r"),
                                  ins("return", [VarRef("r")])]),
            CANBasicBlock("def_block", [const(5, I64, "v"), ins("branch", [BlockRef("use")])]),
        ])
        validate_module(m)

    def test_sibling_definition_does_not_dominate(self):
        m = module([
            CANBasicBlock("entry", [const(True, BOOL, "c"),
                                    ins("conditional_branch", [VarRef("c"), BlockRef("a"), BlockRef("b")])]),
            CANBasicBlock("a", [const(1, I64, "v"), ins("return", [VarRef("v")])]),
            CANBasicBlock("b", [ins("return", [VarRef("v")])]),
        ])
        with self.assertRaisesRegex(IRValidationError, "dominate etmiyor"):
            validate_module(m)

    def test_use_before_definition_in_the_same_block(self):
        m = module([CANBasicBlock("entry", [
            ins("add", [VarRef("v"), VarRef("v")], "r"),
            const(5, I64, "v"),
            ins("return", [VarRef("r")]),
        ])])
        with self.assertRaisesRegex(IRValidationError, "önce tanımlanıyor"):
            validate_module(m)

    def test_phi_from_both_branches_is_valid(self):
        m = module([
            CANBasicBlock("entry", [const(True, BOOL, "c"),
                                    ins("conditional_branch", [VarRef("c"), BlockRef("a"), BlockRef("b")])]),
            CANBasicBlock("a", [const(1, I64, "v"), ins("branch", [BlockRef("j")])]),
            CANBasicBlock("b", [const(2, I64, "w"), ins("branch", [BlockRef("j")])]),
            CANBasicBlock("j", [ins("phi", [TypeOperand(I64), VarRef("v"), BlockRef("a"),
                                            VarRef("w"), BlockRef("b")], "r"),
                                ins("return", [VarRef("r")])]),
        ])
        validate_module(m)

    def test_phi_value_must_dominate_its_incoming_block(self):
        # v is defined in a, but b is the incoming block for v
        m = module([
            CANBasicBlock("entry", [const(True, BOOL, "c"),
                                    ins("conditional_branch", [VarRef("c"), BlockRef("a"), BlockRef("b")])]),
            CANBasicBlock("a", [const(1, I64, "v"), ins("branch", [BlockRef("j")])]),
            CANBasicBlock("b", [const(2, I64, "w"), ins("branch", [BlockRef("j")])]),
            CANBasicBlock("j", [ins("phi", [TypeOperand(I64), VarRef("v"), BlockRef("b"),
                                            VarRef("w"), BlockRef("a")], "r"),
                                ins("return", [VarRef("r")])]),
        ])
        with self.assertRaisesRegex(IRValidationError, "dominate edilmiyor"):
            validate_module(m)

    def test_unreachable_block_is_rejected(self):
        m = module([
            CANBasicBlock("entry", [ins("return", [Literal(I64, 0)])]),
            CANBasicBlock("dead", [ins("return", [Literal(I64, 1)])]),
        ])
        with self.assertRaisesRegex(IRValidationError, "erişilemeyen blok"):
            validate_module(m)


if __name__ == "__main__":
    unittest.main()
