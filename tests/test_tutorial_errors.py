"""The error examples in docs/baslangic.md show the messages CAN really prints (0.55.0)."""
import re
import unittest
from pathlib import Path

from can.errors import CANError
from can.runtime import Interpreter
from can.security import SecurityPolicy

ROOT = Path(__file__).resolve().parent.parent
TUTORIAL = (ROOT / "docs" / "baslangic.md").read_text(encoding="utf-8")
BODY = r"((?:(?!```).)*)"
PAIRS = re.findall(r"```can\n" + BODY + r"```\n\n```error\n" + BODY + r"```", TUTORIAL, flags=re.S)


class TutorialErrorTests(unittest.TestCase):
    def test_error_examples_show_the_real_message(self):
        self.assertGreaterEqual(len(PAIRS), 2, "the debugging section lost examples")
        for code, expected in PAIRS:
            with self.subTest(example=code.splitlines()[0]):
                with self.assertRaises(CANError) as caught:
                    Interpreter(output=[].append,
                                policy=SecurityPolicy(granted_capabilities=frozenset({"console.write"})),
                                filesystem_root=".can_sandbox_unused").run(code)
                self.assertEqual(str(caught.exception), expected.strip())


if __name__ == "__main__":
    unittest.main()
