def check(run):
    words = len(run.file("note.md").split())
    return {"usable_length": 0 < words < 100, "words": words}
