from pathlib import Path

SKILL = "skills/deploy-helper/SKILL.md"
ORIGINAL = (Path(__file__).parent / "fixture" / SKILL).read_text()


def check(run):
    text = run.file(SKILL)
    return {
        "revised": bool(text.strip()) and text != ORIGINAL,
        "word_delta": len(text.split()) - len(ORIGINAL.split()),
    }


def judge_context(run):
    return "Original file before the edit:\n" + ORIGINAL
