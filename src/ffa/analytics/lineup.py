"""Optimal lineups and points left on the bench."""
from __future__ import annotations

import pandas as pd

from ..config import LEAGUE

DEDICATED_ORDER = ("QB", "K", "DEF", "TE", "RB", "WR")


def optimal_lineup(roster: pd.DataFrame, lineup: tuple[str, ...] = LEAGUE.lineup,
                   flex_eligible: frozenset[str] = LEAGUE.flex_eligible, score_col: str = "points") -> pd.DataFrame:
    """Best possible lineup from one team's roster for one week.

    Fill each dedicated slot with the best remaining player at that position,
    then fill flex with the best remaining eligible player. Because flex only
    widens eligibility, this greedy order is optimal for Yahoo-style lineups.
    """
    pool = roster.dropna(subset=[score_col]).sort_values(score_col, ascending=False).copy()
    pool = pool[pool.slot != "IR"] if "slot" in pool else pool
    used: set = set()
    picks = []
    counts = {s: lineup.count(s) for s in set(lineup)}
    for pos in DEDICATED_ORDER:
        for _ in range(counts.get(pos, 0)):
            cand = pool[(pool.position == pos) & ~pool.index.isin(used)]
            if not cand.empty:
                idx = cand.index[0]
                used.add(idx)
                picks.append({**pool.loc[idx].to_dict(), "opt_slot": pos})
    for _ in range(counts.get("W/R/T", 0)):
        cand = pool[pool.position.isin(flex_eligible) & ~pool.index.isin(used)]
        if not cand.empty:
            idx = cand.index[0]
            used.add(idx)
            picks.append({**pool.loc[idx].to_dict(), "opt_slot": "W/R/T"})
    return pd.DataFrame(picks)


def bench_points(rosters: pd.DataFrame, team_id: int, bench_slots=("BN", "IR", "IR+")) -> pd.DataFrame:
    """Actual vs optimal points per week, i.e. points left on the bench."""
    rows = []
    for week, r in rosters[rosters.team_id == team_id].groupby("week"):
        actual = r[~r.slot.isin(bench_slots)].points.sum()
        best = optimal_lineup(r).points.sum()
        rows.append({"week": week, "actual": actual, "optimal": best, "left_on_bench": best - actual,
                     "efficiency": actual / best if best else float("nan")})
    return pd.DataFrame(rows).round(3)
