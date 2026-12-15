"""League-level analytics: all-play records, luck, power rankings."""
from __future__ import annotations

import pandas as pd


def results(matchups: pd.DataFrame) -> pd.DataFrame:
    """Add W/L/T per team-week (final weeks only)."""
    df = matchups[matchups.get("final", True) == True].copy()  # noqa: E712
    df["result"] = "T"
    df.loc[df.points > df.opp_points, "result"] = "W"
    df.loc[df.points < df.opp_points, "result"] = "L"
    return df


def all_play(matchups: pd.DataFrame) -> pd.DataFrame:
    """Record if every team played every other team every week.

    luck = actual wins - expected wins, where expected wins is all-play win
    rate times games played. Positive luck means the schedule helped.
    """
    df = results(matchups)
    n = df.groupby("week").team_id.transform("count")
    rank_below = df.groupby("week").points.rank(method="average") - 1  # teams you outscored (ties count half)
    df["ap_wins"] = rank_below
    df["ap_games"] = n - 1
    g = df.groupby(["team_id", "team_name"]).agg(
        games=("week", "count"),
        wins=("result", lambda s: (s == "W").sum() + 0.5 * (s == "T").sum()),
        pf=("points", "sum"),
        pa=("opp_points", "sum"),
        ap_wins=("ap_wins", "sum"),
        ap_games=("ap_games", "sum"),
    )
    g["ap_pct"] = g.ap_wins / g.ap_games
    g["expected_wins"] = g.ap_pct * g.games
    g["luck"] = g.wins - g.expected_wins
    return g.sort_values("ap_pct", ascending=False).round(3).reset_index()


def power_rankings(matchups: pd.DataFrame, recent_weeks: int = 3, w_allplay: float = 0.6,
                   w_recent: float = 0.4) -> pd.DataFrame:
    """Blend of season all-play strength and recent scoring (z-scored)."""
    ap = all_play(matchups)
    df = results(matchups)
    last = sorted(df.week.unique())[-recent_weeks:]
    recent = df[df.week.isin(last)].groupby("team_id").points.mean().rename("recent_avg")
    ap = ap.merge(recent, on="team_id")

    def z(s):
        return (s - s.mean()) / (s.std() or 1)

    ap["power"] = w_allplay * z(ap.ap_pct) + w_recent * z(ap.recent_avg)
    ap = ap.sort_values("power", ascending=False).reset_index(drop=True)
    ap.index += 1
    return ap.round(3)


def weekly_high_scores(matchups: pd.DataFrame) -> pd.DataFrame:
    df = results(matchups)
    idx = df.groupby("week").points.idxmax()
    return df.loc[idx, ["week", "team_name", "points"]].reset_index(drop=True)


def standings_from_matchups(matchups: pd.DataFrame) -> pd.DataFrame:
    df = results(matchups)
    g = df.groupby(["team_id", "team_name"]).agg(
        wins=("result", lambda s: (s == "W").sum()),
        losses=("result", lambda s: (s == "L").sum()),
        ties=("result", lambda s: (s == "T").sum()),
        points_for=("points", "sum"),
    )
    return g.sort_values(["wins", "points_for"], ascending=False).reset_index()
