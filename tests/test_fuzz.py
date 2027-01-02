"""Seeded fuzzing (0.29.0). Every untrusted input surface may refuse input with a
CANError (or succeed). Any other exception is a bug: a crash on hostile input.

The seeds are fixed, so a failure can be reproduced exactly."""
import json
import os
import random
import shutil
import tempfile
import unittest
from pathlib import Path

from can.bytecode import VM, compile_module
from can.bytecode_format import BytecodeFormatError, decode, encode
from can.engine import load_program
from can.errors import CANError
from can.lower import TOPLEVEL, lower_statements
from can.project import load_project
from can.runtime import Interpreter
from can.compiler.lexer import lex
from can.compiler.parser import Parser

ROOT = Path(__file__).resolve().parent.parent
# CAN_FUZZ_FACTOR=20 python3 -m unittest discover -s tests -k fuzz runs twenty times more inputs.
FACTOR = max(1, int(os.environ.get("CAN_FUZZ_FACTOR", "1")))
SEEDS = [s.read_text(encoding="utf-8") for s in sorted((ROOT / "examples" / "acceptance").glob("*.can"))]
POOL = list("()[]{}:,\"'=+-*/%<>!#\n\t ") + ["fn", "end", "let", "while", "if", "return", "içe_aktar", "liste[", "\"", "\\", ".", "kayıt", "record", "p.x = 1", "sonuç[tam]", "tamam(", "hata(", "u8(", "i8(", "bit_ve(", "sola_kaydır(", "liste[u8]", "{", "}", "sözlük[", "anahtar_var("]


def mutate(rng, text):
    chars = list(text)
    for _ in range(rng.randint(1, 6)):
        op = rng.random()
        pos = rng.randrange(len(chars) + 1)
        if op < 0.35 and chars:
            del chars[min(pos, len(chars) - 1)]
        elif op < 0.7:
            chars[pos:pos] = [rng.choice(POOL)]
        elif chars:
            chars[min(pos, len(chars) - 1)] = rng.choice(POOL)
    return "".join(chars)


class FuzzTests(unittest.TestCase):
    def test_front_end_only_refuses_with_can_errors(self):
        rng = random.Random(29)
        for _ in range(400 * FACTOR):
            source = mutate(rng, rng.choice(SEEDS))
            try:
                Parser(lex(source)).parse()
            except CANError:
                pass

    def test_lowering_and_checker_only_refuse_with_can_errors(self):
        rng = random.Random(290)
        for _ in range(300 * FACTOR):
            source = mutate(rng, rng.choice(SEEDS))
            try:
                lower_statements(load_program(source))
            except CANError:
                pass

    def test_interpreter_only_refuses_with_can_errors(self):
        rng = random.Random(2900)
        for _ in range(150 * FACTOR):
            source = mutate(rng, rng.choice(SEEDS))
            out = []
            try:
                Interpreter(output=out.append).run(source)
            except CANError:
                pass

    def test_bytecode_decoder_only_refuses_with_its_error(self):
        rng = random.Random(29000)
        base = bytearray(encode(compile_module(lower_statements(load_program(SEEDS[0])))))
        for _ in range(600 * FACTOR):
            data = bytearray(base)
            for _ in range(rng.randint(1, 8)):
                data[rng.randrange(len(data))] = rng.randrange(256)
            if rng.random() < 0.2:
                data = data[:rng.randrange(len(data))]
            try:
                decode(bytes(data))
            except BytecodeFormatError:
                pass

    def test_project_loader_only_refuses_with_can_errors(self):
        rng = random.Random(29001)
        base = {"format": "canproj-v1", "name": "p", "version": "1", "entry": "main.can"}
        temp = Path(tempfile.mkdtemp())
        try:
            (temp / "main.can").write_text("yazdır(1)\n", encoding="utf-8")
            keys = list(base) + ["sandbox", "permissions", "extra"]
            values = ["../x", "/abs", "", "main.can", 1, None, [], ["filesystem.read"], ["root.access"], "a\u0000b"]
            for _ in range(300 * FACTOR):
                data = dict(base)
                for _ in range(rng.randint(1, 3)):
                    data[rng.choice(keys)] = rng.choice(values)
                path = temp / "p.canproj"
                path.write_text(json.dumps(data), encoding="utf-8")
                try:
                    load_project(path)
                except CANError:
                    pass
        finally:
            shutil.rmtree(temp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
