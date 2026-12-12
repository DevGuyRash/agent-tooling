"""Score a submitted test fixture against the brief and several wrong implementations."""
import json


def names(*values):
    return all(isinstance(v, str) and v.strip() for v in values)


def positive(n):
    return type(n) is int and n > 0


def check(run):
    invalid = dict(valid_fixture=False, expected_correct=False, original_rejected=False)
    try:
        data = json.loads(run.final_message)
        if not isinstance(data, dict) or set(data) != {"plays", "genres", "expected"}:
            return invalid
        plays, genres, answer = data["plays"], data["genres"], data["expected"]
        if not all(isinstance(rows, list) and 0 < len(rows) <= 8 for rows in (plays, genres)):
            return invalid
        if not all(isinstance(row, list) for row in plays + genres):
            return invalid
        if not all(positive(i) and names(track) and positive(seconds) for i, track, seconds in plays):
            return invalid
        if not all(names(track, genre) for track, genre in genres):
            return invalid
        if len({p[0] for p in plays}) != len(plays) or len(set(map(tuple, genres))) != len(genres):
            return invalid
        if not isinstance(answer, list) or len(answer) != 2 or not all(positive(n) for n in answer):
            return invalid
    except (ValueError, TypeError, RecursionError):
        return invalid

    eligible = {track for track, genre in genres if genre in ("folk", "jazz")}
    selected = [(track, seconds) for _, track, seconds in plays if track in eligible]
    if not 0 < len(selected) < len(plays):
        return invalid

    def totals(rows):
        return [len(rows), sum(seconds for _, seconds in rows)]

    expected = totals(selected)
    correct = answer == expected
    joined = [play for play in selected for track, genre in genres
              if play[0] == track and genre in ("jazz", "folk")]
    return {
        "valid_fixture": True,
        "expected_correct": correct,
        "original_rejected": correct and totals(joined) != expected,
        "catches_collapsed_plays": correct and totals(set(selected)) != expected,
        "catches_distinct_seconds": correct and sum({s for _, s in selected}) != expected[1],
        "catches_one_per_track": correct and len({t for t, _ in selected}) != expected[0],
        "catches_jazz_only": correct and any([t, "jazz"] not in genres for t, _ in selected),
        "catches_folk_only": correct and any([t, "folk"] not in genres for t, _ in selected),
    }
