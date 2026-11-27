import json
import tempfile
import unittest
from pathlib import Path

from can.bytecode import VM, compile_module
from can.errors import CANError
from can.ir import IREvaluator, IRRuntimeError, IRValidationError, dumps, loads, validate_module
from can.lower import lower_source
from can.runtime import Interpreter
from can.security import SecurityPolicy

FILES = """
fn kaydet(ad: metin, icerik: metin): bool
    return dosya_yaz(ad, icerik)
end
fn oku(ad: metin): metin
    return dosya_oku(ad)
end
fn listele(): liste[metin]
    return dizin_listele()
end
fn tekrar(ad: metin): metin
    dosya_yaz("kopya.txt", dosya_oku(ad) + "!")
    yazdır(dosya_oku("kopya.txt"))
    return dosya_oku("kopya.txt")
end
"""

GRANTS = frozenset({"filesystem.read", "filesystem.write", "filesystem.list", "console.write"})


class FilesystemSyscallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "sandbox"
        self.root.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def ir(self, src, name, args, grants=GRANTS):
        module = lower_source(src)
        evaluator = IREvaluator(module, granted=grants, sandbox=self.root)
        return evaluator.call(name, args), evaluator.printed

    def vm(self, src, name, args, grants=GRANTS):
        vm = VM(compile_module(lower_source(src)), granted=grants, sandbox=self.root)
        return vm.call(name, args), vm.printed

    def interp(self, src, call, grants=GRANTS):
        out = []
        policy = SecurityPolicy(granted_capabilities=frozenset(grants))
        Interpreter(output=out.append, policy=policy, filesystem_root=self.root).run(src + "\n" + call)
        return out

    def test_write_then_read_matches_interpreter(self):
        value, _ = self.ir(FILES, "kaydet", ["a.txt", "Merhaba"])
        self.assertIs(value, True)
        self.assertEqual((self.root / "a.txt").read_text(encoding="utf-8"), "Merhaba")
        self.assertEqual(self.ir(FILES, "oku", ["a.txt"])[0], "Merhaba")
        self.assertEqual(self.vm(FILES, "oku", ["a.txt"])[0], "Merhaba")
        self.assertEqual(self.interp(FILES, 'print(oku("a.txt"))'), ["Merhaba"])

    def test_directory_listing_matches_interpreter(self):
        (self.root / "b.txt").write_text("x", encoding="utf-8")
        (self.root / "a.txt").write_text("y", encoding="utf-8")
        value, _ = self.ir(FILES, "listele", [])
        self.assertEqual(value, ["a.txt", "b.txt"])
        self.assertEqual(self.vm(FILES, "listele", [])[0], ["a.txt", "b.txt"])
        self.assertEqual(self.interp(FILES, "print(listele())"), ["['a.txt', 'b.txt']"])

    def test_printing_inside_file_program(self):
        (self.root / "a.txt").write_text("içerik", encoding="utf-8")
        value, printed = self.ir(FILES, "tekrar", ["a.txt"])
        self.assertEqual(value, "içerik!")
        self.assertEqual(printed, ["içerik!"])
        self.assertEqual(self.interp(FILES, 'tekrar("a.txt")'), ["içerik!"])

    def test_denied_without_grant_in_every_engine(self):
        (self.root / "a.txt").write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(IRRuntimeError, "İzin reddedildi"):
            self.ir(FILES, "oku", ["a.txt"], grants=frozenset())
        with self.assertRaisesRegex(IRRuntimeError, "İzin reddedildi"):
            self.vm(FILES, "oku", ["a.txt"], grants=frozenset())
        with self.assertRaises(CANError):
            self.interp(FILES, 'print(oku("a.txt"))', grants=frozenset())

    def test_write_grant_does_not_allow_read(self):
        (self.root / "a.txt").write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(IRRuntimeError, "filesystem.read"):
            self.ir(FILES, "oku", ["a.txt"], grants=frozenset({"filesystem.write"}))

    def test_path_escape_rejected(self):
        with self.assertRaisesRegex(IRRuntimeError, r"\.\."):
            self.ir(FILES, "oku", ["../secret.txt"])
        with self.assertRaisesRegex(IRRuntimeError, "Mutlak|sürücü"):
            self.ir(FILES, "oku", ["/etc/passwd"])
        with self.assertRaises(CANError):
            self.interp(FILES, 'print(oku("../secret.txt"))')

    def test_missing_file_traps(self):
        with self.assertRaisesRegex(IRRuntimeError, "bulunamadı"):
            self.ir(FILES, "oku", ["yok.txt"])
        with self.assertRaisesRegex(IRRuntimeError, "bulunamadı"):
            self.vm(FILES, "oku", ["yok.txt"])
        with self.assertRaisesRegex(CANError, "bulunamadı"):
            self.interp(FILES, 'print(oku("yok.txt"))')

    def test_no_sandbox_root_traps(self):
        module = lower_source(FILES)
        with self.assertRaisesRegex(IRRuntimeError, "sandbox"):
            IREvaluator(module, granted=GRANTS).call("oku", ["a.txt"])

    def test_lowering_declares_filesystem_capabilities(self):
        caps = lower_source(FILES).capabilities
        self.assertTrue({"filesystem.read", "filesystem.write", "filesystem.list"} <= caps)
        self.assertNotIn("network.connect", caps)

    def test_verifier_requires_declared_capability(self):
        module = lower_source(FILES)
        module.capabilities = frozenset()
        with self.assertRaisesRegex(IRValidationError, "bildirilmemiş"):
            validate_module(module)

    def test_serialized_filesystem_program_runs(self):
        (self.root / "a.txt").write_text("sıcak", encoding="utf-8")
        module = loads(dumps(lower_source(FILES)))
        self.assertEqual(IREvaluator(module, granted=GRANTS, sandbox=self.root).call("oku", ["a.txt"]), "sıcak")

    def test_argument_type_rejected_at_lowering(self):
        from can.lower import LowerError
        with self.assertRaisesRegex(LowerError, "metin olmalı"):
            lower_source("fn f(): metin\n return dosya_oku(3)\nend\n")


if __name__ == "__main__":
    unittest.main()
