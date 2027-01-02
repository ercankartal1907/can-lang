"""WASM memory freeing (0.87.0, decision 0029): reference counts, free lists, no leaks.

Every program here runs on the VM and on WASM with the same output, and after a normal end the WASM
heap must hold no blocks (`live == 0`): every value the program made was given back."""
import os
import random
import unittest
from pathlib import Path

from can.engine import load_program, lower_statements, run_program
from can.errors import CANError
from can.native.wasm import run_wasm

FACTOR = int(os.environ.get("CAN_FUZZ_FACTOR", "1"))
GRANT = frozenset({"console.write"})
ROOT = Path(__file__).resolve().parent.parent


def wasm_run(src):
    out, stats = [], {}
    try:
        run_wasm(lower_statements(load_program(src)), GRANT, out.append, stats=stats)
        return out, None, stats
    except CANError as exc:
        return out, str(exc), stats


def vm_run(src):
    out = []
    try:
        run_program(src, grants=GRANT, output=out.append, engine="vm")
        return out, None
    except CANError as exc:
        return out, str(exc)


def no_leak(test, src):
    """Same output as the VM, and nothing left on the heap."""
    out, err, stats = wasm_run(src)
    test.assertEqual(vm_run(src), (out, err), src)
    test.assertIsNone(err, src)
    test.assertEqual(stats.get("live"), 0, src)
    return out, stats


RECORDS = ("kayıt Kişi\n  ad: metin\n  yaş: tam\n  notlar: liste[tam]\nson\n"
           "kayıt Takım\n  baş: Kişi\n  üyeler: liste[Kişi]\n  ad: metin\nson\n")


class Freeing(unittest.TestCase):
    def test_copy_loop_that_used_to_hit_the_limit_now_runs(self):
        # decision 0026's example: 40,000 copies of a 1,000-element list. 0.86.0 stopped with
        # "Bellek sınırı aşıldı."; now each old copy is freed and the same two blocks are reused.
        src = ("değişken l: liste[tam] = [" + ", ".join(["0"] * 1000) + "]\ndeğişken i: tam = 0\n"
               "while i < 40000\n  l[i % 1000] = i\n  i = i + 1\nson\nyazdır(l[0])\nyazdır(l[999])\n")
        out, err, stats = wasm_run(src)           # too long for the VM's operation budget
        self.assertEqual((out, err, stats["live"]), (["39000", "39999"], None, 0))
        self.assertLess(stats["heap_top"], 64 * 1024)

    def test_text_built_in_a_loop_reuses_memory(self):
        src = ('değişken s: metin = ""\ndeğişken i: tam = 0\nwhile i < 20000\n'
               '  s = "ab" + "cd"\n  s = s + "ef"\n  i = i + 1\nson\nyazdır(s)\n')
        out, stats = no_leak(self, src)
        self.assertEqual(out, ["abcdef"])
        self.assertLess(stats["heap_top"], 4096)

    def test_live_data_beyond_the_limit_still_stops(self):
        # 300 distinct texts of 524,289 bytes each are all alive at once: about 300 MiB of blocks.
        src = ('değişken s: metin = "ab"\ndeğişken i: tam = 0\nwhile i < 18\n  s = s + s\n  i = i + 1\nson\n'
               'değişken l: liste[metin] = [' + ", ".join(['""'] * 300) + ']\n'
               'i = 0\nwhile i < 300\n  l[i] = s + "x"\n  i = i + 1\nson\nyazdır(uzunluk(l[299]))\n')
        out, err, _ = wasm_run(src)
        self.assertEqual(err, "Bellek sınırı aşıldı.")

    def test_freed_blocks_are_reused_before_the_heap_grows(self):
        # one record and its parts made and thrown away 5,000 times
        src = (RECORDS + "değişken i: tam = 0\ndeğişken t: tam = 0\nwhile i < 5000\n"
               '  değişken k: Kişi = Kişi("a" + "b", i, [i, i + 1])\n  t = t + k.notlar[1]\n  i = i + 1\nson\nyazdır(t)\n')
        out, stats = no_leak(self, src)
        self.assertLess(stats["heap_top"], 4096)

    def test_shared_values_survive_until_their_last_owner(self):
        no_leak(self, RECORDS + 'değişken a: Kişi = Kişi("can", 3, [1, 2])\ndeğişken b: Kişi = a\nb.ad = "ece"\n'
                                'değişken t: Takım = Takım(a, [a, b, a], "x" + "y")\na.notlar = [9]\n'
                                'değişken ü: liste[Kişi] = t.üyeler\nü[1] = a\nt.üyeler = ü\nyazdır(t)\nyazdır(a)\nyazdır(b)\n'
                                'değişken u: liste[Kişi] = t.üyeler\nt.üyeler = [b]\nyazdır(u)\nyazdır(t.üyeler)\n')

    def test_nested_lists_and_copy_on_write(self):
        no_leak(self, 'değişken a: liste[liste[metin]] = [["a", "b" + "c"], ["d"]]\ndeğişken b: liste[liste[metin]] = a\n'
                      'değişken iç: liste[metin] = a[0]\niç[1] = "z"\nb[1] = iç\na[0] = b[1]\n'
                      'yazdır(a)\nyazdır(b)\nyazdır(iç)\nyazdır(a[0][1] + b[0][0])\n')

    def test_functions_take_return_and_drop_values(self):
        no_leak(self, 'fonksiyon aynı(s: metin): metin\n  return s\nson\n'
                      'fonksiyon yeni(s: metin): metin\n  return s + "!"\nson\n'
                      'fonksiyon kullanmaz(s: metin, l: liste[metin]): tam\n  return 7\nson\n'
                      'fonksiyon seç(a: metin, b: metin, c: mantıksal): metin\n  eğer c\n    return a\n  değilse\n    return b\n  son\nson\n'
                      'fonksiyon ilk(l: liste[liste[tam]]): liste[tam]\n  return l[0]\nson\n'
                      'değişken x: metin = "a" + "b"\nyazdır(aynı(x))\nyazdır(yeni(aynı(x)))\n'
                      'yazdır(kullanmaz(yeni(x), [x, x, "c"]))\nyazdır(seç(x, yeni(x), doğru))\nyazdır(seç(x, yeni(x), yanlış))\n'
                      'yeni(x)\ndeğişken l: liste[tam] = ilk([[1, 2], [3]])\nyazdır(l)\n')

    def test_values_live_on_one_branch_only(self):
        no_leak(self, 'değişken a: metin = "x" + "y"\ndeğişken b: metin = a + "z"\ndeğişken i: tam = 0\n'
                      'while i < 6\n  eğer i % 2 == 0\n    a = a + b\n  değilse\n    b = a\n  son\n  i = i + 1\nson\n'
                      'yazdır(a)\nyazdır(b)\n'
                      'değişken c: metin = "q" + "r"\neğer uzunluk(a) > 3\n  yazdır(c)\nson\nyazdır(uzunluk(b))\n')

    def test_literals_are_never_counted(self):
        no_leak(self, 'değişken a: metin = "sabit"\ndeğişken i: tam = 0\nwhile i < 3\n  a = "sabit"\n  i = i + 1\nson\n'
                      'değişken l: liste[metin] = ["sabit", a]\nl[0] = "sabit"\nyazdır(l)\nyazdır(a)\n')

    def test_records_in_loops_through_phis(self):
        no_leak(self, RECORDS + 'değişken k: Kişi = Kişi("a", 0, [0])\ndeğişken i: tam = 0\n'
                                'while i < 50\n  k.yaş = k.yaş + 1\n  k.ad = k.ad + "a"\n  k.notlar = [k.yaş, i]\n  i = i + 1\nson\n'
                                'yazdır(k)\nyazdır(uzunluk(k.ad))\n')

    def test_acceptance_programs_free_everything(self):
        for name in ("wasm_sayisal", "wasm_liste", "wasm_metin", "wasm_kayit", "wasm_bellek", "wasm_sozluk", "wasm_sonuc", "wasm_metin_islevleri"):
            with self.subTest(program=name):
                no_leak(self, (ROOT / "examples" / "acceptance" / f"{name}.can").read_text(encoding="utf-8"))

    def test_a_trap_after_allocation_keeps_the_vm_message(self):
        out, err, _ = wasm_run('değişken l: liste[metin] = ["a" + "b"]\nyazdır(l)\nyazdır(l[3])\n')
        self.assertEqual((out, err), (["['ab']"], "Liste indeksi sınır dışı: 3"))


def gen_pointer_program(rng):
    """Random statements over text, lists of text, nested lists and records, inside ifs and loops."""
    lines = [RECORDS.rstrip("\n"),
             'fonksiyon ek(s: metin, l: liste[metin]): metin\n  eğer uzunluk(s) > 6\n    return l[0]\n  son\n  return s + l[1]\nson',
             'değişken s: metin = "a"', 'değişken l: liste[metin] = ["b", "c" + "d", "e"]',
             'değişken ll: liste[liste[tam]] = [[1], [2, 3]]',
             'değişken k: Kişi = Kişi("k", 1, [4])', 'değişken t: Takım = Takım(k, [k, k], "t")',
             'değişken ü: liste[Kişi] = t.üyeler', 'değişken i: tam = 0']
    def stmt(depth):
        r, a, b = rng.random(), rng.randint(0, 2), rng.randint(0, 1)
        if r < 0.10: return 's = s + "x"' if rng.random() < 0.5 else f's = l[{a}]'
        if r < 0.20: return f'l[{a}] = s' if rng.random() < 0.5 else f'l[{a}] = l[{rng.randint(0, 2)}] + "y"'
        if r < 0.28: return f'k.ad = l[{a}]' if rng.random() < 0.5 else f'k.notlar = ll[{b}]'
        if r < 0.36: return f'll[{b}] = k.notlar' if rng.random() < 0.5 else f'll[{b}] = [i, {a}]'
        if r < 0.44: return f'k = Kişi(l[{a}], i, ll[{b}])' if rng.random() < 0.5 else f'ü = t.üyeler\nü[{b}] = k\nt.üyeler = ü'
        if r < 0.52: return f't = Takım(t.üyeler[{b}], [k, t.baş], s)' if rng.random() < 0.5 else 't.baş = k'
        if r < 0.60: return 's = ek(s, l)' if rng.random() < 0.5 else 'ek(t.ad, l)'
        if r < 0.70: return rng.choice(['yazdır(s)', 'yazdır(l)', 'yazdır(ll)', 'yazdır(k)', 'yazdır(t)'])
        if r < 0.85 and depth < 2:
            body = "\n".join("  " + x for x in stmt(depth + 1).split("\n"))
            other = "\n".join("  " + x for x in stmt(depth + 1).split("\n"))
            return f'eğer uzunluk(s) % 2 == {b}\n{body}\ndeğilse\n{other}\nson'
        if depth < 1:
            body = "\n".join("  " + x for x in (stmt(depth + 1) + "\n" + stmt(depth + 1)).split("\n"))
            return f'i = 0\nwhile i < {rng.randint(1, 4)}\n{body}\n  i = i + 1\nson'
        return 'i = i + 1'
    for _ in range(rng.randint(3, 10)):
        lines.append(stmt(0))
    lines += ['yazdır(s)', 'yazdır(l)', 'yazdır(ll)', 'yazdır(t)']
    return "\n".join(lines) + "\n"


class Fuzz(unittest.TestCase):
    def test_random_pointer_programs_match_vm_and_free_everything(self):
        rng = random.Random(87)
        for _ in range(30 * FACTOR):
            no_leak(self, gen_pointer_program(rng))


if __name__ == "__main__":
    unittest.main()
