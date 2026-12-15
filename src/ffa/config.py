"""League settings. Override with environment variables or a .env file."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
SEED_DIR = DATA_DIR / "seed"
SYNC_DIR = DATA_DIR / "synced"
REPORTS_DIR = REPO_ROOT / "reports"
TOKEN_PATH = Path(os.environ.get("FFA_TOKEN_PATH", Path.home() / ".ffa" / "yahoo_token.json"))


def _load_dotenv() -> None:
    env = REPO_ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"'))


_load_dotenv()


@dataclass(frozen=True)
class League:
    season: int = int(os.environ.get("FFA_SEASON", 2026))
    league_id: str = os.environ.get("FFA_LEAGUE_ID", "887723")
    my_team_id: int = int(os.environ.get("FFA_TEAM_ID", 8))
    num_teams: int = 10
    regular_season_weeks: int = 14
    playoff_teams: int = 6
    playoff_weeks: tuple[int, ...] = (15, 16, 17)
    # Starting lineup: QB, RB, RB, WR, WR, TE, W/R/T, K, DEF
    lineup: tuple[str, ...] = ("QB", "RB", "RB", "WR", "WR", "TE", "W/R/T", "K", "DEF")
    flex_eligible: frozenset[str] = field(default_factory=lambda: frozenset({"RB", "WR", "TE"}))


LEAGUE = League()
