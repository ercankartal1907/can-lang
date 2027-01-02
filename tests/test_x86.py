"""Native x86 back end, hosted on Linux (0.91.0, decision 0033).

Every program runs on the VM and as a 32-bit Linux program with the same output (or the same error text).
Skipped when `nasm` or `ld` is missing, or when the kernel does not run 32-bit programs."""
import os
import random
import shutil
import unittest

from can.engine import load_program, lower_statements, run_program
from can.errors import CANError
from can.native.x86 import X86Error, generate_assembly, run_x86

FACTOR = int(os.environ.get("CAN_FUZZ_FACTOR", "1"))
GRANT = frozenset({"console.write"})


def available():
    if not (shutil.which("nasm") and shutil.which("ld")): return False
    try:
        out = []
        run_x86(lower_statements(load_program("yazdır(1)\n")), GRANT, out.append)
        return out == ["1"]
    except Exception:
        return False


HAVE = available()
HAVE_NASM = bool(shutil.which("nasm"))      # boot images are flat binaries: they need nasm but not ld


def native_run(src):
    lower_statements(load_program(src))     # a program the language rejects is a broken test, not a matching error
    out = []
    try:
        run_x86(lower_statements(load_program(src)), GRANT, out.append)
        return out, None
    except CANError as exc:
        return out, str(exc)


def vm_run(src):
    out = []
    try:
        run_program(src, grants=GRANT, output=out.append, engine="vm")
        return out, None
    except CANError as exc:
        return out, str(exc)


def same(test, src):
    got = native_run(src)
    test.assertEqual(vm_run(src), got, src)
    return got


@unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
class Programs(unittest.TestCase):
    def test_arithmetic(self):
        out, err = same(self, "yazdır(1 + 2)\nyazdır(7 - 10)\nyazdır(6 * 7)\nyazdır(7 % 3)\nyazdır(-7 % 3)\nyazdır(7 % -3)\n"
                              "yazdır(-7 % -3)\nyazdır(9223372036854775807)\nyazdır(0 - 9223372036854775807 - 1)\n")
        self.assertIsNone(err)

    def test_traps(self):
        for src in ["yazdır(9223372036854775807 + 1)\n", "yazdır(0 - 9223372036854775807 - 2)\n",
                    "yazdır(3037000500 * 3037000500)\n", "değişken z = 0\nyazdır(5 % z)\n", "değişken z = 0\nyazdır(5 + z % z)\n",
                    "yazdır(4611686018427387904 * 2)\n", "yazdır(-4611686018427387904 * 2)\nyazdır(-4611686018427387904 * 3)\n",
                    "değişken m = 0 - 9223372036854775807 - 1\nyazdır(m * -1)\n",
                    "değişken m = 0 - 9223372036854775807 - 1\nyazdır(m % -1)\nyazdır(m * 1)\nyazdır(m + 1)\n"]:
            out, err = same(self, src)

    def test_text(self):
        out, err = same(self, 'yazdır("Merhaba" + " " + "Dünya")\nyazdır(uzunluk("çay şeker"))\nyazdır("a" < "b")\n'
                              'yazdır("ab" < "a")\nyazdır("" == "")\nyazdır("çay" == "çay")\nyazdır("z" >= "ç")\n'
                              'yazdır(metin_yap(-42) + "|" + metin_yap(true) + "|" + metin_yap(false) + "|" + metin_yap("x"))\n'
                              'yazdır(metin_yap(0 - 9223372036854775807 - 1))\nyazdır(metin_yap(0))\n')
        self.assertIsNone(err)

    def test_functions_and_loops(self):
        out, err = same(self, "fonksiyon fib(n: tam): tam\n  eğer n < 2\n    döndür n\n  son\n  döndür fib(n - 1) + fib(n - 2)\nson\n"
                              "yazdır(fib(15))\ndeğişken s = 0\ndeğişken i = 0\nwhile i < 100\n  s = s + i * i\n  i = i + 1\nson\nyazdır(s)\n")
        self.assertEqual(out, ["610", "328350"])
        out, err = native_run("fonksiyon fib(n: tam): tam\n  eğer n < 2\n    döndür n\n  son\n  döndür fib(n - 1) + fib(n - 2)\nson\nyazdır(fib(32))\n")   # too long for the VM budget
        self.assertEqual((out, err), (["2178309"], None))

    def test_recursion_depth_limit_like_the_vm(self):
        for depth in (250, 255, 256, 257, 258, 300):
            same(self, f"fonksiyon d(n: tam): tam\n  eğer n == 0\n    döndür 0\n  son\n  döndür d(n - 1) + 1\nson\nyazdır(d({depth}))\n")

    def test_comparisons_and_logic(self):
        same(self, "değişken a = 5\nyazdır(a == 5)\nyazdır(a != 5)\nyazdır(a < 6)\nyazdır(a <= 5)\nyazdır(a > 5)\nyazdır(a >= 6)\n"
                   "yazdır(a > 3 and a < 9)\nyazdır(a > 7 or a == 5)\nyazdır(not (a == 5))\n"
                   "yazdır(-1 < 1)\nyazdır(-5 > -6)\nyazdır(9223372036854775807 > 0 - 9223372036854775807)\n")

    def test_fixed_width_integers_and_bits(self):
        same(self, "değişken a: u8 = u8(200)\nyazdır(a)\nyazdır(u8(255))\nyazdır(i8(0 - 128))\nyazdır(u32(4294967295))\nyazdır(i32(0 - 5))\n"
                   "yazdır(bit_ve(a, u8(15)))\nyazdır(bit_veya(a, u8(1)))\nyazdır(bit_özel(a, u8(255)))\nyazdır(bit_değil(a))\n"
                   "yazdır(sola_kaydır(a, 3))\nyazdır(sağa_kaydır(a, 3))\n")
        for src in ["yazdır(u8(256))\n", "yazdır(i8(0 - 129))\n", "yazdır(u32(0 - 1))\n", "yazdır(i32(2147483648))\n",
                    "değişken a: u8 = u8(1)\nyazdır(sola_kaydır(a, 8))\n"]:
            same(self, src)

    def test_denied_print(self):
        with self.assertRaises(CANError) as ctx:
            run_x86(lower_statements(load_program("yazdır(1)\n")), frozenset(), lambda s: None)
        self.assertIn("console.write", str(ctx.exception))

    def test_refused(self):
        for src in ['yazdır(satır_oku())\n', 'yazdır([satır_oku()])\n', 'yazdır(web_al("http://a"))\n']:
            with self.assertRaises(X86Error):
                generate_assembly(lower_statements(load_program(src)), GRANT)


def rnd_int(rng):
    k = rng.random()
    if k < 0.2: return rng.randint(-10, 10)
    if k < 0.4: return rng.randint(-(1 << 31), 1 << 31)
    if k < 0.6: return rng.randint(-(1 << 40), 1 << 40)
    if k < 0.7: return rng.choice([-(1 << 63) + 1, (1 << 63) - 1, 1 << 32, -(1 << 32), (1 << 32) - 1, 1 << 31, -(1 << 31)])
    return rng.randint(-(1 << 63) + 1, (1 << 63) - 1)


@unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
class Fuzz(unittest.TestCase):
    def test_random_arithmetic_and_comparisons(self):
        rng = random.Random(90)
        for _ in range(12 * FACTOR):
            lines = []
            for _ in range(40):
                a, b = rnd_int(rng), rnd_int(rng)
                op = rng.choice(["+", "-", "*", "%", "<", "<=", ">", ">=", "==", "!="])
                if op == "%" and b == 0: b = 1
                lines.append(f"yazdır(({a}) {op} ({b}))")
            # a trap ends the program, so run each line's block as a program of its own when the whole fails
            src = "\n".join(lines) + "\n"
            got, want = native_run(src), vm_run(src)
            self.assertEqual(want, got, src)

    def test_random_division_and_shifts(self):
        rng = random.Random(91)
        for _ in range(8 * FACTOR):
            lines = ["değişken d = 0"]
            for _ in range(30):
                a, b = rnd_int(rng), rnd_int(rng) or 1
                lines.append(f"yazdır(({a}) % ({b}))")
                lines.append(f"d = ({a}) % ({b})")
            src = "\n".join(lines) + "\n"
            self.assertEqual(vm_run(src), native_run(src), src)
        for _ in range(8 * FACTOR):
            ctype = rng.choice(["u8", "u16", "u32", "i8", "i16", "i32"])
            lines = []
            for _ in range(20):
                lo, hi = {"u8": (0, 255), "u16": (0, 65535), "u32": (0, (1 << 32) - 1), "i8": (-128, 127),
                          "i16": (-32768, 32767), "i32": (-(1 << 31), (1 << 31) - 1)}[ctype]
                bits = int(ctype[1:])
                v, k = rng.randint(lo, hi), rng.randint(0, bits - 1)
                lines.append(f"değişken x: {ctype} = {ctype}({v})")
                lines += [f"yazdır(sola_kaydır(x, {k}))", f"yazdır(sağa_kaydır(x, {k}))", f"yazdır(bit_değil(x))",
                          f"yazdır(bit_özel(x, {ctype}({rng.randint(lo, hi)})))"]
                lines = [l for l in lines]
            src = "\n".join(lines) + "\n"
            self.assertEqual(vm_run(src), native_run(src), src)

    def test_random_single_operations(self):
        """One operation per program, so an overflow trap is checked as often as a result."""
        rng = random.Random(93)
        for _ in range(60 * FACTOR):
            a, b = rnd_int(rng), rnd_int(rng)
            op = rng.choice(["+", "-", "*", "*", "*"])
            same(self, f"yazdır(({a}) {op} ({b}))\n")

    def test_products_near_the_limit(self):
        """a * b where b is about 2**63 / a: the product lands just below or above the 64-bit limit."""
        rng = random.Random(94)
        for _ in range(150 * FACTOR):
            a = rng.choice([rng.randint(2, 1 << 12), rng.randint(1 << 20, 1 << 33), rng.randint(1 << 30, 1 << 45), rng.randint(2, 1 << 62)])
            b = ((1 << 63) * rng.choice([1, 1, 2, 3, 4])) // a + rng.randint(-2, 2)
            if b >= 1 << 63: b = (1 << 63) - 1
            sa, sb = rng.choice([1, -1]), rng.choice([1, -1])
            same(self, f"yazdır(({sa * a}) * ({sb * b}))\n")

    def test_integer_division_in_the_ir(self):
        """`div` cannot be written in CAN source (`/` is not defined on integers), so it is checked on IR."""
        from can.ir.core import SysRef, CANBasicBlock, CANFunction, CANInstruction, CANModule, CANType, Literal, TypeKind, VarRef
        from can.ir.eval import IREvaluator
        INT = CANType(TypeKind.INT, bits=64, signed=True)
        values = [0, 1, -1, 2, -2, 7, -7, 10, 3037000500, (1 << 32) - 1, 1 << 32, -(1 << 32), (1 << 62) + 5, (1 << 63) - 1,
                  -(1 << 63) + 1, -(1 << 63)]
        for a in values:
            for b in values:
                ins = [CANInstruction("div", [Literal(INT, a), Literal(INT, b)], "q"),
                       CANInstruction("syscall", [SysRef("console.print"), VarRef("q")]), CANInstruction("return", [])]
                fn = CANFunction("__can_toplevel__", [], CANType(TypeKind.VOID), [CANBasicBlock("entry", ins)])
                module = CANModule("m", functions=[fn], capabilities=frozenset({"console.write"}))
                vm_out, nat_out, vm_err, nat_err = [], [], None, None
                try: IREvaluator(module, GRANT, vm_out.append).call("__can_toplevel__", [])
                except CANError as exc: vm_err = str(exc)
                try: run_x86(module, GRANT, nat_out.append)
                except CANError as exc: nat_err = str(exc)
                self.assertEqual((vm_out, vm_err), (nat_out, nat_err), (a, b))

    def test_random_division_traps_separately(self):
        rng = random.Random(92)
        for _ in range(30 * FACTOR):
            a, b = rnd_int(rng), rng.choice([0, -1, 1, rnd_int(rng)])
            same(self, f"değişken z = {b}\nyazdır(({a}) % z)\n")


if __name__ == "__main__":
    unittest.main()
