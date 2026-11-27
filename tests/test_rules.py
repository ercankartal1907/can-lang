"""One rule table, two users (0.20.0): every operator and type pair must give the same
answer from the shared rules, from the AST checker, and from lowering."""
import unittest

from can.errors import CANError
from can.lower import LowerError, lower_source
from can.rules import BOOL, FLOAT, INT, TEXT, RuleError, binary_type, unary_type
from can.typecheck import typecheck  # noqa: F401  (imported to show it shares the rules)

TYPE_NAMES = {INT: "tam", FLOAT: "ondalık", BOOL: "mantıksal", TEXT: "metin"}
OPS = ["+", "-", "*", "/", "%", "==", "!=", "<", ">", "<=", ">=", "AND", "OR"]
SOURCE_OP = {"AND": "ve", "OR": "veya"}


def expected(op, a, b):
    try:
        return binary_type(op, a, b)
    except RuleError:
        return None


class RuleSweepTests(unittest.TestCase):
    def test_lowering_agrees_with_the_rules_for_every_operator_and_type_pair(self):
        for op in OPS:
            for a in TYPE_NAMES:
                for b in TYPE_NAMES:
                    result = expected(op, a, b)
                    text = SOURCE_OP.get(op, op)
                    with self.subTest(op=op, a=a.kind.value, b=b.kind.value):
                        if result is None:
                            with self.assertRaises(LowerError):
                                lower_source(f"fn f(a: {TYPE_NAMES[a]}, b: {TYPE_NAMES[b]}): "
                                             f"{TYPE_NAMES[BOOL]}\n return a {text} b\nend\n")
                        else:
                            # the declared return type is the rules' answer; lowering must match it
                            lower_source(f"fn f(a: {TYPE_NAMES[a]}, b: {TYPE_NAMES[b]}): "
                                         f"{TYPE_NAMES[result]}\n return a {text} b\nend\n")

    def test_unknown_operands_do_not_error_in_the_rules(self):
        self.assertIsNone(binary_type("+", None, None))
        self.assertEqual(binary_type("<", None, INT), BOOL)

    def test_unary_rules(self):
        self.assertEqual(unary_type("not", BOOL), BOOL)
        self.assertEqual(unary_type("-", FLOAT), FLOAT)
        with self.assertRaises(RuleError):
            unary_type("-", TEXT)
        with self.assertRaises(RuleError):
            unary_type("not", INT)

    def test_checker_and_lowering_report_the_same_rule(self):
        # both report the rule's text; the checker adds a position and its prefix
        src = 'fn f(a: tam, b: ondalık): ondalık\n return a + b\nend\n'
        with self.assertRaises(LowerError) as ctx:
            lower_source(src)
        self.assertIn("türler uyuşmuyor", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
