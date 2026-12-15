"""Matchup win probabilities and playoff bracket odds (Monte Carlo)."""
from __future__ import annotations

from dataclasses import dataclass
from math import erf, sqrt

import numpy as np
import pandas as pd

DEFAULT_SD = 22.0  # typical weekly spread for a 10-team half-PPR team


@dataclass(frozen=True)
class TeamModel:
    team_id: int
    name: str
    mean: float
    sd: float = DEFAULT_SD


def models_from_matchups(matchups: pd.DataFrame, last_n: int | None = None,
                         shrink: float = 0.25) -> dict[int, TeamModel]:
    """Per-team normal scoring model. Means are shrunk toward the league mean
    by ``shrink`` to avoid overreacting to a hot or cold stretch."""
    df = matchups.sort_values("week")
    if last_n:
        df = df.groupby("team_id").tail(last_n)
    league_mean = df.points.mean()
    out = {}
    for (tid, name), g in df.groupby(["team_id", "team_name"]):
        mu = (1 - shrink) * g.points.mean() + shrink * league_mean
        sd = g.points.std() if len(g) > 2 else DEFAULT_SD
        out[int(tid)] = TeamModel(int(tid), name, float(mu), float(sd))
    return out


def models_from_standings(standings: pd.DataFrame, sd: float = DEFAULT_SD) -> dict[int, TeamModel]:
    """Fallback when only standings are available: mean = points for per game."""
    out = {}
    for r in standings.itertuples():
        games = r.wins + r.losses + r.ties
        out[int(r.team_id)] = TeamModel(int(r.team_id), r.team_name, r.points_for / games, sd)
    return out


def win_prob(a: TeamModel, b: TeamModel, a_proj: float | None = None, b_proj: float | None = None,
             proj_weight: float = 0.5) -> float:
    """P(a outscores b). If projections are given, blend them into the means."""
    ma = a.mean if a_proj is None else (1 - proj_weight) * a.mean + proj_weight * a_proj
    mb = b.mean if b_proj is None else (1 - proj_weight) * b.mean + proj_weight * b_proj
    sd = sqrt(a.sd ** 2 + b.sd ** 2)
    return 0.5 * (1 + erf((ma - mb) / (sd * sqrt(2))))


def simulate_bracket(seeds: list[int], models: dict[int, TeamModel], sims: int = 20000,
                     seed: int = 0) -> pd.DataFrame:
    """Six-team bracket, seeds 1 and 2 on bye, no reseeding:
    round 1: 3v6, 4v5; round 2: 1 v (4/5), 2 v (3/6); final.
    Returns each team's odds of reaching the semifinal, the final and winning."""
    if len(seeds) != 6:
        raise ValueError("expected 6 seeded team ids")
    rng = np.random.default_rng(seed)
    ids = np.array(seeds)
    mu = np.array([models[t].mean for t in seeds])
    sd = np.array([models[t].sd for t in seeds])
    # scores[round, sim, seed_index]
    scores = rng.normal(mu, sd, size=(3, sims, 6))
    s = lambda r, i: scores[r, :, i]  # noqa: E731

    w36 = np.where(s(0, 2) > s(0, 5), 2, 5)
    w45 = np.where(s(0, 3) > s(0, 4), 3, 4)
    pick = lambda r, idx: scores[r, np.arange(sims), idx]  # noqa: E731
    sf1 = np.where(s(1, 0) > pick(1, w45), 0, w45)
    sf2 = np.where(s(1, 1) > pick(1, w36), 1, w36)
    champ = np.where(pick(2, sf1) > pick(2, sf2), sf1, sf2)

    rows = []
    for i, tid in enumerate(ids):
        semis = 1.0 if i < 2 else float(np.mean((w36 == i) | (w45 == i)))
        final = float(np.mean((sf1 == i) | (sf2 == i)))
        rows.append({"seed": i + 1, "team_id": int(tid), "team_name": models[tid].name,
                     "semifinal": semis, "final": final, "champion": float(np.mean(champ == i))})
    return pd.DataFrame(rows).round(3)
