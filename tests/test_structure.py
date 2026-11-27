import unittest

import can.compiler.ast as ast_mod
import can.compiler.lexer as lexer_mod
import can.compiler.parser as parser_mod
import can.runtime as runtime


class StructureTests(unittest.TestCase):
    def test_front_end_lives_in_compiler_package(self):
        self.assertIs(runtime.Parser, parser_mod.Parser)
        self.assertIs(runtime.lex, lexer_mod.lex)
        self.assertIs(runtime.Token, lexer_mod.Token)
        self.assertIs(runtime.Expr, ast_mod.Expr)
        self.assertIs(runtime.Stmt, ast_mod.Stmt)

    def test_runtime_keeps_the_interpreter(self):
        self.assertTrue(hasattr(runtime, "Interpreter") and hasattr(runtime, "Environment"))


if __name__ == "__main__":
    unittest.main()
