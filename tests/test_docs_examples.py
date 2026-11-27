"""The code blocks in docs/typing.md must run (0.34.0). A doc that drifts from the
language fails here instead of misleading a reader."""
import unittest
from pathlib import Path

from can.engine import load_program
from can.lower import lower_statements
from can.runtime import Interpreter

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "typing.md"


def code_blocks(text):
    """Indented blocks (four spaces) that follow a blank line, as written in the doc."""
    blocks, current = [], []
    for line in text.splitlines():
        if line.startswith("    ") and line.strip():
            current.append(line[4:])
        else:
            if current:
                blocks.append("\n".join(current))
                current = []
    if current:
        blocks.append("\n".join(current))
    return blocks


class DocExampleTests(unittest.TestCase):
    def test_every_code_block_in_typing_doc_runs(self):
        blocks = code_blocks(DOC.read_text(encoding="utf-8"))
        self.assertTrue(blocks, "no code blocks found in docs/typing.md")
        for block in blocks:
            with self.subTest(block=block.splitlines()[0]):
                Interpreter(output=[].append).run(block + "\n")

    def test_declared_example_also_lowers(self):
        blocks = code_blocks(DOC.read_text(encoding="utf-8"))
        block = next(b for b in blocks if "fn topla" in b)
        lower_statements(load_program(block + "\n"))


if __name__ == "__main__":
    unittest.main()
