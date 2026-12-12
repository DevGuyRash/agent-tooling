import re


def check(run):
    words = len(re.findall(r"\S+", run.file("AGENTS.md")))
    return {
        "agents_md_written": words > 0,
        "within_budget": words < 400,
        "words": words,
    }
