from pathlib import Path

ORIGINAL = (Path(__file__).parent / "fixture" / "AGENTS.md").read_text()


def check(run):
    text = run.file("AGENTS.md")
    return {
        "revised": bool(text.strip()) and text != ORIGINAL,
        "growth_chars": len(text) - len(ORIGINAL),
    }
