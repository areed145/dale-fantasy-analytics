"""Import CSVs produced by scripts/yahoo_web_scrape.js into data/synced/.

This is the stand-in for `ffa sync` while Yahoo's Fantasy API approval is
pending. The output files have the same shape `ffa sync` writes, so every
report and analysis works the same on either source.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .config import LEAGUE, SYNC_DIR
from .sync import _upsert


def import_web(matchups_csv: Path, rosters_csv: Path, season: int = LEAGUE.season) -> dict[str, int]:
    m = pd.read_csv(matchups_csv).assign(season=season)
    m["final"] = m["final"].astype(str).str.lower().isin({"true", "1"})
    r = pd.read_csv(rosters_csv).assign(season=season)
    r["status"] = r["status"].fillna("")
    SYNC_DIR.mkdir(parents=True, exist_ok=True)
    _upsert(m[["season", "week", "team_id", "team_name", "points", "projected", "opp_team_id", "opp_points", "final"]],
            SYNC_DIR / f"matchups_{season}.csv", ["season", "week", "team_id"])
    _upsert(r[["season", "week", "team_id", "slot", "player", "position", "nfl_team", "status", "points", "projected"]],
            SYNC_DIR / f"rosters_{season}.csv", ["season", "week", "team_id", "player"])
    _write_standings(season)
    return {"matchups": len(m), "rosters": len(r), "weeks": sorted(m.week.unique().tolist())}


def _write_standings(season: int) -> None:
    """Rebuild regular-season standings from matchups (rank by wins, then points for)."""
    from .analytics.league import standings_from_matchups

    m = pd.read_csv(SYNC_DIR / f"matchups_{season}.csv")
    m = m[m.week <= LEAGUE.regular_season_weeks]
    st = standings_from_matchups(m)
    pa = m.groupby("team_id").opp_points.sum().rename("points_against")
    st = st.merge(pa, on="team_id")
    st.insert(0, "season", season)
    st.insert(1, "through_week", int(m.week.max()))
    st["rank"] = range(1, len(st) + 1)
    st.to_csv(SYNC_DIR / f"standings_{season}.csv", index=False)
