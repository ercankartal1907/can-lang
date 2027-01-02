"""Libraries, games and window programs from ChatGPT (2.18.18, decision 0145). `tests/chatgpt/` holds what they have to do:
`<library>_testler.md` (a ```can block and its output), `ornek_<name>_olaylar.txt` (event|inputs|text the new state contains)."""
import calendar
import random
import unittest
from pathlib import Path

from can.engine import PROGRAM_STEPS, run_program, try_lower
from can.pencere import PencereProgram
from can.sinama import _BLOK

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "tests" / "chatgpt"
GRANT = frozenset({"console.write"})


def output(src, engine):
    lines = []
    run_program(src, GRANT, output=lambda s: lines.append(str(s)), engine=engine, root=ROOT, max_steps=PROGRAM_STEPS)
    return "\n".join(lines)


class LibraryTests(unittest.TestCase):
    def test_documented_results_on_both_engines(self):
        files = sorted(CASES.glob("*_testler.md"))
        self.assertGreaterEqual(len(files), 4)
        for path in files:
            for code, want in _BLOK.findall(path.read_text(encoding="utf-8")):
                for engine in ("vm", "interp"):
                    self.assertEqual(output(code, engine).rstrip(), want.rstrip(), (path.name, engine, code))

    def test_calendar_against_python(self):
        rng, lines, want = random.Random(1), [], []
        for _ in range(40):
            y, m = rng.randint(1000, 9999), rng.randint(1, 12)
            weeks = calendar.Calendar(0).monthdayscalendar(y, m)
            rows = [" ".join(f"{d:2}" if d else "  " for d in week).rstrip() for week in weeks]
            lines.append(f"yazdır(takvim_ay({y}, {m}))"); want += [f"{self.MONTHS[m - 1]} {y}", "Pt Sa Ça Pe Cu Ct Pa", *rows]
            first, n = rng.randint(-10 ** 11, 10 ** 11), rng.randint(-60, 60)
            lines.append(f"yazdır(takvim_gun_ekle({first}, {n}))"); want.append(str(first + n * 86400))
        self.assertEqual([l.rstrip() for l in output('içe_aktar "std/takvim.can"\n' + "\n".join(lines) + "\n", "vm").split("\n")], want)

    MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]

    def test_roman_numbers_both_ways(self):
        src = 'içe_aktar "std/sayi_yazi.can"\nlet i = 1\nlet yanlışlar = 0\niken i < 4000\n  eğer sayi_yazi_coz(sayi_yazi_roma(i)) != i\n    yanlışlar = yanlışlar + 1\n  son\n  i = i + 1\nson\nyazdır(yanlışlar)\n'
        self.assertEqual(output(src, "vm"), "0")

    def test_all_libraries_together(self):
        names = [p.name.removesuffix("_testler.md") for p in sorted(CASES.glob("*_testler.md"))]
        src = "".join(f'içe_aktar "std/{n}.can"\n' for n in [*names, "oyun", "matematik", "metin", "json", "web"]) + "yazdır(1)\n"
        self.assertIsNotNone(try_lower(src, ROOT))


class WindowTests(unittest.TestCase):
    def test_scenarios_and_random_events(self):
        files = sorted(CASES.glob("*_olaylar.txt"))
        self.assertGreaterEqual(len(files), 8)
        for path in files:
            name = path.name.removesuffix("_olaylar.txt")
            program, state = PencereProgram((ROOT / "examples" / f"{name}.can").read_text(encoding="utf-8"), ROOT / "examples"), ""
            items = program.arayuz("")
            for line in filter(None, path.read_text(encoding="utf-8").split("\n")):
                event, inputs, want = line.split("|", 2)
                state = program.olay(event, dict(x.split("=", 1) for x in inputs.split("&") if x), state)
                self.assertIn(want, state, (name, line))
                program.arayuz(state)
            rng, state, seen = random.Random(2), "", set()
            for _ in range(80):
                choices = []
                for o in items:
                    if o["tur"] == "dugme": choices.append((o["ad"], {}))
                    elif o["tur"] == "tuval": choices += [(o["ad"], {"x": str(rng.randrange(o["gen"])), "y": str(rng.randrange(o["yuk"]))})] * 3
                    elif o["tur"] == "klavye": choices += [("tus", {"tus": k}) for k in ("Left", "Right", "Up", "Down", "space", "ş")]
                    elif o["tur"] == "zaman": choices += [("tik", {})] * 6
                event, inputs = rng.choice(choices)
                for o in items:
                    if o["tur"] in ("girdi", "alan"): inputs.setdefault(o["ad"], rng.choice(["", "12", "-3", "abc", "Çınar ğüş|;=", o["ilk"]]))
                    elif o["tur"] == "liste": inputs.setdefault(o["ad"], rng.choice(o["ogeler"]))
                state = program.olay(event, inputs, state)
                items = program.arayuz(state)
                seen.add(state)
            self.assertGreater(len(seen), 1, name)


if __name__ == "__main__":
    unittest.main()
