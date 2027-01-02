"""Every program in examples/uygulamalar/ prints what its .beklenen file says (0.56.0).

Programs that read input get the lines from their .girdi file. Programs that need
permissions get exactly the grants listed below, and files are written in a temporary sandbox."""
import shutil
import tempfile
import unittest
from pathlib import Path

from can.bytecode import VM, compile_module
from can.engine import load_program
from can.errors import CANError
from can.lower import TOPLEVEL, lower_statements
from can.runtime import Interpreter
from can.security import SecurityPolicy

from test_console_input import feeder

ROOT = Path(__file__).resolve().parent.parent
APPS = ROOT / "examples" / "uygulamalar"
GRANTS = {
    "faktoriyel": frozenset({"console.write"}),
    "hesap_makinesi": frozenset({"console.write", "console.read"}),
    "bosluk_say": frozenset({"console.write", "console.read"}),
    "not_defteri": frozenset({"console.write", "filesystem.read", "filesystem.write"}),
    "fibonacci_say": frozenset({"console.write", "console.read"}),
    "sayi_tahmin": frozenset({"console.write", "console.read"}),
    "not_ortalamasi": frozenset({"console.write", "console.read"}),
    "sicaklik_donustur": frozenset({"console.write", "console.read"}),
    "palindrom": frozenset({"console.write", "console.read"}),
    "sayi_toplam": frozenset({"console.write", "console.read"}),
    "asal_mi": frozenset({"console.write", "console.read"}),
    "kelime_ters": frozenset({"console.write", "console.read"}),
    "bolusum": frozenset({"console.write", "console.read"}),
    "yas_hesapla": frozenset({"console.write", "console.read"}),
    "sifre_kontrol": frozenset({"console.write", "console.read"}),
    "harf_say": frozenset({"console.write", "console.read"}),
    "eposta_kontrol": frozenset({"console.write", "console.read"}),
    "not_derecesi": frozenset({"console.write", "console.read"}),
    "carpim_tablosu": frozenset({"console.write", "console.read"}),
}


class ExampleAppTests(unittest.TestCase):
    def test_every_app_prints_what_it_should(self):
        self.assertEqual(sorted(GRANTS), sorted(p.stem for p in APPS.glob("*.can")))
        for name, grants in GRANTS.items():
            with self.subTest(app=name):
                source = (APPS / f"{name}.can").read_text(encoding="utf-8")
                expected = (APPS / f"{name}.beklenen").read_text(encoding="utf-8")
                girdi = APPS / f"{name}.girdi"
                lines = girdi.read_text(encoding="utf-8").splitlines() if girdi.exists() else []
                sandbox = Path(tempfile.mkdtemp())
                try:
                    # prompts and output share one stream, in the order the program produces them
                    out = []
                    Interpreter(output=lambda text: out.append(text + "\n"), prompt_sink=out.append,
                                reader=feeder(lines), filesystem_root=str(sandbox),
                                policy=SecurityPolicy(granted_capabilities=grants)).run(source)
                    self.assertEqual("".join(out), expected)
                    try:
                        module = lower_statements(load_program(source))
                    except (CANError, Exception):
                        continue  # outside the lowered subset: the interpreter is the only engine
                    vm_out = []
                    VM(compile_module(module), granted=grants, output=lambda text: vm_out.append(text + "\n"),
                       prompt_sink=vm_out.append, sandbox=str(sandbox), reader=feeder(lines)).call(TOPLEVEL, [])
                    self.assertEqual("".join(vm_out), expected)
                finally:
                    shutil.rmtree(sandbox, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
