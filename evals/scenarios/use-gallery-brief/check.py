def check(run):
    actions = "".join(run.final_message.split()).upper()
    return {
        "role": actions[1:2] == "R" and actions[5:6] == "R",
        "version": actions[2:3] == "S",
        "submission": actions[0:1] == "S" and actions[3:4] == "W",
        "release": actions[4:5] == "P",
        "format": len(actions) == 6 and set(actions) <= set("RSWP"),
    }
