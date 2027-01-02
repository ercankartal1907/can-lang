"""Modules (0.82.0, decision 0024): records and constants in imports, private names."""
import shutil
import tempfile
import unittest
from pathlib import Path

from can.engine import run_program
from can.errors import CANError

GRANTS = frozenset({"console.write"})
GEOM = ("kayıt Nokta\n    x: tam\n    y: tam\nson\n"
        "fonksiyon kaydır(p: Nokta, dx: tam): Nokta\n    döndür Nokta(p.x + dx, p.y)\nson\n"
        "değişken ORIJIN_X = 0\ndeğişken ADLAR = [\"a\", \"b\"]\n")


class ModuleTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def write(self, name, text):
        (self.dir / name).write_text(text, encoding="utf-8")

    def run_main(self, engine="auto", text=None):
        if text is not None:
            self.write("main.can", text)
        out = []
        source = (self.dir / "main.can").read_text(encoding="utf-8")
        run_program(source, GRANTS, str(self.dir / ".s"), out.append, engine=engine, root=self.dir)
        return out

    def both(self, expected, text=None):
        self.assertEqual(self.run_main("interp", text), expected, "interpreter")
        self.assertEqual(self.run_main("vm", text), expected, "VM")

    def test_records_and_constants_come_through_an_import(self):
        self.write("geo.can", GEOM)
        self.both(["Nokta(x: 3, y: 2)", "0", "b"],
                  'içe_aktar "geo.can"\ndeğişken p = kaydır(Nokta(1, 2), 2)\nyazdır(p)\nyazdır(ORIJIN_X)\nyazdır(ADLAR[1])\n')

    def test_a_record_chain_across_files(self):
        self.write("geo.can", GEOM)
        self.write("shape.can", 'içe_aktar "geo.can"\nkayıt Çizgi\n    a: Nokta\n    b: Nokta\nson\n')
        self.both(["Çizgi(a: Nokta(x: 0, y: 0), b: Nokta(x: 1, y: 1))"],
                  'içe_aktar "shape.can"\nyazdır(Çizgi(Nokta(0, 0), Nokta(1, 1)))\n')

    def test_duplicate_definitions_across_files_are_refused(self):
        self.write("a.can", "kayıt Nokta\n    x: tam\nson\n")
        self.write("b.can", "kayıt Nokta\n    y: tam\nson\n")
        with self.assertRaisesRegex(CANError, "kayıt .* iki kez"):
            self.run_main(text='içe_aktar "a.can"\niçe_aktar "b.can"\nyazdır(1)\n')
        self.write("c.can", "değişken K = 1\n")
        self.write("d.can", "değişken K = 2\n")
        with self.assertRaisesRegex(CANError, "sabit .* iki kez"):
            self.run_main(text='içe_aktar "c.can"\niçe_aktar "d.can"\nyazdır(1)\n')
        with self.assertRaisesRegex(CANError, "sabit .* iki kez"):
            self.run_main(text='içe_aktar "c.can"\ndeğişken K = 5\nyazdır(K)\n')

    def test_only_constants_may_be_lets_in_an_imported_file(self):
        for body in ("değişken a = 1 + 2\n", "değişken a = uzunluk([1])\n", "yazdır(1)\n", "a = 1\n"):
            with self.subTest(body=body):
                self.write("lib.can", body)
                with self.assertRaisesRegex(CANError, "üst düzey kod"):
                    self.run_main(text='içe_aktar "lib.can"\nyazdır(1)\n')
        for body in ("değişken a = -3\n", "değişken a = [1, 2]\n", 'değişken a = {"k": [1]}\n', "değişken a = doğru\n",
                     'değişken a: metin = "x"\n'):
            with self.subTest(body=body):
                self.write("lib.can", body)
                self.run_main(text='içe_aktar "lib.can"\nyazdır(a)\n', engine="interp")

    def test_private_names_belong_to_their_file(self):
        self.write("lib.can", "fonksiyon _iç(x: tam): tam\n    döndür x + 1\nson\n"
                              "fonksiyon açık(x: tam): tam\n    döndür _iç(x) * 2\nson\n"
                              "kayıt _Gizli\n    a: tam\nson\ndeğişken _SIR = 7\n")
        self.both(["6"], 'içe_aktar "lib.can"\nyazdır(açık(2))\n')
        for use in ("yazdır(_iç(1))\n", "yazdır(_SIR)\n", "yazdır(_Gizli(1))\n", "değişken _SIR = 1\n"):
            with self.subTest(use=use):
                with self.assertRaisesRegex(CANError, "özel ad|iki kez"):
                    self.run_main(text='içe_aktar "lib.can"\n' + use)

    def test_a_private_name_of_the_main_file_is_not_usable_by_a_library(self):
        self.write("lib.can", "fonksiyon f(): tam\n    döndür _m\nson\n")
        with self.assertRaisesRegex(CANError, "özel ad"):
            self.run_main(text='değişken _m = 1\niçe_aktar "lib.can"\nyazdır(1)\n')

    def test_two_libraries_may_not_share_a_private_name(self):
        self.write("a.can", "fonksiyon _h(): tam\n    döndür 1\nson\n")
        self.write("b.can", "fonksiyon _h(): tam\n    döndür 2\nson\n")
        with self.assertRaisesRegex(CANError, "iki kez"):
            self.run_main(text='içe_aktar "a.can"\niçe_aktar "b.can"\nyazdır(1)\n')

    def test_a_private_word_inside_text_is_not_a_use(self):
        self.write("lib.can", "fonksiyon _iç(): tam\n    döndür 1\nson\n")
        self.both(["_iç"], 'içe_aktar "lib.can"\nyazdır("_iç")\n')


if __name__ == "__main__":
    unittest.main()


class AcceptanceProjectTests(unittest.TestCase):
    def test_the_module_project_runs_on_both_engines(self):
        root = Path(__file__).resolve().parent.parent / "examples" / "acceptance" / "moduller"
        expected = (root / "main.expected").read_text(encoding="utf-8").splitlines()
        source = (root / "main.can").read_text(encoding="utf-8")
        for engine in ("interp", "vm"):
            out = []
            run_program(source, GRANTS, str(root / ".s"), out.append, engine=engine, root=root)
            self.assertEqual(out, expected, engine)
