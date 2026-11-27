"""The input examples in docs/baslangic.md run with the grants and input the guide shows (0.54.0)."""
import re
import unittest
from pathlib import Path

from can.runtime import Interpreter
from can.security import SecurityPolicy

from test_console_input import feeder

ROOT = Path(__file__).resolve().parent.parent
TUTORIAL = (ROOT / "docs" / "baslangic.md").read_text(encoding="utf-8")
BODY = r"((?:(?!```).)*)"
TRIPLES = re.findall(r"```can\n" + BODY + r"```\n\n```input\n" + BODY + r"```\n\n```text\n" + BODY + r"```", TUTORIAL, flags=re.S)


class TutorialInputTests(unittest.TestCase):
    def test_input_examples_show_what_they_print(self):
        self.assertGreaterEqual(len(TRIPLES), 4, "the input section lost examples")
        for code, typed, expected in TRIPLES:
            with self.subTest(example=code.splitlines()[0]):
                chunks = []
                lines = [line for line in typed.splitlines()]
                Interpreter(output=lambda text: chunks.append(text + "\n"), prompt_sink=chunks.append,
                            reader=feeder(lines),
                            policy=SecurityPolicy(granted_capabilities=frozenset(
                                {"console.write", "console.read"}))).run(code)
                self.assertEqual("".join(chunks), expected)


if __name__ == "__main__":
    unittest.main()
