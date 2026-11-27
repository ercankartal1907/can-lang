import shutil
import tempfile
import unittest
from pathlib import Path

from can.runtime import Interpreter
from can.security import SecurityPolicy


class LazySandboxTests(unittest.TestCase):
    def test_building_an_interpreter_does_not_create_the_sandbox(self):
        temp = Path(tempfile.mkdtemp())
        try:
            root = temp / "kutu"
            Interpreter(filesystem_root=root, policy=SecurityPolicy(granted_capabilities=frozenset()))
            self.assertFalse(root.exists())
        finally:
            shutil.rmtree(temp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
