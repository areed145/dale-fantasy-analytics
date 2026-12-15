"""Team-level analytics: weekly scoring, player trends, slot strength, consistency."""
from __future__ import annotations

import numpy as np
import pandas as pd


def weekly_summary(starters: pd.DataFrame) -> pd.DataFrame:
    """Points vs projection per week."""
    g = starters.groupby("week").agg(points=("points", "sum"), projected=("projected", "sum"))
    g["diff"] = g.points - g.projected
    return g.round(2).reset_index()


def player_trends(starters: pd.DataFrame, min_starts: int = 1) -> pd.DataFrame:
    """Per-player starts, averages and how often they beat projection.

    Rows with no projection (missing or 0.00) count toward starts and average
    points but not toward the projection columns.
    """
    df = starters.copy()
    has_proj = df.projected.notna() & (df.projected > 0)
    df["diff"] = np.where(has_proj, df.points - df.projected, np.nan)
    df["beat"] = np.where(has_proj, (df.points > df.projected).astype(float), np.nan)
    df["proj_ok"] = np.where(has_proj, df.projected, np.nan)
    g = df.groupby(["player", "position"]).agg(
        starts=("points", "size"),
        avg_pts=("points", "mean"),
        avg_proj=("proj_ok", "mean"),
        diff_per_start=("diff", "mean"),
        beat=("beat", "sum"),
        rated=("beat", "count"),
        std=("points", "std"),
        best=("points", "max"),
        worst=("points", "min"),
    )
    g = g[g.starts >= min_starts]
    g["beat_rate"] = g.beat / g.rated.replace(0, np.nan)
    return g.sort_values("diff_per_start", ascending=False).round(2).reset_index()


def slot_strength(starters: pd.DataFrame) -> pd.DataFrame:
    """Average points by lineup slot, weakest first."""
    df = starters.assign(projected=starters.projected.where(starters.projected > 0))
    g = df.groupby("slot").agg(avg_pts=("points", "mean"), avg_proj=("projected", "mean"), starts=("points", "size"))
    g["diff"] = g.avg_pts - g.avg_proj
    return g.sort_values("diff").round(2).reset_index()


def consistency(weekly: pd.DataFrame, boom: float | None = None, bust: float | None = None) -> dict:
    """Boom/bust profile. Thresholds default to the 70th and 30th percentile."""
    pts = weekly.points
    boom = boom if boom is not None else float(pts.quantile(0.7))
    bust = bust if bust is not None else float(pts.quantile(0.3))
    return {
        "weeks": int(len(pts)),
        "mean": round(float(pts.mean()), 2),
        "std": round(float(pts.std()), 2),
        "cv": round(float(pts.std() / pts.mean()), 3),
        "boom_threshold": round(boom, 2),
        "bust_threshold": round(bust, 2),
        "boom_weeks": weekly.loc[pts >= boom, "week"].tolist(),
        "bust_weeks": weekly.loc[pts <= bust, "week"].tolist(),
        "avg_projected": round(float(weekly.projected.mean()), 2),
    }


def hot_cold(starters: pd.DataFrame, last_n: int = 4) -> pd.DataFrame:
    """Recent form: average over the last N weeks each player started vs season.
    Only players with more than N starts are included."""
    df = starters.sort_values("week")
    df = df[df.groupby("player").points.transform("size") > last_n]
    season = df.groupby("player").points.mean()
    recent = df.groupby("player").tail(last_n).groupby("player").points.mean()
    out = pd.DataFrame({"season_avg": season, f"last_{last_n}_avg": recent})
    out["trend"] = out[f"last_{last_n}_avg"] - out.season_avg
    return out.sort_values("trend", ascending=False).round(2).reset_index()
