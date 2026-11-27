import unittest

from can.ir import dumps, loads, to_dict, validate_module
from can.ir.core import (
    BlockRef, CANBasicBlock, CANFunction, CANInstruction, CANModule, CANType,
    FuncRef, IRValidationError, Literal, TypeKind, VarRef,
)
from can.ir.serial import from_dict

I32 = CANType(TypeKind.INT, "", 32, True)
F64 = CANType(TypeKind.FLOAT, "", 64, True)
BOOL = CANType(TypeKind.BOOL)
VOID = CANType(TypeKind.VOID)


def ins(op, operands=(), result=None):
    return CANInstruction(op, list(operands), result)


def module_with(blocks, params=(), ret=I32, extra_functions=()):
    fn = CANFunction("main", list(params), ret, blocks)
    return CANModule("demo", functions=[fn, *extra_functions])


def ok_add_module():
    return module_with(
        [CANBasicBlock("entry", [
            ins("const", [Literal(I32, 2)], "two"),
            ins("add", [VarRef("a"), VarRef("two")], "s"),
            ins("return", [VarRef("s")]),
        ])],
        params=[("a", I32)],
    )


class IRValidTests(unittest.TestCase):
    def test_valid_module_passes(self):
        validate_module(ok_add_module())

    def test_roundtrip_is_lossless(self):
        module = ok_add_module()
        self.assertEqual(to_dict(loads(dumps(module))), to_dict(module))

    def test_branch_and_loop_structure_passes(self):
        module = module_with([
            CANBasicBlock("entry", [
                ins("const", [Literal(I32, 0)], "i"),
                ins("branch", [BlockRef("head")]),
            ]),
            CANBasicBlock("head", [
                ins("const", [Literal(I32, 3)], "lim"),
                ins("lt", [VarRef("i"), VarRef("lim")], "c"),
                ins("conditional_branch", [VarRef("c"), BlockRef("entry"), BlockRef("done")]),
            ]),
            CANBasicBlock("done", [ins("return", [VarRef("i")])]),
        ])
        validate_module(module)


class IRRejectTests(unittest.TestCase):
    def assertInvalid(self, module, pattern=None):
        if pattern:
            with self.assertRaisesRegex(IRValidationError, pattern):
                validate_module(module)
        else:
            with self.assertRaises(IRValidationError):
                validate_module(module)

    def test_unknown_ir_version(self):
        module = ok_add_module()
        module.ir_version = 2
        self.assertInvalid(module, "Desteklenmeyen IR sürümü")

    def test_undefined_variable(self):
        module = module_with([CANBasicBlock("entry", [ins("return", [VarRef("nope")])])])
        self.assertInvalid(module, "tanımsız değişken")

    def test_missing_terminator(self):
        module = module_with([CANBasicBlock("entry", [ins("const", [Literal(I32, 1)], "x")])])
        self.assertInvalid(module, "terminator")

    def test_terminator_in_middle_of_block(self):
        module = module_with([CANBasicBlock("entry", [
            ins("return", [Literal(I32, 1)]),
            ins("return", [Literal(I32, 2)]),
        ])])
        self.assertInvalid(module, "ortasında")

    def test_empty_block(self):
        module = module_with([CANBasicBlock("entry", [])])
        self.assertInvalid(module, "boş")

    def test_bad_branch_target(self):
        module = module_with([CANBasicBlock("entry", [ins("branch", [BlockRef("ghost")])])])
        self.assertInvalid(module, "geçersiz dal hedefi")

    def test_branch_target_must_be_block_ref_not_string(self):
        module = module_with([CANBasicBlock("entry", [ins("branch", ["entry"])])])
        self.assertInvalid(module, "BlockRef")

    def test_int_plus_float_rejected(self):
        module = module_with([CANBasicBlock("entry", [
            ins("const", [Literal(I32, 1)], "a"),
            ins("const", [Literal(F64, 1.0)], "b"),
            ins("add", [VarRef("a"), VarRef("b")], "c"),
            ins("return", [VarRef("c")]),
        ])])
        self.assertInvalid(module, "türleri uyuşmuyor")

    def test_condition_must_be_bool(self):
        module = module_with([CANBasicBlock("entry", [
            ins("conditional_branch", [Literal(I32, 1), BlockRef("entry"), BlockRef("entry")]),
        ])])
        self.assertInvalid(module, "bool")

    def test_ssa_redefinition_rejected(self):
        module = module_with([CANBasicBlock("entry", [
            ins("const", [Literal(I32, 1)], "x"),
            ins("const", [Literal(I32, 2)], "x"),
            ins("return", [VarRef("x")]),
        ])])
        self.assertInvalid(module, "SSA")

    def test_constant_division_by_zero_rejected(self):
        module = module_with([CANBasicBlock("entry", [
            ins("const", [Literal(I32, 7)], "a"),
            ins("div", [VarRef("a"), Literal(I32, 0)], "q"),
            ins("return", [VarRef("q")]),
        ])])
        self.assertInvalid(module, "sıfıra bölme")

    def test_integer_literal_overflow_rejected(self):
        i8 = CANType(TypeKind.INT, "", 8, True)
        module = module_with([CANBasicBlock("entry", [
            ins("const", [Literal(i8, 200)], "x"),
            ins("return", [VarRef("x")]),
        ])])
        self.assertInvalid(module, "taşma")

    def test_return_value_in_void_function_rejected(self):
        module = module_with([CANBasicBlock("entry", [ins("return", [Literal(I32, 1)])])], ret=VOID)
        self.assertInvalid(module, "argüman|operand")

    def test_missing_return_value_rejected(self):
        module = module_with([CANBasicBlock("entry", [ins("return")])], ret=I32)
        self.assertInvalid(module)

    def test_call_arity_checked(self):
        callee = CANFunction("twice", [("x", I32)], I32,
                             [CANBasicBlock("entry", [ins("return", [VarRef("x")])])])
        main = CANFunction("main", [], I32, [CANBasicBlock("entry", [
            ins("call", [FuncRef("twice")], "r"),
            ins("return", [VarRef("r")]),
        ])])
        self.assertInvalid(CANModule("demo", functions=[main, callee]), "argüman bekliyor")

    def test_call_to_missing_function(self):
        module = module_with([CANBasicBlock("entry", [
            ins("call", [FuncRef("missing")], "r"),
            ins("return", [VarRef("r")]),
        ])])
        self.assertInvalid(module, "tanımsız fonksiyon")

    def test_unknown_opcode(self):
        module = module_with([CANBasicBlock("entry", [ins("system_exec", []), ins("return", [Literal(I32, 0)])])])
        self.assertInvalid(module, "opcode")

    def test_memory_opcodes_not_in_ir_v1(self):
        module = module_with([CANBasicBlock("entry", [ins("load", [VarRef("p")], "x"),
                                                     ins("return", [VarRef("x")])])])
        self.assertInvalid(module, "opcode")

    def test_unknown_capability_in_module(self):
        module = ok_add_module()
        module.capabilities = frozenset({"root.access"})
        self.assertInvalid(module, "Bilinmeyen yetenek")

    def test_duplicate_function_names(self):
        a = module_with([CANBasicBlock("entry", [ins("return", [Literal(I32, 1)])])])
        self.assertInvalid(CANModule("demo", functions=[a.functions[0], a.functions[0]]), "Yinelenen fonksiyon")

    def test_nan_literal_rejected(self):
        module = module_with([CANBasicBlock("entry", [
            ins("const", [Literal(F64, float("nan"))], "x"),
            ins("return", [VarRef("x")]),
        ])])
        self.assertInvalid(module, "sonlu")


class IRSerialTests(unittest.TestCase):
    def test_loads_rejects_nan_token(self):
        with self.assertRaisesRegex(IRValidationError, "yasak"):
            loads('{"format":"can-ir","ir_version":1,"x":NaN}')

    def test_loads_rejects_wrong_format(self):
        with self.assertRaisesRegex(IRValidationError, "can-ir"):
            loads('{"format":"other","ir_version":1}')

    def test_from_dict_rejects_bool_as_int(self):
        data = to_dict(ok_add_module())
        data["functions"][0]["blocks"][0]["instructions"][0]["operands"][0]["type"]["bits"] = True
        with self.assertRaisesRegex(IRValidationError, "bool"):
            from_dict(data)

    def test_from_dict_reports_unsupported_version(self):
        data = to_dict(ok_add_module())
        data["ir_version"] = 9
        with self.assertRaisesRegex(IRValidationError, "migration kaydı yok"):
            from_dict(data)

    def test_bool_literal_survives_roundtrip(self):
        module = module_with([CANBasicBlock("entry", [
            ins("const", [Literal(BOOL, True)], "t"),
            ins("return", [Literal(I32, 0)]),
        ])])
        restored = loads(dumps(module))
        self.assertIs(restored.functions[0].blocks[0].instructions[0].operands[0].value, True)


if __name__ == "__main__":
    unittest.main()
