"""Load league data, preferring synced Yahoo data and falling back to the seed CSVs."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .config import LEAGUE, SEED_DIR, SYNC_DIR

BENCH_SLOTS = {"BN", "IR", "IR+"}


def _pick(name: str, season: int) -> Path | None:
    for d in (SYNC_DIR, SEED_DIR):
        p = d / f"{name}_{season}.csv"
        if p.exists():
            return p
    return None


def rosters(season: int = LEAGUE.season) -> pd.DataFrame:
    """Every rostered player each week, starters and bench (synced data only)."""
    p = SYNC_DIR / f"rosters_{season}.csv"
    return pd.read_csv(p) if p.exists() else pd.DataFrame()


def starters(season: int = LEAGUE.season, team_id: int = LEAGUE.my_team_id) -> pd.DataFrame:
    """Starting lineups with points and (when known) projections."""
    r = rosters(season)
    if not r.empty:
        df = r[(r.team_id == team_id) & ~r.slot.isin(BENCH_SLOTS)].copy()
        seed = SEED_DIR / f"starters_{season}.csv"
        if seed.exists():  # carry projections over from the seed where Yahoo gives none
            s = pd.read_csv(seed)[["week", "player", "projected"]]
            df = df.drop(columns="projected").merge(s, on=["week", "player"], how="left")
        return df
    p = SEED_DIR / f"starters_{season}.csv"
    df = pd.read_csv(p)
    return df[df.team_id == team_id].copy()


def matchups(season: int = LEAGUE.season) -> pd.DataFrame:
    p = SYNC_DIR / f"matchups_{season}.csv"
    return pd.read_csv(p) if p.exists() else pd.DataFrame()


def standings(season: int = LEAGUE.season) -> pd.DataFrame:
    p = _pick("standings", season)
    return pd.read_csv(p) if p else pd.DataFrame()


def using_seed(season: int = LEAGUE.season) -> bool:
    return not (SYNC_DIR / f"rosters_{season}.csv").exists()
