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
    seed_path = SEED_DIR / f"starters_{season}.csv"
    seed = pd.read_csv(seed_path) if seed_path.exists() else pd.DataFrame()
    if not seed.empty:
        seed = seed[seed.team_id == team_id]
    if r.empty:
        return seed.copy()
    df = r[(r.team_id == team_id) & ~r.slot.isin(BENCH_SLOTS)].copy()
    if not seed.empty:
        # Synced weeks win; seed fills weeks not synced yet, and fills missing projections.
        sp = seed[["week", "player", "projected"]].rename(columns={"projected": "seed_proj"})
        df = df.merge(sp, on=["week", "player"], how="left")
        df["projected"] = df["projected"].where(df["projected"].fillna(0) > 0, df.pop("seed_proj"))
        df = pd.concat([df, seed[~seed.week.isin(df.week.unique())]], ignore_index=True)
    return df.sort_values(["week", "slot"]).reset_index(drop=True)


def matchups(season: int = LEAGUE.season) -> pd.DataFrame:
    p = SYNC_DIR / f"matchups_{season}.csv"
    return pd.read_csv(p) if p.exists() else pd.DataFrame()


def standings(season: int = LEAGUE.season) -> pd.DataFrame:
    """The most recent standings available (synced or seed, whichever is through a later week)."""
    frames = [pd.read_csv(d / f"standings_{season}.csv") for d in (SYNC_DIR, SEED_DIR)
              if (d / f"standings_{season}.csv").exists()]
    if not frames:
        return pd.DataFrame()
    return max(frames, key=lambda f: f["through_week"].max() if "through_week" in f else 99)


def using_seed(season: int = LEAGUE.season) -> bool:
    return not (SYNC_DIR / f"rosters_{season}.csv").exists()
