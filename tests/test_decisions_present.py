"""Each numbered decision record exists and names its status (0.40.0)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DECISIONS = ROOT / "docs" / "decisions"


class DecisionRecordTests(unittest.TestCase):
    def test_records_are_numbered_and_have_a_status(self):
        records = sorted(DECISIONS.glob("[0-9][0-9][0-9][0-9]-*.md"))
        self.assertGreaterEqual(len(records), 5)
        for path in records:
            with self.subTest(record=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertTrue(text.startswith("# "), "record must start with a title")
                self.assertRegex(text, r"(?m)^Status: (accepted|proposed|superseded)")

    def test_proposed_records_are_not_runnable_examples(self):
        # a proposed record may show code, but it must not be an indented example the suite would run
        for path in sorted(DECISIONS.glob("[0-9][0-9][0-9][0-9]-*.md")):
            text = path.read_text(encoding="utf-8")
            if "Status: proposed" in text:
                with self.subTest(record=path.name):
                    self.assertFalse(any(line.startswith("    ") and line.strip() for line in text.splitlines()))


if __name__ == "__main__":
    unittest.main()
