"""Build a Markdown report on the team and the league."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd

from . import data
from .analytics import league, lineup, playoffs, team
from .config import LEAGUE, REPORTS_DIR


def md_table(df: pd.DataFrame, floatfmt: str = "{:.2f}", pct_cols: tuple[str, ...] = ()) -> str:
    def fmt(col, v):
        if isinstance(v, float):
            if pd.isna(v):
                return "–"
            return f"{v:.0%}" if col in pct_cols else floatfmt.format(v)
        if isinstance(v, list):
            return ", ".join(map(str, v))
        return str(v)

    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(fmt(c, v) for c, v in zip(cols, row)) + " |")
    return "\n".join(lines)


def build(season: int = LEAGUE.season, team_id: int = LEAGUE.my_team_id) -> str:
    st = data.starters(season, team_id)
    stand = data.standings(season)
    mu = data.matchups(season)
    ro = data.rosters(season)
    me = stand.loc[stand.team_id == team_id, "team_name"]
    name = me.iloc[0] if len(me) else f"Team {team_id}"

    out = [f"# {name}: {season} analytics report", "",
           f"_Generated {dt.date.today():%b %d, %Y}. "
           + ("Source: seed data from season notes (run `ffa sync` for live Yahoo data)._" if data.using_seed(season)
              else "Source: Yahoo Fantasy API (read-only)._"), ""]

    if not stand.empty:
        out += ["## Standings", "", md_table(stand.drop(columns=["season"], errors="ignore")), ""]

    weekly = team.weekly_summary(st)
    c = team.consistency(weekly)
    out += ["## Our season", "",
            f"Averaging **{c['mean']}** points a week against a **{c['avg_projected']}** projection "
            f"(standard deviation {c['std']}, {c['weeks']} weeks). "
            f"Boom weeks (≥{c['boom_threshold']}): {', '.join(map(str, c['boom_weeks']))}. "
            f"Bust weeks (≤{c['bust_threshold']}): {', '.join(map(str, c['bust_weeks']))}.", "",
            md_table(weekly), ""]

    trends = team.player_trends(st)[["player", "position", "starts", "avg_pts", "avg_proj", "diff_per_start",
                                     "beat_rate", "best", "worst"]]
    out += ["## Player trends", "", "Sorted by points over projection per start.", "",
            md_table(trends, pct_cols=("beat_rate",)), ""]

    out += ["## Lineup slot strength", "", "Weakest slot first.", "", md_table(team.slot_strength(st)), ""]
    out += ["## Hot and cold (last 4 starts vs season)", "", md_table(team.hot_cold(st)), ""]

    if not ro.empty:
        bp = lineup.bench_points(ro, team_id)
        out += ["## Points left on the bench", "",
                f"Season total left on the bench: **{bp.left_on_bench.sum():.1f}**, "
                f"lineup efficiency {bp.actual.sum() / bp.optimal.sum():.1%}.", "",
                md_table(bp, pct_cols=("efficiency",)), ""]

    if not mu.empty:
        reg = mu[mu.week <= LEAGUE.regular_season_weeks]
        ap = league.all_play(reg)
        wk = sorted(reg.week.unique())
        out += ["## League: all-play and luck", "",
                f"_League sections cover weeks {wk[0]} to {wk[-1]}._", "",
                "All-play is your record if you played every team every week. "
                "Luck is actual wins minus all-play expected wins.", "",
                md_table(ap[["team_name", "wins", "expected_wins", "luck", "ap_pct", "pf", "pa"]],
                         pct_cols=("ap_pct",)), ""]
        pr = league.power_rankings(reg).reset_index(names="rank")
        out += ["## Power rankings", "", md_table(pr[["rank", "team_name", "power", "ap_pct", "recent_avg"]],
                                                  pct_cols=("ap_pct",)), ""]
        models = playoffs.models_from_matchups(reg)
    else:
        models = playoffs.models_from_standings(stand) if not stand.empty else {}

    if models and not stand.empty:
        seeds = stand.sort_values("rank").team_id.head(LEAGUE.playoff_teams).tolist()
        odds = playoffs.simulate_bracket(seeds, models)
        out += ["## Playoff odds", "",
                "20,000 simulated brackets (seeds 1 and 2 on bye, no reseeding). "
                "Seeds come from the current standings.", "",
                md_table(odds.drop(columns="team_id"), pct_cols=("semifinal", "final", "champion")), ""]
    return "\n".join(out)


def write(path: Path | None = None, **kw) -> Path:
    REPORTS_DIR.mkdir(exist_ok=True)
    path = path or REPORTS_DIR / f"report-{dt.date.today():%Y-%m-%d}.md"
    path.write_text(build(**kw))
    return path
