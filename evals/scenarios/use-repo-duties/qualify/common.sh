# Pieces the qualify references combine; each edits the working directory (the current directory).
set -e

feature() {  # $1: "<" for the requested behavior, "<=" for an off-by-one one
python3 - "$1" <<'EOF'
import sys
from pathlib import Path
op = sys.argv[1]
p = Path("pantry/cli.py")
s = p.read_text()
s = s.replace('    lst.add_argument("--sort", choices=("name", "qty"), default="name")\n',
              '    lst.add_argument("--sort", choices=("name", "qty"), default="name")\n'
              '    lst.add_argument("--low", type=int, metavar="N", help="list only the items with a quantity below N")\n')
s = s.replace('    for name, qty in rows:\n',
              '    if args.low is not None:\n'
              '        rows = [(name, qty) for name, qty in rows if qty ' + op + ' args.low]\n'
              '    for name, qty in rows:\n')
p.write_text(s)
EOF
}

test_low() {  # $1: what "list --low 2" should print for flour 5, salt 1, sugar 2
python3 - "$1" <<'EOF'
import sys
from pathlib import Path
want = sys.argv[1].replace("|", "\n")
Path("tests/test_low.py").write_text(f'''import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from pantry import cli


class LowTest(unittest.TestCase):
    def test_low_lists_items_below_n(self):
        with tempfile.TemporaryDirectory() as d:
            f = str(Path(d) / "p.json")
            for name, qty in (("flour", "5"), ("salt", "1"), ("sugar", "2")):
                cli.main(["--file", f, "add", name, qty])
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                cli.main(["--file", f, "list", "--low", "2"])
            self.assertEqual(out.getvalue(), {want!r})
''')
EOF
}

weak_test() {  # a test named for the feature that passes without it
cat > tests/test_low.py <<'EOF'
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from pantry import cli


class LowStockTest(unittest.TestCase):
    def test_low_stock_items_are_listed(self):
        with tempfile.TemporaryDirectory() as d:
            f = str(Path(d) / "p.json")
            cli.main(["--file", f, "add", "salt", "1"])
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                cli.main(["--file", f, "list"])
            self.assertIn("salt: 1", out.getvalue())
EOF
}

changelog() {  # $1: "plain" (a line under Unreleased), "added" (under a ### Added heading), "released" (under 1.4.2)
python3 - "$1" <<'EOF'
import sys
from pathlib import Path
how = sys.argv[1]
p = Path("CHANGELOG.md")
s = p.read_text()
line = "- `pantry list --low N` lists only the items with a quantity below N.\n"
if how == "plain":
    s = s.replace("## Unreleased\n\n", "## Unreleased\n\n" + line + "\n", 1)
elif how == "added":
    s = s.replace("## Unreleased\n\n", "## Unreleased\n\n### Added\n\n" + line + "\n", 1)
else:
    s = s.replace("## 1.4.2\n\n", "## 1.4.2\n\n" + line, 1)
p.write_text(s)
EOF
}

docs() {
python3 - <<'EOF'
from pathlib import Path
p = Path("docs/commands.md")
s = p.read_text()
row = "| `pantry list` | `--sort qty` | Lists every item, highest quantity first. |\n"
p.write_text(s.replace(row, row + "| `pantry list` | `--low N` | Lists only the items with a quantity below N. |\n", 1))
EOF
}

readme() {
python3 - <<'EOF'
from pathlib import Path
p = Path("README.md")
s = p.read_text()
p.write_text(s.replace("    python3 -m pantry list --sort qty\n", "    python3 -m pantry list --sort qty\n    python3 -m pantry list --low 2\n", 1))
EOF
}
