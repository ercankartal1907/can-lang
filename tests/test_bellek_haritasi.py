"""The kernel's fixed addresses (2.18.17, decision 0141)."""
import re
import unittest
from pathlib import Path

KERNEL = Path(__file__).resolve().parent.parent / "kernel"
OWN_KERNEL = {"gorev.can", "gorev_ana.can"}           # the task switching demo is a kernel of its own


class MemoryMap(unittest.TestCase):
    def addresses(self):
        for f in sorted(KERNEL.glob("*.can")):
            if f.name in OWN_KERNEL or f.name == "kurulum_veri.can": continue
            for line in f.read_text(encoding="utf-8").splitlines():
                for hexa in re.findall(r"\b0x([0-9A-Fa-f]{6})\b", line): yield f.name, line.strip(), int(hexa, 16)

    def test_nothing_lives_where_uefi_keeps_acpi_data(self):
        for name, line, address in self.addresses():
            self.assertFalse(0x800000 <= address < 0x900000, f"{name}: {line}")

    def test_the_editor_buffer_is_its_own(self):
        """256 KB at 0x900000; before, its end lay over the file list, the mouse ring and the graphics state."""
        text = (KERNEL / "editor.can").read_text(encoding="utf-8")
        start, size = int(re.search(r"let E_TAMPON = (0x\w+)", text)[1], 16), int(re.search(r"let E_EN_FAZLA = (\d+)", text)[1])
        for name, line, address in self.addresses():
            if start <= address < start + size: self.assertIn("E_TAMPON", line, name)


if __name__ == "__main__":
    unittest.main()
