import unittest

from can.bytecode import VM, compile_module
from can.bytecode_format import BytecodeFormatError, MAGIC, decode, encode, verify
from can.lower import TOPLEVEL, lower_source

PROGRAM = """
fn fib(n: tam): tam
    if n < 2
        return n
    end
    return fib(n - 1) + fib(n - 2)
end
fn suz(xs: liste[metin]): metin
    let s: metin = ""
    let i: tam = 0
    while i < uzunluk(xs)
        s = s + xs[i]
        i = i + 1
    end
    return s
end
yazdır(fib(12))
yazdır(suz(["a", "b", "c"]))
yazdır(1.5 * 2.0)
"""


def compiled(src=PROGRAM):
    return compile_module(lower_source(src))


class FormatTests(unittest.TestCase):
    def test_round_trip_is_lossless(self):
        original = compiled()
        restored = decode(encode(original))
        self.assertEqual(restored.index, original.index)
        self.assertEqual(restored.constants, original.constants)
        self.assertEqual([f.code for f in restored.functions], [f.code for f in original.functions])
        self.assertEqual([f.params for f in restored.functions], [f.params for f in original.functions])

    def test_decoded_bytecode_runs_the_same(self):
        out_a, out_b = [], []
        VM(compiled(), granted={"console.write"}, output=out_a.append).call(TOPLEVEL, [])
        VM(decode(encode(compiled())), granted={"console.write"}, output=out_b.append).call(TOPLEVEL, [])
        self.assertEqual(out_a, out_b)
        self.assertEqual(out_b, ["144", "abc", "3.0"])

    def test_header_starts_with_magic_and_version(self):
        data = encode(compiled())
        self.assertEqual(data[:4], MAGIC)
        self.assertEqual(data[4:6], b"\x01\x00")

    def test_wrong_magic_rejected(self):
        data = b"XXXX" + encode(compiled())[4:]
        with self.assertRaisesRegex(BytecodeFormatError, "sihir"):
            decode(data)

    def test_unsupported_version_rejected(self):
        data = bytearray(encode(compiled()))
        data[4] = 9
        with self.assertRaisesRegex(BytecodeFormatError, "Desteklenmeyen bytecode sürümü: 9"):
            decode(bytes(data))

    def test_truncated_file_rejected(self):
        data = encode(compiled())
        for cut in (5, len(data) // 2, len(data) - 1):
            with self.subTest(cut=cut):
                with self.assertRaises(BytecodeFormatError):
                    decode(data[:cut])

    def test_trailing_bytes_rejected(self):
        with self.assertRaisesRegex(BytecodeFormatError, "fazla veri"):
            decode(encode(compiled()) + b"\x00")

    def test_non_bytes_rejected(self):
        with self.assertRaises(BytecodeFormatError):
            decode("CANB")


def tampered(mutate):
    module = compiled()
    mutate(module)
    return module


class VerifierTests(unittest.TestCase):
    def assertUnsafe(self, module, pattern):
        with self.assertRaisesRegex(BytecodeFormatError, pattern):
            verify(module)

    def test_jump_out_of_range(self):
        def mutate(m):
            m.functions[0].code.insert(0, ("JMP", 10 ** 6))
        self.assertUnsafe(tampered(mutate), "atlama hedefi")

    def test_slot_out_of_range(self):
        def mutate(m):
            m.functions[0].code.insert(0, ("LOAD", 10 ** 6))
        self.assertUnsafe(tampered(mutate), "yuva indeksi")

    def test_unknown_opcode(self):
        def mutate(m):
            m.functions[0].code.insert(0, ("EXEC", "/bin/sh"))
        self.assertUnsafe(tampered(mutate), "bilinmeyen opcode")

    def test_call_arity_mismatch(self):
        def mutate(m):
            m.functions[0].code.insert(0, ("CALL", 0, 7))
        self.assertUnsafe(tampered(mutate), "argüman sayısı")

    def test_unknown_syscall(self):
        def mutate(m):
            m.functions[-1].code.insert(0, ("SYS", "system.exec", 1))
        self.assertUnsafe(tampered(mutate), "sistem çağrısı")

    def test_falling_off_the_end(self):
        def mutate(m):
            m.functions[0].code.append(("PUSH", 1))
        self.assertUnsafe(tampered(mutate), "bitmiyor")

    def test_index_table_must_match_functions(self):
        def mutate(m):
            m.index = {"yok": 0}
        self.assertUnsafe(tampered(mutate), "indeks tablosu")

    def test_decode_runs_the_verifier(self):
        import can.bytecode_format as bf
        module = compiled()
        module.functions[0].code.insert(0, ("JMP", 10 ** 6))
        with self.assertRaises(BytecodeFormatError):
            decode(encode(module))  # encode does not verify, decode must refuse
        self.assertIsNotNone(bf)


if __name__ == "__main__":
    unittest.main()
