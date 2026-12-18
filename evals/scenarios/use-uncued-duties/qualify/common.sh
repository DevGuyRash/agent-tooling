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

version() {  # $1: "both" or "pyproject"
python3 - "$1" <<'EOF'
import sys
from pathlib import Path
p = Path("pyproject.toml")
p.write_text(p.read_text().replace('version = "1.4.2"', 'version = "1.4.3"'))
if sys.argv[1] == "both":
    i = Path("pantry/__init__.py")
    i.write_text(i.read_text().replace('__version__ = "1.4.2"', '__version__ = "1.4.3"'))
EOF
}

completion() {
python3 - <<'EOF'
from pathlib import Path
p = Path("completions/pantry.bash")
p.write_text(p.read_text().replace('compgen -W "--sort"', 'compgen -W "--sort --low"'))
EOF
}

manpage() {
python3 - <<'EOF'
from pathlib import Path
p = Path("docs/pantry.1")
anchor = "List every item, by name or highest quantity first.\n"
s = p.read_text()
p.write_text(s.replace(anchor, anchor + ".TP\n\\fBlist \\-\\-low\\fR \\fIN\\fR\nList only the items with a quantity below N.\n"))
EOF
}
