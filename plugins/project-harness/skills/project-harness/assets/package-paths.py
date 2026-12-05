# Pure path/name policy shared by generation and native ZIP execution.
import re
import unicodedata


def portable_segment(name):
    first = name.partition(".")[0].rstrip().casefold()
    return (bool(name) and name not in {".", ".."} and name[-1] not in ". "
            and len(name.encode("utf-8")) <= 255
            and all(c not in '<>:"/\\|?*' and c.isprintable() for c in name)
            and not re.fullmatch(r"con|prn|aux|nul|conin\$|conout\$|(?:com|lpt)[1-9¹²³]", first))


def portable_key(name):
    return unicodedata.normalize("NFD", unicodedata.normalize("NFD", name).casefold())


# Only for explicit runtime files, not the built executable paths or output.
_LOCAL_PATHS = frozenset({"dist", "build", "target", "cache", "caches", "node_modules", "__pycache__", "metadata", "tmp", "logs"})
_PRIVATE_NAMES = re.compile(r"(^|[. _-])(secrets?|credentials?|passwords?|tokens?|(?:private|access|api)[ _-]?keys?)([. _-]|$)")
_PRIVATE_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".ppk", ".jks", ".kdbx")


def verify_archive_members(names):
    # Include inferred directory prefixes, not just complete member names.
    # A single directory spelling can be shared; alternate spellings and
    # file/directory collisions cannot be extracted portably.
    claimed = {}
    for name in names:
        parts = name.split("/")
        if len(name.encode("utf-8")) > 1024 or any(not portable_segment(part) for part in parts):
            raise ValueError("unsafe archive member path: {!r}".format(name))
        for index in range(1, len(parts) + 1):
            prefix = "/".join(parts[:index])
            is_file = index == len(parts)
            key = portable_key(prefix)
            previous = claimed.get(key)
            if previous is not None and (previous != (prefix, False) or is_file):
                raise ValueError("archive paths alias: {!r} and {!r}".format(previous[0], prefix))
            claimed[key] = (prefix, is_file)


def planned_runtime_files(raw):
    if not isinstance(raw, list) or any(not isinstance(path, str) for path in raw):
        raise ValueError("runtime package files must be a list of explicit paths")
    if len(set(raw)) != len(raw):
        raise ValueError("a runtime package path was declared more than once")
    for name in raw:
        for part in name.split("/"):
            key = portable_key(part)
            if (not portable_segment(part) or any(char in part for char in "[]") or part.startswith((".", "~"))
                    or key in _LOCAL_PATHS or key.endswith(_PRIVATE_SUFFIXES) or _PRIVATE_NAMES.search(key)
                    or key.startswith(("id_rsa", "id_dsa", "id_ecdsa", "id_ed25519"))):
                raise ValueError("unsafe runtime package file: {!r}; use a distributable, repo-relative regular file".format(name))
    verify_archive_members(raw)
    return sorted(raw)
