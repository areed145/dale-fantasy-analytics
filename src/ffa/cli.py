"""Command line entry point: `ffa auth | sync | report | odds | matchup`."""
from __future__ import annotations

import argparse
import sys

from .config import LEAGUE


def _weeks(spec: str) -> list[int]:
    out: list[int] = []
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-")
            out += list(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ffa", description="Read-only fantasy football analytics")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("auth", help="Authorize read-only Yahoo access")
    s = sub.add_parser("sync", help="Pull standings, scoreboards and rosters from Yahoo")
    s.add_argument("--weeks", default=f"1-{LEAGUE.regular_season_weeks}")
    s.add_argument("--mine-only", action="store_true", help="Only pull our roster (faster)")
    r = sub.add_parser("report", help="Write a Markdown report to reports/")
    r.add_argument("--stdout", action="store_true")
    sub.add_parser("odds", help="Print playoff odds")
    m = sub.add_parser("matchup", help="Win probability vs another team")
    m.add_argument("opponent_id", type=int)
    m.add_argument("--my-proj", type=float)
    m.add_argument("--opp-proj", type=float)
    a = ap.parse_args(argv)

    if a.cmd == "auth":
        from .yahoo import authorize_url, exchange_code
        print("1. Open this URL and click Agree:\n\n   " + authorize_url() + "\n")
        print("2. Your browser goes to https://localhost:8080/?code=... and shows an error page.")
        print("   That's expected. Copy the whole address from the address bar and paste it here.\n")
        tok = exchange_code(input("address or code> "))
        print("\nSaved token to ~/.ffa/yahoo_token.json")
        print("For GitHub Actions, save this as the YAHOO_REFRESH_TOKEN secret:\n\n" + tok["refresh_token"])
    elif a.cmd == "sync":
        from .sync import sync
        print(sync(_weeks(a.weeks), all_rosters=not a.mine_only))
    elif a.cmd == "report":
        from .report import build, write
        if a.stdout:
            print(build())
        else:
            print(f"Wrote {write()}")
    elif a.cmd in ("odds", "matchup"):
        from . import data
        from .analytics import playoffs
        mu, st = data.matchups(), data.standings()
        models = playoffs.models_from_matchups(mu) if not mu.empty else playoffs.models_from_standings(st)
        if a.cmd == "odds":
            seeds = st.sort_values("rank").team_id.head(LEAGUE.playoff_teams).tolist()
            print(playoffs.simulate_bracket(seeds, models).to_string(index=False))
        else:
            me, opp = models[LEAGUE.my_team_id], models[a.opponent_id]
            p = playoffs.win_prob(me, opp, a.my_proj, a.opp_proj)
            print(f"{me.name} vs {opp.name}: {p:.0%} win probability")
    return 0


if __name__ == "__main__":
    sys.exit(main())
