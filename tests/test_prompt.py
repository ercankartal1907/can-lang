import os as _os
UTF8_ENV = dict(_os.environ, PYTHONIOENCODING="utf-8")  # child processes print UTF-8 on every platform
import unittest

from can.bytecode import VM, compile_module
from can.bytecode_format import decode, encode
from can.engine import load_program
from can.errors import CANError
from can.ir import IREvaluator, IRRuntimeError
from can.lower import TOPLEVEL, lower_statements
from can.runtime import Interpreter
from can.security import SecurityPolicy

from test_console_input import feeder

PROGRAM = 'let ad = istem("Adın: ")\nyazdır("Merhaba " + ad)\n'
GRANTS = frozenset({"console.write", "console.read"})


class PromptTests(unittest.TestCase):
    def test_every_engine_writes_the_prompt_without_a_line_break(self):
        prompts, out = [], []
        Interpreter(output=out.append, policy=SecurityPolicy(granted_capabilities=GRANTS),
                    reader=feeder(["Ada"]), prompt_sink=prompts.append).run(PROGRAM)
        self.assertEqual((prompts, out), (["Adın: "], ["Merhaba Ada"]))

        module = lower_statements(load_program(PROGRAM))
        ir_prompts = []
        ev = IREvaluator(module, granted=GRANTS, reader=feeder(["Ada"]), prompt_sink=ir_prompts.append)
        ev.call(TOPLEVEL, [])
        self.assertEqual((ir_prompts, ev.printed), (["Adın: "], ["Merhaba Ada"]))

        vm_prompts = []
        vm = VM(compile_module(module), granted=GRANTS, reader=feeder(["Ada"]), prompt_sink=vm_prompts.append)
        vm.call(TOPLEVEL, [])
        self.assertEqual((vm_prompts, vm.printed), (["Adın: "], ["Merhaba Ada"]))

        bc_prompts, bc = [], []
        VM(decode(encode(compile_module(module))), granted=GRANTS, output=bc.append,
           reader=feeder(["Ada"]), prompt_sink=bc_prompts.append).call(TOPLEVEL, [])
        self.assertEqual((bc_prompts, bc), (["Adın: "], ["Merhaba Ada"]))

    def test_needs_both_capabilities(self):
        for grants in (frozenset({"console.read"}), frozenset({"console.write"})):
            with self.subTest(grants=sorted(grants)):
                with self.assertRaisesRegex(CANError, "İzin reddedildi"):
                    Interpreter(output=[].append, policy=SecurityPolicy(granted_capabilities=grants),
                                reader=feeder(["Ada"]), prompt_sink=[].append).run(PROGRAM)

    def test_end_of_input_after_the_prompt_is_an_error(self):
        with self.assertRaisesRegex(IRRuntimeError, "EOF"):
            IREvaluator(lower_statements(load_program(PROGRAM)), granted=GRANTS,
                        reader=feeder([]), prompt_sink=[].append).call(TOPLEVEL, [])


    def test_the_command_line_writes_the_prompt_on_the_same_line(self):
        import subprocess, sys, tempfile
        from pathlib import Path
        root = Path(__file__).resolve().parent.parent
        temp = Path(tempfile.mkdtemp())
        program = temp / "istem.can"
        program.write_text(PROGRAM, encoding="utf-8")
        result = subprocess.run([sys.executable, "-m", "can", str(program), "--allow", "console.read"],
                                cwd=root, input="Ada\n", capture_output=True, encoding="utf-8", env=UTF8_ENV, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "Adın: Merhaba Ada\n")


if __name__ == "__main__":
    unittest.main()
