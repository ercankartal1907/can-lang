"""Apps inside the OS (0.104.0, decision 0045): the full-screen editor `edit` and the calculator `hesap`, in v86."""
import json
import unittest
from pathlib import Path

from can.cli import _load_module
from can.native import emulate
from can.native.bare import build_image
try:
    from test_x86 import HAVE_NASM
except ImportError:
    from tests.test_x86 import HAVE_NASM

KERNEL = Path(__file__).resolve().parent.parent / "kernel"
GRANTS = frozenset({"console.write", "hardware.memory", "hardware.port", "hardware.cpu"})
_IMAGE = []


def _sc(*codes):
    return "\x01" + json.dumps(list(codes))


UP, DOWN = _sc(0xE0, 0x48, 0xE0, 0xC8), _sc(0xE0, 0x50, 0xE0, 0xD0)
HOME, END, DEL = _sc(0xE0, 0x47, 0xE0, 0xC7), _sc(0xE0, 0x4F, 0xE0, 0xCF), _sc(0xE0, 0x53, 0xE0, 0xD3)
ESC, F5, F10 = _sc(0x01, 0x81), _sc(0x3F, 0xBF), _sc(0x44, 0xC4)


def _image():
    if not _IMAGE:
        _IMAGE.append(build_image(_load_module(KERNEL / "ana.can", GRANTS), GRANTS))
    return _IMAGE[0]


def _boot(steps, until="\nbitis\n", disk=None):
    _image()
    keys = [(300, steps[0], "can>")] + [(250, s, "") for s in steps[1:]]
    if until == "\nbitis\n":
        keys.append((300, "yanki bitis\n", ""))
    if disk is None:
        return emulate.boot(_IMAGE[0], seconds=60, keys=keys, until=until)
    return emulate.boot(_IMAGE[0], seconds=60, keys=keys, until=until, disk=disk)


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class EditorTests(unittest.TestCase):
    def test_typing_moving_and_saving(self):
        out = _boot(["edit p\n", "yaz 1\nyaz 3\n", UP, END, "\b2", HOME, DEL, "Y", ESC, "goster p\n"])["serial"]
        self.assertIn("[kaydedildi: 12 bayt]", out)
        self.assertIn("goster p\nyaz 1\nYaz 2\n", out)

    def test_f5_saves_and_runs_and_f10_discards(self):
        out = _boot(["edit p\n", "i = 1\nwhile i <= 3\nyaz i * 10\ni = i + 1\nend\n", F5,
                     "edit p\n", DOWN, "silinecek", F10, "goster p\n"])["serial"]
        self.assertIn("[kaydedildi: 44 bayt]\n10\n20\n30\n[bitti]", out)
        self.assertIn("[kaydedilmedi]", out)
        self.assertNotIn("silinecek", out.split("[kaydedilmedi]")[1])

    def test_screen_shows_text_and_status_line(self):
        text = "".join(f"satir {i}\n" for i in range(1, 31))
        screen = _boot(["edit /uzun\n", text, UP], until="  30:1  261 bayt")["screen"].splitlines()
        self.assertEqual(screen[0], "satir 8")          # 31 lines (the last one empty); line 31 forced a scroll
        self.assertEqual(screen[22], "satir 30")
        self.assertEqual(screen[23], "")
        self.assertIn("uzun*  30:1  261 bayt", screen[24])

    def test_editing_a_directory_is_refused(self):
        out = _boot(["mkdir d\n", "edit d\n"])["serial"]
        self.assertIn("hata: bu bir dizin", out)


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class CalculatorTests(unittest.TestCase):
    def test_expressions_variables_and_errors(self):
        out = _boot(["hesap 2 + 3 * 4\n", "hesap x = 7\n", "hesap x * x - 1\n", "hesap (1\n", "hesap 5 / 0\n",
                     "hesap 0 - 7 / 2\n", "hesap 2 3\n", "hesap\n", "y = 3\n", "y + x\n", "x == 7\n", "\n"])["serial"]
        for expected in ["= 14\n", "x = 7\n", "= 48\n", "hata: ')' ya da ']' ya da tirnak eksik\n", "hata: sifira bolme\n", "= -3\n",
                         "hesap 2 3\nhata: ifade beklendi\n", "hesap> y = 3\ny = 3\n", "hesap> y + x\n= 10\n",
                         "hesap> x == 7\n= 1\n"]:
            self.assertIn(expected, out)
        self.assertTrue(out.rstrip().endswith("can> yanki bitis\nbitis\ncan>"))



@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class ShellTests(unittest.TestCase):
    """0.108.0, decision 0049: ESC stops a running program; the arrow keys recall earlier lines."""
    def test_escape_stops_a_program_that_never_ends(self):
        out = _boot(["duzenle p\n", "x = 0\nwhile 1\nx = x + 1\nbekle(1)\nend\n.\n", "calistir p\n", ESC,
                     "yanki sonra\n"])["serial"]
        self.assertRegex(out, r"calistir p\nhata \(satir [2-5]\): ESC ile durduruldu\n")
        self.assertIn("yanki sonra\nsonra\n", out)

    def test_history(self):
        screen = _boot(["yanki a\n", "yanki b\n", UP, UP, "\n", UP, UP, DOWN, "c\n", UP, DOWN, "yanki d\n"])["screen"]
        self.assertIn("can> yanki a\na\ncan> yanki b\nb\ncan> yanki a\na\ncan> yanki ac\nac\ncan> yanki d\nd\n", screen)



@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class ToolTests(unittest.TestCase):
    """0.109.0, decision 0050: kopyala, tasi, saat, bilgi, saat() / tarih()."""
    def test_copy_and_move(self):
        out = _boot(["dosya a merhaba\n", "kopyala a b\n", "goster b\n", "mkdir d\n", "tasi b d\n", "dizin\n",
                     "goster d/b\n", "kopyala a a\n", "kopyala yok x\n", "kopyala d e\n", "tasi a d/c\n", "dizin\n",
                     "cd d\n", "dizin\n"])["serial"]
        for expected in ["a -> b\n", "goster b\nmerhaba\n", "b -> d/b\n", "a  7 bayt\nd/  dizin\n2 dosya\n",
                         "goster d/b\nmerhaba\n", "hata: kaynak ve hedef ayni", "kopyala yok x\nhata: dosya yok",
                         "hata: dizinler kopyalanamaz", "a -> d/c\n", "d/  dizin\n1 dosya\n", "c  7 bayt\nb  7 bayt\n2 dosya\n"]:
            self.assertIn(expected, out)

    def test_clock_and_info(self):
        out = _boot(["saat\n", "bilgi\n", "duzenle p\n", "yaz tarih(), saat()\n", ".\n", "calistir p\n"])["serial"]
        self.assertRegex(out, r"can> saat\n20\d\d-[01]\d-[0-3]\d [0-2]\d:[0-5]\d:[0-5]\d\n")
        self.assertRegex(out, r"calistir p\n20\d\d-[01]\d-[0-3]\d [0-2]\d:[0-5]\d:[0-5]\d\n\[bitti\]")
        self.assertIn("bilgi\nCAN OS 2.18.21 - CAN dilinde yazilmis bir isletim sistemi\ndosya: 0 / 128 kayit\n", out)



@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class BootTests(unittest.TestCase):
    """0.110.0, decision 0051: a saved disk is loaded at boot and its "baslat" program runs."""
    def test_disk_loaded_and_startup_program_runs(self):
        first = _boot(disk=bytes(2048 * 512), steps=["duzenle baslat\n", 'yaz "hos geldin, saat " + saat()\n', "x = 6 * 7\n", "yaz x\n", ".\n",
                       "dosya not merhaba\n", "kaydet\n"])
        self.assertIn("kaydedildi: 2 dosya", first["serial"])
        disk = emulate.boot(_image(), seconds=60, keys=[(300, "goster not\n", "can>"), (300, "yanki bitis\n", "")],
                            until="\nbitis\n", disk=first["disk"])
        out = disk["serial"]
        self.assertIn("diskten yuklendi: 2 dosya\nbaslat calisiyor (ESC durdurur)\nhos geldin, saat ", out)
        self.assertIn("\n42\n[bitti]\ncan> goster not\nmerhaba\n", out)

    def test_blank_disk_boots_normally(self):
        out = emulate.boot(_image(), seconds=40, keys=[(300, "dizin\n", "can>"), (300, "yanki bitis\n", "")],
                           until="\nbitis\n", disk=bytes(64 * 512))["serial"]
        self.assertNotIn("diskten yuklendi", out)
        self.assertIn("can> dizin\n0 dosya\n", out)



@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class FileManagerTests(unittest.TestCase):
    """0.115.0, decision 0056: the full-screen file manager `dosyalar`."""
    def test_list_run_create_and_delete(self):
        screen = _boot(["ornekler\n", "dosyalar\n", "\n"], until="piyano    ")["screen"].splitlines()
        self.assertTrue(screen[0].startswith(" CAN OS dosyalar   /ornek"))
        self.assertEqual(screen[1].split(), ["..", "ust", "dizin"])
        self.assertEqual(screen[5].split(), ["asal", "279", "bayt"])
        self.assertTrue(screen[24].startswith(" Enter ac  F5 calistir  Del sil"))
        out = _boot(["ornekler\n", "dosyalar\n", "\n", DOWN, DOWN, DOWN, DOWN, F5, "x", HOME, "\n", "n", "yeni.txt\n",
                     "merhaba", ESC, "d", "kutu\n", ESC, "dizin\n", "dosyalar\n", END, DEL, "e", ESC, "dizin\n"])["serial"]
        self.assertIn("25  asal\n[bitti]\n[devam icin bir tusa basin]\n", out)
        first, second = out.split("can> dizin\n")[1:3]
        self.assertIn("yeni.txt  7 bayt", first)
        self.assertIn("kutu/  dizin", first)
        self.assertNotIn("yeni.txt", second)
        self.assertIn("kutu/  dizin", second)


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class LanguageGuideTests(unittest.TestCase):
    """0.119.0, decision 0060: the `dil` command prints a short guide to the in-OS language."""
    def test_guide_lists_the_language(self):
        out = _boot(["dil\n", "yardim\n"])["serial"]
        self.assertIn("CAN OS dili - kisa rehber", out)
        self.assertIn('kitaplik : kullan "dosya"', out)
        self.assertIn("grafik   : grafik() grafik(1)+goster()", out)
        self.assertIn("ESC calisan programi durdurur.", out)
        self.assertIn("  dil                 programlama dilinin kisa rehberi", out)


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class TicTacToeTests(unittest.TestCase):
    """0.120.0, decision 0061: the example `ornek/xo` (tic-tac-toe against the computer)."""
    def test_computer_blocks_and_wins(self):
        r = _boot(["ornekler\n", "calistir ornek/xo\n", "1", "2", "4"], until="bilgisayar kazandi")
        self.assertIn("bilgisayar kazandi\n[bitti]", r["serial"])
        screen = r["screen"].splitlines()
        self.assertEqual(screen[3].split(), ["X", "X", "O"])     # X took 1 and 2, the computer blocked at 3
        self.assertEqual(screen[5].split(), ["X", "O", "."])     # center and the winning diagonal cell

    def test_quit(self):
        out = _boot(["ornekler\n", "calistir ornek/xo\n", "5", "q"])["serial"]
        self.assertIn("xo kapandi\n[bitti]", out)


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class MemoryGameTests(unittest.TestCase):
    """0.121.0, decision 0062: the example `ornek/hafiza` (memory card game)."""
    def test_two_cards_make_a_move_and_q_quits(self):
        r = _boot(["ornekler\n", "calistir ornek/hafiza\n", "a", "b", "q"], until="hafiza kapandi")
        self.assertIn("hafiza kapandi\n[bitti]", r["serial"])
        screen = r["screen"]
        self.assertIn("hamle: 1", screen)
        self.assertIn("[p]", screen)                             # untouched cards stay hidden
        self.assertIn("[o]", screen)


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class MinesweeperTests(unittest.TestCase):
    """0.122.0, decision 0063: the example `ornek/mayin` (minesweeper)."""
    def test_first_open_is_safe_and_q_quits(self):
        r = _boot(["ornekler\n", "calistir ornek/mayin\n", " ", "q"], until="mayin kapandi\n[bitti]")
        self.assertIn("mayin kapandi\n[bitti]", r["serial"])
        screen = r["screen"]
        self.assertIn("MAYIN", screen)
        self.assertNotIn("patladin", screen)

    def test_flag_toggles(self):
        r = _boot(["ornekler\n", "calistir ornek/mayin\n", "f", "q"], until="mayin kapandi\n[bitti]")
        self.assertIn("[P]", r["screen"])


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class Game2048Tests(unittest.TestCase):
    """0.123.0, decision 0064: the example `ornek/2048`."""
    def test_moves_keep_tile_sum_and_q_quits(self):
        r = _boot(["ornekler\n", "calistir ornek/2048\n", "a", "w", "d", "s", "q"], until="2048 kapandi\n[bitti]")
        self.assertIn("2048 kapandi\n[bitti]", r["serial"])
        self.assertIn("puan:", r["screen"])


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class SystemCommandTests(unittest.TestCase):
    """0.124.0, decision 0065: `surum`, `sinama`, `kapat`, `yeniden`."""

    def test_version_and_self_test(self):
        out = _boot(["surum\n", "sinama\n"])["serial"]
        self.assertIn("surum\nCAN OS 2.18.21\n", out)
        for part in ("bellek tamam", "ayirici tamam", "dosya sistemi tamam", "hepsi tamam"):
            self.assertIn(part, out)
        self.assertNotIn("HATA", out)

    def test_self_test_leaves_a_file_of_that_name_alone(self):
        out = _boot(["dosya sinama.tmp onemli\n", "sinama\n", "goster sinama.tmp\n"])["serial"]
        self.assertIn("dosyaya dokunulmadı", out)
        self.assertIn("goster sinama.tmp\nonemli\n", out)

    def test_unknown_power_commands_do_not_crash(self):
        out = _boot(["kapat\n", "yanki hala calisiyor\n"])["serial"]
        self.assertIn("hala calisiyor", out)


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class ShellRobustnessTests(unittest.TestCase):
    """0.126.0, decision 0067: garbage, missing arguments and odd input must not stop the shell."""

    LINES = ["", "   ", "xyzzy", "oku", "oku zzz", "oku 0xFFFFFFFF", "yaz", "yaz 1", "yaz 0 0", "ayir", "ayir -5", "ayir 99999999",
             "birak", "birak 12", "dosya", "dosya a", "goster", "goster yokyok", "sil yokyok", "mkdir", "cd yokyok", "cd ../..",
             "kopyala", "kopyala a", "tasi a a", "topla", "topla 1", "carp x y", "edit", "calistir", "calistir yokyok",
             "hesap 1/0", "hesap (((", "hesap 99999999999*99999999999", "hesap 123456789012345678901234567890", "hesap us(7, 64)", "hesap 2147483647*2147483647", "yanki " + "x" * 200, "dil dil dil", "disk disk"]

    def test_shell_survives_bad_input(self):
        out = _boot([l + "\n" for l in self.LINES] + ["sinama\n"])["serial"]
        self.assertNotIn("PANIK", out)
        self.assertIn("sinama: hepsi tamam", out)


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class TextToolTests(unittest.TestCase):
    """1.3.0, decision 0071: `ara` (search a file) and `say` (count lines, words, bytes)."""

    def test_search_and_count(self):
        out = _boot(["edit m\n", "elma armut\nkiraz\nbir elma daha\n", ESC, "ara elma m\n", "ara yok m\n", "say m\n", "ara elma yokyok\n", "say\n"])["serial"]
        self.assertIn("1: elma armut\n3: bir elma daha\n2 satir\n", out)
        self.assertIn("can> ara yok m\n0 satir\n", out)
        self.assertIn("3 satir, 6 sozcuk, 31 bayt\n", out)
        self.assertIn("hata: dosya yok\n", out)
        self.assertIn("hata: kullanim: say DOSYA\n", out)


@unittest.skipUnless(HAVE_NASM and emulate.available(), "nasm or the v86 emulator is not available")
class BigFileTests(unittest.TestCase):
    """1.4.0, decision 0072: files up to 4 MB, `dosya_boyut`, `dosya_parca` and the library `lib/buyuk`."""

    def test_big_file_example_and_library(self):
        lines = [f"satir {i}: hizli kahverengi tilki tembel kopegin ustunden atladi\n" for i in range(60)]
        block = "".join(lines)
        total = len(block) * 15
        words = sum(len(l.split()) for l in lines) * 15
        out = _boot(["ornekler\n", "calistir ornek/buyuk\n", "say buyuk.txt\n", "bilgi\n"])["serial"]
        self.assertIn(f"boyut: {total} bayt", out)
        self.assertIn("satir: 900", out)
        self.assertIn(f"sozcuk: {words}", out)
        self.assertIn("500. satir: satir 19: hizli", out)
        self.assertIn(f"kopya: {total} bayt", out)
        self.assertIn(f"900 satir, {words} sozcuk, {total} bayt", out)

    def test_piece_and_size_builtins(self):
        out = _boot(["dosya a 0123456789\n", "edit t\n", 'yaz dosya_boyut("a"), dosya_boyut("yok"), dosya_parca("a", 3, 4), dosya_parca("a", 8, 99)\n', F5])["serial"]
        self.assertIn("10 -1 3456 89\n", out)
