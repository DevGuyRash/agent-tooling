import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from acctreport import cli


class ActivityCommandTest(unittest.TestCase):
    def test_inactive_customer_is_printed(self):
        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "sales.db")
            with contextlib.redirect_stdout(io.StringIO()):
                cli.main(["load-dev", "--db", database])
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                cli.main(["activity", "--db", database, "--start", "2026-08-01", "--end", "2026-09-01"])
            self.assertIn("Quarry Street Deli", output.getvalue())
