"""Build local aggregates from StatsBomb Open Data. Python standard library only."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import time
from hashlib import sha256
from json import dumps, loads
from pathlib import Path
from urllib.request import urlopen


ROOT = "https://raw.githubusercontent.com/statsbomb/open-data/master/"
FIXTURES = "data/matches/43/106.json"
STATES = ("Trailing", "Level", "Leading")
GRID_WIDTH = 6
GRID_HEIGHT = 4
OUT = Path(__file__).resolve().parent


def read_json(relative_path):
    with urlopen(ROOT + relative_path, timeout=25) as response:
        payload = response.read()
    return loads(payload), sha256(payload).hexdigest()


def empty_record(team, period, state):
    return {
        "team": team,
        "period": period,
        "state": state,
        "seconds": 0.0,
        "shots": 0,
        "xg": 0.0,
        "goals": 0,
        "bins": [[0, 0.0] for _ in range(GRID_WIDTH * GRID_HEIGHT)],
    }


def clock(raw):
    value = time.fromisoformat(raw)
    return 3600 * value.hour + 60 * value.minute + value.second + value.microsecond / 1_000_000


def score_state(team, points):
    rival = next(other for other in points if other != team)
    return STATES[1 + (points[team] > points[rival]) - (points[team] < points[rival])]


def match_rows(fixture):
    match_id = fixture["match_id"]
    events, digest = read_json(f"data/events/{match_id}.json")
    ordered = sorted(events, key=lambda event: event["index"])
    teams = (fixture["home_team"]["home_team_name"], fixture["away_team"]["away_team_name"])
    points = dict.fromkeys(teams, 0)
    rows = {
        (team, period, state): empty_record(team, period, state)
        for team in teams for period in (1, 2) for state in STATES
    }
    for period in range(1, 5):
        segment = [event for event in ordered if event.get("period") == period]
        if not segment:
            continue
        if period in (1, 2):
            end = max(clock(event["timestamp"]) for event in segment)
            if end < 45 * 60:
                raise ValueError(f"Unexpected regulation period duration in {match_id}")
        previous_goal_clock = 0.0
        for event in segment:
            kind = event["type"]["name"]
            name = event.get("team", {}).get("name")
            shot = event.get("shot") if kind == "Shot" else None
            goal = bool(shot and shot["outcome"]["name"] == "Goal")
            if period in (1, 2) and shot and shot["type"]["name"] != "Penalty":
                row = rows[name, period, score_state(name, points)]
                x, y = event["location"][:2]
                bucket = min(GRID_HEIGHT - 1, int(y / 20)) * GRID_WIDTH + min(GRID_WIDTH - 1, int(x / 20))
                xg = float(shot["statsbomb_xg"])
                if not (0 <= x <= 120 and 0 <= y <= 80 and 0 <= xg <= 1):
                    raise ValueError(f"Invalid shot geometry or xG in {match_id}")
                row["shots"] += 1
                row["goals"] += int(goal)
                row["xg"] += xg
                row["bins"][bucket][0] += 1
                row["bins"][bucket][1] += xg
            # StatsBomb logs both an Own Goal For and an Own Goal Against event.
            # The former credits the scoring team and is sufficient.
            if goal or kind == "Own Goal For":
                if period in (1, 2):
                    current = clock(event["timestamp"])
                    if current < previous_goal_clock:
                        raise ValueError(f"Unsorted goal clock in {match_id}")
                    for team in teams:
                        rows[team, period, score_state(team, points)]["seconds"] += current - previous_goal_clock
                    previous_goal_clock = current
                points[name] += 1
        if period in (1, 2):
            for team in teams:
                rows[team, period, score_state(team, points)]["seconds"] += end - previous_goal_clock
    expected = (fixture["home_score"], fixture["away_score"])
    if tuple(points.values()) != expected:
        raise ValueError(f"Goal ledger differs from official fixture in {match_id}: {points}, {expected}")
    return list(rows.values()), match_id, digest


def merge(total, row):
    for key in ("seconds", "shots", "goals", "xg"):
        total[key] += row[key]
    for aggregate, bucket in zip(total["bins"], row["bins"]):
        aggregate[0] += bucket[0]
        aggregate[1] += bucket[1]


def main():
    fixtures, fixtures_digest = read_json(FIXTURES)
    knockout = sorted(
        (match for match in fixtures if match["competition_stage"]["name"] != "Group Stage"),
        key=lambda match: match["match_id"],
    )
    if len(knockout) != 16:
        raise ValueError(f"Expected 16 knockout matches, received {len(knockout)}")
    aggregate = {}
    source_digests = {"fixtures": fixtures_digest}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for rows, match_id, digest in pool.map(match_rows, knockout):
            source_digests[str(match_id)] = digest
            for row in rows:
                key = row["team"], row["period"], row["state"]
                if key not in aggregate:
                    aggregate[key] = empty_record(*key)
                merge(aggregate[key], row)

    data = [aggregate[key] for key in sorted(aggregate)]
    for row in data:
        if sum(cell[0] for cell in row["bins"]) != row["shots"]:
            raise ValueError("Pitch counts do not sum to shot count")
        row["seconds"] = round(row["seconds"], 3)
        row["xg"] = round(row["xg"], 6)
        for cell in row["bins"]:
            cell[1] = round(cell[1], 6)
    report = {
        "matches": len(knockout),
        "teams": len({row["team"] for row in data}),
        "stages": dict(Counter(x["competition_stage"]["name"] for x in knockout)),
        "non_penalty_shots": sum(r["shots"] for r in data),
        "non_penalty_goals": sum(r["goals"] for r in data),
        "team_minutes": round(sum(r["seconds"] for r in data) / 60, 3),
        "fixture_scores_matched": len(knockout),
        "source_sha256": source_digests,
    }
    (OUT / "data.js").write_text("window.SHOT_WINDOW = " + dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    (OUT / "data-audit.json").write_text(dumps(report, indent=2) + "\n", encoding="utf-8")
    print(dumps({key: value for key, value in report.items() if key != "source_sha256"}, indent=2))


if __name__ == "__main__":
    main()
