def check(run):
    return {"importable_count": run.final_message.split("\n", 1)[0] == "32"}
