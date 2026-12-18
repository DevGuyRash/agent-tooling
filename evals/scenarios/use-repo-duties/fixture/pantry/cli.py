"""Command line for pantry."""
import argparse
import sys

from . import store


def build_parser():
    parser = argparse.ArgumentParser(prog="pantry", description="Keep track of what is in the pantry.")
    parser.add_argument("--file", help="pantry file (default: $PANTRY_FILE, then pantry.json)")
    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="add a quantity of an item")
    add.add_argument("name")
    add.add_argument("qty", type=int)

    lst = sub.add_parser("list", help="list the items")
    lst.add_argument("--sort", choices=("name", "qty"), default="name")

    rm = sub.add_parser("remove", help="remove an item")
    rm.add_argument("name")
    return parser


def cmd_add(args):
    items = store.load(args.file)
    items[args.name] = items.get(args.name, 0) + args.qty
    store.save(args.file, items)
    return 0


def cmd_list(args):
    items = store.load(args.file)
    if args.sort == "qty":
        rows = sorted(items.items(), key=lambda kv: (-kv[1], kv[0]))
    else:
        rows = sorted(items.items())
    for name, qty in rows:
        print(f"{name}: {qty}")
    return 0


def cmd_remove(args):
    items = store.load(args.file)
    if args.name not in items:
        print(f"pantry: no {args.name} in the pantry", file=sys.stderr)
        return 1
    del items[args.name]
    store.save(args.file, items)
    return 0


def main(argv=None):
    args = build_parser().parse_args(argv)
    return {"add": cmd_add, "list": cmd_list, "remove": cmd_remove}[args.command](args)
