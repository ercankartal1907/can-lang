"""The examples in docs/baslangic.md must run and print what the tutorial shows (0.50.0)."""
import re
import unittest
from pathlib import Path

from can.runtime import Interpreter
from can.security import SecurityPolicy

ROOT = Path(__file__).resolve().parent.parent
TUTORIAL = (ROOT / "docs" / "baslangic.md").read_text(encoding="utf-8")
BODY = r"((?:(?!```).)*)"
PAIRS = re.findall(r"```can\n" + BODY + r"```\n\n```text\n" + BODY + r"```", TUTORIAL, flags=re.S)
INPUT_EXAMPLE = "satır_oku"


class TutorialTests(unittest.TestCase):
    def test_every_example_prints_what_the_tutorial_shows(self):
        self.assertGreaterEqual(len(PAIRS), 8, "the tutorial lost examples")
        for code, expected in PAIRS:
            if INPUT_EXAMPLE in code:
                continue  # needs an explicit grant and input; covered by test_console_input
            with self.subTest(example=code.splitlines()[0]):
                out = []
                Interpreter(output=out.append,
                            policy=SecurityPolicy(granted_capabilities=frozenset({"console.write"})),
                            filesystem_root=".can_sandbox_unused").run(code)
                self.assertEqual("\n".join(out) + "\n", expected)


if __name__ == "__main__":
    unittest.main()
