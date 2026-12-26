"""WASM maps and results (0.88.0, decision 0030).

Every program runs on the VM and on WASM with the same output (or the same error text), and after a normal
end the WASM heap must hold no blocks (`live == 0`)."""
import os
import random
import unittest
from pathlib import Path

from can.engine import load_program, lower_statements, run_program
from can.errors import CANError
from can.native.wasm import NativeError, run_wasm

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


def same(test, src):
    """Same output and same error text as the VM."""
    out, err, stats = wasm_run(src)
    test.assertEqual(vm_run(src), (out, err), src)
    return out, err, stats


def no_leak(test, src):
    out, err, stats = same(test, src)
    test.assertIsNone(err, src)
    test.assertEqual(stats.get("live"), 0, src)
    return out, stats


RECORDS = "kayıt Kişi\n  ad: metin\n  yaş: tam\n  notlar: liste[tam]\nson\nkayıt Defter\n  ad: metin\n  sayım: sözlük[metin, tam]\nson\n"


class Maps(unittest.TestCase):
    def test_text_keys_and_every_built_in(self):
        no_leak(self, 'değişken d: sözlük[metin, tam] = {"a": 1, "b": 2}\nyazdır(d)\nd["c"] = 3\nd["a"] = 10\nyazdır(d)\n'
                      'yazdır(d["c"])\nyazdır(uzunluk(d))\nyazdır(anahtarlar(d))\nyazdır(değerler(d))\n'
                      'yazdır(anahtar_var(d, "b"))\nyazdır(anahtar_var(d, "z"))\n'
                      'yazdır(anahtar_sil(d, "b"))\nyazdır(anahtar_sil(d, "zz"))\nyazdır(d)\n')

    def test_int_keys_and_every_value_kind(self):
        no_leak(self, 'değişken a: sözlük[tam, metin] = {1: "bir", 2: "iki" + "!"}\na[3] = "üç"\nyazdır(a)\n'
                      'değişken b: sözlük[tam, ondalık] = {1: 1.5, 0 - 4: 2.25}\nb[7] = b[1] * 2.0\nyazdır(b)\n'
                      'değişken c: sözlük[metin, mantıksal] = {"x": doğru}\nc["y"] = yanlış\nyazdır(c)\nyazdır(c["x"])\n'
                      'değişken d: sözlük[metin, liste[tam]] = {"l": [1, 2]}\nd["m"] = [3]\nyazdır(d)\nyazdır(d["l"][1])\n'
                      'değişken e: sözlük[metin, sözlük[metin, tam]] = {"a": {"x": 1}}\ne["b"] = {"y": 2, "z": 3}\n'
                      'yazdır(e)\nyazdır(e["b"]["z"])\n'
                      'değişken f: sözlük[tam, liste[sözlük[metin, tam]]] = {1: [{"q": 1}, {"r": 2}]}\nyazdır(f)\n')

    def test_empty_map_and_text_keys_with_quotes_and_unicode(self):
        no_leak(self, 'değişken d: sözlük[metin, tam] = {}\nyazdır(d)\nyazdır(uzunluk(d))\nyazdır(anahtarlar(d))\n'
                      'd["it\'s"] = 1\nd["çay"] = 2\nd[""] = 3\nyazdır(d)\nyazdır(anahtar_var(d, "çay"))\n'
                      'yazdır(anahtar_sil(anahtar_sil(d, ""), "çay"))\n')

    def test_records_with_map_fields_and_maps_of_records(self):
        no_leak(self, RECORDS + 'değişken d: Defter = Defter("g", {"a": 1})\nyazdır(d)\ndeğişken sy: sözlük[metin, tam] = d.sayım\nsy["b"] = 2\nd.sayım = sy\nyazdır(d)\n'
                      'değişken e: Defter = d\nd.sayım = anahtar_sil(d.sayım, "a")\nyazdır(e)\nyazdır(d)\n'
                      'değişken r: sözlük[tam, Kişi] = {1: Kişi("Ali", 30, [1]), 2: Kişi("Ece", 25, [0])}\n'
                      'r[3] = Kişi("Can", 7, [2, 3])\nyazdır(r[3].ad)\nyazdır(r)\nyazdır(uzunluk(r))\n'
                      'değişken l: liste[sözlük[metin, tam]] = [{"a": 1}, {"b": 2}]\nl[0] = {"c": 3}\nyazdır(l)\n')

    def test_values_are_copied_not_shared(self):
        no_leak(self, 'değişken a: sözlük[metin, liste[metin]] = {"x": ["p" + "q"]}\ndeğişken b: sözlük[metin, liste[metin]] = a\n'
                      'b["y"] = a["x"]\nb["x"] = ["z"]\ndeğişken k: liste[metin] = b["y"]\nk[0] = "w"\nyazdır(a)\nyazdır(b)\nyazdır(k)\n'
                      'değişken c: sözlük[metin, liste[metin]] = anahtar_sil(b, "x")\nyazdır(c)\nyazdır(b)\n')

    def test_word_count_function(self):
        no_leak(self, 'fonksiyon say(kelimeler: liste[metin]): sözlük[metin, tam]\n  değişken sayım: sözlük[metin, tam] = {}\n'
                      '  for k in kelimeler\n    eğer anahtar_var(sayım, k)\n      sayım[k] = sayım[k] + 1\n    değilse\n'
                      '      sayım[k] = 1\n    son\n  son\n  döndür sayım\nson\n'
                      'değişken s = say(["elma", "armut", "elma", "kiraz", "elma"])\nyazdır(s)\n'
                      'for k içinde anahtarlar(s)\n  yazdır(k)\n  yazdır(s[k])\nson\n')

    def test_loops_free_old_copies(self):
        src = ('değişken d: sözlük[tam, metin] = {0: "a"}\ndeğişken i: tam = 0\nwhile i < 3000\n'
               '  d[i % 40] = "x" + "y"\n  i = i + 1\nson\nyazdır(uzunluk(d))\nyazdır(d[39])\n'
               'değişken s: sözlük[metin, tam] = {"a": 0}\ni = 0\nwhile i < 3000\n'
               '  s["a"] = s["a"] + 1\n  s = anahtar_sil(anahtar_sil(s, "q"), "zz")\n  i = i + 1\nson\nyazdır(s)\n')
        out, err, stats = wasm_run(src)           # long loops: the VM budget is too small to compare with
        self.assertEqual((out, err, stats["live"]), (["40", "xy", "{'a': 3000}"], None, 0))
        self.assertLess(stats["heap_top"], 64 * 1024)

    def test_maps_through_branches_phis_and_calls(self):
        no_leak(self, 'fonksiyon ekle(d: sözlük[metin, metin], k: metin): sözlük[metin, metin]\n  d[k] = k + k\n  döndür d\nson\n'
                      'fonksiyon ilk(d: sözlük[metin, metin]): metin\n  döndür anahtarlar(d)[0]\nson\n'
                      'değişken d: sözlük[metin, metin] = {"a": "b" + "c"}\ndeğişken i: tam = 0\nwhile i < 6\n'
                      '  eğer i % 2 == 0\n    d = ekle(d, "k")\n  değilse\n    d = anahtar_sil(d, "a")\n  son\n  i = i + 1\nson\n'
                      'yazdır(d)\nyazdır(ilk(d))\nyazdır(ilk(ekle({"z": "y"}, "w")))\n')

    def test_traps_have_the_vm_messages(self):
        for src, message in [
                ('değişken d: sözlük[metin, tam] = {"a": 1}\nyazdır(d["b"])\n', "Sözlükte anahtar yok: 'b'"),
                ('değişken d: sözlük[tam, tam] = {1: 1}\nyazdır(d[0 - 7])\n', "Sözlükte anahtar yok: -7"),
                ('değişken d: sözlük[metin, tam] = {"it\'s": 1}\nyazdır(d["x\'y"])\n', None),
                ('yazdır({"a": 1, "b": 2, "a": 3})\n', "Sözlük değerinde yinelenen anahtar: 'a'"),
                ('değişken k: tam = 4\nyazdır({k: 1, 2 + 2: 3})\n', "Sözlük değerinde yinelenen anahtar: 4")]:
            with self.subTest(src=src):
                out, err, _ = same(self, src)
                self.assertIsNotNone(err)
                if message: self.assertEqual(err, message)

    def test_a_trap_after_allocation_still_reports(self):
        out, err, _ = same(self, 'değişken d: sözlük[metin, liste[metin]] = {"a": ["x" + "y"]}\nyazdır(d)\nyazdır(d["b"])\n')
        self.assertEqual(err, "Sözlükte anahtar yok: 'b'")
        self.assertEqual(out, ["{'a': ['xy']}"])

    def test_the_entry_limit(self):
        src = ('değişken d: sözlük[tam, tam] = {}\ndeğişken i: tam = 0\nwhile i < 10001\n  d[i] = i\n  i = i + 1\nson\nyazdır(uzunluk(d))\n')
        out, err, stats = wasm_run(src)
        self.assertEqual(err, "Sözlük eleman sayısı sınırı aşıldı.")
        ok = src.replace("10001", "10000")
        out, err, stats = wasm_run(ok)
        self.assertEqual((out, err, stats["live"]), (["10000"], None, 0))

    def test_ordering_is_refused(self):
        with self.assertRaises(CANError):
            run_program('değişken a: sözlük[metin, tam] = {"a": 1}\nyazdır(a < a)\n', grants=GRANT, output=lambda s: None, engine="wasm")


class Results(unittest.TestCase):
    def test_every_operation_for_every_value_kind(self):
        no_leak(self, 'değişken a = tamam(5)\nyazdır(a)\nyazdır(başarılı(a))\nyazdır(değer(a) + 1)\n'
                      'değişken b = tamam(2.5)\nyazdır(b)\nyazdır(değer(b) * 2.0)\n'
                      'değişken c = tamam(doğru)\nyazdır(c)\nyazdır(değer(c))\n'
                      'değişken d = tamam("a" + "b")\nyazdır(d)\nyazdır(değer(d))\nyazdır(başarılı(d))\n'
                      'fonksiyon f(x: tam): sonuç[tam]\n  eğer x < 0\n    döndür hata("negatif " + "sayı")\n  son\n  döndür tamam(x * 2)\nson\n'
                      'değişken e = f(0 - 1)\nyazdır(e)\nyazdır(başarılı(e))\nyazdır(hata_metni(e))\nyazdır(f(4))\n')

    def test_try_int_and_try_float(self):
        no_leak(self, 'yazdır(tam_dene("42"))\nyazdır(tam_dene("abc"))\nyazdır(tam_dene(""))\nyazdır(tam_dene(" -7 "))\n'
                      'yazdır(tam_dene("1_000"))\nyazdır(tam_dene("1__0"))\nyazdır(tam_dene("+5"))\nyazdır(tam_dene("9223372036854775807"))\n'
                      'yazdır(tam_dene("9223372036854775808"))\nyazdır(tam_dene("-9223372036854775808"))\nyazdır(tam_dene("1.5"))\n'
                      'yazdır(ondalık_dene("1.5"))\nyazdır(ondalık_dene(".5"))\nyazdır(ondalık_dene("5."))\nyazdır(ondalık_dene("1e3"))\n'
                      'yazdır(ondalık_dene("1e400"))\nyazdır(ondalık_dene("inf"))\nyazdır(ondalık_dene("nan"))\nyazdır(ondalık_dene("."))\n'
                      'yazdır(ondalık_dene("1_0.2_5E-1_0"))\nyazdır(ondalık_dene("0x10"))\nyazdır(ondalık_dene("-0"))\nyazdır(ondalık_dene("7"))\n')

    def test_try_parsing_follows_python_for_unicode_digits_and_spaces(self):
        texts = ["٣٤", "１２３", "१२", " 12", "12 ", "　12　", "1 2", "٣.٥", "१_२", "+٣", "-１",
                 "x" * 129, "1" * 128, "1" * 129, "9" * 19, "٩" * 19, "0" * 128, "1e5", "１e２", "1.0e+٢"]
        lines = []
        for t in texts:
            lines += [f'yazdır(tam_dene("{t}"))', f'yazdır(ondalık_dene("{t}"))']
        no_leak(self, "\n".join(lines) + "\n")

    def test_comparison(self):
        no_leak(self, 'yazdır(tam_dene("1") == tam_dene("1"))\nyazdır(tam_dene("1") == tam_dene("2"))\nyazdır(tam_dene("1") != tam_dene("2"))\n'
                      'yazdır(tam_dene("a") == tam_dene("b"))\nyazdır(tam_dene("a") == tam_dene("1"))\n'
                      'yazdır(ondalık_dene("a") != ondalık_dene("a"))\n'
                      'yazdır(ondalık_dene("1.5") == ondalık_dene("1.50"))\nyazdır(tamam("a") == tamam("a" + ""))\n'
                      'yazdır(tamam("a") == tamam("b"))\nyazdır(tamam(doğru) != tamam(yanlış))\n'
                      'değişken e = tam_dene("x")\nyazdır(e == e)\nyazdır(e != e)\n'
                      'fonksiyon iyi(): sonuç[metin]\n  döndür tamam("x")\nson\nfonksiyon kötü(): sonuç[metin]\n  döndür hata("x")\nson\n'
                      'yazdır(iyi() == kötü())\nyazdır(iyi() != kötü())\nyazdır(kötü() == kötü())\nyazdır(iyi() == iyi())\n')

    def test_traps_have_the_vm_messages(self):
        for src, message in [
                ('yazdır(değer(tam_dene("abc")))\n', "değer: sonuç başarısız: Tam sayıya dönüştürülemedi."),
                ('fonksiyon f(): sonuç[tam]\n  döndür hata("çok \'kötü\'")\nson\nyazdır(değer(f()))\n', "değer: sonuç başarısız: çok 'kötü'"),
                ('yazdır(hata_metni(tam_dene("5")))\n', "hata_metni: sonuç başarılı, hata metni yok.")]:
            with self.subTest(src=src):
                out, err, _ = same(self, src)
                self.assertEqual(err, message)

    def test_results_through_branches_loops_and_calls(self):
        no_leak(self, 'fonksiyon kalan(a: tam, b: tam): sonuç[tam]\n  eğer b == 0\n    döndür hata("sıfıra bölme")\n  son\n  döndür tamam(a % b)\nson\n'
                      'fonksiyon dene(a: tam, b: tam): sonuç[tam]\n  değişken r = kalan(a, b)\n  eğer başarılı(r)\n    eğer değer(r) > 100\n'
                      '      döndür hata("büyük")\n    son\n  son\n  döndür r\nson\n'
                      'fonksiyon bildir(r: sonuç[tam])\n  eğer başarılı(r)\n    yazdır(değer(r))\n  değilse\n    yazdır(hata_metni(r))\n  son\nson\n'
                      'değişken i: tam = 0\nwhile i < 5\n  bildir(dene(1000 - i * 300, i % 3))\n  i = i + 1\nson\n'
                      'değişken son_r: sonuç[tam] = tamam(0)\ni = 0\nwhile i < 4\n  eğer i % 2 == 0\n    son_r = kalan(i, 1)\n  değilse\n    son_r = hata("e" + "x")\n  son\n  i = i + 1\nson\n'
                      'yazdır(son_r)\n')

    def test_a_long_loop_frees_every_result(self):
        src = ('değişken i: tam = 0\ndeğişken t: tam = 0\nwhile i < 20000\n  değişken r = tam_dene("12")\n'
               '  değişken e = tam_dene("x" + "y")\n  eğer başarılı(r) ve değil başarılı(e)\n    t = t + değer(r)\n  son\n  i = i + 1\nson\nyazdır(t)\n')
        out, err, stats = wasm_run(src)
        self.assertEqual((out, err, stats["live"]), (["240000"], None, 0))
        self.assertLess(stats["heap_top"], 4096)


class Together(unittest.TestCase):
    def test_acceptance_programs(self):
        for name in ("wasm_sozluk", "wasm_sonuc"):
            with self.subTest(program=name):
                src = (ROOT / "examples" / "acceptance" / f"{name}.can").read_text(encoding="utf-8")
                out, stats = no_leak(self, src)
                expected = (ROOT / "examples" / "acceptance" / f"{name}.expected").read_text(encoding="utf-8").splitlines()
                self.assertEqual(out, expected)

    def test_the_decision_example_runs_on_wasm(self):
        text = (ROOT / "docs" / "decisions" / "0030-wasm-maps-results.md").read_text(encoding="utf-8")
        src = "\n".join(line[4:] for line in text.splitlines() if line.startswith("    ") and line.strip()) + "\n"
        out, stats = no_leak(self, src)
        self.assertEqual(out, ["{'a': 2, 'b': 1}", "['a', 'b']", "tamam(30)", "hata('sayı değil: otuz')"])

    def test_a_cli_run_on_the_wasm_engine(self):
        out = []
        ran = run_program('değişken d: sözlük[metin, tam] = {"a": 1}\nyazdır(tam_dene("3"))\nyazdır(d)\n', GRANT, None, out.append, engine="wasm")
        self.assertEqual((ran, out), ("wasm", ["tamam(3)", "{'a': 1}"]))


def gen_program(rng):
    """Random statements over maps of text, int-keyed maps of lists, nested maps, records with a map field,
    and results, inside ifs and loops."""
    lines = [RECORDS.rstrip("\n"),
             'fonksiyon artır(d: sözlük[metin, tam], k: metin): sözlük[metin, tam]\n  eğer anahtar_var(d, k)\n    d[k] = d[k] + 1\n  değilse\n    d[k] = 1\n  son\n  döndür d\nson',
             'fonksiyon çevir(s: metin): sonuç[tam]\n  değişken r = tam_dene(s)\n  eğer başarılı(r) ve değer(r) > 5\n    döndür hata(s + "!")\n  son\n  döndür r\nson',
             'değişken m: sözlük[metin, tam] = {"a": 1, "b": 2}', 'değişken n: sözlük[tam, liste[metin]] = {1: ["x", "y"], 2: ["w"]}',
             'değişken o: sözlük[metin, sözlük[metin, tam]] = {"p": {"q": 1}}', 'değişken t: Defter = Defter("d", m)',
             'değişken s: metin = "a"', 'değişken r: sonuç[tam] = tamam(1)', 'değişken i: tam = 0']
    keys, texts = ['"a"', '"b"', '"c"', 's', '"d" + s'], ['"1"', '"7"', '"x"', 's', '"3"']
    def stmt(depth):
        x, a, b = rng.random(), rng.choice(keys), rng.randint(1, 3)
        if x < 0.10: return f'm[{a}] = {b}' if rng.random() < 0.5 else f'm = artır(m, {a})'
        if x < 0.18: return f'm = anahtar_sil(m, {a})' if rng.random() < 0.5 else 'm = t.sayım'
        if x < 0.26: return f'n[{b}] = ["z" + s, {a}]' if rng.random() < 0.5 else f'n = anahtar_sil(n, {b})'
        if x < 0.34: return f'o[{a}] = m' if rng.random() < 0.5 else f'o = anahtar_sil(o, {a})'
        if x < 0.42: return 't.sayım = m' if rng.random() < 0.5 else f't = Defter(s, anahtar_sil(m, {a}))'
        if x < 0.50: return f'eğer anahtar_var(m, {a})\n  s = {a}\nson'
        if x < 0.58: return f'r = çevir({rng.choice(texts)})' if rng.random() < 0.7 else f'r = tam_dene({rng.choice(texts)})'
        if x < 0.66: return 'eğer başarılı(r)\n  i = i + değer(r)\ndeğilse\n  s = hata_metni(r)\nson'
        if x < 0.78: return rng.choice(['yazdır(m)', 'yazdır(n)', 'yazdır(o)', 'yazdır(t)', 'yazdır(r)', 'yazdır(anahtarlar(m))',
                                        'yazdır(değerler(o))', 'yazdır(uzunluk(n))', 'yazdır(anahtar_var(o, s))'])
        if x < 0.90 and depth < 2:
            body = "\n".join("  " + y for y in stmt(depth + 1).split("\n"))
            other = "\n".join("  " + y for y in stmt(depth + 1).split("\n"))
            return f'eğer uzunluk(m) % 2 == {b % 2}\n{body}\ndeğilse\n{other}\nson'
        if depth < 1:
            body = "\n".join("  " + y for y in (stmt(depth + 1) + "\n" + stmt(depth + 1)).split("\n"))
            return f'i = 0\nwhile i < {rng.randint(1, 4)}\n{body}\n  i = i + 1\nson'
        return 'i = i + 1'
    for _ in range(rng.randint(3, 10)):
        lines.append(stmt(0))
    lines += ['yazdır(m)', 'yazdır(n)', 'yazdır(o)', 'yazdır(t)', 'yazdır(r)']
    return "\n".join(lines) + "\n"


class Fuzz(unittest.TestCase):
    def test_random_map_and_result_programs_match_vm_and_free_everything(self):
        rng = random.Random(88)
        runs = 40 * FACTOR
        finished = 0
        for _ in range(runs):
            src = gen_program(rng)
            out, err, stats = same(self, src)
            if err is None:                        # a trap (a missing key, say) stops the program before the end
                finished += 1
                self.assertEqual(stats.get("live"), 0, src)
            else:
                self.assertNotIn("satır", err, src)   # never a program the front end refuses
        self.assertGreater(finished, runs // 2)


if __name__ == "__main__":
    unittest.main()
