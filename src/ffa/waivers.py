"""Read-only waiver wire scanner.

Lists the best unowned players at each position (Yahoo's performance rank over
the last month), flags who is trending (rising % owned), and highlights the
positions where our roster has a need: injured or out starters, empty depth,
or a slot that has underperformed all season. It never places a claim.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from .config import LEAGUE
from .yahoo import YahooClient, _items, _merge

POSITIONS = ("QB", "RB", "WR", "TE", "K", "DEF")
OUT_STATUSES = {"O", "IR", "IR-R", "PUP-R", "PUP-P", "NFI-R", "SUSP", "D", "COVID-19"}
# Minimum healthy players we want at each position (starters + one backup for RB/WR).
DEPTH = {"QB": 1, "RB": 3, "WR": 3, "TE": 1, "K": 1, "DEF": 1}


def parse_players(fc: dict[str, Any], key: str = "league") -> pd.DataFrame:
    node = fc[key][1]["players"]
    if not isinstance(node, dict):  # empty collection comes back as []
        return pd.DataFrame()
    rows = []
    for rank, p in enumerate(_items(node, "player"), start=1):
        m = _merge(p)
        po = _merge(m.get("percent_owned", []))
        sel = _merge(m.get("selected_position", []))
        rows.append({
            "rank": rank,
            "player": m["name"]["full"],
            "position": str(m.get("display_position", "")).split(",")[0],
            "nfl_team": str(m.get("editorial_team_abbr", "")).upper(),
            "status": m.get("status", ""),
            "injury": m.get("injury_note", ""),
            "pct_owned": _num(po.get("value")),
            "pct_owned_delta": _num(po.get("delta")),
            "slot": sel.get("position", ""),
        })
    return pd.DataFrame(rows)


def _num(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


def roster_needs(roster: pd.DataFrame, weak_slots: list[str] | None = None) -> dict[str, list[str]]:
    """Positions where we need help, with the reason."""
    needs: dict[str, list[str]] = {}
    healthy = roster[~roster.status.isin(OUT_STATUSES)]
    for r in roster[roster.status.isin(OUT_STATUSES)].itertuples():
        needs.setdefault(r.position, []).append(f"{r.player} {r.status}")
    for pos, want in DEPTH.items():
        have = int((healthy.position == pos).sum())
        if have < want:
            needs.setdefault(pos, []).append(f"{have} healthy, want {want}")
    for pos in weak_slots or []:
        if pos in DEPTH:
            needs.setdefault(pos, []).append("weakest slot this season")
    return needs


def rank_pickups(available: pd.DataFrame, needs: dict[str, list[str]], per_position: int = 3) -> pd.DataFrame:
    """Top available players per needed position, then the biggest risers anywhere."""
    if available.empty:
        return available
    picks = []
    for pos in needs:
        top = available[available.position == pos].nsmallest(per_position, "rank").assign(reason=f"need {pos}")
        picks.append(top)
    risers = available.sort_values("pct_owned_delta", ascending=False).head(per_position)
    picks.append(risers.assign(reason="trending"))
    out = pd.concat(picks).drop_duplicates("player")
    return out.reset_index(drop=True)


def scan(client: YahooClient | None = None, count: int = 10) -> tuple[pd.DataFrame, dict[str, list[str]], pd.DataFrame]:
    """Returns (pickups, needs, all available). Read-only API calls only."""
    from . import data
    from .analytics import team

    client = client or YahooClient()
    lk = client.league_key()
    frames = []
    for status in ("W", "FA"):
        for pos in POSITIONS:
            df = parse_players(client.available_players(lk, pos, status=status, count=count))
            if not df.empty:
                frames.append(df.assign(avail=status))
    available = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if not available.empty:  # re-rank within position across FA + W
        available["rank"] = available.groupby("position")["rank"].rank(method="first")

    roster = parse_roster_now(client.roster(f"{lk}.t.{LEAGUE.my_team_id}"))
    slots = team.slot_strength(data.starters())
    weak = [s for s in slots[slots["diff"] < -1.5].slot.tolist() if s in DEPTH]
    needs = roster_needs(roster, weak)
    return rank_pickups(available, needs), needs, available


def parse_roster_now(fc: dict[str, Any]) -> pd.DataFrame:
    """Current roster (team resource) into the same shape as parse_players."""
    node = fc["team"][1]["roster"]["0"]["players"]
    return parse_players({"x": [None, {"players": node}]}, key="x")


def format_message(pickups: pd.DataFrame, needs: dict[str, list[str]]) -> tuple[str, str]:
    """Short title and body for a phone notification."""
    title = "Waiver scan: " + (", ".join(needs) + " needed" if needs else "no urgent needs")
    lines = []
    for pos, why in needs.items():
        lines.append(f"{pos}: {'; '.join(why)}")
    if lines:
        lines.append("")
    for r in pickups.itertuples():
        tag = "waivers" if getattr(r, "avail", "") == "W" else "FA"
        delta = f" ({r.pct_owned_delta:+.0f})" if pd.notna(r.pct_owned_delta) else ""
        lines.append(f"{r.position} {r.player} {r.nfl_team}, {tag}, {r.pct_owned:.0f}% owned{delta}")
    lines.append("")
    lines.append("Read-only scan. No claims were made.")
    return title, "\n".join(lines)
