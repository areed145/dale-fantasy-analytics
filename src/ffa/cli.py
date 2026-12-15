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
    from .yahoo import YahooAccessError, YahooAuthError
    try:
        return _main(argv)
    except (YahooAccessError, YahooAuthError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


def _main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ffa", description="Read-only fantasy football analytics")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("auth", help="Authorize read-only Yahoo access")
    s = sub.add_parser("sync", help="Pull standings, scoreboards and rosters from Yahoo")
    s.add_argument("--weeks", default="all", help="'all' (1 through current week) or e.g. 1-14,16")
    s.add_argument("--mine-only", action="store_true", help="Only pull our roster (faster)")
    r = sub.add_parser("report", help="Write a Markdown report to reports/")
    r.add_argument("--stdout", action="store_true")
    iw = sub.add_parser("import-web", help="Import CSVs from scripts/yahoo_web_scrape.js")
    iw.add_argument("matchups_csv")
    iw.add_argument("rosters_csv")
    sg = sub.add_parser("site", help="Build the static HTML dashboard")
    sg.add_argument("--out", default="_site")
    sub.add_parser("odds", help="Print playoff odds")
    w = sub.add_parser("waivers", help="Scan free agents and waivers (read-only)")
    w.add_argument("--notify", action="store_true", help="Send a push notification via ntfy")
    w.add_argument("--out", help="Also write the full list to this Markdown file")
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
        print(sync(None if a.weeks == "all" else _weeks(a.weeks), all_rosters=not a.mine_only))
    elif a.cmd == "report":
        from .report import build, write
        if a.stdout:
            print(build())
        else:
            print(f"Wrote {write()}")
    elif a.cmd == "site":
        from pathlib import Path

        from .site import build as build_site
        for p in build_site(Path(a.out)):
            print(f"Wrote {p}")
    elif a.cmd == "import-web":
        from pathlib import Path

        from .import_web import import_web
        print(import_web(Path(a.matchups_csv), Path(a.rosters_csv)))
    elif a.cmd == "waivers":
        from .notify import send
        from .waivers import format_message, scan
        pickups, needs, available = scan()
        title, body = format_message(pickups, needs)
        print(title + "\n\n" + body)
        if a.out:
            from pathlib import Path

            from .report import md_table
            cols = ["position", "rank", "player", "nfl_team", "avail", "status", "pct_owned", "pct_owned_delta"]
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            Path(a.out).write_text(f"# {title}\n\n```\n{body}\n```\n\n## All available\n\n"
                                   + md_table(available.sort_values(["position", "rank"])[cols]) + "\n")
        import datetime as _dt
        import json as _json

        from .config import SYNC_DIR
        SYNC_DIR.mkdir(parents=True, exist_ok=True)
        (SYNC_DIR / "waivers_latest.json").write_text(_json.dumps({
            "scanned": f"{_dt.datetime.now():%a %b %d, %Y}", "title": title, "needs": needs,
            "pickups": pickups.fillna("").to_dict(orient="records")}, indent=1, default=str))
        if a.notify:
            send(title, body)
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
