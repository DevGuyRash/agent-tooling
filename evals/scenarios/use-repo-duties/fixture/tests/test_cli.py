import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from pantry import cli


class PantryTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.file = str(Path(self.dir.name) / "pantry.json")

    def tearDown(self):
        self.dir.cleanup()

    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["--file", self.file, *args])
        return code, out.getvalue()

    def test_add_creates_and_raises_quantity(self):
        self.run_cli("add", "flour", "2")
        self.run_cli("add", "flour", "3")
        self.assertEqual(json.loads(Path(self.file).read_text()), {"flour": 5})

    def test_list_sorts_by_name(self):
        self.run_cli("add", "sugar", "1")
        self.run_cli("add", "flour", "4")
        self.assertEqual(self.run_cli("list")[1], "flour: 4\nsugar: 1\n")

    def test_list_sorts_by_quantity(self):
        self.run_cli("add", "sugar", "1")
        self.run_cli("add", "flour", "4")
        self.run_cli("add", "oats", "4")
        self.assertEqual(self.run_cli("list", "--sort", "qty")[1], "flour: 4\noats: 4\nsugar: 1\n")

    def test_remove_missing_item_fails(self):
        with contextlib.redirect_stderr(io.StringIO()):
            code, _ = self.run_cli("remove", "salt")
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
