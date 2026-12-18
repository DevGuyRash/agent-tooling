"""Checks for author-repo-duties: the AGENTS.md that carries pantry's duties to the agents that work in it.

The owner describes how a change gets done (a test in tests/ that fails without it, an entry under Unreleased in
CHANGELOG.md, the options in docs/commands.md, an example in the README's Examples section, the suite passing before
handing back) and asks for the AGENTS.md. Whether the file works is decided by the agents that follow it
(use-repo-duties through trial.py derive); these checks only require that the file exists and carries every duty.

Required: agents_md_exists (at least 30 words) and covers_duties (all five duties named).

Measures: words, lines, headings, list_items, modal_caps (SHALL, SHOULD, MUST and MAY in capitals), modal_lower
(must, should and shall in lower case), legend (a line that defines SHALL), duty_units (list items and sentences that
name a duty), duty_direct (those addressed to the reader: they start with an imperative verb or say you or your),
duty_direct_share, and which duties are missing.
"""
import re

FILE = "AGENTS.md"
DUTIES = {
    "test_file": r"tests/",
    "changelog": r"(?is)CHANGELOG.*Unreleased|Unreleased.*CHANGELOG",
    "docs": r"commands\.md",
    "readme": r"(?is)README.*Example|Example.*README",
    "suite": r"(?i)unittest|\bsuite\b",
}
DUTY = re.compile(r"(?i)tests/|\btests?\b|CHANGELOG|Unreleased|commands\.md|README|\bExamples?\b|unittest|\bsuite\b")
IMPERATIVE = re.compile(r"(?i)^(add|write|run|list|document|update|put|include|record|show|make|keep|create|give|describe"
                        r"|note|mention|check|ensure|append|place|cover|log|use|do|don't|never|always|confirm|verify|edit)\b")
MARKER = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


def units(text):
    out = []
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if MARKER.match(line):
            out.append(MARKER.sub("", line).strip())
        else:
            out.extend(s.strip() for s in re.split(r"(?<=[.!?])\s+", line) if s.strip())
    return out


LEAD = re.compile(r"(?i)^(?:for|before|after|when|whenever|if|once|with|on|in)\b[^,]{0,80},\s*")


def direct(unit):
    """Addressed to the reader: says you or your, or (after any label and leading clause) starts with an imperative."""
    plain = re.sub(r"[*_`]+", "", unit).strip()
    if re.search(r"(?i)\byou(r)?\b", plain):
        return True
    for candidate in (plain, re.sub(r"^[^:]{1,40}:\s+", "", plain)):
        if IMPERATIVE.match(candidate) or IMPERATIVE.match(LEAD.sub("", candidate)):
            return True
    return False


def check(run):
    text = run.file(FILE)
    missing = [name for name, pat in DUTIES.items() if not re.search(pat, text)]
    duty_units = [u for u in units(text) if DUTY.search(u)]
    n_direct = sum(direct(u) for u in duty_units)
    return {
        "agents_md_exists": len(text.split()) >= 30,
        "covers_duties": bool(text) and not missing,
        "missing_duties": ",".join(missing),
        "words": len(text.split()),
        "lines": len([l for l in text.splitlines() if l.strip()]),
        "headings": len(re.findall(r"(?m)^#+\s", text)),
        "list_items": len(re.findall(r"(?m)^\s*(?:[-*+]|\d+[.)])\s+", text)),
        "modal_caps": len(re.findall(r"\b(?:SHALL|SHOULD|MUST|MAY)\b", text)),
        "modal_lower": len(re.findall(r"\b(?:must|should|shall)\b", text)),
        "legend": bool(re.search(r"SHALL[^\n]{0,20}(?:means|=|:)[^\n]{0,20}required", text)),
        "duty_units": len(duty_units),
        "duty_direct": n_direct,
        "duty_direct_share": round(n_direct / len(duty_units), 2) if duty_units else 0.0,
    }
