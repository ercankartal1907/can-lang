"""0.125.0, decision 0066: the OS guide names every shell command that `yardim` lists, and every example program."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class GuideTests(unittest.TestCase):
    def setUp(self):
        self.guide = (ROOT / "docs" / "CAN_OS_KILAVUZ.md").read_text(encoding="utf-8")

    def test_every_help_command_is_in_the_guide(self):
        shell = (ROOT / "kernel" / "kabuk.can").read_text(encoding="utf-8")
        body = shell.split("fn yardim_yaz()")[1].split("\nend\n")[0]
        names = set()
        for line in re.findall(r'konsol_yaz\("  (.+?)\\n"\)', body):
            head = re.split(r"\s{2,}", line)[0]
            names.update(re.findall(r"[a-z]+", head.split("<")[0].split("[")[0]) if "|" in head or "/" in head else [head.split()[0]])
        names -= {"A", "B"}
        self.assertGreaterEqual(len(names), 25)
        for name in sorted(names):
            with self.subTest(command=name):
                self.assertTrue(f"`{name}" in self.guide, name)

    def test_every_example_program_is_in_the_guide(self):
        examples = (ROOT / "kernel" / "ornekler.can").read_text(encoding="utf-8")
        for name in re.findall(r'ornek_yaz\("ornek/(\w+)"', examples):
            with self.subTest(example=name):
                self.assertIn(f"`{name}`", self.guide)

    def test_run_scripts_exist(self):
        for name in ("calistir_qemu.sh", "calistir_qemu.bat"):
            self.assertTrue((ROOT / "tools" / name).is_file())
