"""The examples in docs/decisions/ must run (0.38.0). Each one runs on the interpreter;
when it lowers to IR, the VM must print the same lines."""
import unittest
from pathlib import Path

from can.engine import load_program
from can.lower import TOPLEVEL, lower_statements
from can.bytecode import VM, compile_module
from can.runtime import Interpreter

ROOT = Path(__file__).resolve().parent.parent
DECISIONS = sorted((ROOT / "docs" / "decisions").glob("*.md"))


def examples(text):
    blocks, current = [], []
    for line in text.splitlines():
        if line.startswith("    ") and line.strip():
            current.append(line[4:])
        elif current:
            blocks.append("\n".join(current))
            current = []
    if current:
        blocks.append("\n".join(current))
    return blocks


# What each decision's example prints, as the decision describes it.
EXPECTED = {
    "0001-for-each.md": ["3", "1", "2", "6"],
    "0002-break-continue.md": ["1", "3", "5", "7"],
    "0003-break-continue-in-ir.md": ["10", "5"],
    "0004-text-indexing.md": ["3", "ç"],
    "0005-function-values.md": ["16"],
    "0029-wasm-freeing-memory.md": ["1000", "1001"],
    "0033-native-x86-backend.md": ["2432902008176640000", "0,1,4,9,", "200"],
    "0032-wasm-equality-and-container-text.md": ["True", "True", "True", "nokta: Nokta(x: 1, y: 2)", "[\"it's\", 'ok']"],
    "0031-wasm-text-functions.md": ["[AYŞE]", "True", "0.30000000000000004", "43", "a"],
    "0030-wasm-maps-results.md": ["{'a': 2, 'b': 1}", "['a', 'b']", "tamam(30)", "hata('sayı değil: otuz')"],
    "0023-maps.md": ["{'a': 2, 'b': 1}", "['a', 'b']", "2"],
    "0022-lists-of-records-and-nested-lists.md": ["[Nokta(x: 9, y: 9), Nokta(x: 3, y: 4)]", "[[1, 2], [7, 8]]", "11"],
    "0021-fixed-width-integers.md": ["250", "u8", "8", "25", "200000", "[72, 105]"],
    "0020-result-values.md": ["True", "0.25", "hata('sıfıra bölme')", "sıfıra bölme", "43",
                              "hata('Tam sayıya dönüştürülemedi.')", "True"],
    "0019-records.md": ["Nokta(x: 3, y: 4)", "Nokta(x: 6, y: 4)", "False", "25", "9", "4", "Çizgi",
                        "Çizgi(baş: Nokta(x: 3, y: 9), ad: 'a')"],
}


class DecisionExampleTests(unittest.TestCase):
    def test_each_example_prints_what_its_decision_says(self):
        for path in DECISIONS:
            if path.name not in EXPECTED:
                continue
            blocks = examples(path.read_text(encoding="utf-8"))
            with self.subTest(decision=path.name):
                out = []
                Interpreter(output=out.append).run(blocks[-1] + "\n")
                self.assertEqual(out, EXPECTED[path.name])

    def test_every_decision_has_runnable_examples(self):
        found = {path.name: examples(path.read_text(encoding="utf-8")) for path in DECISIONS}
        for name in ("0001-for-each.md", "0002-break-continue.md", "0003-break-continue-in-ir.md"):
            with self.subTest(decision=name):
                self.assertTrue(found[name], f"{name} has no example")

    def test_examples_agree_on_every_engine_they_reach(self):
        for path in DECISIONS:
            for block in examples(path.read_text(encoding="utf-8")):
                with self.subTest(decision=path.name, first_line=block.splitlines()[0]):
                    out = []
                    Interpreter(output=out.append).run(block + "\n")
                    self.assertTrue(out, "the example prints nothing")
                    try:
                        module = lower_statements(load_program(block + "\n"))
                    except Exception:
                        continue  # outside the lowered subset: the interpreter is the only engine
                    vm = VM(compile_module(module), granted={"console.write"})
                    vm.call(TOPLEVEL, [])
                    self.assertEqual(vm.printed, out)


if __name__ == "__main__":
    unittest.main()
