import os as _os
UTF8_ENV = dict(_os.environ, PYTHONIOENCODING="utf-8")  # child processes print UTF-8 on every platform
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from can.bytecode import VM, compile_module
from can.bytecode_format import decode, encode
from can.engine import load_program, run_program
from can.errors import CANError
from can.ir import IREvaluator, IRRuntimeError
from can.lower import TOPLEVEL, lower_statements
from can.runtime import Interpreter

ROOT = Path(__file__).resolve().parent.parent
PROGRAM = ('let ad = satır_oku()\nyazdır("Merhaba " + ad)\n'
           'let n = tam_sayı(read_line())\nyazdır(n * 2)\n')
GRANTS = frozenset({"console.write", "console.read"})


def feeder(lines):
    queue = list(lines)

    def read():
        if not queue:
            raise IRRuntimeError("Girdi sonuna ulaşıldı (EOF).")
        return queue.pop(0)
    return read


class ConsoleInputTests(unittest.TestCase):
    def test_all_engines_read_the_same_lines(self):
        expected = ["Merhaba Ada", "42"]
        out = []
        from can.security import SecurityPolicy
        Interpreter(output=out.append, policy=SecurityPolicy(granted_capabilities=GRANTS),
                    reader=feeder(["Ada", "21"])).run(PROGRAM)
        self.assertEqual(out, expected)
        module = lower_statements(load_program(PROGRAM))
        ev = IREvaluator(module, granted=GRANTS, reader=feeder(["Ada", "21"]))
        ev.call(TOPLEVEL, [])
        self.assertEqual(ev.printed, expected)
        vm = VM(compile_module(module), granted=GRANTS, reader=feeder(["Ada", "21"]))
        vm.call(TOPLEVEL, [])
        self.assertEqual(vm.printed, expected)
        bc = []
        VM(decode(encode(compile_module(module))), granted=GRANTS, output=bc.append,
           reader=feeder(["Ada", "21"])).call(TOPLEVEL, [])
        self.assertEqual(bc, expected)

    def test_reading_is_refused_without_the_grant(self):
        with self.assertRaisesRegex(IRRuntimeError, "İzin reddedildi"):
            IREvaluator(lower_statements(load_program(PROGRAM)), granted=frozenset({"console.write"}),
                        reader=feeder(["x"])).call(TOPLEVEL, [])
        with self.assertRaisesRegex(CANError, "İzin reddedildi"):
            run_program(PROGRAM, frozenset({"console.write"}), ".can_sandbox_unused", [].append,
                        engine="interp", reader=feeder(["x", "1"]))

    def test_end_of_input_is_an_error(self):
        with self.assertRaisesRegex(IRRuntimeError, "EOF"):
            IREvaluator(lower_statements(load_program(PROGRAM)), granted=GRANTS,
                        reader=feeder(["Ada"])).call(TOPLEVEL, [])

    def test_the_module_declares_the_capability(self):
        self.assertIn("console.read", lower_statements(load_program(PROGRAM)).capabilities)

    def test_the_command_line_reads_standard_input_only_when_allowed(self):
        temp = Path(tempfile.mkdtemp())
        program = temp / "ad.can"
        program.write_text(PROGRAM, encoding="utf-8")
        denied = subprocess.run([sys.executable, "-m", "can", str(program)], cwd=ROOT,
                                input="Ada\n21\n", capture_output=True, encoding="utf-8", env=UTF8_ENV, timeout=60)
        self.assertNotEqual(denied.returncode, 0)
        allowed = subprocess.run([sys.executable, "-m", "can", str(program), "--allow", "console.read"],
                                 cwd=ROOT, input="Ada\n21\n", capture_output=True, encoding="utf-8", env=UTF8_ENV, timeout=60)
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        self.assertEqual(allowed.stdout.splitlines(), ["Merhaba Ada", "42"])


if __name__ == "__main__":
    unittest.main()
