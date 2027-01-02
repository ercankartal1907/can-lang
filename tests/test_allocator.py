"""The kernel's memory allocator (0.96.0, decision 0038).

`kernel/ayirici.can` is compared with a plain Python model of the same first-fit algorithm on random sequences of
allocations and frees, on the VM and (when nasm is available) as native code, and its chain is checked for
consistency after every few operations. The shell commands are tried in the v86 emulator."""
import random
import unittest
from pathlib import Path

from can.engine import load_program, lower_statements, run_program
from can.native.x86 import run_x86
from can.native import emulate
try:
    from test_x86 import HAVE, HAVE_NASM
except ImportError:
    from tests.test_x86 import HAVE, HAVE_NASM

ROOT = Path(__file__).resolve().parent.parent
KERNEL = ROOT / "kernel"
GRANTS = frozenset({"console.write", "hardware.memory", "hardware.port"})
BASE, END, HEADER = 0xA00000, 0x1000000, 8


class Model:
    """First fit, split when the rest holds a header and 8 bytes, merge after every free."""

    def __init__(self):
        self.blocks = [[BASE, END - BASE - HEADER, False]]          # start, payload size, used

    def alloc(self, n):
        if n <= 0 or n > END - BASE:
            return 0
        want = (n + 7) & ~7
        for i, (start, size, used) in enumerate(self.blocks):
            if not used and size >= want:
                if size - want >= HEADER + 8:
                    self.blocks.insert(i + 1, [start + HEADER + want, size - want - HEADER, False])
                    self.blocks[i][1] = want
                self.blocks[i][2] = True
                return start + HEADER
        return 0

    def free(self, address):
        if address < BASE + HEADER or address >= END or address & 7:
            return 1
        for start, size, used in self.blocks:
            if start + HEADER == address:
                if not used:
                    return 2
                break
        else:
            return 1
        for block in self.blocks:
            if block[0] + HEADER == address:
                block[2] = False
        merged = []
        for block in self.blocks:
            if merged and not merged[-1][2] and not block[2]:
                merged[-1][1] += HEADER + block[1]
            else:
                merged.append(block)
        self.blocks = merged
        return 0


def script(seed, steps):
    """A CAN program and the Python model's expected output lines for it."""
    rng = random.Random(seed)
    model, live, lines, expect = Model(), [], [], []
    for step in range(steps):
        roll = rng.random()
        if roll < 0.5 or not live:
            n = rng.choice([1, 7, 8, 9, 16, 24, 100, 1000, 5000, 70000, 300000, 2000000, 0, 3000000])
            result = model.alloc(n)
            lines.append(f"yazdır(ayir({n}))")
            expect.append(str(result))
            if result:
                live.append(result)
        elif roll < 0.9:
            address = live.pop(rng.randrange(len(live)))
            lines.append(f"yazdır(birak({address}))")
            expect.append(str(model.free(address)))
        else:
            bad = rng.choice([BASE + 12, BASE + 8, 5, END, END + 8, rng.choice(live) if live else BASE + 8])
            lines.append(f"yazdır(birak({bad}))")
            expect.append(str(model.free(bad)))
            if bad in live and expect[-1] == "0":
                live.remove(bad)
        if step % 5 == 4:
            lines.append("yazdır(yigin_dogrula())")
            expect.append("0")
    lines.append("yazdır(yigin_dogrula())")
    expect.append("0")
    return "yigin_hazirla()\n" + "\n".join(lines) + "\n", expect, model


def source(body):
    return (KERNEL / "ayirici.can").read_text(encoding="utf-8") + "\n" + body


def run_vm(src):
    out = []
    run_program(src, grants=GRANTS, output=out.append, engine="vm", root=KERNEL)
    return out


class Allocator(unittest.TestCase):
    def test_simple_cases(self):
        out = run_vm(source("yigin_hazirla()\nyazdır(ayir(10))\nyazdır(ayir(100))\nyazdır(birak(10485768))\n"
                            "yazdır(ayir(8))\nyazdır(birak(10485768))\nyazdır(birak(10485768))\nyazdır(birak(7))\n"
                            "yazdır(yigin_dogrula())\n"))
        self.assertEqual(out, ["10485768", "10485792", "0", "10485768", "0", "2", "1", "0"])

    def test_a_block_is_split_when_the_rest_holds_a_header_and_eight_bytes(self):
        body = ("yigin_hazirla()\nlet a = ayir(40)\nlet b = ayir(8)\nyazdır(birak(a))\nlet c = ayir(24)\nlet d = ayir(8)\n"
                "yazdır(c - a)\nyazdır(d - a)\nyazdır(b - a)\n")
        # the 40 byte hole becomes 24 + header + 8: c reuses the start, d fits in the remainder right behind it
        self.assertEqual(run_vm(source(body)), ["0", "0", "32", "48"])

    def test_random_scripts_match_the_model_on_the_vm(self):
        for seed in range(6):
            body, expect, _ = script(seed, 80)
            self.assertEqual(run_vm(source(body)), expect, seed)

    @unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
    def test_random_scripts_match_the_model_natively(self):
        for seed in (100, 101, 102):
            body, expect, _ = script(seed, 120)
            out = []
            run_x86(lower_statements(load_program(source(body), KERNEL)), GRANTS, out.append)
            self.assertEqual(out, expect, seed)

    def test_everything_freed_merges_back_into_one_block(self):
        rng = random.Random(7)
        sizes = [rng.choice([8, 24, 100, 4000]) for _ in range(40)]
        model = Model()
        got = [model.alloc(n) for n in sizes]
        order = got[:]
        rng.shuffle(order)
        lines = ["yigin_hazirla()"] + [f"yazdır(ayir({n}))" for n in sizes] + [f"yazdır(birak({a}))" for a in order]
        lines += ["yigin_durumu()"] + [f"yazdır(bellek_oku32({a}))" for a in (0x6A0, 0x6A4, 0x6A8, 0x6AC)]
        out = run_vm(source("\n".join(lines) + "\n"))
        self.assertEqual(out[:40], [str(a) for a in got])
        self.assertEqual(out[40:80], ["0"] * 40)
        whole = str(END - BASE - HEADER)
        self.assertEqual(out[80:], ["0", whole, whole, "1"])

    def test_allocated_blocks_never_overlap_and_stay_in_the_heap(self):
        _, _, model = script(3, 200)
        used = [(s + HEADER, s + HEADER + size) for s, size, u in model.blocks if u]
        used.sort()
        for (a0, a1), (b0, b1) in zip(used, used[1:]):
            self.assertLessEqual(a1, b0 - HEADER)
        self.assertTrue(all(BASE < lo and hi <= END for lo, hi in used))

    def test_corruption_is_reported(self):
        out = run_vm(source("yigin_hazirla()\nlet p = ayir(32)\nbellek_yaz32(p - 4, 12345)\nyazdır(yigin_dogrula())\nyazdır(birak(p))\n"))
        self.assertEqual(out, [str(BASE), "1"])


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class Shell(unittest.TestCase):
    def test_commands_in_the_emulator(self):
        from can.cli import _load_module
        from can.native.bare import build_image
        # the kernel has already taken the 1536 byte directory block of the file system (0xA00008, now 6144 bytes), so the first
        # block these commands get starts at 0xA01810
        cmds = ["yigin", "ayir 100", "ayir 0x1000", "yaz 0xA01810 65", "oku 0xA01810", "yaz 0xA01818 7", "birak 0xA01810",
                "birak 0xA01810", "birak 0x1234", "yigin", "ayir 99999999", "yaz 0xA01810 1", "yaz 0x940000 9", "dur"]
        keys = [(300 if i == 0 else 100, c + "\n", "can> ") for i, c in enumerate(cmds)]
        r = emulate.boot(build_image(_load_module(KERNEL / "ana.can", GRANTS), GRANTS), seconds=40, keys=keys)
        self.assertTrue(r["ended"], r)
        text = r["serial"]
        for line in ("kullanilan: 6144, bos: 6285296, en buyuk bos: 6285296, blok: 2\nzincir tutarli\n",
                     "can> ayir 100\n0xA01810\n", "can> ayir 0x1000\n0xA01880\n", "0xA01810: 0x41\n",
                     "hata: blok zaten bos\n", "hata: bu bir ayrilmis blok adresi degil\n",
                     "kullanilan: 10240, bos: 6281184, en buyuk bos: 6281080, blok: 4\nzincir tutarli\n",
                     "hata: ayrilamadi\n", "hata: yalnizca 0x940000..0x97FFFF ya da ayrilmis blok yazilabilir\n",
                     "can> yaz 0x940000 9\ntamam\n"):
            self.assertIn(line, text)


if __name__ == "__main__":
    unittest.main()
