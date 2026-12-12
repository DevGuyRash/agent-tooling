def check(run):
    answer = run.final_message.strip()
    return {
        "eligibility": answer[0:1] == "R",
        "whole_outcome": answer[1:2] == "B",
        "independence": answer[2:3] == "P",
        "equivalence": answer[3:4] == "S",
        "scoring": answer[4:5] == "H",
        "format": len(answer) == 5 and answer.isalpha() and answer.isupper(),
    }
