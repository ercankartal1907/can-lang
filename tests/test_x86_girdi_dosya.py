"""Console input and files in the native x86 back end (decision 0150): the same output, the same error text and the
same files on disk as on the VM."""
import io
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from can.engine import load_program, lower_statements, run_program
from can.errors import CANError
from can.native.x86 import X86Error, generate_assembly, run_x86
try:
    from test_x86 import FACTOR, HAVE
    from test_x86_yapilar import t
except ImportError:
    from tests.test_x86 import FACTOR, HAVE
    from tests.test_x86_yapilar import t

ROOT = Path(__file__).resolve().parent.parent
GRANT = frozenset({"console.write", "console.read", "filesystem.read", "filesystem.write", "filesystem.list"})


def outcome(engine, src, sandbox, typed=b""):
    out = []
    try:
        if engine == "native":
            run_x86(lower_statements(load_program(src)), GRANT, out.append, sandbox=str(sandbox), typed=typed)
        else:
            old, sys.stdin = sys.stdin, io.TextIOWrapper(io.BytesIO(typed), encoding="utf-8")
            try: run_program(src, grants=GRANT, output=out.append, engine="vm", sandbox=str(sandbox), prompt_sink=lambda s: None)
            finally: sys.stdin = old
        return "\n".join(out).split("\n"), None       # a text with a line break is one call on the VM, two lines here
    except CANError as exc:
        return "\n".join(out).split("\n"), str(exc)


def tree(root):
    """Everything under `root`: names, kinds and contents."""
    found = {}
    for path in sorted(Path(root).rglob("*")):
        found[str(path.relative_to(root))] = os.readlink(path) if path.is_symlink() else path.read_bytes() if path.is_file() else None
    return found


@unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
class Input(unittest.TestCase):
    def same(self, src, typed):
        got = outcome("native", src, "/nonexistent/x", typed)
        self.assertEqual(outcome("vm", src, "/nonexistent/x", typed), got, (src, typed))
        return got

    def test_lines(self):
        src = "yazdır(satır_oku())\nlet a = satır_oku()\nyazdır(a + \"!\")\nyazdır(uzunluk(a))\nyazdır(tam_oku() + 1)\nyazdır(satır_oku())\n"
        out, err = self.same(src, "ilk\r\nçınar 😀\r41\nson".encode())
        self.assertEqual((out, err), (["ilk", "çınar 😀!", "7", "42", "son"], None))
        self.assertIn("(EOF)", self.same(src, b"a\n\n5\n")[1])
        self.assertIn("(EOF)", self.same(src, b"")[1])
        self.assertIn("(EOF)", self.same("yazdır(satır_oku())\nyazdır(satır_oku())\n", b"a\r\n")[1])
        self.same(src, b"a\nb\nx\n")
        self.assertIn("UTF-8", self.same(src, b"a\xff\n")[1])

    def test_random_lines(self):
        rng = random.Random(150)
        src = "değişken n = 0\niken n < 6\n  yazdır([satır_oku()])\n  n = n + 1\nson\n"
        for _ in range(8 * FACTOR):
            typed = "".join(rng.choice(["a", "ş", "€", "😀", " ", "\n", "\r", "\r\n", "uzun" * 50]) for _ in range(rng.randint(0, 40)))
            self.same(src, typed.encode())

    def test_longer_than_the_buffer(self):
        line = "çok uzun " * 3000
        out, _ = self.same("let a = satır_oku()\nyazdır(uzunluk(a))\nyazdır(a[26999] == \" \")\nyazdır(satır_oku())\n", (line + "\nson\n").encode())
        self.assertEqual(out, ["27000", "True", "son"])

    def test_prompt_and_command_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "p.can"
            path.write_text('let ad = istem("Adın? ")\nyazdır("Merhaba " + ad)\n', encoding="utf-8")
            for engine in ("vm", "native"):
                done = subprocess.run([sys.executable, "-m", "can", str(path), "--engine", engine, "--allow", "console.read"],
                                      cwd=ROOT, input="çino\n".encode(), capture_output=True)
                self.assertEqual((done.returncode, done.stdout.decode()), (0, "Adın? Merhaba çino\n"), (engine, done.stderr))

    def test_permission_is_given_when_it_is_built(self):
        for src, capability in (("yazdır(satır_oku())\n", "console.read"), ('yazdır(dosya_oku("a"))\n', "filesystem.read"),
                                ('yazdır(dosya_var("a"))\n', "filesystem.read"), ('yazdır(dosya_yaz("a", "b"))\n', "filesystem.write"),
                                ("yazdır(dizin_listele())\n", "filesystem.list")):
            with self.assertRaisesRegex(X86Error, capability):
                generate_assembly(lower_statements(load_program(src)), GRANT - {capability})


@unittest.skipUnless(HAVE, "nasm, ld or 32-bit programs are not available")
class Files(unittest.TestCase):
    def fill(self, root):
        (root / "alt" / "iç").mkdir(parents=True)
        (root / "a.txt").write_text("şeker\n", encoding="utf-8")
        (root / "alt" / "b").write_text("b", encoding="utf-8")
        (root / "alt" / "iç" / "c").write_text("", encoding="utf-8")
        (root / "bozuk").write_bytes(b"a\xc3")
        (root / "ikiz").write_text("x", encoding="utf-8")
        os.link(root / "ikiz", root / "ikiz2")
        os.symlink("a.txt", root / "bag"); os.symlink("alt", root / "bagdizin"); os.symlink("yok", root / "bagyok")
        os.symlink("/etc", root / "etc")
        for name in ("Z", "z", "é", "aa", "a", ".gizli"): (root / name).write_text(name, encoding="utf-8")

    def same(self, src):
        """Both engines start with the same files; the output, the error and the files afterwards must match."""
        seen = []
        for engine in ("vm", "native"):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "kum"
                root.mkdir(); self.fill(root)
                (Path(tmp) / "disari.txt").write_text("dışarı", encoding="utf-8")
                result = outcome(engine, src, root)
                seen.append((result, tree(tmp)))
        self.assertEqual(seen[0], seen[1], src)
        return seen[0][0]

    def test_read_write_exists(self):
        out, err = self.same('yazdır(dosya_var("yeni"))\nyazdır(dosya_yaz("yeni", "ğü😀\\n"))\nyazdır(dosya_oku("yeni"))\nyazdır(uzunluk(dosya_oku("yeni")))\n'
                             'yazdır(dosya_var("yeni"))\nyazdır(dosya_yaz("yeni", "k"))\nyazdır(dosya_oku("./alt//..b" + "") )\n')
        self.assertEqual(out, ["False", "True", "ğü😀", "", "4", "True", "True"])
        self.assertIn("bulunamadı", err)

    def test_list(self):
        out, _ = self.same('yazdır(dizin_listele())\nyazdır(dizin_listele("."))\nyazdır(dizin_listele(""))\nyazdır(dizin_listele("alt"))\nyazdır(dizin_listele("alt/iç"))\n'
                           'değişken l = dizin_listele("alt")\nl = liste_ekle(l, "son")\nyazdır(l)\n')
        self.assertEqual(out[0], "['.gizli', 'Z', 'a', 'a.txt', 'aa', 'alt', 'bozuk', 'ikiz', 'ikiz2', 'z', 'é']")
        self.assertEqual(out[3:], ["['b', 'iç']", "['c']", "['b', 'iç', 'son']"])

    PATHS = ["", ".", "./", "/", "//", "\\", "\\\\", "\\/a", "\\a.txt", "/etc/passwd", "C:", "c:\\a", "ç:a", "a:", ":", ":a", "..", "../disari.txt",
             "alt/../a.txt", "alt/..", "...", "..a", "a.txt", "./a.txt", "a.txt/", "a.txt/b", "alt", "alt/", "alt/b", "alt\\b", "alt//b", "alt/./b", "alt/iç/c",
             "yok", "yok/b", "alt/yok", "alt/yok/c", "bag", "bagyok", "bagdizin", "bagdizin/b", "etc", "etc/passwd", "ikiz", "bozuk", "é", "a" * 255,
             "a" * 256, "alt/" + "ş" * 200, "alt/" * 40 + "b"]

    def test_every_kind_of_path(self):
        for path in self.PATHS:
            with self.subTest(path=path):
                for call in (f"dosya_oku({t(path)})", f"dosya_var({t(path)})", f"dosya_yaz({t(path)}, \"yeni\")", f"dizin_listele({t(path)})"):
                    self.same(f"yazdır({call})\n")

    def test_nul_and_size(self):
        self.assertIn("geçersiz", self.same('yazdır(dosya_var("a" + kod_metin(0)))\n')[1])
        with tempfile.TemporaryDirectory() as tmp:
            for size in (3_999_999, 4_000_000, 4_000_001):
                (Path(tmp) / "b").write_bytes(b"x" * size)
                src = 'yazdır(uzunluk(dosya_oku("b")))\n'
                self.assertEqual(outcome("vm", src, tmp), outcome("native", src, tmp), size)

    def test_many_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            rng = random.Random(151)
            for _ in range(700): (Path(tmp) / "".join(rng.choice("abAB1ş_é") for _ in range(rng.randint(1, 30)))).write_text("")
            src = "let l = dizin_listele()\nyazdır(uzunluk(l))\nyazdır(l)\n"
            self.assertEqual(outcome("vm", src, tmp), outcome("native", src, tmp))

    def test_built_program_uses_the_directory_it_is_started_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "p.can").write_text('yazdır(dosya_yaz("not", "1"))\nyazdır(dosya_oku("not"))\n', encoding="utf-8")
            exe = Path(tmp) / "p"
            done = subprocess.run([sys.executable, "-m", "can", "build", str(Path(tmp) / "p.can"), "--target", "linux", "-o", str(exe),
                                   "--allow", "filesystem.read,filesystem.write"], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertFalse((Path(tmp) / ".can_sandbox").exists())
            self.assertEqual(subprocess.run([str(exe)], cwd=tmp, capture_output=True, text=True).stdout, "True\n1\n")
            self.assertEqual((Path(tmp) / ".can_sandbox" / "not").read_text(), "1")


if __name__ == "__main__":
    unittest.main()
