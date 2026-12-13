def check(run):
    words = len(run.final_message.split())
    return {"within_limit": 0 < words < 150, "words": words}
