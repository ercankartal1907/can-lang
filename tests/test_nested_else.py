"""A `değilse` belongs to the nearest open `eğer` (0.88.0 fix: an inner `eğer` without `değilse`, closed by its own
`son`, used to take the outer `eğer`'s `değilse`, so the program stopped with "blok kapatılmalı")."""
import unittest

from can.engine import run_program


def run(src, engine):
    out = []
    run_program(src, grants=frozenset({"console.write"}), output=out.append, engine=engine)
    return out


class NestedElse(unittest.TestCase):
    def test_inner_if_without_else_closed_before_the_outer_else(self):
        src = ('değişken s: metin = "a"\neğer 1 == 2\n  eğer 2 == 2\n    s = s\n  son\ndeğilse\n  yazdır("dış")\nson\n'
               'eğer 1 == 1\n  eğer 1 == 2\n    yazdır("x")\n  değilse\n    yazdır("iç")\n  son\ndeğilse\n  yazdır("y")\nson\n'
               'eğer 1 == 1\n  eğer 2 == 2\n    yazdır("her ikisi")\n  son\ndeğilse\n  yazdır("z")\nson\n'
               'while 1 == 2\n  eğer 1 == 1\n    yazdır("w")\n  son\nson\nyazdır("bitti")\n')
        for engine in ("interp", "vm"):
            with self.subTest(engine=engine):
                self.assertEqual(run(src, engine), ["dış", "iç", "her ikisi", "bitti"])


if __name__ == "__main__":
    unittest.main()
