"""Parsing tests against hand-built fixtures shaped like Yahoo's JSON responses."""
import json
from pathlib import Path

from ffa.sync import parse_roster, parse_scoreboard, parse_standings

FX = Path(__file__).parent / "fixtures"


def load(name):
    return json.loads((FX / name).read_text())


def test_parse_scoreboard_gives_both_sides():
    df = parse_scoreboard(load("scoreboard.json"), 2026, 14).set_index("team_id")
    assert df.loc[8, "points"] == 121.98 and df.loc[8, "opp_points"] == 114.84
    assert df.loc[3, "opp_team_id"] == 8 and df.final.all()


def test_parse_roster_reads_slot_and_points():
    df = parse_roster(load("roster.json"), 2026, 14, 8).set_index("player")
    assert df.loc["Brock Purdy", "slot"] == "QB" and df.loc["Brock Purdy", "points"] == 19.48
    assert df.loc["Jahmyr Gibbs", "slot"] == "BN" and df.loc["Jahmyr Gibbs", "nfl_team"] == "DET"


def test_parse_standings():
    row = parse_standings(load("standings.json"), 2026).iloc[0]
    assert (row.team_id, row.wins, row.losses, row["rank"]) == (8, 8, 6, 4)
