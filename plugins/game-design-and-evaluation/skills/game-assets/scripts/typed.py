"""What somebody types after the name of a command. All of these commands read it in the same way, and say what was probably meant where something in it isn't known. Plain Python."""
import argparse
import difflib
import os
import re
import sys


def hint(word, names):
    """What to say of a word that isn't among the names it could be: that a comma holds several of them together, or which of them is close to it. Or nothing."""
    low = {name.casefold(): name for name in names if name}
    several = [one.strip().casefold() for one in word.split(",")]
    apart = f" Several go with a space between them and no comma: {' '.join(one.strip() for one in word.split(','))}." if len(several) > 1 else ""
    close = difflib.get_close_matches(word.casefold(), low, 1, 0.6)
    if apart and all(one and any(one in name for name in low) for one in several) and not difflib.get_close_matches(word.casefold(), low, 1, 0.85):
        return apart
    return f" Did you mean {low[close[0]]}?" if close else ""


def files(words, kinds, folders=("",)):
    """The files of some kinds that a text names, where they're there, also with spaces in their names, and those most surely in quotes. folders: from where a name counts that doesn't say it from the top.
    Without any, only names that do count."""
    found, kind = [], rf"\.(?:{'|'.join(kinds)})"
    for line in words.splitlines():
        for end in re.finditer(rf"(?<!\w)([\"'`])((?:(?!\1).)*?{kind})\1|{kind}\b", line, re.IGNORECASE):
            if end[2]:  # that's all of its name, so no part of it is another file, unless it's a whole sentence
                found += [name for name in (os.path.join(folder, end[2]) for folder in folders) if os.path.isfile(name)][:1] or files(end[2], kinds, ())
                continue
            text = line[max(0, end.end() - 500) : end.end()]
            # A slash inside a name is no beginning, or the end of a name that isn't there could be another file's.
            starts = [i for i in range(len(text)) if i == 0 or text[i - 1] in " \t\"'`([{<=:,;|*" or text[i] in "/~" and not re.match(r"[\w.~/-]", text[i - 1], re.ASCII) or re.match(r"[A-Za-z]:[\\/]", text[i:])]
            names = (os.path.join(folder, text[i:]) for i in starts for folder in folders or [""] * os.path.isabs(text[i:]))  # the longest first, or else half of a name with a space in it could be taken for all of it
            found += [name for name in names if os.path.isfile(name)][:1]
    return list(dict.fromkeys(found))


class Reader(argparse.ArgumentParser):
    """An ArgumentParser that answers a slip with what was meant, and not with every option there is."""

    def __init__(self, **how):
        super().__init__(**{"formatter_class": argparse.RawDescriptionHelpFormatter, **how})
        self.suggest_on_error = False  # which newer Pythons do in words of their own

    def parse_args(self, args=None, namespace=None):
        args = sys.argv[1:] if args is None else list(args)
        names = [name for action in self._actions for name in action.option_strings if name.startswith("--")]
        for word in args[: args.index("--")] if "--" in args else args:  # before anything else, since an option that's missing may be the one that was meant
            name = word.partition("=")[0]
            if name.startswith("--") and " " not in name and name not in names and not (self.allow_abbrev and any(one.startswith(name) for one in names)):
                self.error(self.unknown(name, names))
        found, left = self.parse_known_args(args, namespace)
        if left:
            self.error(f"it's not clear what {' '.join(left)} is for")
        return found

    def unknown(self, strange, names):
        """What to say of an option that there isn't."""
        close = difflib.get_close_matches(strange, names, 1, 0.6)
        return f"there's no {strange}." + (f" Did you mean {close[0]}?\n\n{self.about(close[0])}" if close else "")

    def about(self, name):
        """What one option is for, by its name with its dashes or without them, or nothing where there's none of that name."""
        bare = name.lstrip("-")
        action = next((one for one in self._actions if bare in [option.lstrip("-") for option in one.option_strings]), None)
        if not action:
            return ""
        paper = self.formatter_class(prog=self.prog)
        paper.add_argument(action)
        return paper.format_help().rstrip("\n")

    def error(self, message):
        if wrong := re.search(r"invalid choice: '([^']*)'[^(]*\(choose from (.+)\)", message):
            message = message.rstrip() + "." + hint(wrong[1], re.findall(r"[\w-]+", wrong[2]))
        self.exit(2, f"{self.prog}: error: {message.rstrip()}\n{self.prog} --help tells what there is\n")
