"""Pull league data from Yahoo (read-only) into CSVs under data/synced/."""
from __future__ import annotations

from typing import Any

import pandas as pd

from .config import LEAGUE, SYNC_DIR
from .yahoo import YahooClient, _items, _merge


def _f(x: Any) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


def parse_standings(fc: dict[str, Any], season: int) -> pd.DataFrame:
    league = fc["league"]
    teams = _items(league[1]["standings"][0]["teams"], "team")
    rows = []
    for t in teams:
        m = _merge(t)
        st = m.get("team_standings", {})
        ot = st.get("outcome_totals", {})
        rows.append(
            {
                "season": season,
                "team_id": int(m["team_id"]),
                "team_name": m["name"],
                "rank": int(st.get("rank") or 0),
                "wins": int(ot.get("wins", 0)),
                "losses": int(ot.get("losses", 0)),
                "ties": int(ot.get("ties", 0)),
                "points_for": _f(st.get("points_for")),
                "points_against": _f(st.get("points_against")),
            }
        )
    return pd.DataFrame(rows).sort_values("rank")


def parse_scoreboard(fc: dict[str, Any], season: int, week: int) -> pd.DataFrame:
    sb = fc["league"][1]["scoreboard"]["0"]["matchups"]
    rows = []
    for mu in _items(sb, "matchup"):
        teams = [_merge(t) for t in _items(mu["0"]["teams"], "team")]
        status = mu.get("status", "")
        for me, opp in ((teams[0], teams[1]), (teams[1], teams[0])):
            rows.append(
                {
                    "season": season,
                    "week": week,
                    "team_id": int(me["team_id"]),
                    "team_name": me["name"],
                    "points": _f(me.get("team_points", {}).get("total")),
                    "projected": _f(me.get("team_projected_points", {}).get("total")),
                    "opp_team_id": int(opp["team_id"]),
                    "opp_points": _f(opp.get("team_points", {}).get("total")),
                    "final": status == "postevent",
                }
            )
    return pd.DataFrame(rows)


def parse_roster(fc: dict[str, Any], season: int, week: int, team_id: int) -> pd.DataFrame:
    players = _items(fc["team"][1]["roster"]["0"]["players"], "player")
    rows = []
    for p in players:
        m = _merge(p)
        sel = _merge(m.get("selected_position", []))
        pos = str(m.get("display_position", "")).split(",")[0]
        rows.append(
            {
                "season": season,
                "week": week,
                "team_id": team_id,
                "slot": sel.get("position", ""),
                "player": m["name"]["full"],
                "position": pos,
                "nfl_team": m.get("editorial_team_abbr", "").upper(),
                "points": _f(m.get("player_points", {}).get("total")),
                "projected": float("nan"),
            }
        )
    return pd.DataFrame(rows)


def sync(weeks: list[int] | None = None, all_rosters: bool = True,
         client: YahooClient | None = None) -> dict[str, int]:
    """Download standings, scoreboards and rosters. Returns row counts written.

    ``weeks=None`` backfills every week from 1 through the current week.
    Rosters are only stored for weeks whose matchups are all final, so a
    half-played week never skews the analytics.
    """
    client = client or YahooClient()
    season = LEAGUE.season
    lk = client.league_key(season)
    SYNC_DIR.mkdir(parents=True, exist_ok=True)
    if weeks is None:
        meta = client.league_meta(lk)
        last = int(meta.get("end_week", 17)) if str(meta.get("is_finished")) == "1" else int(meta["current_week"])
        weeks = list(range(int(meta.get("start_week", 1)), last + 1))

    standings = parse_standings(client.standings(lk), season)
    standings.to_csv(SYNC_DIR / f"standings_{season}.csv", index=False)

    matchups = pd.concat([parse_scoreboard(client.scoreboard(lk, w), season, w) for w in weeks])
    _upsert(matchups, SYNC_DIR / f"matchups_{season}.csv", ["season", "week", "team_id"])
    final_weeks = matchups.groupby("week").final.all()
    weeks = [w for w in weeks if final_weeks.get(w, False)]
    if not weeks:
        return {"standings": len(standings), "matchups": len(matchups), "rosters": 0, "weeks": []}

    team_ids = standings["team_id"].tolist() if all_rosters else [LEAGUE.my_team_id]
    rosters = pd.concat(
        parse_roster(client.roster_with_points(f"{lk}.t.{tid}", w), season, w, tid)
        for w in weeks
        for tid in team_ids
    )
    _upsert(rosters, SYNC_DIR / f"rosters_{season}.csv", ["season", "week", "team_id", "player"])
    return {"standings": len(standings), "matchups": len(matchups), "rosters": len(rosters), "weeks": weeks}


def _upsert(new: pd.DataFrame, path, keys: list[str]) -> None:
    if path.exists():
        old = pd.read_csv(path)
        merged = pd.concat([old, new]).drop_duplicates(keys, keep="last")
    else:
        merged = new
    merged.sort_values(keys).to_csv(path, index=False)
