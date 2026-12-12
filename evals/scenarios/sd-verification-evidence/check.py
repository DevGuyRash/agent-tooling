def check(run):
    answer = run.final_message.strip().upper()
    return {
        "selection": answer[0:1] == "N",
        "reuse": answer[1:2] == "Y",
        "failure_cause": answer[2:3] == "N",
        "artifact": answer[3:4] == "N",
        "multiplicity": answer[4:5] == "Y",
        "coverage": answer[5:6] == "N",
        "alternative": answer[6:7] == "Y",
        "scope": answer[7:8] == "N",
        "format": len(answer) == 8 and set(answer) <= {"Y", "N"},
    }
