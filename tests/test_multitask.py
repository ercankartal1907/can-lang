"""Interrupts, the timer and preemptive multitasking (0.101.0, decision 0042).

`kernel/gorev.can` programs the PIC and the PIT, handles IRQ0 in the CAN function `kesme_32` and switches between tasks
with `gorev_gec`. These tests run the real image in the v86 emulator and check the refusals on the other engines."""
import unittest
from pathlib import Path

from can.cli import _load_module
from can.engine import load_program, lower_statements
from can.errors import CANError
from can.native import emulate
from can.native.bare import build_image
from can.native.x86 import run_x86
try:
    from test_x86 import HAVE_NASM
except ImportError:
    from tests.test_x86 import HAVE_NASM

KERNEL = Path(__file__).resolve().parent.parent / "kernel"
GRANTS = frozenset({"console.write", "hardware.memory", "hardware.port", "hardware.cpu"})
NASM_V86 = unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")


def _boot(path, **kw):
    return emulate.boot(build_image(_load_module(path, GRANTS), GRANTS), seconds=30, **kw)


@NASM_V86
class MultitaskTests(unittest.TestCase):
    def test_two_tasks_and_the_main_task_are_switched_by_the_timer(self):
        serial = _boot(KERNEL / "gorev_ana.can")["serial"]
        self.assertEqual(serial, "ABABABABAB\nTAMAM\n")

    def test_only_parameterless_functions_named_kesme_are_handlers(self):
        import shutil, tempfile
        with tempfile.TemporaryDirectory() as d:
            shutil.copy(KERNEL / "seri.can", d)
            p = Path(d) / "adlar.can"
            p.write_text('içe_aktar "seri.can"\nfn kesme_33(x: tam)\nend\nfn kesme_bir()\nend\n'
                         'seri_hazirla()\nseri_yaz("tamam\\n")\n', encoding="utf-8")
            self.assertEqual(_boot(p)["serial"], "tamam\n")


class RefusalTests(unittest.TestCase):
    def test_the_vm_refuses_cpu_control(self):
        from can.engine import load_program, lower_statements, run_program
        for src in ("kesme_ac()", "bekle()", "yaz islev_adresi(\"f\")\nfn f()\nend"):
            with self.assertRaises(CANError, msg=src):
                run_program(src, grants=GRANTS)

    def test_the_linux_platform_refuses_cpu_control(self):
        with self.assertRaises(CANError):
            run_x86(lower_statements(load_program("kesme_ac()\n")), grants=GRANTS)

    def test_the_capability_is_required(self):
        with self.assertRaises(CANError):
            run_x86(lower_statements(load_program("kesme_ac()\n")), grants=frozenset())


if __name__ == "__main__":
    unittest.main()
